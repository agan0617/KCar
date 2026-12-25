// 楓紅峽谷新場景第 1 項（US-045）：遠山、岩壁、楓樹、起點門前後的護牆與佈置、抱橡果的大松鼠。直接讀 GLB 的內容與 layout 量。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { THEMES } from '../js/themes.js';
import { readPixels } from './sky_pixels.mjs';
import { Kart } from '../js/kart.js';
import { Track } from '../js/track.js';
import { readTrackData } from '../server/load_track.mjs';

const at = (p) => new URL(`../${p}`, import.meta.url);
const json = (p) => JSON.parse(readFileSync(at(p), 'utf8'));

function loadGlb(p) {
  const b = readFileSync(at(p));
  const n = b.readUInt32LE(12);
  const g = JSON.parse(b.subarray(20, 20 + n).toString('utf8'));
  const bin = 20 + n + 8;
  const read = (i) => {
    const a = g.accessors[i], v = g.bufferViews[a.bufferView];
    const k = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type];
    const [sz, get] = { 5126: [4, 'readFloatLE'], 5125: [4, 'readUInt32LE'], 5123: [2, 'readUInt16LE'], 5121: [1, 'readUInt8'], 5122: [2, 'readInt16LE'], 5120: [1, 'readInt8'] }[a.componentType];
    const max = a.normalized ? { 5123: 65535, 5121: 255, 5122: 32767, 5120: 127 }[a.componentType] : 1;
    const o = bin + (v.byteOffset || 0) + (a.byteOffset || 0);
    return Array.from({ length: a.count }, (_, r) => Array.from({ length: k }, (_, c) => b[get](o + r * (v.byteStride || k * sz) + c * sz) / max));
  };
  const tris = (m) => m.primitives.reduce((s, q) => s + (q.indices === undefined ? g.accessors[q.attributes.POSITION].count : g.accessors[q.indices].count) / 3, 0);
  /** 每個擺出來的物件（instancing 展開）：{mesh, pos, scale} */
  const placed = [];
  for (const nd of g.nodes) {
    if (nd.mesh === undefined) continue;
    const ins = nd.extensions?.EXT_mesh_gpu_instancing?.attributes;
    const base = nd.translation || [0, 0, 0], ns = nd.scale || [1, 1, 1];
    const T = ins ? read(ins.TRANSLATION) : [[0, 0, 0]], S = ins?.SCALE !== undefined ? read(ins.SCALE) : T.map(() => [1, 1, 1]);
    T.forEach((t, i) => placed.push({ mesh: g.meshes[nd.mesh], pos: t.map((v, k) => v * ns[k] + base[k]), scale: S[i].map((v, k) => v * ns[k]) }));
  }
  return { g, read, tris, placed, bytes: b.length, mat: (q) => g.materials[q.material], total: placed.reduce((s, o) => s + tris(o.mesh), 0) };
}
const glb = loadGlb('assets/canyon.glb');
const path = json('assets/canyon_path.json');
const layout = json('tools/blender/canyon_layout.json');
const N = path.pts.length / 3, P = (i) => path.pts.slice(((i + N) % N) * 3, ((i + N) % N) * 3 + 3);
const sideName = (d) => (d < 0 ? '左' : '右');

/** 離中心線最近的取樣：沿線距離（起點線前是負的）、左右（-1／1）、離中心線多遠、半路寬 */
function locate(x, z) {
  let best = { d: Infinity };
  for (let i = 0; i < N; i++) {
    const [px, , pz] = P(i), d = Math.hypot(x - px, z - pz);
    if (d < best.d) best = { d, i };
  }
  const [ax, , az] = P(best.i), [bx, , bz] = P(best.i + 1), s = best.i * path.step;
  return { s: s > path.length / 2 ? s - path.length : s, side: (bx - ax) * (z - az) - (bz - az) * (x - ax) >= 0 ? 1 : -1, d: best.d, hw: path.hw[best.i] };
}

// ---- 遠山
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const srgb = (c) => 255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
const hexLin = (h) => [1, 3, 5].map((i) => lin(parseInt(h.slice(i, i + 2), 16) / 255));
const avg = (list) => [0, 1, 2].map((i) => list.reduce((s, c) => s + c[i], 0) / list.length);
const lum = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

/** 每一座遠山：山形（已乘縮放）、三角形、線性頂點色、離賽道中心多遠 */
function placedMountains() {
  const X = [], Z = [];
  for (let i = 0; i < N; i++) { X.push(P(i)[0]); Z.push(P(i)[2]); }
  const mid = (v) => (Math.min(...v) + Math.max(...v)) / 2, cx = mid(X), cz = mid(Z);
  return glb.placed.filter((o) => o.mesh.primitives.every((q) => /^Mountain/.test(glb.mat(q).name))).map((o, k) => {
    const pos = [], col = [], tri = [];
    for (const q of o.mesh.primitives) {
      assert.ok(q.attributes.COLOR_0 !== undefined, `${o.mesh.name} 要有頂點色`);
      const b = pos.length, idx = glb.read(q.indices);
      pos.push(...glb.read(q.attributes.POSITION).map((v) => v.map((c, i) => c * o.scale[i])));
      col.push(...glb.read(q.attributes.COLOR_0).map((c) => c.slice(0, 3)));
      for (let i = 0; i < idx.length; i += 3) tri.push([idx[i][0] + b, idx[i + 1][0] + b, idx[i + 2][0] + b]);
    }
    return { name: `${o.mesh.name}#${k}`, pos, col, tri, dist: Math.hypot(o.pos[0] - cx, o.pos[2] - cz) };
  });
}

/** 從側面看的輪廓在一半高度處，主峰那一段連續有多寬（axis 0＝看長邊、2＝看短邊） */
function halfWidth(o, axis) {
  const ys = o.pos.map((p) => p[1]), y0 = Math.min(...ys), H = Math.max(...ys) - y0, half = y0 + H / 2;
  const peak = o.pos[ys.indexOf(Math.max(...ys))][axis], spans = [];
  for (const t of o.tri) { // 每個三角形高於一半高度的部分，投影在水平方向是一段區間
    const x = [];
    t.forEach((i, k) => {
      const a = o.pos[i], b = o.pos[t[(k + 1) % 3]];
      if (a[1] >= half) x.push(a[axis]);
      if ((a[1] >= half) !== (b[1] >= half)) x.push(a[axis] + (b[axis] - a[axis]) * (half - a[1]) / (b[1] - a[1]));
    });
    if (x.length) spans.push([Math.min(...x), Math.max(...x)]);
  }
  spans.sort((a, b) => a[0] - b[0]);
  let cur = null;
  for (const s of spans) { // 併成連續的一段；隔著山谷的矮峰不算進主峰的寬度
    if (cur && s[0] <= cur[1] + 1e-3) cur[1] = Math.max(cur[1], s[1]);
    else { if (cur && peak <= cur[1]) break; cur = [...s]; }
  }
  return { w: cur[1] - cur[0], H };
}

/** 照遊戲的霧（three.js 線性霧：smoothstep(near, far, 距離)，在線性色彩混合）算完的顏色；遠山另乘主題的 mountainFog */
function fogged(c, dist) {
  const th = THEMES.autumn, t = Math.min(1, Math.max(0, (dist - th.fog[0]) / (th.fog[1] - th.fog[0])));
  const f = t * t * (3 - 2 * t) * (th.mountainFog ?? 1), h = hexLin(th.horizon);
  return c.map((v, i) => v + (h[i] - v) * f);
}

const sub = (a, b) => a.map((v, k) => v - b[k]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
/** 從 o 沿 d 射出，碰到三角形的位置（d 的倍數）；沒碰到回 Infinity。整圈要算上億次，拆成純數字、不產生陣列 */
function hit([ox, oy, oz], [dx, dy, dz], [[ax, ay, az], [bx, by, bz], [cx, cy, cz]]) {
  const ex = bx - ax, ey = by - ay, ez = bz - az, fx = cx - ax, fy = cy - ay, fz = cz - az;
  const hx = dy * fz - dz * fy, hy = dz * fx - dx * fz, hz = dx * fy - dy * fx, a = ex * hx + ey * hy + ez * hz;
  if (Math.abs(a) < 1e-9) return Infinity;
  const sx = ox - ax, sy = oy - ay, sz = oz - az, u = (sx * hx + sy * hy + sz * hz) / a;
  if (u < 0 || u > 1) return Infinity;
  const qx = sy * ez - sz * ey, qy = sz * ex - sx * ez, qz = sx * ey - sy * ex, v = (dx * qx + dy * qy + dz * qz) / a;
  const r = (fx * qx + fy * qy + fz * qz) / a;
  return v < 0 || u + v > 1 || r <= 0 ? Infinity : r;
}
/** 從 eye 往外看，把三角形按水平方位分成 180 格；回傳「這個方向可能碰到的三角形」 */
function byBearing(tris, eye) {
  const N = 180, bins = Array.from({ length: N }, () => []), at = (p) => ((Math.atan2(p[2] - eye[2], p[0] - eye[0]) / Math.PI + 1) * N) / 2;
  for (const t of tris) {
    const a = at(t[0]), rel = t.map((p) => { const d = at(p) - a; return d > N / 2 ? d - N : d < -N / 2 ? d + N : d; }), lo = Math.min(...rel), hi = Math.max(...rel);
    if (hi - lo >= N / 2) bins.forEach((b) => b.push(t)); // 跨過頭頂的，每個方向都算
    else for (let k = Math.floor(a + lo - 0.01); k <= Math.floor(a + hi + 0.01); k++) bins[(k + N) % N].push(t);
  }
  return (p) => bins[Math.floor(at(p)) % N];
}
/** 每個擺出來的物件（instancing、旋轉、縮放都展開）：{name, pos, r（離 pos 最遠的點）, tris（世界座標三角形，用到才算）} */
function worldObjects(want) {
  const out = [];
  for (const nd of glb.g.nodes) {
    if (nd.mesh === undefined) continue;
    const m = glb.g.meshes[nd.mesh];
    if (!want(m)) continue;
    const parts = m.primitives.map((q) => ({ mat: glb.mat(q).name, V: glb.read(q.attributes.POSITION), I: glb.read(q.indices).map((i) => i[0]) }));
    const at = nd.extensions?.EXT_mesh_gpu_instancing?.attributes, T = at ? glb.read(at.TRANSLATION) : [[0, 0, 0]];
    const R = at?.ROTATION !== undefined ? glb.read(at.ROTATION) : T.map(() => [0, 0, 0, 1]), S = at?.SCALE !== undefined ? glb.read(at.SCALE) : T.map(() => [1, 1, 1]);
    const turn = (p, [x, y, z, w]) => { const c = cross([x, y, z], p).map((v) => 2 * v), e = cross([x, y, z], c); return p.map((v, k) => v + w * c[k] + e[k]); };
    const place = (p, t, r, s) => turn(p.map((v, k) => v * s[k]), r).map((v, k) => v + t[k]);
    const nt = nd.translation || [0, 0, 0], nr = nd.rotation || [0, 0, 0, 1], ns = nd.scale || [1, 1, 1];
    const far = parts.reduce((b, { V }) => V.reduce((q, p) => Math.max(q, Math.hypot(...p)), b), 0) * Math.max(...ns.map(Math.abs));
    T.forEach((t, i) => {
      let tris;
      out.push({
        name: m.name, pos: place(t, nt, nr, ns), r: far * Math.max(...S[i]), local: (p) => place(place(p, t, R[i], S[i]), nt, nr, ns),
        get tris() {
          return tris ||= parts.flatMap(({ mat, V, I }) => {
            const P = V.map((p) => place(place(p, t, R[i], S[i]), nt, nr, ns)), list = [];
            for (let k = 0; k < I.length; k += 3) list.push(Object.assign([P[I[k]], P[I[k + 1]], P[I[k + 2]]], { mat }));
            return list;
          });
        },
      });
    });
  }
  return out;
}


/** 看得到的地面（地形、過渡帶、岩壁）最高在哪裡；沒有地面回 -Infinity。先按 12 公尺的格子分堆 */
const groundAt = (() => {
  let cells;
  const C = 12, key = (x, z) => `${Math.floor(x / C)},${Math.floor(z / C)}`;
  return (x, z) => {
    if (!cells) {
      cells = new Map();
      for (const t of worldObjects((m) => /^(Terrain|Verge|CanyonCliff|Tunnel.*)$/.test(m.name)).flatMap((o) => o.tris)) {
        const X = t.map((p) => p[0]), Z = t.map((p) => p[2]);
        for (let a = Math.floor(Math.min(...X) / C); a <= Math.floor(Math.max(...X) / C); a++) {
          for (let b = Math.floor(Math.min(...Z) / C); b <= Math.floor(Math.max(...Z) / C); b++) cells.set(`${a},${b}`, [...(cells.get(`${a},${b}`) || []), t]);
        }
      }
    }
    let y = -Infinity;
    for (const t of cells.get(key(x, z)) || []) {
      const h = hit([x, 500, z], [0, -1, 0], t);
      if (h < Infinity) y = Math.max(y, 500 - h);
    }
    return y;
  };
})();

// ---- 沿線位置：s 可以是負的（起點線前）
const LAP = path.length, START = 3429 - LAP, END = 170; // 第 1 項的路段：3,429 公尺過起點線到 170 公尺
const AHEAD = 5.5, EYE = 2.6; // 追車鏡頭：車後幾公尺、離路面多高
const frameAt = (s) => { // 沿線 s 公尺：路中間、前進方向、右手方向
  const i = Math.round(((s % LAP) + LAP) % LAP / path.step) % N, c = P(i), n = P(i + 1), l = Math.hypot(n[0] - c[0], n[2] - c[2]), f = [(n[0] - c[0]) / l, (n[2] - c[2]) / l];
  return { i, c, f, r: [-f[1], f[0]], eye: [c[0] - f[0] * AHEAD, c[1] + EYE, c[2] - f[1] * AHEAD] };
};
/** 只跟沿線 a～b 這一段比：沿線距離、離中心線多遠、左右、半路寬、路面高度 */
function locateIn(x, z, a, b) {
  let best = { d: Infinity };
  for (let i = Math.floor(a / path.step); i * path.step <= b; i++) { const p = P(i), d = Math.hypot(x - p[0], z - p[2]); if (d < best.d) best = { d, i }; }
  const s = best.i * path.step, { c, r } = frameAt(s);
  return { s, d: best.d, side: (x - c[0]) * r[0] + (z - c[2]) * r[1] >= 0 ? 1 : -1, hw: path.hw[(best.i + N) % N], y: c[1] };
}
/** 主線與捷徑的取樣：[x, z, 半路寬, 高度]，按 40 公尺的格子分堆，找最近的路不用整圈比 */
const roads = [...Array.from({ length: N }, (_, i) => [P(i)[0], P(i)[2], path.hw[i], P(i)[1]]),
  ...path.shortcuts.flatMap((sc) => Array.from({ length: sc.pts.length / 3 }, (_, i) => [sc.pts[i * 3], sc.pts[i * 3 + 2], sc.hw, sc.pts[i * 3 + 1]]))];
function nearestRoad(x, z) { // 離路邊最近的那個取樣與距離
  let best = { d: Infinity };
  for (const r of roads) { const d = Math.hypot(x - r[0], z - r[1]) - r[2]; if (d < best.d) best = { d, r }; }
  return best;
}
/** 起點這一段（第 1 項的路段，前後各多看 pad 公尺）的新護牆三角形：{t, uv, l（沿線位置）, cap（頂蓋、下緣）, image（貼圖名）}。吊橋從上面跨過去，只跟這一段比、高度差太多的不算 */
function wallTris(pad = 0) {
  const out = [];
  for (const nd of glb.g.nodes) {
    if (nd.mesh === undefined) continue;
    const mv = nd.translation || [0, 0, 0], k = nd.scale || [1, 1, 1];
    for (const q of glb.g.meshes[nd.mesh].primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name)) continue;
      const cap = /Cap/.test(m.name), V = glb.read(q.attributes.POSITION).map((p) => p.map((v, i) => v * k[i] + mv[i])), I = glb.read(q.indices).map((i) => i[0]);
      const U = cap ? null : glb.read(q.attributes.TEXCOORD_0), image = cap ? '' : glb.g.images[glb.g.textures[m.pbrMetallicRoughness.baseColorTexture.index].source].name;
      for (let j = 0; j < I.length; j += 3) {
        const ids = [I[j], I[j + 1], I[j + 2]], t = ids.map((i) => V[i]), c = [0, 1, 2].map((a) => (t[0][a] + t[1][a] + t[2][a]) / 3), l = locateIn(c[0], c[2], START - pad - 8, END + pad + 8);
        if (l.s < START - pad || l.s > END + pad || l.d > 20 || Math.abs(c[1] - l.y) > 3) continue;
        out.push({ t, uv: cap ? null : ids.map((i) => U[i]), l, cap, image });
      }
    }
  }
  return out;
}

