// 楓紅峽谷新場景第 1 項（US-045）：遠山、岩壁、楓樹、起點門前後的護牆與佈置、抱橡果的大松鼠。直接讀 GLB 的內容與 layout 量。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { THEMES } from '../js/themes.js';
import { readPixels } from './sky_pixels.mjs';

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
        name: m.name, pos: place(t, nt, nr, ns), r: far * Math.max(...S[i]),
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
    if (t.mat === 'Cliff') { rock += len / 2; continue; }
    if (t.mat !== 'Ground' || !crosses(r[0], r[1], c[0], c[2], r[3])) continue;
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
  const has = { '-1': new Set(), 1: new Set() }, across = { '-1': [], 1: [] };
  for (const { t, l, cap } of wallTris()) {
    if (!cap) has[l.side].add(Math.round(l.s / path.step));
    else if (l.s > -60 && l.s < 100) for (const p of t) { const g = frameAt(l.s); across[l.side].push(Math.abs((p[0] - g.c[0]) * g.r[0] + (p[2] - g.c[2]) * g.r[1])); }
  }
  for (const side of [-1, 1]) {
    const bare = [];
    for (let i = Math.ceil(START / path.step) + 1; i * path.step < END - 2; i++) if (![-1, 0, 1].some((k) => has[side].has(i + k))) bare.push(Math.round(i * path.step));
    assert.equal(bare.length, 0, `${sideName(side)}側護牆沒有新字樣：${bare.join('、')} 公尺`);
    assert.ok(across[side].length > 50 && across[side].reduce((a, b) => Math.max(a, b)) - across[side].reduce((a, b) => Math.min(a, b)) >= 0.6, `${sideName(side)}側護牆厚度不到 0.6 公尺`);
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
  const deco = worldObjects((m) => /^(canyon|autumn|common)_/.test(m.name) && !/(tire_wall|boost_arrow|gate_start|arch_|wallpost)/.test(m.name));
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
