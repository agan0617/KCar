// 加速帶的發光箭頭（BUG-013）：直接讀每條賽道 GLB 裡箭頭板的擺放，跟碰撞檔的加速帶、路面、賽道前進方向對照。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { TRACKS } from '../js/tracks.js';
import { Collision, SURF } from '../js/collision.js';
import { readTrackData } from '../server/load_track.mjs';

const root = fileURLToPath(new URL('..', import.meta.url));
const IDS = [...TRACKS.map((t) => t.id), 'testbed'];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

/** 向量套上四元數旋轉 */
function rotate([x, y, z, w], [a, b, c]) {
  const tx = 2 * (y * c - z * b), ty = 2 * (z * a - x * c), tz = 2 * (x * b - y * a);
  return [a + w * tx + y * tz - z * ty, b + w * ty + z * tx - x * tz, c + w * tz + x * ty - y * tx];
}

/** GLB 裡每塊箭頭板：位置、旋轉、縮放，還有底板與箭頭的外框 */
function arrows(id) {
  const b = readFileSync(`${root}/assets/${id}.glb`), n = b.readUInt32LE(12);
  const g = JSON.parse(b.subarray(20, 20 + n).toString('utf8')), out = [];
  const read = (i, k) => {
    const a = g.accessors[i], v = g.bufferViews[a.bufferView], o = 28 + n + (v.byteOffset || 0) + (a.byteOffset || 0);
    assert.equal(a.componentType, 5126);
    return Array.from({ length: a.count }, (_, r) => Array.from({ length: k }, (_, c) => b.readFloatLE(o + r * (v.byteStride || k * 4) + c * 4)));
  };
  for (const nd of g.nodes) {
    const m = g.meshes[nd.mesh];
    if (m?.name !== 'common_boost_arrow_a') continue;
    const box = (re) => g.accessors[m.primitives.find((q) => re.test(g.materials[q.material].name)).attributes.POSITION];
    const at = nd.extensions?.EXT_mesh_gpu_instancing?.attributes;
    const T = at ? read(at.TRANSLATION, 3) : [nd.translation || [0, 0, 0]];
    const R = at ? read(at.ROTATION, 4) : [nd.rotation || [0, 0, 0, 1]], S = at ? read(at.SCALE, 3) : [nd.scale || [1, 1, 1]];
    T.forEach((pos, i) => out.push({ pos, rot: R[i], scale: S[i], base: box(/BoostBase/), glow: box(/BoostGlow/) }));
  }
  return out;
}

/** 碰撞檔裡的加速帶：相連的加速帶三角形算一塊，回傳每塊的中心 */
function pads(col) {
  const T = col.tris, boss = new Map();
  const find = (k) => { while (boss.get(k) !== k) k = boss.get(k); return k; };
  const pt = new Map();
  for (let t = 0; t < col.surf.length; t++) {
    if (col.surf[t] !== SURF.BOOST) continue;
    const ks = [0, 3, 6].map((o) => {
      const p = [T[t * 9 + o], T[t * 9 + o + 1], T[t * 9 + o + 2]], k = p.map((v) => v.toFixed(2)).join();
      if (!boss.has(k)) { boss.set(k, k); pt.set(k, p); }
      return k;
    });
    for (const k of ks) boss.set(find(k), find(ks[0]));
  }
  const groups = new Map();
  for (const [k, p] of pt) { const r = find(k); groups.set(r, [...(groups.get(r) || []), p]); }
  return [...groups.values()].map((ps) => [0, 1, 2].map((a) => (Math.min(...ps.map((p) => p[a])) + Math.max(...ps.map((p) => p[a]))) / 2));
}

/** 所在路段的前進方向：在主線路寬內就用主線（捷徑的起點可能正好在加速帶上），否則用最近的捷徑 */
function forward(data, [x, y, z]) {
  let best = Infinity, dir = null, onMain = false;
  for (const { pts, closed } of [{ pts: data.pts, closed: true }, ...(data.shortcuts || []).map((s) => ({ pts: s.pts, closed: false }))]) {
    if (onMain) break;
    const n = pts.length / 3;
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const a = i * 3, b = ((i + 1) % n) * 3, e = [pts[b] - pts[a], pts[b + 1] - pts[a + 1], pts[b + 2] - pts[a + 2]];
      const u = Math.max(0, Math.min(1, ((x - pts[a]) * e[0] + (z - pts[a + 2]) * e[2]) / (e[0] ** 2 + e[2] ** 2)));
      const d = Math.hypot(x - pts[a] - e[0] * u, (y - pts[a + 1] - e[1] * u) * 3, z - pts[a + 2] - e[2] * u);
      if (d < best) { best = d; const l = Math.hypot(...e); dir = e.map((v) => v / l); if (closed) onMain = d < data.hw[i]; }
    }
  }
  return dir;
}

const cache = new Map();
function load(id) {
  if (!cache.has(id)) {
    const data = readTrackData(root, id);
    cache.set(id, { data, col: new Collision(data.col), list: arrows(id) });
  }
  return cache.get(id);
}

test('boost_arrows_face_up_and_forward', () => {
  const bad = [];
  for (const id of IDS) {
    const { data, col, list } = load(id), left = pads(col);
    if (!left.length || left.length !== list.length) bad.push(`${id}：碰撞檔有 ${left.length} 個加速帶，模型有 ${list.length} 塊箭頭板`);
    for (const { pos, rot } of list) {
      const at = `${id} (${pos.map((v) => v.toFixed(0)).join()})`;
      const near = left.findIndex((p) => Math.hypot(p[0] - pos[0], p[1] - pos[1], p[2] - pos[2]) < 1.5);
      if (near < 0) bad.push(`${at}：這裡沒有加速帶`); else left.splice(near, 1);
      const gd = col.ground(pos[0], pos[2], pos[1] + 1, {});
      const up = dot(rotate(rot, [0, 1, 0]), [gd.nx, gd.ny, gd.nz]), fw = dot(rotate(rot, [0, 0, 1]), forward(data, pos));
      if (!(up > 0.95)) bad.push(`${at}：加速帶箭頭板沒有朝上，跟路面法線的點積 ${up.toFixed(3)}`);
      if (!(fw > 0.95)) bad.push(`${at}：箭頭沒有指向前進方向，點積 ${fw.toFixed(3)}`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('boost_arrows_not_buried_in_road', () => {
  const bad = [];
  for (const id of IDS) {
    const { col, list } = load(id);
    for (const { pos, rot, scale, base, glow } of list) {
      let low = Infinity;
      for (const { min, max } of [base, glow]) {
        for (let i = 0; i <= 12; i++) {
          for (let j = 0; j <= 24; j++) {
            const l = [min[0] + (max[0] - min[0]) * i / 12, max[1], min[2] + (max[2] - min[2]) * j / 24];
            const w = rotate(rot, l.map((v, a) => v * scale[a])).map((v, a) => v + pos[a]);
            const gd = col.ground(w[0], w[2], w[1] + 1, {});
            if (gd) low = Math.min(low, w[1] - gd.y);
          }
        }
      }
      if (!(low >= 0.03)) bad.push(`${id} (${pos.map((v) => v.toFixed(0)).join()})：箭頭板最低處只比路面高 ${(low * 100).toFixed(1)} 公分`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n'));
});