const TREE = /^canyon_(maple|pine)_/;
const isNew = (m) => /^canyon_/.test(m.name) && !TREE.test(m.name) && !/^canyon_(squirrel|wallpost|gate|arch)/.test(m.name); // 新佈置（樹、松鼠、柱子、門不算）
/** 護牆換到哪裡了：有字樣的護牆佔一圈幾成，決定用哪一項的額度（第 2、3 項做完各自放寬，數字在草稿第 2 節） */
const lettered = () => { let from = 0, sum = 0; for (const w of layout.dressing?.walls || []) { const to = w.to ?? LAP; if (w.tex) sum += to - from; from = to; } return sum; };

test('canyon_mountains_two_layers_clear_of_horizon', () => {
  const ms = placedMountains().sort((a, b) => a.dist - b.dist), h = hexLin(THEMES.autumn.horizon).map(srgb);
  assert.equal(THEMES.autumn.mountainFog, 0.35, '遠山少吃霧的比例');
  assert.ok(ms.length >= 12, `外圍的遠山至少 12 座、一座一個物件，現在 ${ms.length}`);
  for (const o of ms) {
    assert.ok(o.tri.length >= 200, `${o.name} 只有 ${o.tri.length} 個三角形`);
    for (const [axis, label] of [[0, '長邊'], [2, '短邊']]) {
      const { w, H } = halfWidth(o, axis);
      assert.ok(w >= 1.5 * H, `${o.name} 從${label}看太尖：高 ${H.toFixed(0)}、半高處寬 ${w.toFixed(0)}`);
    }
    const ys = o.pos.map((p) => p[1]), y0 = Math.min(...ys), H = Math.max(...ys) - y0;
    const c = fogged(avg(o.col.filter((_, i) => ys[i] > y0 + 0.35 * H && ys[i] < y0 + 0.65 * H)), o.dist).map(srgb), d = Math.hypot(...c.map((v, i) => v - h[i]));
    assert.ok(d >= 40, `${o.name} 山腰跟地平線只差 ${d.toFixed(0)}`);
  }
  const gaps = ms.slice(1).map((o, i) => o.dist - ms[i].dist), cut = gaps.indexOf(Math.max(...gaps)) + 1, layers = [ms.slice(0, cut), ms.slice(cut)];
  assert.ok(gaps[cut - 1] >= 100, `前後兩層要拉開，現在最大間隔 ${gaps[cut - 1].toFixed(0)} 公尺`);
  for (const l of layers) assert.ok(l.length >= 5, `每層至少 5 座，現在 ${layers.map((q) => q.length)}`);
  const [near, back] = layers.map((l) => lum(avg(l.map((o) => fogged(avg(o.col), o.dist)))));
  assert.ok(near < back, `前層亮度 ${near.toFixed(3)} 要比後層 ${back.toFixed(3)} 低`);
});

test('canyon_steep_walls_are_rock', () => {
  // 離路 120 公尺內、坡度超過 50 度的地面：車到得了的不算（從最近的路走過去會先撞到護牆或邊界牆的，就是到不了）
  const col = json('assets/canyon_col.json'), buf = Buffer.from(col.walls, 'base64'), walls = [];
  for (let o = 0; o < buf.length; o += 24) walls.push([0, 4, 8, 12, 16, 20].map((k) => buf.readFloatLE(o + k))); // x0, z0, x1, z1, 底, 頂
  const crosses = (ax, az, bx, bz, y) => walls.some(([x0, z0, x1, z1, lo, hi]) => {
    if (lo > y + 2 || hi < y - 1) return false;
    const dx = bx - ax, dz = bz - az, ex = x1 - x0, ez = z1 - z0, q = dx * ez - dz * ex;
    if (Math.abs(q) < 1e-9) return false;
    const t = ((x0 - ax) * ez - (z0 - az) * ex) / q, u = ((x0 - ax) * dz - (z0 - az) * dx) / q;
    return t > 0 && t < 1 && u >= 0 && u <= 1;
  });
  let rock = 0, bare = 0;
  const where = new Map();
  for (const t of worldObjects((m) => /^(Terrain|Verge|TunnelCover|CanyonCliff)$/.test(m.name)).flatMap((o) => o.tris)) {
    const n = cross(sub(t[1], t[0]), sub(t[2], t[0])), len = Math.hypot(...n);
    if (len < 1e-6 || Math.abs(n[1]) / len > Math.cos(50 * Math.PI / 180)) continue;
    const c = [0, 1, 2].map((k) => (t[0][k] + t[1][k] + t[2][k]) / 3), { d, r } = nearestRoad(c[0], c[2]);
    if (d > 120) continue;
    if (!/^(Cliff|Ground|IslandGround)$/.test(t.mat) || !crosses(r[0], r[1], c[0], c[2], r[3])) continue; // 岩石與草地用同一個算法，比例才公平
    if (t.mat === 'Cliff') { rock += len / 2; continue; }
    bare += len / 2;
    const k = `${Math.round(c[0] / 20) * 20},${Math.round(c[2] / 20) * 20}`;
    where.set(k, (where.get(k) || 0) + len / 2);
  }
  assert.ok(rock >= 8000, `岩石材質的陡面只有 ${rock.toFixed(0)} 平方公尺`);
  const worst = [...where].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k, v]) => `(${k}) ${v.toFixed(0)}`);
  assert.ok(rock / (rock + bare) >= 0.9, `陡面只有 ${(100 * rock / (rock + bare)).toFixed(0)}% 是岩石，還是草地的在 ${worst.join('、')} 平方公尺`);
});

test('canyon_trees_maple_and_pine', () => {
  const old = glb.placed.filter((o) => /_(tree_autumn|birch_autumn|pine_autumn|willow_autumn|oak_fall|tree_fall|pine_fall)_|^autumn_maple_/.test(o.mesh.name));
  assert.equal(old.length, 0, `還有 ${old.length} 棵舊的多角塊樹：${[...new Set(old.map((o) => o.mesh.name))].join('、')}`);
  const trees = glb.placed.filter((o) => TREE.test(o.mesh.name)), share = (re) => trees.filter((o) => re.test(o.mesh.name)).length / trees.length;
  assert.ok(trees.length >= 1000, `樹只剩 ${trees.length} 棵`);
  assert.ok(share(/^canyon_pine_/) <= 0.2 && share(/^canyon_pine_/) > 0.02, `松樹占 ${(share(/^canyon_pine_/) * 100).toFixed(0)}%，要少量、不超過兩成`);
  for (const [c, label] of [['red', '紅'], ['orange', '橘'], ['gold', '金黃']]) assert.ok(share(new RegExp(`^canyon_maple_${c}_`)) >= 0.1, `${label}色的楓樹太少（${(share(new RegExp(`^canyon_maple_${c}_`)) * 100).toFixed(0)}%）`);
  const heavy = trees.filter((o) => glb.tris(o.mesh) > 250 && nearestRoad(o.pos[0], o.pos[2]).d > 40);
  assert.equal(heavy.length, 0, `離路 40 公尺以外還有 ${heavy.length} 棵超過 250 面：${heavy.slice(0, 5).map((o) => `${o.mesh.name}（${glb.tris(o.mesh)} 面）`).join('、')}`);
});

test('canyon_squirrel_seen_from_grid', () => {
  const part = (k) => { const [o, ...more] = worldObjects((m) => m.name === `canyon_squirrel_${k}`); assert.ok(o && !more.length, `大松鼠要有一個 squirrel_${k}`); return o; };
  const body = part('body'), base = part('base'), show = { 臉: part('face'), 橡果: part('acorn'), 尾巴: part('tail') };
  const all = [body, ...Object.values(show)].flatMap((o) => o.tris.flat()), ys = all.map((p) => p[1]), lo = ys.reduce((a, b) => Math.min(a, b)), top = ys.reduce((a, b) => Math.max(a, b));
  assert.ok(top - lo >= 55, `總高 ${(top - lo).toFixed(1)} 公尺，至少 55`);
  assert.ok(nearestRoad(body.pos[0], body.pos[2]).d > 50, '要站在車到不了的山坡上');
  // 台座：腳邊一整圈都埋在坡裡，松鼠坐在台座上
  const rim = base.tris.flat(), y0 = rim.reduce((a, p) => Math.min(a, p[1]), Infinity), y1 = rim.reduce((a, p) => Math.max(a, p[1]), -Infinity);
  const air = rim.filter((p) => p[1] < y0 + 0.5 && groundAt(p[0], p[2]) < p[1]);
  assert.equal(air.length, 0, `台座有 ${air.length} 個點懸在地面上`);
  assert.ok(lo <= y1 + 0.05, `松鼠離台座還有 ${(lo - y1).toFixed(1)} 公尺`);
  // 起點線後 18 公尺的追車鏡頭
  const { eye, f, r } = frameAt(-18), own = [body, base, ...Object.values(show)].flatMap((o) => o.tris), self = byBearing(own, eye);
  const far = Math.hypot(body.pos[0] - eye[0], body.pos[2] - eye[2]);
  const gaze = sub(body.pos, eye), aside = (o) => { const v = sub(o.pos, eye); return Math.abs(v[0] * gaze[2] - v[2] * gaze[0]) / far; }; // 離視線多遠
  const others = byBearing(worldObjects((m) => !/^(Mountain|Clouds|canyon_squirrel)/.test(m.name)).filter((o) => o.r > 60 || aside(o) < o.r + 45).flatMap((o) => o.tris).filter((t) => t.some((p) => { // 只留視線那個方向、松鼠前面的
    const v = sub(p, eye), z = v[0] * f[0] + v[2] * f[1];
    return z > -30 && z < far + 60;
  })), eye);
  for (const [name, o] of Object.entries(show)) {
    let hid = 0, n = 0, open = 0;
    const step = Math.max(1, Math.floor(o.tris.length / 500));
    for (let k = 0; k < o.tris.length; k += step) {
      const t = o.tris[k], c = [0, 1, 2].map((i) => (t[0][i] + t[1][i] + t[2][i]) / 3), v = sub(c, eye);
      if (dot(cross(sub(t[1], t[0]), sub(t[2], t[0])), v) >= 0) continue; // 背面
      n++;
      if (!self(c).some((q) => q !== t && hit(eye, v, q) < 0.999)) open++;
      if (others(c).some((q) => hit(eye, v, q) < 0.999)) hid++;
    }
    assert.ok(n >= 40, `${name}朝鏡頭的面太少（${n}）`);
    assert.ok(hid <= 0.1 * n, `${name}被擋住 ${(100 * hid / n).toFixed(0)}%，最多一成`);
    assert.ok(open >= 0.3 * n, `${name}有 ${(100 - 100 * open / n).toFixed(0)}% 藏在松鼠自己後面`);
    assert.ok(o.tris.flat().reduce((a, p) => Math.min(a, p[1]), Infinity) - groundAt(body.pos[0], body.pos[2]) >= 18, `${name}要在離地 18 公尺以上`);
  }
  // 尾巴往右翹出來：從鏡頭看，尾巴的中心在身體右邊
  const mid = (o) => { const p = o.tris.flat(); return [0, 1, 2].map((k) => p.reduce((s, q) => s + q[k], 0) / p.length); }, right = (o) => { const v = sub(mid(o), eye); return v[0] * r[0] + v[2] * r[1]; };
  assert.ok(right(show.尾巴) > right(body) + 6, `尾巴只比身體偏右 ${(right(show.尾巴) - right(body)).toFixed(1)} 公尺`);
  assert.ok(Math.hypot(...[0, 2].map((k) => mid(show.臉)[k] - eye[k])) < Math.hypot(...[0, 2].map((k) => mid(body)[k] - eye[k])), '臉要朝起點');
});

test('canyon_start_dressing_and_walls', () => {
  // 每 20 公尺、左右兩側都有新佈置
  const cells = new Set(), kinds = new Set(), CELLS = Math.ceil((END - START) / 20);
  for (const o of glb.placed) {
    if (!isNew(o.mesh)) continue;
    const l = locateIn(o.pos[0], o.pos[2], START - 20, END + 20);
    if (l.s < START || l.s >= END || l.d - l.hw > 25 || Math.abs(o.pos[1] - l.y) > 15) continue;
    cells.add(`${l.side}:${Math.floor((l.s - START) / 20)}`);
    kinds.add(o.mesh.name);
    const y = groundAt(o.pos[0], o.pos[2]);
    if (!/nobori|bunting|arch/.test(o.mesh.name)) assert.ok(o.pos[1] - y < 0.6, `${o.mesh.name}（沿線 ${l.s.toFixed(0)}）懸空 ${(o.pos[1] - y).toFixed(1)} 公尺`);
  }
  assert.ok(kinds.size >= 8, `新佈置只有 ${kinds.size} 種`);
  const empty = [];
  for (const side of [-1, 1]) for (let k = 0; k < CELLS; k++) if (!cells.has(`${side}:${k}`)) empty.push(`${sideName(side)}側 ${(START + k * 20).toFixed(0)}～${(START + k * 20 + 20).toFixed(0)}`);
  assert.equal(empty.length, 0, `路邊 25 公尺內沒有新佈置：${empty.join('、')} 公尺`);
  // 護牆：兩側每一個取樣都有新字樣，而且有厚度
  const has = { '-1': new Set(), 1: new Set() }, across = { '-1': {}, 1: {} };
  for (const { t, l, cap } of wallTris()) {
    if (!cap) has[l.side].add(Math.round(l.s / path.step));
    else if (l.s > -60 && l.s < 100) for (const p of t) { // 同一個斷面的頂蓋從內緣到外緣多寬：路寬變化不會混進來
      const g = frameAt(l.s), k = Math.round(l.s / path.step), w = Math.abs((p[0] - g.c[0]) * g.r[0] + (p[2] - g.c[2]) * g.r[1]), y = p[1] - l.y;
      if (y > 0.9) (across[l.side][k] ||= []).push(w);
    }
  }
  for (const side of [-1, 1]) {
    const bare = [];
    for (let i = Math.ceil(START / path.step) + 1; i * path.step < END - 2; i++) if (![-1, 0, 1].some((k) => has[side].has(i + k))) bare.push(Math.round(i * path.step));
    assert.equal(bare.length, 0, `${sideName(side)}側護牆沒有新字樣：${bare.join('、')} 公尺`);
    const wide = Object.values(across[side]).map((w) => Math.max(...w) - Math.min(...w));
    assert.ok(wide.length > 50 && wide.every((w) => w >= 0.6 && w < 1), `${sideName(side)}側護牆厚度 ${Math.min(...wide).toFixed(2)}～${Math.max(...wide).toFixed(2)} 公尺，要 0.6 以上`);
  }
  // 貼圖：每個色塊裡，不同顏色的字與圖案之間至少隔 8 像素
  const cuts = layout.dressing.walls.find((w) => w.tex).cuts;
  const { w, h, d } = readPixels([fileURLToPath(at('assets_src/tex/canyon_wall.png'))])[0], PAL = { 深紅: [156, 28, 32], 米白: [251, 241, 217], 金黃: [240, 174, 48] };
  const kind = (x, y) => Object.keys(PAL).find((k) => Math.hypot(...PAL[k].map((v, i) => v - d[(y * w + x) * 3 + i])) < 40);
  const solid = [0, ...cuts, 1].filter((v, i, a) => i === 0 || v - a[i - 1] > 0.1).map((v) => Math.round(v * w)), y0 = Math.round(h * 0.08), y1 = Math.round(h * 0.82);
  assert.equal(solid.length, 4, '一輪字要剛好三個色塊');
  for (let b = 0; b < 3; b++) {
    const x0 = solid[b] + 34, x1 = solid[b + 1] - 4, seen = {}; // 每個色塊開頭有兩條分隔的直條
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) (seen[kind(x, y)] ||= []).push([x, y]);
    delete seen.undefined;
    const [bg, ...ink] = Object.keys(seen).sort((p, q) => seen[q].length - seen[p].length);
    assert.equal(ink.length, 2, `第 ${b + 1} 個色塊要有底色、字、圖案三種顏色，現在 ${[bg, ...ink].join('、')}`);
    assert.ok(ink.every((k) => seen[k].length > 1500), `第 ${b + 1} 個色塊的字或圖案太小`);
    const other = new Uint8Array(w * h);
    for (const [x, y] of seen[ink[1]]) other[y * w + x] = 1;
    for (const [x, y] of seen[ink[0]]) for (let dy = -7; dy <= 7; dy++) for (let dx = -7; dx <= 7; dx++) {
      if (dx * dx + dy * dy < 64 && y + dy >= 0 && y + dy < h && other[(y + dy) * w + x + dx]) assert.fail(`第 ${b + 1} 個色塊：字跟圖案在 (${x}, ${y}) 只隔 ${Math.hypot(dx, dy).toFixed(1)} 像素`);
    }
  }
});

test('canyon_wall_text_upright_and_not_blocked', () => {
  // 方向：起點這一段朝路的那一面，上緣貼圖座標小、下緣大，從路上看由左往右；字不能切到一半
  const cuts = layout.dressing?.walls?.find((w) => w.tex)?.cuts, spans = { '-1': [], 1: [] };
  assert.ok(cuts, '護牆還沒有新字樣');
  let n = 0;
  for (const { t, uv, l, cap, image } of wallTris(60)) { // 多看前後 60 公尺：路段的邊界才不會剛好把字截斷
    if (cap) continue;
    assert.match(image, /canyon_wall/, '字樣要用楓紅峽谷自己的');
    const c = [0, 1, 2].map((a) => (t[0][a] + t[1][a] + t[2][a]) / 3), { c: mid } = frameAt(l.s), nn = cross(sub(t[1], t[0]), sub(t[2], t[0]));
    if (nn[0] * (mid[0] - c[0]) + nn[2] * (mid[2] - c[2]) <= 0) continue; // 只看朝路的那一面
    const hi = [0, 1, 2].reduce((a, b) => (t[b][1] > t[a][1] ? b : a)), lo = [0, 1, 2].reduce((a, b) => (t[b][1] < t[a][1] ? b : a)), tag = `${sideName(l.side)}側 ${l.s.toFixed(0)} 公尺`;
    assert.ok(uv[hi][1] < 0.05 && uv[lo][1] > 0.95, `${tag}：字上下顛倒（上緣 v＝${uv[hi][1].toFixed(2)}、下緣 ${uv[lo][1].toFixed(2)}）`);
    n++;
    const e = [nn[2], -nn[0]], w = Math.hypot(...e), at = (j) => (t[j][0] * e[0] + t[j][2] * e[1]) / w, s = [0, 1, 2].sort((a, b) => at(a) - at(b)), du = uv[s[2]][0] - uv[s[0]][0];
    if (Math.abs(du) < 1e-4) continue; // 末端素面收邊
    assert.ok(du > 0, `${tag}：字左右相反`);
    const per = (at(s[2]) - at(s[0])) / du;
    assert.ok(per > 12.5 && per < 20, `${tag}：一輪字 ${per.toFixed(1)} 公尺，被擠扁或拉長`);
    spans[l.side].push([Math.min(...uv.map((q) => q[0])), Math.max(...uv.map((q) => q[0])), l.s]);
  }
  assert.ok(n > 300, `只有 ${n} 個字樣三角形`);
  for (const side of [-1, 1]) for (const half of [0, 1]) { // 起點線前後各自接成連續的字，這個路段裡的頭尾都要在字與字的分隔上
    const list = spans[side].filter((q) => (q[2] < 0 ? 0 : 1) === half).sort((p, q) => p[0] - q[0]), run = [];
    for (const [a, b, s] of list) {
      const last = run.at(-1);
      if (!last || a > last.b + 0.003) run.push({ a, b, sa: s, sb: s });
      else if (b > last.b) Object.assign(last, { b, sb: s });
    }
    for (const [u, s] of run.flatMap((q) => [[q.a, q.sa], [q.b, q.sb]])) {
      if (s < START - 4 || s > END + 12) continue;
      const v = u - Math.floor(u);
      assert.ok([0, 1, ...cuts].some((c) => Math.abs(v - c) < 0.012), `${sideName(side)}側 ${s.toFixed(0)} 公尺的字切到一半（第 ${u.toFixed(3)} 輪）`);
    }
  }

  // 遮擋：沿整圈每 8 公尺站在路中間、追車鏡頭的高度往前看 60 公尺。木圍欄怎麼看都不能蓋到字；
  // 旗桿、花叢、佈置只管正要開過去的那一段，同一個位置看過去，每 6 公尺護牆的字最多遮一半
  const mats = (m) => m.primitives.map((q) => glb.mat(q).name), wall = [], text = [];
  for (const o of worldObjects((m) => mats(m).some((k) => /^WallBanner/.test(k)))) for (const t of o.tris) { wall.push(t); if (!/Cap/.test(t.mat)) text.push(t); }
  const wood = worldObjects((m) => mats(m).includes('Fence')).flatMap((o) => o.tris);
  const deco = worldObjects((m) => /^((canyon|autumn|common)_|Canyon(Tor|Cave|Fall|Rope|Waterfall)$)/.test(m.name) && !/(tire_wall|boost_arrow|gate_start|arch_|wallpost)/.test(m.name));
  const land = worldObjects((m) => /^(Terrain|Verge|Road|CanyonCliff)$/.test(m.name)).flatMap((o) => o.tris).filter((t) => t.mat !== 'Bridge');
  assert.ok(land.length > 10000 && wood.length > 1000 && deco.length > 100, '模型裡要找得到地形、木圍欄與佈置');
  const memo = new Map(), where = (p) => { const k = `${p[0].toFixed(0)},${p[2].toFixed(0)}`; return memo.get(k) || memo.set(k, locate(p[0], p[2])).get(k); };
  const spots = text.flatMap((t) => { // 每個三角形撒 10 點
    const nn = cross(sub(t[1], t[0]), sub(t[2], t[0])), out = [];
    for (let i = 0; i < 4; i++) for (let j = 0; j < 4 - i; j++) { const a = (i + 0.33) / 4, b = (j + 0.33) / 4; out.push({ n: nn, p: t[0].map((v, k) => v * (1 - a - b) + t[1][k] * a + t[2][k] * b) }); }
    return out;
  });
  const REACH = 60, blocked = new Map(), views = new Map();
  let seen = 0;
  for (let i = 0; i < N; i += 4) {
    const c = P(i), fwd = sub(P(i + 1), c), eye = [c[0], c[1] + 2.4, c[2]];
    const mine = spots.filter(({ p, n: q }) => { const v = sub(p, eye); return Math.hypot(...v) <= REACH && dot(v, fwd) > 0 && dot(q, v) < 0; });
    if (!mine.length) continue;
    const near = (list) => list.filter((t) => Math.hypot(t[0][0] - c[0], t[0][2] - c[2]) < REACH + 12);
    const wood1 = byBearing(near(wood), eye), wall1 = byBearing(near(wall), eye), land1 = byBearing(near(land), eye);
    const deco1 = deco.filter((o) => Math.hypot(o.pos[0] - c[0], o.pos[2] - c[2]) < REACH + o.r).map((o) => ({ o, w: sub(o.pos, eye), r2: o.r * o.r, near: null }));
    for (const { p } of mine) {
      const v = sub(p, eye), L2 = dot(v, v), len = Math.sqrt(L2);
      seen++;
      if (wall1(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) continue; // 本來就被護牆自己遮住的不算
      if (land1(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) continue;
      const l = where(p), ahead = (l.s - i * path.step + 2 * LAP) % LAP < REACH + 12;
      if (wood1(p).some((t) => hit(eye, v, t) < 1 + 0.05 / len)) { const k = `${sideName(l.side)}側 ${Math.round(l.s)} 公尺被木圍欄`; blocked.set(k, (blocked.get(k) || 0) + 1); continue; }
      let by = null;
      for (const q of ahead ? deco1 : []) { // 先看視線有沒有穿過包住它的球，再逐面算
        const { o, w, r2 } = q, u = Math.max(0, Math.min(1, dot(w, v) / L2)), x = w[0] - v[0] * u, y = w[1] - v[1] * u, z = w[2] - v[2] * u;
        if (x * x + y * y + z * z < r2 && (q.near ||= byBearing(o.tris, eye))(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) { by = o.name; break; }
      }
      const k = `${i}:${l.side}:${Math.round(l.s / 6)}`, g = views.get(k) || views.set(k, { all: 0, hid: 0, by: new Set(), at: `從 ${Math.round(i * path.step)} 公尺看${sideName(l.side)}側 ${Math.round(l.s)} 公尺` }).get(k);
      g.all++;
      if (by) { g.hid++; g.by.add(by); }
    }
  }
  assert.ok(seen > 1000, `整圈只看到 ${seen} 點字樣`);
  for (const g of views.values()) if (g.all >= 6 && g.hid > g.all / 2) blocked.set(`${g.at}被${[...g.by].join('與')}`, `${g.hid}/${g.all}`);
  assert.equal(blocked.size, 0, `護牆字被擋住：${[...blocked].map(([k, v]) => `${k}（${v} 點）`).join('、')}`);
});

test('canyon_within_budget', () => {
  // 三項各自的額度（草稿第 2 節）：護牆字換到哪一項，就用那一項的
  const done = lettered(), [tris, bytes] = done < 600 ? [1_150_000, 6_600_000] : done < 2000 ? [1_320_000, 7_400_000] : [1_500_000, 8_000_000];
  assert.ok(glb.total <= tris, `總面數 ${glb.total}，這一項的上限 ${tris}`);
  assert.ok(glb.bytes <= bytes, `canyon.glb ${glb.bytes} bytes，這一項的上限 ${bytes}`);
});

// ---- 第 2 項（US-046）：溪谷、三連髮夾、崖頂楓林，沿線 170～1,862 公尺
const A2 = 170, B2 = 1862, BAND = /^canyon_(drift|mums|mums_low|reeds_low|stones_low)_/;
// 放不了連續花草的地方：[左右, 從, 到, 為什麼]
const BAND_GAPS = [];
/** 沿線公尺（小數）：只跟 a～b 這一段比 */
const along = (p, a, b) => { const l = locateIn(p[0], p[2], a, b), g = frameAt(l.s); return { ...l, s: l.s + (p[0] - g.c[0]) * g.f[0] + (p[2] - g.c[2]) * g.f[1] }; };
/** 碰撞牆：[x0, z0, x1, z1, 底, 頂]；crossesWall＝從 a 直直走到 b 會不會撞到 */
const colWalls = (() => { let list; return () => { if (!list) { const b = Buffer.from(json('assets/canyon_col.json').walls, 'base64'); list = []; for (let o = 0; o < b.length; o += 24) list.push([0, 4, 8, 12, 16, 20].map((k) => b.readFloatLE(o + k))); } return list; }; })();
const crossesWall = (ax, az, bx, bz, y) => colWalls().some(([x0, z0, x1, z1, lo, hi]) => {
  if (lo > y + 2 || hi < y - 1) return false;
  const dx = bx - ax, dz = bz - az, ex = x1 - x0, ez = z1 - z0, q = dx * ez - dz * ex;
  if (Math.abs(q) < 1e-9) return false;
  const t = ((x0 - ax) * ez - (z0 - az) * ex) / q, u = ((x0 - ax) * dz - (z0 - az) * dx) / q;
  return t > 0 && t < 1 && u >= 0 && u <= 1;
});
/** a～b 公尺路段裡的帶狀佈置：{name, side, s0, s1（沿線頭尾）, lat（離路邊）, o} */
const bandPiecesIn = (() => {
  const memo = {};
  return (a, b) => memo[a] ||= worldObjects((m) => BAND.test(m.name)).flatMap((o) => {
    const l = locateIn(o.pos[0], o.pos[2], a - 10, b + 10);
    if (l.d - l.hw > 24 || Math.abs(o.pos[1] - l.y) > 9) return [];
    const V = o.tris.flat(), far = V.reduce((a, p) => (Math.hypot(p[0] - o.pos[0], p[2] - o.pos[2]) > Math.hypot(a[0] - o.pos[0], a[2] - o.pos[2]) ? p : a));
    const tip = V.reduce((a, p) => (Math.hypot(p[0] - far[0], p[2] - far[2]) > Math.hypot(a[0] - far[0], a[2] - far[2]) ? p : a));
    const e = [far, tip].map((p) => along(p, Math.max(a - 12, l.s - 14), Math.min(b + 12, l.s + 14)).s).sort((p, q) => p - q);
    return [{ name: o.name, side: l.side, s0: e[0], s1: e[1], s: l.s, lat: l.d - l.hw, o }];
  });
})();
const bandPieces = () => bandPiecesIn(A2, B2);

test('canyon2_bands_cover_both_sides', () => {
  const bad = [], kinds = new Set(bandPieces().map((q) => q.name));
  assert.ok(kinds.size >= 6, `花草帶、落葉帶至少 6 種，現在 ${kinds.size}`);
  for (const side of [-1, 1]) {
    const runs = [];
    for (const { s0, s1 } of bandPieces().filter((q) => q.side === side).sort((a, b) => a.s0 - b.s0)) {
      if (runs.length && s0 <= runs.at(-1)[1]) runs.at(-1)[1] = Math.max(runs.at(-1)[1], s1); else runs.push([s0, s1]);
    }
    const skip = (a, b) => BAND_GAPS.some(([d, x, y]) => d === side && x <= a + 0.5 && y >= b - 0.5);
    for (let a = A2; a < B2; a += 20) {
      const b = Math.min(B2, a + 20), full = runs.reduce((n, [x, y]) => n + Math.max(0, Math.min(y, b) - Math.max(x, a)), 0);
      if (full < 14 * (b - a) / 20 && !BAND_GAPS.some(([d, x, y]) => d === side && x < b && y > a)) bad.push(`${sideName(side)}側 ${a}～${b} 只蓋 ${full.toFixed(1)}`);
    }
    const edge = [A2, ...runs.flat(), B2];
    for (let i = 0; i < edge.length; i += 2) {
      const [a, b] = [Math.max(A2, edge[i]), Math.min(B2, edge[i + 1])];
      if (b - a > 6 && !skip(a, b)) bad.push(`${sideName(side)}側 ${a.toFixed(0)}～${b.toFixed(0)} 空了 ${(b - a).toFixed(1)}`);
    }
  }
  assert.equal(bad.length, 0, `${bad.length} 處花草帶斷掉（公尺）：${bad.join('、')}`);
});

test('canyon2_low_dressing_where_cars_go', () => {
  // 車開得到的地方（從最近的路走過去不會先撞到牆）只能放 0.9 公尺以下、沒有碰撞、貼著地的東西
  const land = byCell(worldObjects((m) => /^(Terrain|Verge|Road|Curbs|CanyonCliff)$/.test(m.name)).flatMap((o) => o.tris)), bad = [];
  let n = 0;
  for (const { name, o, s } of [...bandPieces(), ...bandPiecesIn(1862, 3429)]) {
    const [x, y, z] = o.pos, { r } = nearestRoad(x, z);
    if (crossesWall(r[0], r[1], x, z, r[3])) continue;
    n++;
    const V = o.tris.flat(), tag = `${name}（${s.toFixed(0)} 公尺）`, under = (px, pz) => Math.max(...land(px, pz).map((t) => hit([px, y + 6, pz], [0, -1, 0], t)).filter((h) => h < 14).map((h) => y + 6 - h));
    if (Math.max(...V.map((p) => p[1])) - y > 1.0) { const top = V.reduce((a, p) => (p[1] > a[1] ? p : a)), h = top[1] - under(top[0], top[2]); if (h > 0.95) bad.push(`${tag}高 ${h.toFixed(2)}`); }
    const gap = y - under(x, z);
    if (Math.abs(gap) > 0.15) bad.push(`${tag}離地 ${gap.toFixed(2)}`);
    for (const u of [-1.8, 1.8]) { const p = o.local([u, 0, 0]), e = p[1] - under(p[0], p[2]); if (Math.abs(e) > 0.15) bad.push(`${tag}${u < 0 ? '左' : '右'}端離地 ${e.toFixed(2)}`); }
    if (colWalls().some(([x0, z0, x1, z1, lo, hi]) => lo < y + 0.9 && hi > y && Math.hypot(x0 - x, z0 - z) < 0.6 && Math.hypot(x1 - x, z1 - z) < 0.6)) bad.push(`${tag}有碰撞`);
  }
  assert.ok(n >= 300, `車開得到的地方只有 ${n} 件花草與落葉`);
  assert.equal(bad.length, 0, `${bad.length} 件不合格：${bad.slice(0, 12).join('、')}`);
});

/** 三角形按 8 公尺的格子分堆：回傳「這個位置附近有哪些三角形」 */
function byCell(tris) {
  const cells = new Map(), C = 8;
  for (const t of tris) {
    const X = t.map((p) => p[0]), Z = t.map((p) => p[2]);
    for (let a = Math.floor(Math.min(...X) / C); a <= Math.floor(Math.max(...X) / C); a++) for (let b = Math.floor(Math.min(...Z) / C); b <= Math.floor(Math.max(...Z) / C); b++) {
      const k = `${a},${b}`; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(t);
    }
  }
  return (x, z) => cells.get(`${Math.floor(x / C)},${Math.floor(z / C)}`) || [];
}

/** 第 2 項的中景：設計檔裡標 mid 的木屋、觀景台、楓樹，加上大岩石。只算這些，換造型的舊東西不算 */
function midScenery() {
  const want = [...(layout.dressing.late || []).filter((o) => o.mid).map((o) => [`canyon_${o.kind}`, o.x, o.z]), ...(layout.dressing.rock.tors || []).map((o) => ['CanyonTor', o.x, o.z])];
  const objs = worldObjects((m) => /^(canyon_(maple|cabin|lookout)_|CanyonTor$)/.test(m.name)), tor = objs.filter((o) => o.name === 'CanyonTor').flatMap((o) => o.tris);
  return want.map(([name, x, z]) => {
    const o = objs.find((q) => q.name === name && Math.hypot(q.pos[0] - x, q.pos[2] - z) < 0.3);
    const tris = name === 'CanyonTor' ? tor.filter((t) => Math.hypot(t[0][0] - x, t[0][2] - z) < 14) : o ? o.tris : [], V = tris.flat();
    return { name, x, z, tris, V, top: V.length ? Math.max(...V.map((p) => p[1])) : -Infinity, foot: groundAt(x, z) };
  });
}

test('canyon2_mid_scenery_every_120m', () => {
  const list = midScenery();
  for (const o of list) assert.ok(o.V.length, `模型裡找不到 (${o.x}, ${o.z}) 的 ${o.name}`);
  const count = (re) => list.filter((o) => re.test(o.name)).length;
  assert.ok(count(/cabin/) >= 4 && count(/lookout/) >= 2 && count(/Tor/) >= 5 && count(/maple/) >= 30, `木屋 ${count(/cabin/)}、觀景台 ${count(/lookout/)}、大岩石 ${count(/Tor/)}、楓樹 ${count(/maple/)}`);
  // 車到不了；放得穩：底部不能懸空，也不能半埋
  const far = [], bad = [];
  for (const o of list) {
    const { d, r } = nearestRoad(o.x, o.z), tag = `${o.name}（${o.x.toFixed(0)}, ${o.z.toFixed(0)}）`;
    if (!crossesWall(r[0], r[1], o.x, o.z, r[3])) bad.push(`${tag}車到得了`);
    if (o.top - o.foot < 4) bad.push(`${tag}只有 ${(o.top - o.foot).toFixed(1)} 公尺高`);
    const low = Math.min(...o.V.map((p) => p[1])), rim = o.V.filter((p) => p[1] < low + 0.05);
    for (const p of rim) if (p[1] > groundAt(p[0], p[2]) + 0.1) { bad.push(`${tag}底部懸空 ${(p[1] - groundAt(p[0], p[2])).toFixed(2)}`); break; }
    if (d >= 20) far.push(o);
  }
  assert.equal(bad.length, 0, bad.join('、'));
  // 每 120 公尺：這一段（或前 60 公尺）的追車鏡頭看得到至少一組離這段路 20～70 公尺的；上半截露出來才算看得到
  const land = worldObjects((m) => /^(Terrain|Verge|CanyonCliff|TunnelCover|BridgeDeck|Walls|WallBanner)$/.test(m.name)).flatMap((o) => o.tris), empty = [];
  for (let a = A2; a < B2; a += 120) {
    const b = Math.min(B2, a + 120), near = far.filter((o) => { const l = locateIn(o.x, o.z, a, b); return l.d - l.hw >= 20 && l.d - l.hw <= 70; });
    let seen = false;
    for (let s = a - 60; s < b && !seen; s += 12) {
      const { eye, f, r } = frameAt(s), block = byBearing(land.filter((t) => Math.hypot(t[0][0] - eye[0], t[0][2] - eye[2]) < 190), eye);
      seen = near.some((o) => {
        const shown = [[0.55, 0], [0.75, 0], [0.75, 1.5], [0.75, -1.5], [0.9, 0]].filter(([h, w]) => {
          const p = [o.x + r[0] * w, o.foot + (o.top - o.foot) * h, o.z + r[1] * w], v = sub(p, eye), z = v[0] * f[0] + v[2] * f[1], x = v[0] * r[0] + v[2] * r[1];
          return z > 4 && z < 150 && Math.abs(x) < 1.1 * z && !block(p).some((t) => hit(eye, v, t) < 0.98);
        });
        return shown.length >= 3;
      });
    }
    if (!seen) empty.push(`${a}～${b}（附近有 ${near.length} 組）`);
  }
  assert.equal(empty.length, 0, `看不到新的中景：${empty.join('、')} 公尺`);
});

test('canyon2_rock_texture_not_stretched', () => {
  // 岩石的貼圖是遊戲用世界座標貼的（js/world.js worldUV 的 box）：照頂點法線挑投影方向，這裡照樣算一次，量貼圖兩個方向的拉伸比
  const uvOf = (p, n) => (Math.abs(n[1]) < 0.6 ? (Math.abs(n[0]) > Math.abs(n[2]) ? [p[2], p[1]] : [p[0], p[1]]) : [p[0], p[2]]);
  let all = 0, tor = 0;
  const bad = new Map();
  for (const nd of glb.g.nodes) {
    if (nd.mesh === undefined || !/^Canyon(Cliff|Tor)$/.test(glb.g.meshes[nd.mesh].name)) continue;
    const mv = nd.translation || [0, 0, 0], k = nd.scale || [1, 1, 1];
    for (const q of glb.g.meshes[nd.mesh].primitives) {
      const V = glb.read(q.attributes.POSITION).map((p) => p.map((v, i) => v * k[i] + mv[i])), M = glb.read(q.attributes.NORMAL), I = glb.read(q.indices).map((i) => i[0]);
      for (let j = 0; j < I.length; j += 3) {
        const ids = [I[j], I[j + 1], I[j + 2]], [a, b, c] = ids.map((i) => V[i]), e1 = sub(b, a), e2 = sub(c, a), nn = cross(e1, e2), area = Math.hypot(...nn) / 2;
        if (area < 0.02) continue;
        const l = locateIn(a[0], a[2], A2, B2), { d, r } = nearestRoad(a[0], a[2]);
        if (l.d - l.hw > 75 || d > 75 || nn[0] * (r[0] - a[0]) + nn[1] * (r[3] + EYE - a[1]) + nn[2] * (r[1] - a[2]) <= 0) continue; // 只看朝著最近那段路的面
        const [ua, ub, uc] = ids.map((i) => uvOf(V[i], M[i])), l1 = Math.hypot(...e1), x = e1.map((v) => v / l1), px = dot(e2, x), py = 2 * area / l1;
        // 面上的 (x, y) → 貼圖座標的 2×2 矩陣，兩個奇異值的比就是拉伸比
        const m00 = (ub[0] - ua[0]) / l1, m10 = (ub[1] - ua[1]) / l1, m01 = (uc[0] - ua[0] - m00 * px) / py, m11 = (uc[1] - ua[1] - m10 * px) / py;
        const S = m00 ** 2 + m01 ** 2 + m10 ** 2 + m11 ** 2, D = Math.abs(m00 * m11 - m01 * m10), hi = Math.sqrt((S + Math.sqrt(Math.max(0, S * S - 4 * D * D))) / 2), ratio = D > 1e-6 ? hi * hi / D : 99;
        all += area;
        if (/Tor/.test(glb.g.meshes[nd.mesh].name)) tor += area;
        if (ratio > 2) { const key = `${sideName(l.side)}側 ${Math.round(l.s / 20) * 20}`; bad.set(key, (bad.get(key) || 0) + area); }
      }
    }
  }
  assert.ok(tor > 400, `路上看得到的獨立大岩石只有 ${tor.toFixed(0)} 平方公尺`);
  assert.ok(all > 3000, `路上看得到的岩壁只有 ${all.toFixed(0)} 平方公尺`);
  const sum = [...bad.values()].reduce((a, b) => a + b, 0);
  assert.ok(sum < all * 0.005, `貼圖拉伸超過 2 倍的有 ${sum.toFixed(0)}／${all.toFixed(0)} 平方公尺：${[...bad].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([k, v]) => `${k} 公尺 ${v.toFixed(0)}`).join('、')}`);
});

// 三連髮夾右側輪胎牆後面留素面的範圍（沿線公尺）
const TYRE_BLANKS = [[804.42, 834.71], [1180.19, 1208.26], [1246.55, 1277.93]];
const END_BLANKS = [[888.5, 892], [1476, 1482.3], [1666.3, 1676]]; // 左側護牆的盡頭：剩不到一個詞的地方照底色收邊
const SEPARATORS = [0, 0.0065, 0.3628, 0.6558, 1];
/** 第 2 項路段護牆朝路的那一面：字樣面 text、素面 plain（有顏色），每個三角形附左右、沿線公尺、貼圖座標 */
const wallFaces = (() => {
  const memo = {};
  return (a, b) => {
    if (memo[a]) return memo[a];
    const out = memo[a] = { text: [], plain: [], old: [] };
    for (const nd of glb.g.nodes) {
      if (nd.mesh === undefined) continue;
      const mv = nd.translation || [0, 0, 0], k = nd.scale || [1, 1, 1];
      for (const q of glb.g.meshes[nd.mesh].primitives) {
        const name = glb.mat(q).name;
        if (!/^(WallBanner|WallA$|WallB$)/.test(name)) continue;
        const cap = /Cap/.test(name), V = glb.read(q.attributes.POSITION).map((p) => p.map((v, i) => v * k[i] + mv[i])), I = glb.read(q.indices).map((i) => i[0]);
        const U = name === 'WallBanner' ? glb.read(q.attributes.TEXCOORD_0) : null, C = cap ? glb.read(q.attributes.COLOR_0) : null;
        for (let j = 0; j < I.length; j += 3) {
          const ids = [I[j], I[j + 1], I[j + 2]], p = ids.map((i) => V[i]), c = [0, 1, 2].map((i) => (p[0][i] + p[1][i] + p[2][i]) / 3), l = locateIn(c[0], c[2], a - 8, b + 8);
          if (l.d > 20 || l.s <= a || l.s >= b || Math.abs(c[1] - l.y) > 3) continue;
          const n = cross(sub(p[1], p[0]), sub(p[2], p[0])), { c: mid } = frameAt(l.s), len = Math.hypot(...n), ys = p.map((v) => v[1]);
          if (n[0] * (mid[0] - c[0]) + n[2] * (mid[2] - c[2]) <= (U ? 0 : 0.7) * len * Math.hypot(mid[0] - c[0], mid[2] - c[2])) continue; // 只要對著路的面（盡頭往外斜收的那一截也有字）
          const t = { p, n, side: l.side, s: p.map((v) => along(v, l.s - 6, l.s + 6).s) };
          if (U) out.text.push({ ...t, u: ids.map((i) => U[i]) });
          else if (!cap) out.old.push(t);
          else if (Math.max(...ys) - Math.min(...ys) > 0.5) {
            const col = ids.map((i) => C[i].slice(0, 3).map(srgb)).reduce((x, y) => (lum(y) > lum(x) ? y : x));
            if (Math.max(...col) > 130) out.plain.push({ ...t, look: col[2] > 150 ? '米白' : '深紅' });
          }
        }
      }
    }
    return out;
  };
})();
const walls2 = () => wallFaces(A2, B2);

test('canyon2_wall_text_direction_and_cuts', () => {
  const { text, plain, old } = walls2(), at = (t) => (Math.min(...t.s) + Math.max(...t.s)) / 2;
  assert.equal(old.length, 0, `還有沒換字樣的舊護牆：${[...new Set(old.map((t) => `${sideName(t.side)}側 ${Math.round(at(t) / 20) * 20}`))].slice(0, 12).join('、')} 公尺`);
  assert.ok(text.length > 1200, `這一段只有 ${text.length} 個字樣三角形`);
  for (const t of text) {
    const tag = `${sideName(t.side)}側 ${at(t).toFixed(0)} 公尺`, hi = [0, 1, 2].reduce((a, b) => (t.p[b][1] > t.p[a][1] ? b : a)), lo = [0, 1, 2].reduce((a, b) => (t.p[b][1] < t.p[a][1] ? b : a));
    assert.ok(t.u[hi][1] < 0.05 && t.u[lo][1] > 0.95, `${tag}：字上下顛倒`);
    const e = [t.n[2], -t.n[0]], w = Math.hypot(...e), x = t.p.map((p) => (p[0] * e[0] + p[2] * e[1]) / w), o = [0, 1, 2].sort((a, b) => x[a] - x[b]), du = t.u[o[2]][0] - t.u[o[0]][0];
    if (Math.abs(du) < 1e-3) continue;
    assert.ok(du > 0, `${tag}：字左右相反`);
    const per = (x[o[2]] - x[o[0]]) / du;
    assert.ok(per > 12.5 && per < 20, `${tag}：一輪字 ${per.toFixed(1)} 公尺，被擠扁或拉長`);
  }
  // 素面只有三處輪胎牆後面，深紅、米白相間七格、兩頭深紅
  const stray = plain.filter((t) => t.side < 0 ? !END_BLANKS.some(([a, b]) => at(t) > a && at(t) < b) : !TYRE_BLANKS.some(([a, b]) => at(t) > a - 1 && at(t) < b + 1));
  assert.equal(stray.length, 0, `輪胎牆以外還有素面：${[...new Set(stray.map((t) => `${sideName(t.side)}側 ${at(t).toFixed(0)}`))].slice(0, 12).join('、')} 公尺`);
  for (const [a, b] of TYRE_BLANKS) {
    const list = plain.filter((t) => t.side > 0 && at(t) > a - 1 && at(t) < b + 1).sort((p, q) => at(p) - at(q)), ends = list.flatMap((t) => t.s);
    assert.ok(list.length && Math.abs(Math.min(...ends) - a) < 0.8 && Math.abs(Math.max(...ends) - b) < 0.8, `${a}～${b} 公尺右側要留素面，現在 ${Math.min(...ends).toFixed(1)}～${Math.max(...ends).toFixed(1)}`);
    assert.deepEqual(list.map((t) => t.look).filter((v, i, all) => v !== all[i - 1]), ['深紅', '米白', '深紅', '米白', '深紅', '米白', '深紅'], `${a}～${b} 公尺的格子`);
    assert.equal(text.filter((t) => t.side > 0 && at(t) > a + 0.5 && at(t) < b - 0.5).length, 0, `${a}～${b} 公尺還有字`);
  }
  // 每一段連續的字，頭尾都要在字與字的分隔上（牆末端收邊的窄面是素色，不算）
  for (const side of [-1, 1]) {
    const runs = [];
    for (const [a, b, s] of text.filter((t) => t.side === side && Math.max(...t.u.map(([x]) => x)) - Math.min(...t.u.map(([x]) => x)) > 1e-3).map((t) => { const u = t.u.map(([x]) => x); return [Math.min(...u), Math.max(...u), at(t)]; }).sort((p, q) => p[0] - q[0])) {
      const last = runs.at(-1);
      if (last && a <= last.b + 0.003) { if (b > last.b) Object.assign(last, { b, sb: s }); } else runs.push({ a, b, sa: s, sb: s });
    }
    if (side > 0) assert.ok(runs.length >= TYRE_BLANKS.length + 1, `右側的字要被三處素面分開，現在 ${runs.length} 段`);
    for (const [u, s] of runs.flatMap((q) => [[q.a, q.sa], [q.b, q.sb]])) {
      if (s < A2 + 4 || s > B2 - 4) continue; // 路段的邊界不是字的頭尾
      assert.ok(SEPARATORS.some((c) => Math.abs(u - Math.floor(u) - c) < 0.004), `${sideName(side)}側 ${s.toFixed(0)} 公尺的字切到一半（第 ${u.toFixed(4)} 輪）`);
    }
  }
});

test('canyon2_no_text_behind_tyres', () => {
  // 右側三處輪胎牆擋得到的字，都要換成素面，才不會只露出半個詞
  const tyres = worldObjects((m) => /tire_wall/.test(m.name)).map((o) => ({ o, l: locateIn(o.pos[0], o.pos[2], 760, 1320) })).filter(({ l }) => l.side > 0 && l.d < 18);
  for (const [a, b] of TYRE_BLANKS) assert.ok(tyres.filter(({ l }) => l.s > a - 1 && l.s < b + 1).length >= 4, `${a}～${b} 公尺右側要有輪胎牆`);
  const mix = (t, w) => t[0].map((_, k) => t[0][k] * w[0] + t[1][k] * w[1] + t[2][k] * w[2]), grid = Array.from({ length: 5 }, (_, i) => Array.from({ length: 5 - i }, (_, j) => [1 - (i + j + 0.66) / 5, (i + 0.33) / 5, (j + 0.33) / 5])).flat();
  const face = walls2().text.filter((t) => t.side > 0 && t.s[0] > 740 && t.s[0] < 1340), wall = worldObjects((m) => m.name === 'WallBanner').flatMap((o) => o.tris), land = worldObjects((m) => /^(Terrain|CanyonCliff)$/.test(m.name)).flatMap((o) => o.tris), bad = new Set();
  const tyre = tyres.flatMap(({ o }) => o.tris);
  assert.ok(face.length > 300, `右側只有 ${face.length} 個字樣三角形`);
  for (let s = 720; s < 1300; s += 10) {
    const { eye, f, r } = frameAt(s), near = (list, d) => byBearing(list.filter((t) => Math.hypot(t[0][0] - eye[0], t[0][2] - eye[2]) < d), eye), ty = near(tyre, 100), wa = near(wall, 110), la = near(land, 130), words = new Map();
    for (const t of face) for (const w of grid) {
      const p = mix(t.p, w), v = sub(p, eye), z = v[0] * f[0] + v[2] * f[1], x = v[0] * r[0] + v[2] * r[1], len = Math.hypot(...v), [u, h] = mix(t.u, w), k = Math.floor(u), i = [0.0065, 0.3628, 0.6558].findLastIndex((c) => u - k > c);
      if (z < 1 || Math.abs(x) > 1.15 * z || len > 90 || dot(t.n, v) >= 0 || h < 0.15 || h > 0.8 || i < 0) continue;
      if (wa(p).some((q) => hit(eye, v, q) < 1 - 0.05 / len) || la(p).some((q) => hit(eye, v, q) < 0.99)) continue;
      const o = words.get(`${k}:${i}`) || words.set(`${k}:${i}`, { all: 0, hid: 0, at: t.s[0] }).get(`${k}:${i}`);
      o.all++; if (ty(p).some((q) => hit(eye, v, q) < 1)) o.hid++;
    }
    for (const o of words.values()) if (o.hid > 0.12 * o.all && o.all > 6) bad.add(`從 ${s} 看 ${o.at.toFixed(0)} 公尺（${o.hid}/${o.all}）`);
  }
  assert.equal(bad.size, 0, `輪胎牆把字擋成半截：${[...bad].slice(0, 12).join('、')}`);
});

test('canyon2_within_budget_and_in_model', () => {
  assert.ok(lettered() >= 1900, `護牆字樣只換了 ${lettered().toFixed(0)} 公尺`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}`);
  assert.ok(glb.bytes <= 8_000_000, `canyon.glb ${glb.bytes} bytes`);
  // 設計檔寫的中景與橋柱基座，模型裡一件不少
  const want = new Map(), have = new Map();
  for (const o of layout.dressing.late.filter((q) => q.mid || /pier_base/.test(q.kind))) want.set(`canyon_${o.kind}`, (want.get(`canyon_${o.kind}`) || 0) + 1);
  for (const o of glb.placed) have.set(o.mesh.name, (have.get(o.mesh.name) || 0) + 1);
  assert.ok(want.size >= 8, `新中景只有 ${want.size} 種`);
  for (const [k, n] of want) assert.ok((have.get(k) || 0) >= n, `${k} 要 ${n} 件，模型裡 ${have.get(k) || 0} 件`);
  assert.ok(have.get('canyon_pier_base_a') >= 1, '吊橋橋柱底下要有基座（兩根共用一座）');
  assert.ok(glb.placed.filter((o) => BAND.test(o.mesh.name)).length >= 900, '花草帶、落葉帶要在模型裡');
});

// ---- 第 3 項（US-047）：吊橋、瀑布、岩洞、跳台、楓林小村，沿線 1,862～3,429 公尺
const A3 = 1862, B3 = 3429;
// 不放花草帶的地方：[左右（0＝兩側）, 從, 到, 為什麼]
const BAND_GAPS3 = [
  [0, 2186, 2280, '吊橋橋面'], [0, 2727, 2832, '岩洞裡'], [0, 2903, 2917, '跳台缺口'],
];
const CUT = path.shortcuts[0], cutPts = Array.from({ length: CUT.pts.length / 3 }, (_, i) => CUT.pts.slice(i * 3, i * 3 + 3));
const toCut = (x, z) => cutPts.reduce((d, p) => Math.min(d, Math.hypot(x - p[0], z - p[2])), Infinity);
const toMain = (x, z) => { let d = Infinity; for (let i = 0; i < N; i++) { const p = P(i); d = Math.min(d, Math.hypot(x - p[0], z - p[2])); } return d; };
const only = (name) => { const list = worldObjects((m) => m.name === name); assert.equal(list.length, 1, `模型裡要剛好一個 ${name}，現在 ${list.length}`); return list[0]; };
const normal = (t) => { const n = cross(sub(t[1], t[0]), sub(t[2], t[0])), l = Math.hypot(...n) || 1; return n.map((v) => v / l); };
/** 擋視線的東西（遠山、雲不算）：eye 附近 reach 公尺內、名稱不符合 skip 的三角形，按方位分堆 */
const blockers = (eye, reach, skip) => byBearing(worldObjects((m) => !/^(Mountain|Clouds)/.test(m.name) && !skip.test(m.name))
  .filter((o) => o.r > 60 || Math.hypot(o.pos[0] - eye[0], o.pos[2] - eye[2]) < reach + o.r).flatMap((o) => o.tris).filter((t) => t.some((p) => Math.hypot(p[0] - eye[0], p[2] - eye[2]) < reach)), eye);

test('canyon3_bands_and_mid_scenery', () => {
  const pieces = bandPiecesIn(A3, B3), bad = [];
  for (const side of [-1, 1]) {
    const runs = [], out = BAND_GAPS3.filter(([d]) => !d || d === side).map(([, a, b]) => [a, b]);
    for (const { s0, s1 } of pieces.filter((q) => q.side === side).sort((a, b) => a.s0 - b.s0)) if (runs.length && s0 <= runs.at(-1)[1]) runs.at(-1)[1] = Math.max(runs.at(-1)[1], s1); else runs.push([s0, s1]);
    for (let a = A3; a < B3; a += 20) {
      const b = Math.min(B3, a + 20);
      if (out.some(([x, y]) => x < b && y > a)) continue;
      const full = runs.reduce((n, [x, y]) => n + Math.max(0, Math.min(y, b) - Math.max(x, a)), 0);
      if (full < 14 * (b - a) / 20) bad.push(`${sideName(side)}側 ${a}～${b} 只蓋 ${full.toFixed(1)}`);
    }
    const all = [...runs, ...out].sort((a, b) => a[0] - b[0]);
    let end = A3;
    for (const [a, b] of [...all, [B3, B3]]) { if (a - end > 6) bad.push(`${sideName(side)}側 ${end.toFixed(0)}～${a.toFixed(0)} 空了 ${(a - end).toFixed(1)}`); end = Math.max(end, b); }
  }
  assert.equal(bad.length, 0, `${bad.length} 處花草帶斷掉（公尺）：${bad.join('、')}`);
  // 新中景：每 120 公尺追車鏡頭看得到至少一個高 4 公尺以上、離這段路 20～70 公尺、車到不了的（岩洞裡除外）
  const mids = midScenery().filter((o) => o.V.length && o.top - o.foot >= 4 && crossesWall(...nearestRoad(o.x, o.z).r.slice(0, 2), o.x, o.z, nearestRoad(o.x, o.z).r[3]));
  const land = worldObjects((m) => /^(Terrain|Verge|Canyon(Cliff|Cave|Fall)|TunnelCover|BridgeDeck|Walls|WallBanner)$/.test(m.name)).flatMap((o) => o.tris), empty = [];
  for (let a = A3; a < B3; a += 120) {
    const b = Math.min(B3, a + 120), near = mids.filter((o) => { const l = locateIn(o.x, o.z, a, b); return l.d - l.hw >= 20 && l.d - l.hw <= 70; });
    let seen = false;
    for (let s = a - 60; s < b && !seen; s += 12) {
      const { eye, f, r } = frameAt(s), block = byBearing(land.filter((t) => Math.hypot(t[0][0] - eye[0], t[0][2] - eye[2]) < 190), eye);
      seen = near.some((o) => [[0.55, 0], [0.75, 0], [0.75, 1.5], [0.75, -1.5], [0.9, 0]].filter(([h, w]) => {
        const p = [o.x + r[0] * w, o.foot + (o.top - o.foot) * h, o.z + r[1] * w], v = sub(p, eye), z = v[0] * f[0] + v[2] * f[1], x = v[0] * r[0] + v[2] * r[1];
        return z > 4 && z < 150 && Math.abs(x) < 1.1 * z && !block(p).some((t) => hit(eye, v, t) < 0.98);
      }).length >= 3);
    }
    if (!seen) empty.push(`${a}～${b}（附近有 ${near.length} 組）`);
  }
  assert.equal(empty.length, 0, `看不到新的中景：${empty.join('、')} 公尺`);
});

test('canyon3_waterfall_seen_and_pool_level', () => {
  const water = only('CanyonWaterfall'), rock = only('CanyonFall'), flat = water.tris.filter((t) => normal(t)[1] > 0.999), level = flat.map((t) => t[0][1]).sort((a, b) => a - b)[flat.length >> 1];
  const pool = flat.filter((t) => Math.abs(t[0][1] - level) < 0.02), sheet = water.tris.filter((t) => Math.abs(normal(t)[1]) < 0.5 && Math.max(...t.map((p) => p[1])) > level + 1.6);
  const top = Math.max(...sheet.flat().map((p) => p[1]));
  assert.ok(pool.length >= 40 && top - level >= 25, `水幕高 ${(top - level).toFixed(0)} 公尺、潭面 ${pool.length} 個三角形`);
  // 水幕從頂端到潭面連續：每 0.5 公尺高都有水
  for (let y = level + 0.05; y < top - 0.05; y += 0.5) assert.ok(water.tris.some((t) => Math.abs(normal(t)[1]) < 0.9 && Math.min(...t.map((p) => p[1])) <= y && Math.max(...t.map((p) => p[1])) >= y), `水幕在 ${y.toFixed(1)} 公尺高的地方斷了`);
  // 潭面是平的、沒有被坡蓋住；四面八方的石頭都往下插進地裡，沒有懸空
  const V = pool.flat(), cx = (Math.min(...V.map((p) => p[0])) + Math.max(...V.map((p) => p[0]))) / 2, cz = (Math.min(...V.map((p) => p[2])) + Math.max(...V.map((p) => p[2]))) / 2;
  for (const p of V) assert.ok(groundAt(p[0], p[2]) < level + 0.02 || Math.hypot(p[0] - cx, p[2] - cz) > 0.97 * Math.max(...V.map((q) => Math.hypot(q[0] - cx, q[2] - cz))), `潭面 (${p[0].toFixed(0)}, ${p[2].toFixed(0)}) 埋在坡裡 ${(groundAt(p[0], p[2]) - level).toFixed(1)} 公尺`);
  const ring = rock.tris.flat().filter((p) => p[1] < level + 1.2 && Math.hypot(p[0] - cx, p[2] - cz) < 16);
  for (let k = 0; k < 16; k++) {
    const a = k * Math.PI / 8, dir = [Math.sin(a), Math.cos(a)], fan = ring.filter((p) => { const x = p[0] - cx, z = p[2] - cz, d = Math.hypot(x, z); return (x * dir[0] + z * dir[1]) / d > 0.94; });
    assert.ok(fan.length && Math.min(...fan.map((p) => p[1] - groundAt(p[0], p[2]))) < -0.3, `水潭 ${k * 22.5} 度那一邊的石頭沒有碰到地`);
  }
  // 離路夠遠：捷徑 60 公尺、主線 25 公尺
  const all = [...water.tris, ...rock.tris].flat(), cut = Math.min(...all.map((p) => toCut(p[0], p[2]))), main = Math.min(...all.filter((_, i) => i % 3 === 0).map((p) => toMain(p[0], p[2])));
  assert.ok(cut >= 60, `離捷徑中心線 ${cut.toFixed(1)} 公尺`);
  assert.ok(main >= 25, `離主線中心線 ${main.toFixed(1)} 公尺`);
  // 從 2,400、2,440 公尺的追車鏡頭看，上面三分之二至少九成露出來，而且在畫面裡
  for (const s of [2400, 2440]) {
    const { eye, f, r } = frameAt(s), block = blockers(eye, 220, /^CanyonWaterfall$/);
    let n = 0, hid = 0;
    for (const t of sheet) {
      const c = [0, 1, 2].map((k) => (t[0][k] + t[1][k] + t[2][k]) / 3), v = sub(c, eye);
      if (c[1] < level + (top - level) / 3 || dot(normal(t), v) >= 0) continue;
      const area = Math.hypot(...cross(sub(t[1], t[0]), sub(t[2], t[0]))), z = v[0] * f[0] + v[2] * f[1], x = v[0] * r[0] + v[2] * r[1];
      n += area;
      if (z < 1 || Math.abs(x) > 0.9 * z || block(c).some((q) => hit(eye, v, q) < 0.997)) hid += area;
    }
    assert.ok(n > 50 && hid <= 0.1 * n, `從 ${s} 公尺看，瀑布上面三分之二被擋住 ${(100 * hid / n).toFixed(0)}%`);
  }
});

test('canyon3_bridge_towers_and_ropes', () => {
  const legs = worldObjects((m) => m.name === 'canyon_bridge_leg_a').map((o) => ({ o, l: locateIn(o.pos[0], o.pos[2], 2120, 2340) }));
  for (const [a, b] of [[2170, 2190], [2278, 2296]]) for (const side of [-1, 1]) assert.equal(legs.filter(({ l }) => l.side === side && l.s > a && l.s < b).length, 1, `${a}～${b} 公尺${sideName(side)}側要有一座橋塔`);
  // 護牆：同一段路、同一側護牆頂蓋最外緣離中心線多遠
  const wall = new Map();
  for (const t of worldObjects((m) => /^(Walls|WallBanner)$/.test(m.name)).flatMap((o) => o.tris)) for (const p of t) {
    if (p[2] > 120 || p[2] < -110 || p[1] < 55) continue;
    const l = along(p, 2150, 2310); if (l.d > 16 || Math.abs(p[1] - l.y) > 3) continue;
    const k = `${l.side}:${Math.round(l.s / 4)}`; wall.set(k, Math.max(wall.get(k) || 0, l.d));
  }
  const edge = (side, s) => Math.max(0, ...[-1, 0, 1].map((d) => wall.get(`${side}:${Math.round(s / 4) + d}`) || 0));
  for (const { o, l } of legs) for (const p of o.tris.flat()) { const q = along(p, 2150, 2310); if (p[1] > l.y - 1 && p[1] < l.y + 7) assert.ok(q.d > edge(q.side, q.s) - 0.05 && q.side === l.side, `橋塔（${l.s.toFixed(0)} 公尺${sideName(l.side)}側）有東西伸進護牆裡：離中心線 ${q.d.toFixed(1)}，護牆外緣 ${edge(q.side, q.s).toFixed(1)}`); }
  for (const { o, l } of legs) { const foot = o.tris.flat().reduce((a, p) => (p[1] < a[1] ? p : a)); assert.ok(foot[1] < groundAt(foot[0], foot[2]) + 0.05, `橋塔（${l.s.toFixed(0)} 公尺）腳底懸空`); }
  // 吊索：兩側都有、順著橋面外緣、在護牆外、最低點離橋面 1.2 公尺以上、不跨過路面
  const rope = only('CanyonRope'), low = { '-1': new Map(), 1: new Map() };
  for (const t of rope.tris) {
    const q = t.map((p) => along(p, 2150, 2310));
    assert.ok(q.every((v) => v.side === q[0].side), `吊索在 ${q[0].s.toFixed(0)} 公尺跨過路中間`);
    for (let k = 0; k < 3; k++) if (q[k].s > 2184 && q[k].s < 2284) {
      assert.ok(q[k].d > edge(q[k].side, q[k].s) - 0.05 && q[k].d < edge(q[k].side, q[k].s) + 2.5, `${q[k].s.toFixed(0)} 公尺${sideName(q[k].side)}側的吊索離護牆外緣 ${(q[k].d - edge(q[k].side, q[k].s)).toFixed(1)} 公尺`);
      const c = Math.round(q[k].s / 4); // 每 4 公尺：這裡最高的一點就是吊索本身（吊桿、旗子都掛在下面）
      low[q[k].side].set(c, Math.max(low[q[k].side].get(c) ?? -99, t[k][1] - q[k].y));
    }
  }
  for (const side of [-1, 1]) {
    const h = [...low[side].values()];
    assert.ok(h.length >= 22, `${sideName(side)}側的吊索沒有從頭拉到尾（${h.length} 格）`);
    assert.ok(Math.min(...h) >= 1.2, `${sideName(side)}側吊索最低離橋面 ${Math.min(...h).toFixed(2)} 公尺`);
    assert.ok(Math.max(...h) - Math.min(...h) > 4, `${sideName(side)}側吊索沒有垂下來的弧度`);
    // 吊桿：從吊索直直拉到橋面外緣，要有粗細（縮成一條線等於沒畫）
    const rods = new Set(rope.tris.filter((t) => { const w = Math.max(...[0, 1, 2].map((k) => Math.hypot(t[k][0] - t[(k + 1) % 3][0], t[k][2] - t[(k + 1) % 3][2]))), ys = t.map((p) => p[1]); return w > 0.05 && w < 0.3 && Math.max(...ys) - Math.min(...ys) > 1.5 && along(t[0], 2150, 2310).side === side; }).map((t) => Math.round(along(t[0], 2150, 2310).s)));
    assert.ok(rods.size >= 20, `${sideName(side)}側看得到的吊桿只有 ${rods.size} 根`);
  }
  // 加速帶（沿線約 2,209 公尺）從後面 40 公尺內看都沒有被新東西擋到
  const pads = worldObjects((m) => /boost/i.test(m.name)).filter((o) => Math.hypot(o.pos[0] - 524.9, o.pos[2] - 2.9) < 14 || o.tris.some((t) => Math.hypot(t[0][0] - 524.9, t[0][2] - 2.9) < 6)).flatMap((o) => o.tris).filter((t) => Math.hypot(t[0][0] - 524.9, t[0][2] - 2.9) < 8);
  assert.ok(pads.length, '找不到 2,209 公尺的加速帶');
  const added = worldObjects((m) => /^(canyon_bridge_|CanyonRope$|CanyonWaterfall$)/.test(m.name)).flatMap((o) => o.tris);
  for (const s of [2170, 2185, 2198]) { const { eye } = frameAt(s), b = byBearing(added, eye); for (const t of pads) for (const p of t) assert.ok(!b(p).some((q) => hit(eye, sub(p, eye), q) < 0.99), `從 ${s} 公尺看，加速帶被吊橋的東西擋到`); }
});

const WALL_TEXT3 = [[2106, 2376], [3014, 3429]], TYRE_BLANK3 = [3344.3, 3376.1], END_BLANKS3 = [];
test('canyon3_wall_text_direction_and_cuts', () => {
  const at = (t) => (Math.min(...t.s) + Math.max(...t.s)) / 2, all = wallFaces(A3, B3 + 20);
  for (const [a, b] of WALL_TEXT3) {
    const text = all.text.filter((t) => at(t) > a - 14 && at(t) < b + (b === 3429 ? 12 : 14)), old = all.old.filter((t) => at(t) > a + 1 && at(t) < b - 1);
    assert.equal(old.length, 0, `還有沒換字樣的護牆：${[...new Set(old.map((t) => `${sideName(t.side)}側 ${Math.round(at(t) / 20) * 20}`))].slice(0, 12).join('、')} 公尺`);
    for (const t of text) {
      const tag = `${sideName(t.side)}側 ${at(t).toFixed(0)} 公尺`, hi = [0, 1, 2].reduce((x, y) => (t.p[y][1] > t.p[x][1] ? y : x)), lo = [0, 1, 2].reduce((x, y) => (t.p[y][1] < t.p[x][1] ? y : x));
      assert.ok(t.u[hi][1] < 0.05 && t.u[lo][1] > 0.95, `${tag}：字上下顛倒`);
      const e = [t.n[2], -t.n[0]], w = Math.hypot(...e), x = t.p.map((p) => (p[0] * e[0] + p[2] * e[1]) / w), o = [0, 1, 2].sort((p, q) => x[p] - x[q]), du = t.u[o[2]][0] - t.u[o[0]][0];
      if (Math.abs(du) < 1e-3) continue;
      assert.ok(du > 0, `${tag}：字左右相反`);
      const per = (x[o[2]] - x[o[0]]) / du;
      assert.ok(per > 12.5 && per < 20, `${tag}：一輪字 ${per.toFixed(1)} 公尺，被擠扁或拉長`);
    }
    for (const side of [-1, 1]) {
      const mine = text.filter((t) => t.side === side), blank = (s) => (side > 0 && s > TYRE_BLANK3[0] - 4 && s < TYRE_BLANK3[1] + 4) || END_BLANKS3.some(([d, x, y]) => d === side && s > x && s < y), bare = [];
      for (let s = a + 3; s < b - 3; s += 2) if (!blank(s) && !mine.some((t) => Math.min(...t.s) - 0.1 <= s && Math.max(...t.s) + 0.1 >= s)) bare.push(s);
      assert.equal(bare.length, 0, `${sideName(side)}側護牆沒有字：${bare.join('、')} 公尺`);
      const runs = [];
      for (const [u0, u1, s] of mine.map((t) => { const u = t.u.map(([x]) => x); return [Math.min(...u), Math.max(...u), at(t)]; }).filter((q) => q[1] - q[0] > 1e-3).sort((p, q) => p[0] - q[0])) {
        const last = runs.at(-1);
        if (last && u0 <= last.b + 0.003) { if (u1 > last.b) Object.assign(last, { b: u1, sb: s }); } else runs.push({ a: u0, b: u1, sa: s, sb: s });
      }
      for (const [u, s] of runs.flatMap((q) => [[q.a, q.sa], [q.b, q.sb]])) if (s < 3429 - 4 || b !== 3429) assert.ok(SEPARATORS.some((c) => Math.abs(u - Math.floor(u) - c) < 0.004), `${sideName(side)}側 ${s.toFixed(0)} 公尺的字切到一半（第 ${u.toFixed(4)} 輪）`);
    }
  }
  // 輪胎牆後面留素面，頭尾就是字與字的分隔
  const list = all.plain.filter((t) => t.side > 0 && at(t) > TYRE_BLANK3[0] - 5 && at(t) < TYRE_BLANK3[1] + 5), ends = list.flatMap((t) => t.s), tyres = worldObjects((m) => /tire_wall/.test(m.name)).map((o) => locateIn(o.pos[0], o.pos[2], 3300, 3429)).filter((l) => l.side > 0 && l.d < 18).map((l) => l.s);
  assert.ok(tyres.length >= 4 && list.length, '3,350 公尺右側要有輪胎牆，後面的護牆要留素面');
  assert.ok(Math.min(...ends) <= Math.min(...tyres) - 1 && Math.max(...ends) >= Math.max(...tyres) + 1, `素面 ${Math.min(...ends).toFixed(1)}～${Math.max(...ends).toFixed(1)}，輪胎牆 ${Math.min(...tyres).toFixed(1)}～${Math.max(...tyres).toFixed(1)}`);
  assert.equal(all.text.filter((t) => t.side > 0 && at(t) > Math.min(...ends) + 0.5 && at(t) < Math.max(...ends) - 0.5).length, 0, '輪胎牆後面還有字');
  // 2,661～2,917 公尺左側只有短短一段，維持素面
  assert.equal(all.text.filter((t) => at(t) > 2400 && at(t) < 2990).length, 0, '瀑布彎到跳台的護牆要維持素面');
});

test('canyon3_village_and_shortcut', () => {
  const houses = midScenery().filter((o) => /cabin/.test(o.name) && o.V.length).map((o) => ({ ...o, l: locateIn(o.x, o.z, 3013, 3429) })).filter((o) => { const a = locateIn(o.x, o.z, A3, 2990); return o.l.d < 75 && o.l.d < a.d; });
  assert.ok(new Set(houses.map((o) => o.name)).size >= 3 && houses.length >= 10, `村子有 ${houses.length} 棟、${new Set(houses.map((o) => o.name)).size} 種`);
  for (const side of [-1, 1]) { const row = houses.filter((o) => o.l.side === side).sort((a, b) => a.l.s - b.l.s); for (let k = 1; k < row.length; k++) assert.notEqual(row[k].name, row[k - 1].name, `${sideName(side)}側 ${row[k - 1].l.s.toFixed(0)} 與 ${row[k].l.s.toFixed(0)} 公尺兩棟木屋一樣`); }
  // 捷徑兩側：新的矮石頭與落葉，都離中心線 5.5 公尺以上
  const cum = cutPts.map((p, i) => (i ? Math.hypot(p[0] - cutPts[i - 1][0], p[2] - cutPts[i - 1][2]) : 0)).map(((n) => (v) => (n += v))(0)), len = cum.at(-1), cells = { '-1': new Set(), 1: new Set() }, kinds = new Set();
  for (const o of worldObjects((m) => BAND.test(m.name)).filter((o) => toCut(o.pos[0], o.pos[2]) < 12)) {
    let i = 0; cutPts.forEach((p, k) => { if (Math.hypot(p[0] - o.pos[0], p[2] - o.pos[2]) < Math.hypot(cutPts[i][0] - o.pos[0], cutPts[i][2] - o.pos[2])) i = k; });
    const d = Math.min(...o.tris.flat().map((p) => toCut(p[0], p[2])));
    assert.ok(d > 5.5, `捷徑 ${cum[i].toFixed(0)} 公尺的 ${o.name} 離中心線只有 ${d.toFixed(2)} 公尺`);
    const a = cutPts[Math.max(0, i - 1)], b = cutPts[Math.min(cutPts.length - 1, i + 1)], side = (b[0] - a[0]) * (o.pos[2] - a[2]) - (b[2] - a[2]) * (o.pos[0] - a[0]) >= 0 ? 1 : -1;
    cells[side].add(Math.floor(cum[i] / 20)); kinds.add(o.name.replace(/_[a-z]$/, ''));
  }
  assert.ok(kinds.has('canyon_stones_low') && kinds.has('canyon_drift'), `捷徑兩側要有矮石頭與落葉，現在 ${[...kinds].join('、')}`);
  for (const side of [-1, 1]) assert.ok(cells[side].size >= 0.7 * Math.floor(len / 20), `捷徑${sideName(side)}側只有 ${cells[side].size} 格有東西`);
  // 入口：從 2,380、2,400、2,420 公尺看，開頭 20 公尺的路面沒有被新佈置擋到
  const land = worldObjects((m) => /^(Terrain|Verge|Road|Curbs|Shortcut.*)$/.test(m.name)).flatMap((o) => o.tris);
  for (const s of [2380, 2400, 2420]) {
    const { eye } = frameAt(s), fresh = byBearing(worldObjects((m) => /^(canyon_|Canyon)/.test(m.name)).filter((o) => o.r > 60 || Math.hypot(o.pos[0] - eye[0], o.pos[2] - eye[2]) < 90).flatMap((o) => o.tris), eye), g = byBearing(land.filter((t) => Math.hypot(t[0][0] - eye[0], t[0][2] - eye[2]) < 120), eye);
    let n = 0; const hid = [];
    for (let i = 0; cum[i] <= 20; i++) { const a = cutPts[Math.max(0, i - 1)], b = cutPts[i + 1], l = Math.hypot(b[0] - a[0], b[2] - a[2]), r = [-(b[2] - a[2]) / l, (b[0] - a[0]) / l];
      for (const o of [-3, -1.5, 0, 1.5, 3]) { const p = [cutPts[i][0] + r[0] * o, cutPts[i][1] + 0.15, cutPts[i][2] + r[1] * o], v = sub(p, eye); if (g(p).some((t) => hit(eye, v, t) < 0.985)) continue; n++; if (fresh(p).some((t) => hit(eye, v, t) < 0.99)) hid.push(`${cum[i].toFixed(0)}/${o}`); } }
    assert.ok(n >= 10, `從 ${s} 公尺只看得到捷徑入口 ${n} 點`);
    assert.equal(hid.length, 0, `從 ${s} 公尺看，捷徑入口的路面被擋住：${hid.join('、')}`);
  }
});

test('canyon3_within_budget_and_in_model', () => {
  assert.ok(lettered() >= 2600, `護牆字樣只換了 ${lettered().toFixed(0)} 公尺`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}`);
  assert.ok(glb.bytes <= 8_000_000, `canyon.glb ${glb.bytes} bytes`);
  const have = new Set(glb.placed.map((o) => o.mesh.name));
  for (const k of ['CanyonWaterfall', 'CanyonFall', 'CanyonCave', 'CanyonRope', 'canyon_bridge_leg_a', 'canyon_bridge_beam_a', 'canyon_lantern_arm_a', 'canyon_lantern_post_a', 'canyon_woodfence_a', 'canyon_arch_a_skin']) assert.ok(have.has(k), `模型裡沒有 ${k}`);
  assert.ok(!have.has('common_arch_a'), '白色的舊拱門要換掉');
  // 洞口的岩框與燈籠不伸進車道：離中心線都在洞壁以外，或高過車頂
  for (const o of worldObjects((m) => /^(CanyonCave|canyon_lantern_arm_a)$/.test(m.name))) for (const p of o.tris.flat()) { const l = locateIn(p[0], p[2], 2700, 2850); assert.ok(l.d > l.hw + 1 || p[1] - l.y > 3.5, `${o.name} 在 ${l.s.toFixed(0)} 公尺伸進車道（離中心線 ${l.d.toFixed(1)}、高 ${(p[1] - l.y).toFixed(1)}）`); }
});

// ================================================================ 看得到的就撞得到（規格 3.2.7／BUG-020）
const canyonTrack = () => new Track(readTrackData(fileURLToPath(at('.')), 'canyon'));
const CAR_HALF = 0.89, CAR_TALL = 1.78; // 車身半寬、車高
/** 物件在 lo～hi 這段高度的水平剖面：[x0, z0, x1, z1]（每 0.15 公尺切一刀） */
function slices(tris, lo, hi) {
  const out = [];
  for (let h = lo + 0.003; h <= hi; h += 0.15) {
    for (const t of tris) {
      const p = [];
      for (let i = 0; i < 3; i++) { const a = t[i], b = t[(i + 1) % 3]; if ((a[1] < h) !== (b[1] < h)) { const u = (h - a[1]) / (b[1] - a[1]); p.push(a[0] + (b[0] - a[0]) * u, a[2] + (b[2] - a[2]) * u); } }
      if (p.length === 4) out.push([...p, h]);
    }
  }
  return out;
}
const segDist = (x, z, [ax, az, bx, bz]) => { const ex = bx - ax, ez = bz - az, u = Math.max(0, Math.min(1, ((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez || 1e-9))); return Math.hypot(x - ax - ex * u, z - az - ez * u); };
/** 車心到剖面最近多遠；在裡面回負的 */
function gapTo(cuts, x, z) {
  let d = Infinity;
  const odd = new Map();
  for (const s of cuts) {
    d = Math.min(d, segDist(x, z, s));
    if ((s[1] > z) !== (s[3] > z) && x < s[0] + ((z - s[1]) / (s[3] - s[1])) * (s[2] - s[0])) odd.set(s[4], !odd.get(s[4]));
  }
  return [...odd.values()].some(Boolean) ? -d : d;
}
/** 12% 左側溪裡的基座與旁邊兩顆大石頭 */
const pierThings = (() => { let list; return () => {
  if (!list) {
    list = worldObjects((m) => /^canyon_(pier_base|boulder)_a$/.test(m.name)).filter((o) => Math.hypot(o.pos[0] - 520, o.pos[2] + 54) < 18)
      .map((o) => ({ name: /pier/.test(o.name) ? '橋柱基座' : `大石頭（${o.pos[0].toFixed(0)}, ${o.pos[2].toFixed(0)}）`, tris: o.tris, lo: Math.min(...o.tris.flat().map((p) => p[1])), hi: Math.max(...o.tris.flat().map((p) => p[1])) }));
    assert.equal(list.length, 3, `基座加兩顆大石頭要剛好三個，現在 ${list.length}`);
  }
  return list;
}; })();
/** 車底在 y 的時候，車身高度範圍裡看得到的外形。石頭懸在溪床上面一截、泡在水裡，更低的車照石頭最底下那一截算 */
const carCuts = (o, y) => slices(o.tris, y, Math.max(y + CAR_TALL, o.lo + 2.4));
/** 真的用遊戲的物理開 sec 秒，每一步回呼 fn(車) */
function drive(track, { s, lat, a = 0, v, steer = 0, hold = 0 }, sec, fn) {
  const k = new Kart(track);
  k.place(s, lat);
  k.h = k.phi = k.h + (a * Math.PI) / 180;
  k.spd = v;
  if (v > 41) k.nitroT = 3;
  for (let i = 0; i < sec * 120; i++) {
    k.step(1 / 120, { steer: i < hold * 120 ? steer : 0, throttle: 1, braking: false, driftHeld: false, pressed: () => false }, true);
    if (k.events.some((e) => e.type === 'respawn')) return;
    k.events.length = 0;
    fn(k, i / 120);
  }
}

test('canyon_col_stops_cars_at_pier_base', () => {
  const track = canyonTrack(), things = pierThings().map((o) => ({ ...o, cache: new Map() })), bad = new Map(), touched = new Set();
  const cutsAt = (o, y) => { const k = Math.round(y * 5); if (!o.cache.has(k)) o.cache.set(k, carCuts(o, k / 5)); return o.cache.get(k); };
  const runs = [];
  for (let s = 380; s <= 600; s += 10) for (const lat of [-6, 3]) for (const v of [25, 40, 53]) for (const hold of [0.6, 1.5]) runs.push({ s, lat, v, steer: -1, hold }); // 順路開、往左偏
  for (let s = 440; s <= 600; s += 8) for (const v of [8, 20]) for (let a = 20; a <= 160; a += 20) runs.push({ s, lat: -12, a, v }); // 從河灘任何方向開下溪
  for (const r of runs) {
    drive(track, r, 5, (k) => {
      if (k.x < 500 || k.x > 538 || k.z < -68 || k.z > -40) return;
      for (const o of things) {
        if (k.y > o.hi) continue;
        const d = gapTo(cutsAt(o, k.y), k.x, k.z);
        if (d < CAR_HALF + 0.35) touched.add(o.name);
        // 飛過來、車底離平台頂不到 0.3 公尺的，下一步就站到平台上，不算
        if (d < CAR_HALF - 0.3 && !(k.air && d > -0.3 && k.y > 1.7)) bad.set(o.name, Math.max(bad.get(o.name) || 0, CAR_HALF - d));
      }
    });
  }
  assert.deepEqual([...bad].map(([n, d]) => `${n} ${d.toFixed(1)} 公尺`), [], `車身開進看得到的外形超過 0.3 公尺：${[...bad].map(([n, d]) => `${n} ${d.toFixed(1)} 公尺`).join('、')}`);
  assert.equal(touched.size, 3, `試開只碰到 ${[...touched].join('、')}`);
});

test('canyon_col_pier_base_fits_shape', () => {
  // 逐格量：碰撞把車心擋在外面的地方，離看得到的外形不超過車身半徑加 0.3 公尺；緊貼著外形的地方一定擋得住
  const track = canyonTrack(), things = pierThings(), wide = [], open = [];
  let blocked = 0;
  for (const y of [-4.6, -4, -3, -2, -1.2, -0.4, 0.3, 1, 1.6]) { // 車底高度：溪床到第一階平台頂
    const cuts = things.filter((o) => y + 0.3 < o.hi).map((o) => carCuts(o, y));
    for (let x = 500; x <= 537; x += 0.3) for (let z = -56; z <= -42; z += 0.3) {
      const d = Math.min(...cuts.map((c) => gapTo(c, x, z)));
      if (d < 0 || d > 2.5) continue;
      let deep = 0;
      track.col.eachWallHit(x, z, y + 0.3, 0.85, (nx, nz, q) => { deep = Math.max(deep, q); });
      if (deep > 0) blocked++;
      if (deep > 0.001 && d > 0.85 + 0.31) wide.push(`(${x}, ${y}, ${z}) 離外形 ${d.toFixed(2)}`);
      if (!deep && d < CAR_HALF - 0.3) open.push(`(${x}, ${y}, ${z}) 離外形 ${d.toFixed(2)}`);
    }
  }
  assert.ok(blocked > 1500, `基座與石頭旁邊擋得住車的格子只有 ${blocked} 個`);
  assert.deepEqual(wide.slice(0, 6), [], `隱形牆：${wide.length} 格的碰撞比看得到的外形多出超過 0.3 公尺`);
  assert.deepEqual(open.slice(0, 6), [], `${open.length} 格貼著外形卻沒有碰撞`);
  // 平台頂踩得到：從上面飛過來的車落在看得到的平台上，不會掉進去
  const base = things.find((o) => o.name === '橋柱基座');
  for (const [x, z, top] of [[511, -54, 2.05], [518, -49.2, 2.05], [525, -46.5, 2.05]]) {
    const seen = Math.max(...base.tris.map((t) => { const h = hit([x, 30, z], [0, -1, 0], t); return h < Infinity ? 30 - h : -Infinity; })), g = track.col.ground(x, z, 2.3, {});
    assert.ok(Math.abs(seen - top) < 0.05 && Math.abs(g.y - seen) < 0.1, `(${x}, ${z}) 平台頂 ${seen.toFixed(2)}，車站的高度 ${g.y.toFixed(2)}`);
  }
});

// ---- 左邊大石頭貼到溪床、基座最頂層的碰撞跟看得到的一樣高（規格 3.2.7／BUG-021）
const leftBoulder = () => pierThings().find((o) => /^大石頭（506/.test(o.name));
/** 這一點看得到的地面（溪床、岩壁）多高 */
const landTop = (() => { let land; return (x, z) => {
  land = land || worldObjects((m) => /^(Terrain|CanyonCliff|Verge)$/.test(m.name)).flatMap((o) => o.tris).filter((t) => t.some((p) => Math.hypot(p[0] - 519, p[2] + 54) < 26));
  return Math.max(...land.map((t) => { const h = hit([x, 40, z], [0, -1, 0], t); return h < Infinity ? 40 - h : -Infinity; }));
}; })();
/** 車停在 (x, 車底 y, z)：碰撞有沒有把車心擋住 */
const wallAt = (track, x, z, y) => { let deep = 0; track.col.eachWallHit(x, z, y + 0.3, 0.85, (nx, nz, q) => { deep = Math.max(deep, q); }); return deep > 0.001; };

test('canyon_boulder_sits_on_creek_bed', () => {
  const o = leftBoulder(), pts = o.tris.flat(), low = pts.filter((p) => p[1] < o.lo + 0.05);
  assert.ok(low.length > 10, `石頭底面只有 ${low.length} 個點`);
  // 石頭底面的每一點都要埋在溪床裡
  const float = Math.max(...low.map((p) => p[1] - landTop(p[0], p[2])));
  assert.ok(float <= 0, `大石頭懸空：底部離溪床 ${float.toFixed(2)} 公尺`);
  // 溪水在 -1.5 公尺：露出來的部分要看得出是一顆石頭
  const cut = slices(o.tris, -1.4, -1.4 + 0.1), xs = cut.flatMap((s) => [s[0], s[2]]);
  assert.ok(o.hi > -1.5 + 1, `石頭只露出水面 ${(o.hi + 1.5).toFixed(2)} 公尺`);
  assert.ok(xs.length && Math.max(...xs) - Math.min(...xs) > 2.5, '水面上的石頭寬度不到 2.5 公尺');
});

test('canyon_boulder_col_fits_shape', () => {
  // 車在溪床上、或從上面飛過來（車底每 0.4 公尺一層）：碰撞擋住的地方離看得到的外形不超過 0.3 公尺，貼著外形的地方一定擋得住
  const track = canyonTrack(), things = pierThings(), wide = [], open = [], seen = [0, 0], cache = new Map();
  const cutsAt = (n, y) => { const k = `${n},${Math.round(y * 10)}`; if (!cache.has(k)) cache.set(k, slices(things[n].tris, Math.round(y * 10) / 10, Math.round(y * 10) / 10 + CAR_TALL)); return cache.get(k); };
  for (const [side, x0, x1, z0, z1, top] of [[0, 501, 509, -62, -52, 0.8], [1, 529, 537, -53, -44, -0.5]]) {
    for (let x = x0; x <= x1; x += 0.2) for (let z = z0; z <= z1; z += 0.2) {
      const g = track.col.ground(x, z, -2.5, {});
      if (!g || g.y < -5.2) continue;
      for (let y = g.y; y <= top; y = y === g.y ? Math.ceil((y + 0.2) / 0.4) * 0.4 : y + 0.4) {
        const d = Math.min(...things.map((o, n) => gapTo(cutsAt(n, y), x, z))), at = `(${x.toFixed(1)}, ${y.toFixed(1)}, ${z.toFixed(1)})`;
        if (d < 0 || d > 2.5) continue;
        const stop = wallAt(track, x, z, y);
        if (stop) seen[side]++;
        if (stop && d > 0.85 + 0.3) wide.push(`${at} 離外形 ${(d - 0.85).toFixed(2)}`);
        // 車底離頂端不到 0.3 公尺的，下一步就站到頂上，不算
        if (!stop && d < CAR_HALF - 0.3 && y + 0.3 < things[things.findIndex((o, n) => gapTo(cutsAt(n, y), x, z) === d)].hi - 0.1) open.push(`${at} 進去 ${(CAR_HALF - d).toFixed(2)}`);
      }
    }
  }
  assert.ok(seen[0] > 600 && seen[1] > 600, `石頭旁邊擋得住車的格子只有 ${seen}`);
  assert.deepEqual(wide.slice(0, 6), [], `隱形牆：${wide.length} 處車離看得到的外形超過 0.3 公尺就被擋住`);
  assert.deepEqual(open.slice(0, 6), [], `${open.length} 格車身進到外形裡超過 0.3 公尺卻沒擋住`);
});

test('canyon_pier_top_col_matches_platform', () => {
  const track = canyonTrack(), base = pierThings().find((o) => o.name === '橋柱基座'), bad = [], posts = new Map();
  const cuts = slices(base.tris, 10.4, 10.9), side = slices(base.tris, 9.9, 10.2);
  let flat = 0;
  for (let x = 512; x <= 533; x += 0.25) for (let z = -62; z <= -45; z += 0.25) {
    const seen = Math.max(...base.tris.map((t) => { const h = hit([x, 30, z], [0, -1, 0], t); return h < Infinity ? 30 - h : -Infinity; }));
    const edge = gapTo(side, x, z), post = gapTo(cuts, x, z);
    if (seen > 10 && seen < 10.5 && post > 0.3 && landTop(x, z) < seen - 0.1) { // 平台（埋在岩壁裡的不算）：踩到的高度跟看得到的一樣
      const g = track.col.ground(x, z, 11.5, {});
      flat++;
      if (!g || Math.abs(g.y - seen) > 0.1) bad.push(`(${x}, ${z}) 平台 ${seen.toFixed(2)}、車站在 ${g ? g.y.toFixed(2) : '沒有'}`);
    }
    // 車底在平台高度：離柱座外形 0.3 公尺以外不能被基座的碰撞擋住（平台外緣也一樣），貼著柱座要擋得住
    const stop = wallAt(track, x, z, 10.25), k = x < 523.3 ? '左' : '右';
    if (stop) posts.set(k, (posts.get(k) || 0) + 1);
    if (stop && post > 0.85 + 0.3) bad.push(`(${x}, ${z}) 離柱座 ${post.toFixed(2)}、離平台邊 ${edge.toFixed(2)} 卻被擋住`);
    if (!stop && post >= 0 && post < CAR_HALF - 0.3) bad.push(`(${x}, ${z}) 離柱座 ${post.toFixed(2)} 卻沒擋住`);
  }
  assert.ok(flat > 300, `平台只量到 ${flat} 格`);
  assert.deepEqual(bad.slice(0, 6), [], `基座最頂層的碰撞跟看得到的不一樣，${bad.length} 處`);
  assert.ok(posts.get('左') > 50 && posts.get('右') > 50, '兩個柱座都要擋得住車');
});

test('canyon_col_roadside_pillars_stop_cars', () => {
  // 溪床上靠路那兩根灰色橋柱：從各個方向開過去，車身不會進到 1.3 公尺見方的柱子裡超過 0.3 公尺
  const track = canyonTrack(), posts = [[520.16, -39.05], [526.21, -38.97]], near = [0, 0];
  let worst = 9;
  posts.forEach(([px, pz], n) => {
    for (let a = 0; a < 360; a += 15) for (const v of [8, 25, 50]) for (const off of [-0.6, 0, 0.6]) {
      const k = new Kart(track), h = (a * Math.PI) / 180, fx = Math.sin(h), fz = Math.cos(h);
      k.x = px - fx * 5 + fz * off; k.z = pz - fz * 5 - fx * off;
      const g = track.col.ground(k.x, k.z, 4, {});
      if (!g || g.surf === 5) continue;
      k.y = g.y; k.h = k.phi = h; k.spd = v;
      for (let i = 0; i < 90; i++) {
        k.step(1 / 120, { steer: 0, throttle: 1, braking: false, driftHeld: false, pressed: () => false }, true);
        if (k.events.some((e) => e.type === 'respawn')) break;
        k.events.length = 0;
        const d = Math.hypot(Math.max(0, Math.abs(k.x - px) - 0.65), Math.max(0, Math.abs(k.z - pz) - 0.65));
        if (d < 0.95) near[n]++;
        worst = Math.min(worst, d);
      }
    }
  });
  assert.ok(near.every((n) => n > 100), `試開碰到柱子的次數 ${near}`);
  assert.ok(worst > CAR_HALF - 0.3, `車身進到柱子裡 ${(CAR_HALF - worst).toFixed(2)} 公尺`);
});

test('canyon_col_village_wall_top_matches', () => {
  // 村口兩側護牆的開頭：碰撞頂端跟看得到的牆頂差 0.1 公尺以內，之後接回原高度
  const caps = worldObjects((m) => m.name === 'WallBanner').flatMap((o) => o.tris).filter((t) => t.some((p) => Math.hypot(p[0] - 58, p[2] + 240) < 24));
  const seenTop = (x, z) => Math.max(...caps.map((t) => { const h = hit([x, 60, z], [0, -1, 0], t); return h < Infinity ? 60 - h : -Infinity; }));
  const bad = [];
  for (const [name, xEnd, z0, z1, dz, want] of [['左', 54.6, -228.3, -223, 1, 11], ['右', 57, -257.5, -251.9, -1, 6.9]]) {
    const segs = colWalls().filter(([x0, a, x1, b, lo, hi]) => hi - lo < 2.8 && lo > 13 && lo < 17 && Math.min(x0, x1) >= xEnd - 0.2 && Math.max(x0, x1) < 64 && Math.min(a, b) >= z0 && Math.max(a, b) <= z1);
    assert.ok(segs.reduce((s, w) => s + Math.hypot(w[2] - w[0], w[3] - w[1]), 0) > want - 0.2, `${name}側只找到 ${segs.length} 段碰撞`);
    for (const [ax, az, bx, bz, , top] of segs) {
      for (const u of [0.1, 0.5, 0.9]) {
        const x = ax + (bx - ax) * u, z = az + (bz - az) * u + dz * 0.35, seen = seenTop(x, z);
        if (!(Math.abs(seen - top) <= 0.1)) bad.push(`${name} x=${x.toFixed(1)} 看得到 ${seen.toFixed(2)}、碰撞 ${top.toFixed(2)}`);
      }
    }
  }
  assert.deepEqual(bad.slice(0, 8), [], `碰撞頂端跟看得到的牆頂差超過 0.1 公尺，${bad.length} 處`);
});

test('canyon_wall_text_not_buried', () => {
  // 整圈有字的牆面：下緣（字樣貼圖的底邊）前面的地面不能比它高超過 0.1 公尺
  const text = worldObjects((m) => m.name === 'WallBanner').flatMap((o) => o.tris).filter((t) => !/Cap/.test(t.mat));
  const cells = new Map(), C = 3, bad = new Map();
  for (const t of worldObjects((m) => /^(Terrain|Verge|Road|CanyonCliff)$/.test(m.name)).flatMap((o) => o.tris).filter((t) => t.mat !== 'Bridge')) {
    const X = t.map((p) => p[0]), Z = t.map((p) => p[2]);
    for (let a = Math.floor(Math.min(...X) / C); a <= Math.floor(Math.max(...X) / C); a++) for (let b = Math.floor(Math.min(...Z) / C); b <= Math.floor(Math.max(...Z) / C); b++) { const k = `${a},${b}`; if (!cells.has(k)) cells.set(k, []); cells.get(k).push(t); }
  }
  const landAt = (x, z, ref) => { let y = -Infinity; for (const t of cells.get(`${Math.floor(x / C)},${Math.floor(z / C)}`) || []) { const h = hit([x, ref + 3, z], [0, -1, 0], t); if (h < Infinity) y = Math.max(y, ref + 3 - h); } return y; };
  let n = 0;
  for (const t of text) {
    const [a, b] = [...t].sort((p, q) => p[1] - q[1]), q = normal(t), l = Math.hypot(q[0], q[2]), m = a.map((v, k) => (v + b[k]) / 2);
    if (Math.hypot(a[0] - b[0], a[2] - b[2]) < 0.2) continue; // 只看有底邊的那一片
    const pos = locate(m[0], m[2]), c = P(Math.round(pos.s / path.step));
    if (q[0] * (c[0] - m[0]) + q[2] * (c[2] - m[2]) <= 0) continue; // 只看朝路的那一面
    n++;
    for (const p of [a, m, b]) for (const d of [0.03, 0.15, 0.3, 0.5, 0.8, 1.2]) {
      const up = landAt(p[0] + (q[0] / l) * d, p[2] + (q[2] / l) * d, p[1]) - p[1];
      if (up > 0.1) { const k = `${sideName(pos.side)} ${Math.round((pos.s + LAP) % LAP)} 公尺`; bad.set(k, Math.max(bad.get(k) || 0, up)); }
    }
  }
  assert.ok(n > 1500, `只檢查到 ${n} 片字樣`);
  assert.deepEqual([...bad].map(([k, d]) => `${k} 蓋住 ${d.toFixed(2)}`), [], '護牆字的下緣被地面蓋住');
});
