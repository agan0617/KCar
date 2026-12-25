// 斷崖海岸新場景第 1 項（US-036）：遠山、懸崖與海、起點到第一個彎的護牆與佈置、海上的大鯨魚。直接讀 GLB 的內容與 layout 量。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Collision, SURF } from '../js/collision.js';
import { Kart } from '../js/kart.js';
import { THEMES } from '../js/themes.js';
import { Track } from '../js/track.js';
import { readTrackData } from '../server/load_track.mjs';

const at = (p) => new URL(`../${p}`, import.meta.url);
const json = (p) => JSON.parse(readFileSync(at(p), 'utf8'));
const FIRST_END = 281; // 起點直線到第一個右彎出彎（公尺）：這一段兩側都是護牆
const SEA = -0.6; // 海面高度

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
const glb = loadGlb('assets/coast.glb');
const path = json('assets/coast_path.json');
const layout = json('tools/blender/coast_layout.json');
const N = path.pts.length / 3, P = (i) => path.pts.slice(((i + N) % N) * 3, ((i + N) % N) * 3 + 3);
const sideName = (d) => (d < 0 ? '左' : '右');
const kindOf = (m) => m.name.replace(/^(beach|coast|common)_/, '');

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
  const th = THEMES.coast, t = Math.min(1, Math.max(0, (dist - th.fog[0]) / (th.fog[1] - th.fog[0])));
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
        name: m.name.replace(/^(beach|coast|common)_/, ''), pos: place(t, nt, nr, ns), r: far * Math.max(...S[i]),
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
      for (const t of worldObjects((m) => /^(Terrain|Verge|CoastCliff|Tunnel.*)$/.test(m.name)).flatMap((o) => o.tris)) {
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

test('coast_mountains_two_layers_clear_of_horizon', () => {
  const ms = placedMountains().sort((a, b) => a.dist - b.dist), h = hexLin(THEMES.coast.horizon).map(srgb);
  assert.equal(THEMES.coast.mountainFog, 0.35, '遠山少吃霧的比例');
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

test('coast_cliff_drops_to_sea', () => {
  const high = [];
  for (const [a, b] of [[300, 480], [570, 860]]) {
    for (let s = a; s <= b; s += 20) {
      const i = Math.round(s / path.step), p = P(i), q = P(i + 1), l = Math.hypot(q[0] - p[0], q[2] - p[2]);
      const y = groundAt(p[0] + (q[2] - p[2]) / l * 100, p[2] - (q[0] - p[0]) / l * 100); // 前進方向 (dx, dz) 的左手邊是 (dz, -dx)
      if (y >= SEA) high.push(`${s} 公尺（高 ${y.toFixed(1)}）`);
      assert.ok(groundAt(p[0] + (q[2] - p[2]) / l * 13, p[2] - (q[0] - p[0]) / l * 13) > 3, `${s} 公尺：護欄邊要是陸地，懸崖不能挖到路`);
    }
  }
  assert.equal(high.length, 0, `左側 100 公尺處還是陸地：${high.join('、')}`);
  assert.ok(glb.placed.some((o) => o.mesh.name === 'CoastCliff'), '要有岩壁');
  // 地面壓低以後，原本長在上面的樹、石頭與佈置不能懸空
  const land = new Set(glb.placed.filter((o) => /^(beach|coast)_/.test(o.mesh.name)).map((o) => kindOf(o.mesh)).filter((k) => !/^(boat|buoy|cliff|dock|whale|arch|gate|wallpost|nobori)_/.test(k)));
  const float = glb.placed.filter((o) => land.has(kindOf(o.mesh))).map((o) => ({ o, y: groundAt(o.pos[0], o.pos[2]) })).filter(({ o, y }) => o.pos[1] - y > 0.6);
  assert.equal(float.length, 0, `懸空：${float.map(({ o, y }) => `${o.mesh.name}（${o.pos.map((v) => v.toFixed(0))}，地面 ${y.toFixed(1)}）`).join('、')}`);
});

test('coast_first_section_wall_and_dressing', () => {
  const kinds = new Set((layout.dressing?.rows || []).flatMap((r) => r.kind).filter((k) => !/^palm_/.test(k))), cells = new Set(); // 樹不算佈置
  assert.ok(kinds.size >= 10, `佈置至少 10 種，現在 ${kinds.size}`);
  for (const o of glb.placed) {
    if (!kinds.has(kindOf(o.mesh))) continue;
    const l = locate(o.pos[0], o.pos[2]);
    if (l.s >= 0 && l.s < FIRST_END && l.d - l.hw <= 25) cells.add(`${l.side}:${Math.min(13, Math.floor(l.s / 20))}`);
  }
  const empty = [];
  for (const side of [-1, 1]) for (let k = 0; k < 14; k++) if (!cells.has(`${side}:${k}`)) empty.push(`${sideName(side)}側 ${k * 20}～${k * 20 + 20}`);
  assert.equal(empty.length, 0, `路邊 25 公尺內沒有佈置物：${empty.join('、')} 公尺`);
  // 護牆：兩側全部是新字樣，而且有厚度（同一個取樣的斷面，內側面到外側面）
  const hits = { '-1': new Set(), 1: new Set() }, across = [];
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name)) continue;
      const V = glb.read(q.attributes.POSITION);
      if (/Cap/.test(m.name)) {
        for (const p of V) if (p[0] > 5 && p[0] < 140 && Math.abs(p[2]) < 30 && p[1] < 0.9) across.push(Math.abs(p[2]));
        continue;
      }
      assert.match(glb.g.images[glb.g.textures[m.pbrMetallicRoughness.baseColorTexture.index].source].name, /coast_wall/, '字樣要用斷崖海岸自己的');
      const uv = glb.read(q.attributes.TEXCOORD_0).map((t) => t[0]);
      assert.ok(Math.max(...uv) - Math.min(...uv) > 5, '字樣要沿著護牆重複，不是整面拉伸');
      const I = glb.read(q.indices).map((v) => v[0]);
      for (let k = 0; k < I.length; k += 3) { // 只跟起點這一段比：棧橋從上面跨過去，最近的取樣會認成橋
        const c = [0, 2].map((a) => (V[I[k]][a] + V[I[k + 1]][a] + V[I[k + 2]][a]) / 3);
        let best = { d: Infinity };
        for (let i = 0; i * path.step < FIRST_END; i++) best = Math.hypot(c[0] - P(i)[0], c[1] - P(i)[2]) < best.d ? { d: Math.hypot(c[0] - P(i)[0], c[1] - P(i)[2]), i } : best;
        const [ax, , az] = P(best.i), [bx, , bz] = P(best.i + 1);
        if (best.d < 20) hits[(bx - ax) * (c[1] - az) - (bz - az) * (c[0] - ax) >= 0 ? 1 : -1].add(best.i);
      }
    }
  }
  // 唯一的例外：棧橋的土堤把護牆整個蓋住的地方，被切到的那個詞（不到 6 公尺）整個留素面
  const buried = (i, side) => {
    const [ax, ay, az] = P(i), [bx, , bz] = P(i + 1), l = Math.hypot(bx - ax, bz - az), y = groundAt(ax - (bz - az) / l * side * 14.4, az + (bx - ax) / l * side * 14.4);
    return y > ay + 1 && y < ay + 5; // 再高的是頭上的棧橋
  };
  for (const side of [-1, 1]) {
    const bare = [];
    for (let i = 1; i * path.step < FIRST_END - 3; i++) if (!hits[side].has(i) && ![-3, -2, -1, 0, 1, 2, 3].some((k) => buried(i + k, side))) bare.push(Math.round(i * path.step));
    assert.equal(bare.length, 0, `${sideName(side)}側護牆沒有字樣：${bare.join('、')} 公尺`);
    assert.ok(hits[side].size >= 130, `${sideName(side)}側只有 ${hits[side].size} 段有字樣`);
  }
  assert.ok(Math.max(...across) - Math.min(...across) >= 0.6, '護牆要有厚度');
});

test('coast_whale_at_sea_seen_from_grid', () => {
  const [w, ...more] = worldObjects((m) => kindOf(m) === 'whale_a');
  assert.ok(w && !more.length, '海上要有一隻大鯨魚');
  const pts = w.tris.flat(), ys = pts.map((p) => p[1]);
  assert.ok(Math.max(...ys) - Math.min(...ys) >= 55, `總高 ${(Math.max(...ys) - Math.min(...ys)).toFixed(0)} 公尺，至少 55`);
  for (const [dx, dz] of [[0, 0], [30, 0], [-30, 0], [0, 30], [0, -30]]) assert.ok(groundAt(w.pos[0] + dx, w.pos[2] + dz) < SEA, '鯨魚要在海上，不是在陸地上');
  // 起點線後 18 公尺的追車鏡頭：身體（水面上 5～28 公尺）與水柱（身體以上）都要有一部分沒被任何東西擋住
  const i = Math.round((path.length - 18) / path.step), c = P(i), f = sub(P(i + 1), c), l = Math.hypot(f[0], f[2]);
  const eye = [c[0] - f[0] / l * 5.5, c[1] + 2.6, c[2] - f[2] / l * 5.5];
  const near = byBearing(worldObjects((m) => !/^(Sea|Mountain)/.test(m.name) && kindOf(m) !== 'whale_a').filter((o) => o.r > 60 || Math.hypot(o.pos[0] - 190, o.pos[2]) < 240).flatMap((o) => o.tris), eye);
  const part = (lo, hi) => {
    const list = pts.filter((p, k) => k % 7 === 0 && p[1] > lo && p[1] < hi);
    return list.filter((p) => !near(p).some((t) => hit(eye, sub(p, eye), t) < 1)).length / list.length;
  };
  const body = part(5, 28), spout = part(45, 90);
  assert.ok(body >= 0.25, `身體只露出 ${(body * 100).toFixed(0)}%`);
  assert.ok(spout >= 0.5, `水柱只露出 ${(spout * 100).toFixed(0)}%`);
});

test('coast_wall_text_not_blocked', () => {
  const mats = (m) => m.primitives.map((q) => glb.mat(q).name);
  const d = layout.dressing;
  assert.ok(d, '斷崖海岸還沒有精細佈置');
  const kinds = new Set([...(d.items || []), ...(d.rows || []), ...(d.late || [])].flatMap((r) => r.kind));
  const isDressing = (m) => kinds.has(m.name.replace(/^(beach|coast|common)_/, ''));
  const wall = [], text = [];
  for (const o of worldObjects((m) => mats(m).some((n) => /^WallBanner/.test(n)))) {
    for (const t of o.tris) {
      wall.push(t);
      if (!/Cap/.test(t.mat)) text.push(t);
    }
  }
  // 遮擋物：木圍欄（貼在同一面上也算）與 layout 指定的路邊佈置
  const wood = worldObjects((m) => mats(m).includes('Fence')).flatMap((o) => o.tris);
  const deco = worldObjects(isDressing);
  // 地形與路面：字本來就被土坡或路面遮住的那一點，不算被木圍欄擋住（橋面板不算地面）
  const land = worldObjects((m) => /^(Terrain|Verge|Road)$/.test(m.name)).flatMap((o) => o.tris).filter((t) => t.mat !== 'Bridge');
  assert.ok(land.length > 10000, '模型裡要找得到地形與路面');
  assert.ok(wood.length > 1000 && text.length > 100 && deco.length > 100, '模型裡要找得到木圍欄、護牆字樣與路邊佈置');
  const memo = new Map(), locateText = (p) => { const k = `${p[0].toFixed(0)},${p[2].toFixed(0)}`; return memo.get(k) || memo.set(k, locate(p[0], p[2])).get(k); };
  const spots = text.flatMap((t) => { // 每個三角形撒 10 點
    const n = cross(sub(t[1], t[0]), sub(t[2], t[0])), out = [];
    for (let i = 0; i < 4; i++) {
      for (let j = 0; j < 4 - i; j++) {
        const a = (i + 0.33) / 4, b = (j + 0.33) / 4;
        out.push({ n, p: t[0].map((v, k) => v * (1 - a - b) + t[1][k] * a + t[2][k] * b) });
      }
    }
    return out;
  });
  // 沿整圈每 8 公尺站在路中間、追車鏡頭的高度往前看 60 公尺。木圍欄怎麼看都不能蓋到字；
  // 路邊佈置只管正要開過去的那一段（隔著場地看到對面的牆，中間有樹是正常的前後景），
  // 同一個位置看過去，每 6 公尺護牆的字最多遮一半（鳥居柱、旗桿這種細的掃過去還讀得到）
  const N = path.pts.length / 3, P = (i) => path.pts.slice((i % N) * 3, (i % N) * 3 + 3), REACH = 60, blocked = new Map(), views = new Map();
  let seen = 0;
  for (let i = 0; i < N; i += 4) {
    const c = P(i), fwd = sub(P(i + 1), c), eye = [c[0], c[1] + 2.4, c[2]];
    const near = (list) => list.filter((t) => Math.hypot(t[0][0] - c[0], t[0][2] - c[2]) < REACH + 12);
    const wood1 = byBearing(near(wood), eye), wall1 = byBearing(near(wall), eye);
    let land1; // 有字被木圍欄擋到才需要看地形
    const deco1 = deco.filter((o) => Math.hypot(o.pos[0] - c[0], o.pos[2] - c[2]) < REACH + o.r).map((o) => ({ o, w: sub(o.pos, eye), r2: o.r * o.r, near: null }));
    for (const { p, n } of spots) {
      if (Math.abs(p[0] - eye[0]) > REACH || Math.abs(p[2] - eye[2]) > REACH) continue;
      const v = sub(p, eye), L2 = dot(v, v), len = Math.sqrt(L2);
      if (len > REACH || dot(v, fwd) <= 0 || dot(n, v) >= 0) continue;
      seen++;
      let by = wood1(p).some((t) => hit(eye, v, t) < 1 + 0.05 / len) ? '木圍欄' : null;
      const l = locateText(p), ahead = (l.s - i * path.step + 2 * path.length) % path.length < REACH + 12;
      for (const q of by || !ahead ? [] : deco1) { // 先看視線有沒有穿過包住它的球，再逐面算
        const { o, w, r2 } = q, u = Math.max(0, Math.min(1, dot(w, v) / L2)), x = w[0] - v[0] * u, y = w[1] - v[1] * u, z = w[2] - v[2] * u;
        if (x * x + y * y + z * z < r2 && (q.near ||= byBearing(o.tris, eye))(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) { by = o.name; break; }
      }
      if (wall1(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) continue; // 本來就被護牆自己遮住的不算
      if (by !== '木圍欄') {
        const k = `${i}:${l.side}:${Math.round(l.s / 6)}`, w = views.get(k) || views.set(k, { all: 0, hid: 0, by: new Set(), at: `從 ${Math.round(i * path.step)} 公尺看${sideName(l.side)}側 ${Math.round(l.s)} 公尺` }).get(k);
        w.all++;
        if (by) { w.hid++; w.by.add(by); }
        continue;
      }
      if ((land1 ||= byBearing(near(land), eye))(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) continue;
      const key = `${sideName(l.side)}側 ${Math.round(l.s)} 公尺被${by}`;
      blocked.set(key, (blocked.get(key) || 0) + 1);
    }
  }
  assert.ok(seen > 1000, `整圈只看到 ${seen} 點字樣`);
  for (const w of views.values()) if (w.all >= 6 && w.hid > w.all / 2) blocked.set(`${w.at}被${[...w.by].join('與')}`, `${w.hid}/${w.all}`);
  assert.equal(blocked.size, 0, `wall text covered：${[...blocked].map(([k, v]) => `${k}（${v} 點）`).join('、')}`);
});

test('coast_within_budget_with_light_far_palms', () => {
  // 遠處的椰子樹用省面版，面數才留得給後面兩項的佈置
  const roads = [path.pts, ...path.shortcuts.map((s) => s.pts)].flatMap((v) => Array.from({ length: v.length / 3 }, (_, i) => [v[i * 3], v[i * 3 + 2]])); // 主線與捷徑
  const far = glb.placed.filter((o) => /(^|_)palm_/.test(o.mesh.name)).map((o) => ({ o, d: Math.min(...roads.map(([x, z]) => Math.hypot(o.pos[0] - x, o.pos[2] - z))) })).filter(({ d }) => d > 62);
  assert.ok(far.length >= 10, `離路 62 公尺以外只有 ${far.length} 棵椰子樹`);
  for (const { o } of far) assert.ok(glb.tris(o.mesh) <= 300, `遠處的 ${o.mesh.name} 有 ${glb.tris(o.mesh)} 面，要用省面版`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}，上限 1,500,000`); // 全部做完後的上限（規格 12.1，US-038 工作單）
  assert.ok(glb.bytes <= 8_000_000, `coast.glb ${glb.bytes} bytes，上限 8,000,000`);
});

// ---- 第 2 項（US-037）：東岸公路、燈塔、三連髮夾（沿線 281～2,160 公尺），加第 1 項的四個小修
const AHEAD = 5.5, EYE = 2.6; // 追車鏡頭：車後幾公尺、離路面多高
const frameAt = (s) => { // 沿線 s 公尺：路中間、前進方向、右手方向
  const i = Math.round(((s + path.length) % path.length) / path.step) % N, c = P(i), n = P(i + 1), l = Math.hypot(n[0] - c[0], n[2] - c[2]), f = [(n[0] - c[0]) / l, (n[2] - c[2]) / l];
  return { i, c, f, r: [-f[1], f[0]], eye: [c[0] - f[0] * AHEAD, c[1] + EYE, c[2] - f[1] * AHEAD] };
};
/** 只跟沿線 a～b 這一段比的 locate()（棧橋、髮夾的其他段不會搶走） */
function locateIn(x, z, a, b) {
  let best = { d: Infinity };
  for (let i = Math.floor(a / path.step); i * path.step <= b; i++) { const p = P(i), d = Math.hypot(x - p[0], z - p[2]); if (d < best.d) best = { d, i }; }
  const { c, r } = frameAt(best.i * path.step);
  return { s: best.i * path.step, d: best.d, side: (x - c[0]) * r[0] + (z - c[2]) * r[1] >= 0 ? 1 : -1, hw: path.hw[best.i] };
}
const rowKinds = (from, to) => new Set(layout.dressing.rows.filter((r) => r.from < to && r.to > from).flatMap((r) => r.kind).filter((k) => !/^palm_/.test(k)));
/** 不是 instancing 的物件：世界座標三角形，附每個角的顏色 */
function colored(name) {
  const out = [];
  for (const nd of glb.g.nodes) {
    if (nd.mesh === undefined || glb.g.meshes[nd.mesh].name !== name) continue;
    const t = nd.translation || [0, 0, 0], k = nd.scale || [1, 1, 1];
    for (const q of glb.g.meshes[nd.mesh].primitives) {
      const V = glb.read(q.attributes.POSITION).map((p) => p.map((v, a) => v * k[a] + t[a])), C = glb.read(q.attributes.COLOR_0), I = glb.read(q.indices);
      for (let i = 0; i < I.length; i += 3) { const ids = [I[i][0], I[i + 1][0], I[i + 2][0]]; out.push(Object.assign(ids.map((j) => V[j]), { mat: glb.mat(q).name, col: ids.map((j) => C[j]) })); }
    }
  }
  return out;
}

test('coast2_inland_dressing_every_40m', () => {
  const kinds = rowKinds(290, 2160), cells = new Set();
  for (const o of glb.placed) {
    if (!kinds.has(kindOf(o.mesh).replace(/_skin$/, '')) && !kinds.has(kindOf(o.mesh))) continue;
    const l = locate(o.pos[0], o.pos[2]), s = (l.s + path.length) % path.length; // locate() 過半圈的是負的
    if (l.side > 0 && s >= 281 && s < 2160 && l.d - l.hw <= 25) cells.add(Math.floor((s - 281) / 40));
  }
  const empty = [];
  for (let k = 0; 281 + k * 40 < 2160; k++) {
    const a = 281 + k * 40, b = Math.min(2160, a + 40);
    if (!cells.has(k) && !(a < 560 && b > 490)) empty.push(`${a}～${b}`); // 海蝕洞 490～560 不算
  }
  assert.equal(empty.length, 0, `靠山側 25 公尺內沒有佈置：${empty.join('、')} 公尺`);
});

// 髮夾右側護牆全部要有字，只有這三處例外：輪胎牆（有碰撞、不能搬）擋住後面的字，只露出「LIFF COA」「GP」「KOM」，改成素面（Ken 2026-12-24 選 1A，US-042）
const HAIRPIN_BLANKS = [[1743.5, 1769.58], [1806.84, 1832.69], [2087.52, 2117.46]];
test('coast2_hairpin_wall_text', () => {
  const A = 1460, B = 2160, turns = new Map(); // 取樣 → 這一段護牆上字樣的輪數範圍（由下往上看同一點）
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name) || /Cap/.test(m.name)) continue;
      assert.match(glb.g.images[glb.g.textures[m.pbrMetallicRoughness.baseColorTexture.index].source].name, /coast_wall/, '字樣要用斷崖海岸自己的');
      const V = glb.read(q.attributes.POSITION), U = glb.read(q.attributes.TEXCOORD_0), I = glb.read(q.indices).map((v) => v[0]);
      for (let k = 0; k < I.length; k += 3) {
        const t = [I[k], I[k + 1], I[k + 2]], c = [0, 1, 2].map((a) => (V[t[0]][a] + V[t[1]][a] + V[t[2]][a]) / 3), l = locateIn(c[0], c[2], A - 2, B + 6);
        if (l.d > 14 || l.side < 0 || Math.abs(c[1] - P(Math.round(l.s / path.step))[1]) > 4) continue;
        // 右側的牆：從路上看，左邊是前進方向，所以字（u）要隨著沿線公尺數變小；而且上緣的 v 比下緣大（沒有上下顛倒）
        const { f } = frameAt(l.s), at = (j) => V[j][0] * f[0] + V[j][2] * f[1], s = [...t].sort((a, b) => at(a) - at(b)), du = U[s[2]][0] - U[s[0]][0];
        if (at(s[2]) - at(s[0]) > 0.5) assert.ok(du < 0, `${l.s.toFixed(0)} 公尺：字左右相反`);
        const hi = t.reduce((a, b) => (V[b][1] > V[a][1] ? b : a)), lo = t.reduce((a, b) => (V[b][1] < V[a][1] ? b : a));
        assert.ok(U[hi][1] !== U[lo][1], `${l.s.toFixed(0)} 公尺：字樣沒有高度`);
        const len = Math.hypot(V[s[2]][0] - V[s[0]][0], V[s[2]][2] - V[s[0]][2]);
        const w = turns.get(l.s) || turns.set(l.s, { u: [], per: [] }).get(l.s);
        w.u.push(...t.map((j) => U[j][0]));
        if (Math.abs(du) > 1e-3) w.per.push(len / Math.abs(du)); // 一輪字實際多長
      }
    }
  }
  const bare = [], squeezed = [];
  for (let i = Math.ceil(A / path.step) + 1; i * path.step < B; i++) {
    const s = i * path.step, w = turns.get(s) || turns.get((i - 1) * path.step) || turns.get((i + 1) * path.step);
    if (HAIRPIN_BLANKS.some(([a, b]) => s > a && s < b)) continue;
    if (!w) bare.push(Math.round(s));
    else if (w.per.some((v) => v < 13 || v > 19)) squeezed.push(Math.round(s));
  }
  assert.equal(bare.length, 0, `右側護牆沒有字樣：${bare.join('、')} 公尺`);
  assert.equal(squeezed.length, 0, `字被擠扁或拉長：${squeezed.join('、')} 公尺`);
  const all = [...turns.values()].flatMap((w) => w.u), ends = [Math.min(...all), Math.max(...all)];
  for (const u of ends) assert.ok(Math.abs(u - Math.round(u)) < 0.02, `護牆頭尾的字切到一半（第 ${u.toFixed(2)} 輪）`); // 頭尾都在一輪字的接縫
  assert.ok(ends[1] - ends[0] > 35, `只有 ${(ends[1] - ends[0]).toFixed(0)} 輪字`);
  assert.ok(!(layout.dressing.walls_blank || []).some((w) => w.side > 0 && w.to > A && w.from < B && !HAIRPIN_BLANKS.some(([a, b]) => w.from > a - 0.1 && w.to < b + 0.1)), '除了三處輪胎牆後面，這一段不能留素面');
});

test('coast2_low_dressing_on_slope', () => {
  const open = layout.dressing.rows.filter((r) => r.side > 0 && r.from >= 281 && r.from < 1116 && r.on === 'open'), kinds = new Set(open.flatMap((r) => r.kind));
  assert.ok(kinds.size >= 4, `草坡上的佈置至少 4 種，現在 ${kinds.size}`);
  const col = json('assets/coast_col.json'), wb = Buffer.from(col.walls, 'base64'), walls = []; // 碰撞牆：每段六個小數（x0 z0 x1 z1 y0 y1）
  for (let k = 0; k + 24 <= wb.length; k += 24) walls.push([0, 4, 8, 12].map((o) => wb.readFloatLE(k + o)));
  assert.equal(wb.length % 24, 0);
  assert.ok(walls.some(([x0, z0]) => Math.hypot(x0 - 235, z0 - 80) < 60), '碰撞牆的座標要對得上賽道');
  let n = 0;
  const bad = [];
  for (const o of worldObjects((m) => kinds.has(kindOf(m)))) {
    const l = locate(o.pos[0], o.pos[2]);
    if (l.side < 0 || l.s < 281 || l.s > 1116) continue;
    n++;
    const name = `${o.name}（${l.s.toFixed(0)} 公尺、離路 ${(l.d - l.hw).toFixed(0)}）`, V = o.tris.flat(), g = V.map((p) => p[1] - groundAt(p[0], p[2]));
    if (Math.max(...g) > 0.9 + 0.15) bad.push(`${name}高出地面 ${Math.max(...g).toFixed(2)}`);
    const here = o.pos[1] - groundAt(o.pos[0], o.pos[2]);
    if (Math.abs(here) > 0.15) bad.push(`${name}離地 ${here.toFixed(2)}`);
    // 沿長邊切三段，每一段最低的地方都要貼著地，不能一頭浮空、一頭埋進去
    const [cx, cz] = [o.pos[0], o.pos[2]], m = V.reduce((q, p) => { const x = p[0] - cx, z = p[2] - cz; return [q[0] + x * x, q[1] + x * z, q[2] + z * z]; }, [0, 0, 0]), th = 0.5 * Math.atan2(2 * m[1], m[0] - m[2]);
    const u = V.map((p) => (p[0] - cx) * Math.cos(th) + (p[2] - cz) * Math.sin(th)), lo = Math.min(...u), wide = Math.max(...u) - lo;
    for (let k = 0; k < 3; k++) {
      const low = Math.min(...g.filter((_, j) => Math.min(2, Math.floor((u[j] - lo) / wide * 3)) === k));
      if (Math.abs(low) > 0.15) bad.push(`${name}第 ${k + 1} 段離地 ${low.toFixed(2)}`);
    }
    const near = walls.some(([x0, z0, x1, z1]) => { const dx = x1 - x0, dz = z1 - z0, u = Math.max(0, Math.min(1, ((cx - x0) * dx + (cz - z0) * dz) / (dx * dx + dz * dz || 1))); return Math.hypot(cx - x0 - dx * u, cz - z0 - dz * u) < 0.6; });
    if (near) bad.push(`${name}有碰撞`);
  }
  assert.ok(n >= 40, `草坡上只有 ${n} 件`);
  assert.equal(bad.length, 0, bad.join('、'));
});

test('coast2_lighthouse_new_look', () => {
  const [o, ...more] = worldObjects((m) => /lighthouse/.test(m.name));
  assert.ok(o && !more.length, '燈塔要剛好一座');
  assert.ok(!glb.placed.some((q) => q.mesh.name === 'beach_lighthouse_a'), '還是椰林海灘那座舊燈塔');
  const ys = o.tris.flat().map((p) => p[1]), H = Math.max(...ys) - Math.min(...ys);
  assert.ok(H >= 22.7, `高 ${H.toFixed(1)} 公尺，換之前是 22.7`);
  assert.ok(Math.hypot(o.pos[0] - LIGHT[0], o.pos[2] - LIGHT[2]) < 0.3 && Math.abs(Math.min(...ys) - LIGHT[1]) < 0.3, `底座搬走了：${o.pos.map((v) => v.toFixed(1))}`);
  // 塔身從下往上收（胖瘦有變化，不是一根直筒）：以塔頂那條中心線量半徑
  const top = o.tris.flat().filter((p) => p[1] > Math.max(...ys) - 6), cx = [0, 2].map((a) => (Math.min(...top.map((p) => p[a])) + Math.max(...top.map((p) => p[a]))) / 2);
  const wide = (a, b) => Math.max(...o.tris.filter((t) => t.every((p) => p[1] > LIGHT[1] + a && p[1] < LIGHT[1] + b)).flat().map((p) => Math.hypot(p[0] - cx[0], p[2] - cx[1])));
  assert.ok(wide(6, 9) > wide(12, 15) * 1.12, '塔身要往上收');
});
const LIGHT = [223.6, 50.4, 756.0]; // 換造型之前燈塔底座的位置（碰撞照舊，不能搬）

test('coast2_sea_stacks_rock', () => {
  const list = layout.dressing.cliff.stacks || [];
  assert.ok(list.length >= 1, '海上要有岩柱');
  assert.ok(!glb.placed.some((o) => /cliff_stack/.test(o.mesh.name)), '舊的岩柱還在');
  const all = colored('SeaStack'), foam = colored('SeaStackFoam');
  assert.ok(all.length > 500 && all.every((t) => t.mat === 'Cliff'), '岩柱要用崖壁的岩石紋理（材質 Cliff）');
  for (const q of list) {
    const tris = all.filter((t) => Math.hypot(t[0][0] - q.x, t[0][2] - q.z) < q.r * 1.9), at = `岩柱（${q.x}, ${q.z}）`, runs = [];
    // 從 8 個方位水平往內打，一路往上看顏色：同一個顏色連續多高＝那一層多厚；草皮（偏綠）另外量
    let turf = Infinity;
    for (let k = 0; k < 8; k++) {
      const a = (k + 0.3) * Math.PI / 4, d = [-Math.sin(a), 0, -Math.cos(a)];
      let last = null, h0 = 0, green = 0;
      for (let y = 3; y < q.h * 1.2; y += 0.2) {
        const o = [q.x + Math.sin(a) * q.r * 3, SEA + y, q.z + Math.cos(a) * q.r * 3];
        let best = Infinity, hit1 = null;
        for (const t of tris) { const u = hit(o, d, t); if (u < best) { best = u; hit1 = t; } }
        if (!hit1) break;
        const c = avg(hit1.col.map((v) => v.slice(0, 3)));
        if (c[1] > c[0] * 1.15) { green += 0.2; continue; }
        if (last && Math.hypot(...c.map((v, i) => v - last[i])) > 0.06) { runs.push(y - h0); h0 = y; }
        last = c;
      }
      turf = Math.min(turf, green);
    }
    const m = runs.reduce((s, v) => s + v, 0) / runs.length, sd = Math.sqrt(runs.reduce((s, v) => s + (v - m) ** 2, 0) / runs.length);
    assert.ok(runs.length >= 16 && sd / m >= 0.3, `${at}層次太規則：厚薄變化 ${(sd / m).toFixed(2)}`);
    assert.ok(turf >= 1.2, `${at}草皮最薄只有 ${turf.toFixed(1)} 公尺`);
    let ring = 0; // 柱腳：12 個方位至少 10 個有浪花或落石
    for (let k = 0; k < 12; k++) {
      const a = (k + 0.5) * Math.PI / 6;
      ring += foam.some((t) => t.some((p) => { const r = Math.hypot(p[0] - q.x, p[2] - q.z), b = Math.atan2(p[0] - q.x, p[2] - q.z); return r > q.r * 0.9 && r < q.r * 2 && Math.cos(b - a) > 0.95 && Math.abs(p[1] - SEA) < 0.6; }));
    }
    assert.ok(ring >= 10, `${at}柱腳只有 ${ring}/12 個方位有浪花`);
  }
});

test('coast2_whale_spout_gap', () => {
  const [w] = worldObjects((m) => kindOf(m) === 'whale_a'), V = w.tris.flat(), top = Math.max(...V.map((p) => p[1]));
  // 起點看過去是側向（z）：每半公尺一片，量那一片有多寬
  const slices = [];
  for (let y = top - 0.5; y > top - 40; y -= 0.5) {
    const z = [];
    for (const t of w.tris) for (let k = 0; k < 3; k++) { const a = t[k], b = t[(k + 1) % 3]; if ((a[1] >= y) !== (b[1] >= y)) z.push(a[2] + (b[2] - a[2]) * (y - a[1]) / (b[1] - a[1])); }
    slices.push({ y, lo: Math.min(...z), hi: Math.max(...z), w: Math.max(...z) - Math.min(...z) });
  }
  const splash = Math.max(...slices.filter((q) => q.y > top - 12).map((q) => q.w)), first = slices.findIndex((q) => q.w < 10 && q.y < top - 3);
  assert.ok(first >= 0, '帽子跟水花之間沒有露出水柱');
  let n = first;
  while (n < slices.length && slices[n].w < 10) n++;
  assert.ok((n - first) * 0.5 >= 5, `水柱只露出 ${((n - first) * 0.5).toFixed(1)} 公尺`);
  assert.ok(slices[n + 2].w > 18, '水柱下面要接著船長帽');
  const col = slices[first], mid = (col.lo + col.hi) / 2, wide = slices.filter((q) => q.y > col.y);
  assert.ok(splash > 3.5 * col.w, `水花只有 ${splash.toFixed(0)} 公尺寬，水柱 ${col.w.toFixed(0)}`);
  for (const side of [Math.min(...wide.map((q) => q.lo)) - mid, Math.max(...wide.map((q) => q.hi)) - mid]) assert.ok(Math.abs(side) > 15, `水花要往兩側散開，有一側只有 ${Math.abs(side).toFixed(0)} 公尺`);
});

/** 追車鏡頭畫面（水平約 98 度、垂直約 66 度）裡，每一格最先看到哪個三角形 */
function viewFrom(s, W = 64, H = 36) {
  const { eye, f, r } = frameAt(s), near = byBearing(worldObjects((m) => !/^(Sea|Water|Mountain|ContactShade)$/.test(m.name) && !/^Mountain/.test(m.name)).filter((o) => o.r > 60 || Math.hypot(o.pos[0] - eye[0], o.pos[2] - eye[2]) < 160 + o.r).flatMap((o) => o.tris.map((t) => Object.assign(t, { of: o.name }))), eye), out = [];
  for (let a = 0; a < W; a++) for (let b = 0; b < H; b++) {
    const x = ((a + 0.5) / W * 2 - 1) * 1.15, y = (1 - (b + 0.5) / H * 2) * 0.647 - 0.08, d = [f[0] + r[0] * x, y, f[1] + r[1] * x], p = eye.map((v, k) => v + d[k]);
    let best = 400, t1 = null;
    for (const t of near(p)) { const u = hit(eye, d, t); if (u < best) { best = u; t1 = t; } }
    if (t1) out.push({ x, y, t: t1, p: eye.map((v, k) => v + d[k] * best) });
  }
  return { hits: out, all: W * H };
}

test('coast2_headland_rock_seen', () => {
  // 右彎的外側（左手邊）至少一處崖邊往外凸：離路中間 35 公尺還是陸地（換之前這裡是海）
  const bulge = [];
  for (let s = 400; s <= 720; s += 10) {
    if (s > 470 && s < 570) continue; // 海蝕洞的山本來就凸出去
    const a = frameAt(s - 14), b = frameAt(s + 14), turn = a.f[0] * b.f[1] - a.f[1] * b.f[0], { c, r } = frameAt(s);
    if (turn > 0.1 && groundAt(c[0] - r[0] * 35, c[2] - r[1] * 35) > c[1]) bulge.push(s);
  }
  assert.ok(bulge.length >= 1, '右彎外側的崖邊沒有外凸');
  // 開過去的時候看得到自己這一側帶紋理的岩壁（CoastCliff、材質 Cliff，在前方 40～200 公尺、左側）
  const share = [310, 330, 350].map((s) => {
    const { hits, all } = viewFrom(s);
    return hits.filter(({ t, p, x }) => { const l = x < 0 && t.of === 'CoastCliff' && t.mat === 'Cliff' && locateIn(p[0], p[2], s, s + 200); return l && l.side < 0 && l.s > s + 30 && l.d < 60; }).length / all;
  });
  assert.ok(Math.max(...share) >= 0.02, `自己這一側的岩壁最多只占畫面 ${(Math.max(...share) * 100).toFixed(1)}%`);
});

test('coast2_start_boat_hull_seen', () => {
  const { eye } = frameAt(-18), boats = worldObjects((m) => /^rowboat/.test(kindOf(m))).filter((o) => o.pos[0] > -20 && o.pos[0] < 16 && o.pos[2] > 8 && o.pos[2] < 40);
  assert.ok(boats.length >= 1, '起點右側要有小船');
  const block = byBearing(worldObjects((m) => !/^(Sea|Mountain)/.test(m.name) && !/^rowboat/.test(kindOf(m))).filter((o) => o.r > 60 || Math.hypot(o.pos[0], o.pos[2]) < 70).flatMap((o) => o.tris), eye);
  const seen = boats.map((o) => { // 船身外側（朝外往下斜、朝鏡頭的面），船舷以下到船底有多少沒被護牆擋住
    const top = Math.max(...o.tris.flat().map((p) => p[1])), pts = o.tris.filter((t) => { const n = cross(sub(t[1], t[0]), sub(t[2], t[0])); return n[1] < 0 && dot(n, sub(t[0], eye)) < 0; }).map((t) => [0, 1, 2].map((k) => (t[0][k] + t[1][k] + t[2][k]) / 3)).filter((p) => p[1] > top - 1.45 && p[1] < top - 0.45);
    return pts.filter((p) => !block(p).some((t) => hit(eye, sub(p, eye), t) < 1)).length / pts.length;
  });
  assert.ok(Math.max(...seen) >= 0.85, `船身只露出 ${(Math.max(...seen) * 100).toFixed(0)}%`);
});

test('coast2_section_within_budget', () => {
  assert.ok(rowKinds(290, 2160).size >= 10, `281～2,160 公尺的佈置至少 10 種，現在 ${rowKinds(290, 2160).size}`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}，上限 1,500,000`);
  assert.ok(glb.bytes <= 8_000_000, `coast.glb ${glb.bytes} bytes，上限 8,000,000`);
});

// ---- 第 3 項（US-038）：棧橋、海灣沙灘、漁村（沿線 2,160～3,094 公尺，接回起點）
const V0 = 2594, LAP = path.length, OLD = /^(palm|rock|plant|parasol|lounger|lifeguard|tent|bungalow|barrel|arch_flags)_/; // 原本就在的（或只換造型的）不算新佈置；跨路串旗掛在路上，也不算路邊
const newKinds = (from, to) => new Set(layout.dressing.rows.filter((r) => (r.from < 0 ? r.from + LAP : r.from) < to && (r.to <= 0 ? r.to + LAP : r.to) > from).flatMap((r) => r.kind).filter((k) => !OLD.test(k)));
/** 棧橋到落地坡放不了的位置（公尺、左右）與原因；2,471 公尺以後一處都不准跳過 */
const NO_ROOM = [
  { from: 2400, to: 2420, why: '跳台起跳端：護欄外斜收、兩側是垂直的崖壁' },
  { from: 2420, to: 2440, why: '跳台缺口：底下是海灣，沒有地面' },
];

test('coast3_dressing_every_20m', () => {
  const kinds = newKinds(2160, LAP), cells = new Set();
  assert.ok(kinds.size >= 14, `棧橋到漁村的新佈置至少 14 種，現在 ${kinds.size}`);
  for (const o of glb.placed) {
    if (!kinds.has(kindOf(o.mesh))) continue;
    const l = locateIn(o.pos[0], o.pos[2], 2150, LAP - 1);
    if (l.d - l.hw <= 25 && l.s >= 2160 && Math.abs(o.pos[1] - P(Math.round(l.s / path.step))[1]) < 6) cells.add(`${l.side}:${l.s < 2471 ? Math.floor((l.s - 2160) / 20) - 100 : Math.floor((l.s - 2471) / 20)}`); // 橋底下起跑直線的東西不算橋上的
  }
  const empty = [];
  for (const side of [-1, 1]) {
    for (let k = 0; 2471 + k * 20 < LAP; k++) if (!cells.has(`${side}:${k}`)) empty.push(`${sideName(side)}側 ${2471 + k * 20}～${2491 + k * 20}`);
    for (let k = 0; 2160 + k * 20 < 2460; k++) if (!cells.has(`${side}:${k - 100}`) && !NO_ROOM.some((q) => q.from <= 2160 + k * 20 && q.to >= 2180 + k * 20)) empty.push(`${sideName(side)}側 ${2160 + k * 20}～${2180 + k * 20}`);
  }
  assert.equal(empty.length, 0, `路邊 25 公尺內沒有新佈置：${empty.join('、')} 公尺`);
  for (const q of NO_ROOM) assert.ok(q.why && q.from >= 2160 && q.to <= 2471, '放不了的只准列棧橋、跳台、落地坡');
});

/** 沒有護牆的地方：捷徑（漁村巷弄）的進出口，左側 */
const OPENING = [[2884, 2930], [2970, 3012]];
/** 不印字的例外（US-040）：最後一個彎右側的字被輪胎牆擋成「F COA」「GP」這類殘字，輪胎牆有碰撞、不能搬，Ken 2026-12-24 選 2A 改素面 */
const TYRE_WALL = { side: 1, from: 2918.8, to: 2947.7 };
test('coast3_village_wall_text', () => {
  const A = V0, CUTS = [0, 0.0065, 0.3628, 0.6558, 1], has = { '-1': new Set(), 1: new Set() }, spans = {};
  let n = 0;
  for (const o of glb.placed) for (const q of o.mesh.primitives) {
    const m = glb.mat(q);
    if (!/^WallBanner/.test(m.name) || /Cap/.test(m.name)) continue;
    assert.match(glb.g.images[glb.g.textures[m.pbrMetallicRoughness.baseColorTexture.index].source].name, /coast_wall/, '字樣要用斷崖海岸自己的');
    const V = glb.read(q.attributes.POSITION), U = glb.read(q.attributes.TEXCOORD_0), I = glb.read(q.indices).map((v) => v[0]);
    for (let k = 0; k < I.length; k += 3) {
      const t = [I[k], I[k + 1], I[k + 2]], c = [0, 1, 2].map((a) => (V[t[0]][a] + V[t[1]][a] + V[t[2]][a]) / 3), l = locateIn(c[0], c[2], A - 8, LAP - 1);
      if (l.d > 20 || Math.abs(c[1] - P(Math.round(l.s / path.step))[1]) > 3) continue;
      const { f, c: mid } = frameAt(l.s), nn = cross(sub(V[t[1]], V[t[0]]), sub(V[t[2]], V[t[0]]));
      if (nn[0] * (mid[0] - c[0]) + nn[2] * (mid[2] - c[2]) <= 0) continue; // 只看朝路的那一面
      if (l.s > LAP - 4 && (c[0] - mid[0]) * f[0] + (c[2] - mid[2]) * f[1] > 1.5) continue; // 過了起點線的是第 1 項那一段
      // 上下：GLB 的貼圖座標 v 由上往下算，牆面高的那一頭 v 一定要比較小；整張圖倒過來會紅
      const hi = t.reduce((a, b) => (V[b][1] > V[a][1] ? b : a)), lo = t.reduce((a, b) => (V[b][1] < V[a][1] ? b : a));
      assert.ok(V[hi][1] - V[lo][1] > 0.5, `${l.s.toFixed(0)} 公尺：字樣沒有高度`);
      assert.ok(U[hi][1] < 0.05 && U[lo][1] > 0.95, `${sideName(l.side)}側 ${l.s.toFixed(0)} 公尺：字上下顛倒（上緣 v＝${U[hi][1].toFixed(2)}、下緣 ${U[lo][1].toFixed(2)}）`);
      n++;
      has[l.side].add(Math.round(l.s / path.step));
      // 左右：站在路上看，右側的牆往前進方向是往左，u 變小；左側相反。先照牆面實際的走向排
      const e = [nn[2], -nn[0]], w = Math.hypot(...e), at = (j) => (V[j][0] * e[0] + V[j][2] * e[1]) / w, s = [...t].sort((a, b) => at(a) - at(b)), du = U[s[2]][0] - U[s[0]][0];
      if (Math.abs(du) < 1e-4) continue; // 末端素面收邊
      assert.ok(du > 0, `${sideName(l.side)}側 ${l.s.toFixed(0)} 公尺：字左右相反`);
      const per = (at(s[2]) - at(s[0])) / du;
      assert.ok(per > 12.5 && per < 20, `${sideName(l.side)}側 ${l.s.toFixed(0)} 公尺：一輪字 ${per.toFixed(1)} 公尺，被擠扁或拉長`);
      (spans[`${l.side}:${(l.s < 2990 ? 0 : 1)}`] ||= []).push([Math.min(...t.map((j) => U[j][0])), Math.max(...t.map((j) => U[j][0]))]);
    }
  }
  assert.ok(n > 500, `只有 ${n} 個字樣三角形`);
  for (const side of [-1, 1]) {
    const bare = [];
    for (let i = Math.ceil(A / path.step) + 1; i * path.step < LAP - 2; i++) {
      const s = i * path.step;
      if (side < 0 && OPENING.some(([a, b]) => s > a && s < b)) continue;
      if (side === TYRE_WALL.side && s > TYRE_WALL.from && s < TYRE_WALL.to) continue;
      if (![-1, 0, 1].some((k) => has[side].has(i + k))) bare.push(Math.round(s));
    }
    assert.equal(bare.length, 0, `${sideName(side)}側護牆沒有字樣：${bare.join('、')} 公尺`);
  }
  for (const [key, list] of Object.entries(spans)) { // 接成一段一段連續的字，每一段的頭尾都要在字與字的分隔上
    list.sort((a, b) => a[0] - b[0]);
    const run = [[...list[0]]];
    for (const q of list) q[0] <= run.at(-1)[1] + 0.003 ? (run.at(-1)[1] = Math.max(run.at(-1)[1], q[1])) : run.push([...q]);
    for (const u of run.flat()) { const v = u - Math.floor(u); assert.ok(CUTS.some((c) => Math.abs(v - c) < 0.012), `${key} 的字切到一半（第 ${u.toFixed(3)} 輪）`); }
  }
  assert.ok(!(layout.dressing.walls_blank || []).some((w) => w.to > A && !(w.side === TYRE_WALL.side && w.from >= TYRE_WALL.from && w.to <= TYRE_WALL.to)), '除了輪胎牆後面，這一段不能留素面');
});

const cottages = () => worldObjects((m) => /^cottage_/.test(kindOf(m))).map((o) => ({ o, l: locateIn(o.pos[0], o.pos[2], V0 - 10, 3000) }));
test('coast3_cottages_varied', () => {
  const all = cottages(), shapes = new Map();
  assert.ok(all.length >= 24, `漁村只有 ${all.length} 間小屋`);
  for (const { o } of all) if (!shapes.has(o.name)) {
    const m = glb.placed.find((q) => kindOf(q.mesh) === o.name).mesh, box = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
    for (const q of m.primitives) for (const p of glb.read(q.attributes.POSITION)) p.forEach((v, k) => { box[k] = Math.min(box[k], v); box[k + 3] = Math.max(box[k + 3], v); });
    shapes.set(o.name, [box[3] - box[0], box[4] - box[1], box[5] - box[2]]);
  }
  assert.ok(shapes.size >= 4, `小屋只有 ${shapes.size} 種造型`);
  const list = [...shapes];
  list.forEach(([a, p], i) => list.slice(i + 1).forEach(([b, q]) => assert.ok(Math.max(...p.map((v, k) => Math.abs(v - q[k]))) > 0.5, `${a} 跟 ${b} 大小一樣，要是不同造型，不能只換顏色`)));
  for (const side of [-1, 1]) {
    const row = all.filter((q) => q.l.side === side).sort((a, b) => a.l.s - b.l.s);
    assert.ok(row.length >= 10, `${sideName(side)}側只有 ${row.length} 間`);
    row.slice(1).forEach((q, i) => assert.notEqual(q.o.name, row[i].o.name, `${sideName(side)}側 ${row[i].l.s.toFixed(0)} 與 ${q.l.s.toFixed(0)} 公尺相鄰兩間同款`));
  }
  for (const { o, l } of all) { // 不浮空、不半埋：屋子四個角的地面
    const V = o.tris.flat(), low = Math.min(...V.map((p) => p[1])), foot = V.filter((p) => p[1] < low + 0.2), g = [0, 1, 2, 3].map((k) => foot.reduce((a, b) => ((k & 1 ? 1 : -1) * (b[0] - a[0]) + (k & 2 ? 1 : -1) * (b[2] - a[2]) > 0 ? b : a))).map((p) => low - groundAt(p[0], p[2]));
    assert.ok(Math.max(...g) <= 0.1 && Math.min(...g) >= -0.9, `${o.name}（${l.s.toFixed(0)} 公尺）四角離地 ${g.map((v) => v.toFixed(2))}`);
  }
});

test('coast3_new_things_seen_to_the_bottom', () => {
  const want = [...'abcde'].map((c) => `cottage_${c}`).concat('fishrack_a', 'boat_fish_a', 'boat_fish_b', 'shade_low_a', 'shade_low_b', 'nobori_rail_a'), poor = [];
  const solid = worldObjects((m) => !/^(Sea|Water|PitWater|Mountain|ContactShade|CoastFoam)/.test(m.name));
  for (const kind of want) {
    let best = 0;
    for (const o of solid.filter((q) => q.name === kind)) {
      const V = o.tris.flat(), low = kind.startsWith('boat') ? SEA : Math.min(...V.map((p) => p[1])), l = locateIn(o.pos[0], o.pos[2], 2160, LAP - 1);
      for (const back of kind.startsWith('boat') ? [40, 90, 140, 200] : [15, 30, 50]) { // 漁船停得遠，從更前面就看得到
        const s = l.s - back, { eye, f } = frameAt(s), pts = o.tris.filter((t) => dot(cross(sub(t[1], t[0]), sub(t[2], t[0])), sub(t[0], eye)) < 0).flat().filter((p, k) => p[1] >= low - 0.01 && p[1] < low + 0.6).filter((_, k, a) => k % Math.ceil(a.length / 30) === 0); // 朝鏡頭那一面最底下 60 公分
        if (pts.length < 4 || (o.pos[0] - eye[0]) * f[0] + (o.pos[2] - eye[2]) * f[1] < 5) continue;
        const D = Math.hypot(o.pos[0] - eye[0], o.pos[2] - eye[2]);
        const near = byBearing(solid.filter((q) => q !== o && (q.r > 60 || Math.hypot(q.pos[0] - eye[0], q.pos[2] - eye[2]) < D + q.r)).flatMap((q) => q.tris), eye);
        best = Math.max(best, pts.filter((p) => !near(p).some((t) => hit(eye, sub(p, eye), t) < 0.985)).length / pts.length);
        if (best >= 0.6) break;
      }
      if (best >= 0.6) break;
    }
    if (best < 0.6) poor.push(`${kind} 底部最多只看到 ${(best * 100).toFixed(0)}%`);
  }
  assert.equal(poor.length, 0, poor.join('、'));
});

test('coast3_beach_low_dressing', () => {
  const open = layout.dressing.rows.filter((r) => r.on === 'open' && r.from >= 2420), kinds = new Set(open.flatMap((r) => r.kind)), wb = Buffer.from(json('assets/coast_col.json').walls, 'base64'), bad = [];
  assert.ok(kinds.size >= 6, `沙灘上的佈置至少 6 種，現在 ${kinds.size}`);
  let n = 0;
  for (const o of worldObjects((m) => kinds.has(kindOf(m)))) {
    const l = locateIn(o.pos[0], o.pos[2], 2300, LAP - 1);
    if (l.s < 2430 || l.s > V0 || l.d > 40) continue;
    n++;
    const g = o.tris.flat().map((p) => p[1] - groundAt(p[0], p[2])), at = `${o.name}（${l.s.toFixed(0)} 公尺、離路 ${(l.d - l.hw).toFixed(0)}）`, here = o.pos[1] - groundAt(o.pos[0], o.pos[2]);
    if (Math.max(...g) > 1.05) bad.push(`${at}高出地面 ${Math.max(...g).toFixed(2)}`);
    if (Math.abs(here) > 0.15 || Math.abs(Math.min(...g)) > 0.15) bad.push(`${at}離地 ${here.toFixed(2)}、最低 ${Math.min(...g).toFixed(2)}`);
    for (let k = 0; k + 24 <= wb.length; k += 24) if (Math.hypot(wb.readFloatLE(k) - o.pos[0], wb.readFloatLE(k + 4) - o.pos[2]) < 0.6) { bad.push(`${at}有碰撞`); break; }
  }
  assert.ok(n >= 40, `沙灘上只有 ${n} 件`);
  assert.equal(bad.length, 0, bad.join('、'));
});

test('coast3_whole_track_budget', () => {
  for (const k of ['cottage_a', 'fishrack_a', 'boat_fish_a', 'arch_flags_a']) assert.ok(glb.placed.some((o) => kindOf(o.mesh) === k), `少了 ${k}`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}，上限 1,500,000`);
  assert.ok(glb.bytes <= 8_000_000, `coast.glb ${glb.bytes} bytes，上限 8,000,000`);
});

// ---- 海水不能蓋在路上（BUG-016）：第一個彎右側、終點前最後一個彎左側的路面往內傾，最低處比海面低
const newTrack = () => new Track(readTrackData(fileURLToPath(at('.')), 'coast'));
const LOW_BENDS = [{ from: 120, to: 240, side: 1 }, { from: 2900, to: 3000, side: -1 }]; // side：右 1、左 -1
const across = (tr, s, d) => { const p = tr.pointAt(s); return [p.x - p.tz * d, p.z + p.tx * d, p.y]; }; // 沿線 s、橫向 d（右正）
/** 從路中間往 side 那一側，走多遠碰到護牆（沒有護牆就看到 18 公尺） */
function wallDist(tr, s, side) {
  for (let d = 5; d < 18; d += 0.1) {
    const [x, z, y] = across(tr, s, d * side);
    let hitWall = false;
    tr.col.eachWallHit(x, z, y + 0.3, 0.1, () => { hitWall = true; });
    if (hitWall) return d;
  }
  return 18;
}

test('coast_road_surface_not_hazard', () => {
  const tr = newTrack(), bad = [], g = {};
  for (let s = 0; s < tr.length; s += 2) {
    const i = tr.pointAt(s).i, w = tr.hw[i] + tr.curb;
    if ([-2, -1, 0, 1, 2].some((k) => tr.gap[(i + k + tr.n) % tr.n])) continue; // 跳台缺口
    for (let d = -w; d <= w; d += 0.2) {
      const [x, z, y] = across(tr, s, d), q = tr.col.ground(x, z, y + 3, g);
      if (!q || q.surf === SURF.HAZARD) { bad.push(`${s} 公尺${sideName(d)}側 ${Math.abs(d).toFixed(1)}`); break; }
    }
  }
  assert.equal(bad.length, 0, `柏油或路緣被當成危險區 ${bad.length} 處：${bad.slice(0, 8).join('、')}`);
});

test('coast_low_bends_no_sea_over_road', () => {
  const tr = newTrack(), pos = [], kind = [];
  for (const o of worldObjects((m) => /^(Sea|Road|Curbs|Verge|Terrain)$/.test(m.name))) {
    for (const t of o.tris) { pos.push(...t.flat()); kind.push(o.name === 'Sea' ? SURF.HAZARD : SURF.ROAD); }
  }
  const b64 = (a) => Buffer.from(a.buffer).toString('base64');
  const seen = new Collision({ tris: b64(Float32Array.from(pos)), surf: b64(Uint8Array.from(kind)) }), bad = [], g = {};
  for (const { from, to, side } of LOW_BENDS) {
    for (let s = from; s <= to; s += 2) {
      const end = wallDist(tr, s, side);
      for (let d = 0; d < end; d += 0.25) {
        const [x, z, y] = across(tr, s, d * side), q = seen.ground(x, z, y + 3, g);
        assert.ok(q, `${s} 公尺 ${d} 公尺處沒有地面`);
        if (q.surf === SURF.HAZARD) { bad.push(`${s} 公尺${sideName(side)}側 ${d}`); break; }
      }
    }
  }
  assert.equal(bad.length, 0, `海水蓋在路面、路緣或路肩上 ${bad.length} 處：${bad.slice(0, 8).join('、')}`);
});

test('coast_low_bends_inside_line_no_respawn', () => {
  const tr = newTrack(), bad = [];
  for (const { from, to, side } of LOW_BENDS) for (const v of [8, 14]) for (const off of [-1, 0.5, 1.5]) { // off：離柏油邊多遠（路緣寬 1 公尺，1.5 已壓到路肩）
    const k = new Kart(tr), inp = { steer: 0, throttle: 0, braking: false, driftHeld: false, pressed: () => false };
    k.place(from, side * (tr.hw[tr.pointAt(from).i] + off));
    let t = 0;
    for (; k.lastS < to && t < 60; t += 1 / 120) {
      const s = k.lastS + 5, [x, z] = across(tr, s, side * (tr.hw[tr.pointAt(s).i] + off));
      const e = Math.atan2(x - k.x, z - k.z) - k.phi, turn = Math.atan2(Math.sin(e), Math.cos(e));
      inp.steer = turn > 0.02 ? -1 : turn < -0.02 ? 1 : 0;
      inp.throttle = k.spd < v ? 1 : 0;
      k.step(1 / 120, inp, true);
      if (k.events.some((q) => q.type === 'fall')) break;
      k.events.length = 0;
    }
    if (k.events.length) bad.push(`${v} m/s 離柏油邊 ${off} 公尺：${k.lastS.toFixed(0)} 公尺處被送回`);
    else assert.ok(k.lastS >= to, `${v} m/s 離柏油邊 ${off} 公尺：停在 ${k.lastS.toFixed(0)} 公尺，沒開完`);
  }
  assert.equal(bad.length, 0, `壓內側開過去被送回 ${bad.length} 次：${bad.join('、')}`);
});

test('coast_real_sea_still_hazard', () => {
  const tr = newTrack(), { tris: T, surf } = tr.col, sea = [], g = {};
  for (let t = 0; t < surf.length; t++) if (surf[t] === SURF.HAZARD && [1, 4, 7].every((k) => Math.abs(T[t * 9 + k] - SEA) < 1e-4)) sea.push(t);
  const xs = sea.flatMap((t) => [T[t * 9], T[t * 9 + 3], T[t * 9 + 6]]), zs = sea.flatMap((t) => [T[t * 9 + 2], T[t * 9 + 5], T[t * 9 + 8]]);
  const near = LOW_BENDS.flatMap(({ from, to }) => Array.from({ length: (to - from) / 5 + 1 }, (_, i) => across(tr, from + i * 5, 0)));
  let wet = 0;
  const dry = [];
  for (let x = Math.min(...xs) + 1; x < Math.max(...xs); x += 6) for (let z = Math.min(...zs) + 1; z < Math.max(...zs); z += 6) {
    if (near.some((p) => Math.hypot(p[0] - x, p[1] - z) < 45)) continue; // 兩個彎附近另外驗
    const q = tr.col.ground(x, z, SEA + 0.001, g);
    if (q?.surf === SURF.HAZARD) wet++; else dry.push([x, z]);
  }
  assert.ok(wet > 5000, `海面取樣只有 ${wet} 點`);
  assert.equal(dry.length, 0, `海面破洞 ${dry.length} 點：${dry.slice(0, 5).join(' / ')}`);
  for (let i = 0; i < tr.n; i++) { // 跳台缺口正中間
    if (!tr.gap[i] || !tr.gap[(i + 1) % tr.n] || !tr.gap[(i - 1 + tr.n) % tr.n]) continue;
    assert.equal(tr.col.ground(tr.x[i], tr.z[i], tr.y[i] + 3, g)?.surf, SURF.HAZARD, `缺口 ${(i * tr.step).toFixed(0)} 公尺處要會送回`);
  }
});

// ---- 最後一個彎右側的輪胎牆（US-040）：輪胎牆有碰撞、不能搬，後面的字只會露出「F COA」「GP」，那幾個詞改素面（Ken 2026-12-24 選 2A）
const WORDS = [['KOMUGI GP', 0.027, 0.343], ['斷崖海岸', 0.38, 0.64], ['CLIFF COAST', 0.679, 0.984]]; // 貼圖上每個詞（含兩旁船錨）的左右界
const SEPS = [0, 0.0065, 0.3628, 0.6558, 1]; // 詞與詞之間的分隔
/** 沿線 a～b 公尺 side 側護牆朝路的那一面：字樣面 text 與素面的 plain，每個三角形附沿線公尺數、貼圖座標、顏色 */
function wallFaces(a, b, side) {
  const text = [], plain = [];
  for (const nd of glb.g.nodes) {
    if (nd.mesh === undefined) continue;
    const mv = nd.translation || [0, 0, 0], k = nd.scale || [1, 1, 1];
    for (const q of glb.g.meshes[nd.mesh].primitives) {
      const name = glb.mat(q).name;
      if (!/^WallBanner/.test(name)) continue;
      const cap = /Cap/.test(name), V = glb.read(q.attributes.POSITION).map((p) => p.map((v, i) => v * k[i] + mv[i])), I = glb.read(q.indices).map((i) => i[0]);
      const U = cap ? null : glb.read(q.attributes.TEXCOORD_0), C = cap ? glb.read(q.attributes.COLOR_0) : null;
      for (let j = 0; j < I.length; j += 3) {
        const ids = [I[j], I[j + 1], I[j + 2]], p = ids.map((i) => V[i]), c = [0, 1, 2].map((i) => (p[0][i] + p[1][i] + p[2][i]) / 3), l = locateIn(c[0], c[2], a - 8, b + 8);
        if (l.side !== side || l.d > 20 || l.s <= a || l.s >= b || Math.abs(c[1] - P(Math.round(l.s / path.step))[1]) > 3) continue;
        const n = cross(sub(p[1], p[0]), sub(p[2], p[0])), { c: mid } = frameAt(l.s), len = Math.hypot(...n), ys = p.map((v) => v[1]);
        if (n[0] * (mid[0] - c[0]) + n[2] * (mid[2] - c[2]) <= 0.7 * len * Math.hypot(mid[0] - c[0], mid[2] - c[2])) continue; // 只要正對著路的面
        const s = p.map((v) => { const o = locateIn(v[0], v[2], a - 4, b + 4), g = frameAt(o.s); return o.s + (v[0] - g.c[0]) * g.f[0] + (v[2] - g.c[2]) * g.f[1]; });
        if (!cap) text.push({ p, n, s, u: ids.map((i) => U[i]) });
        else if (Math.max(...ys) - Math.min(...ys) > 0.5) { // 頂蓋、下緣都很矮，夠高的才是牆面
          const col = ids.map((i) => C[i].slice(0, 3).map(srgb)).reduce((x, y) => (lum(y) > lum(x) ? y : x)); // 上緣最亮的那個角
          if (Math.max(...col) > 150 || Math.max(...col) - Math.min(...col) > 40) plain.push({ p, n, s, col }); // 又暗又灰的是牆腳埋進地裡的那一截
        }
      }
    }
  }
  return { text, plain };
}
/** 從追車鏡頭（沿線 s 公尺）看牆面上的點 p（牆面朝 n）：畫面外、背面、被護牆擋住回 null；被輪胎牆擋住回 'tyre'；看得到回 'seen' */
function seeWall(s) {
  const { eye, f, r } = frameAt(s), close = (o) => o.r > 60 || Math.hypot(o.pos[0] - eye[0], o.pos[2] - eye[2]) < 160 + o.r;
  const tyre = byBearing(worldObjects((m) => /tire_wall/.test(m.name)).filter(close).flatMap((o) => o.tris), eye);
  const wall = byBearing(worldObjects((m) => m.primitives.some((q) => /^WallBanner/.test(glb.mat(q).name))).flatMap((o) => o.tris).filter((t) => Math.hypot(t[0][0] - eye[0], t[0][2] - eye[2]) < 160), eye);
  return (p, n) => {
    const v = sub(p, eye), z = v[0] * f[0] + v[2] * f[1], x = v[0] * r[0] + v[2] * r[1], len = Math.hypot(...v);
    if (z < 1 || Math.abs(x) > 1.15 * z || dot(n, v) >= 0 || len > 150) return null;
    if (wall(p).some((t) => hit(eye, v, t) < 1 - 0.05 / len)) return null;
    return tyre(p).some((t) => hit(eye, v, t) < 1) ? 'tyre' : 'seen';
  };
}
/** 三角形裡均勻的 21 點：[重心座標] */
const GRID = Array.from({ length: 6 }, (_, i) => Array.from({ length: 6 - i }, (_, j) => [1 - (i + j + 0.66) / 6, (i + 0.33) / 6, (j + 0.33) / 6])).flat();
const mix = (t, w) => t[0].map((_, k) => t[0][k] * w[0] + t[1][k] * w[1] + t[2][k] * w[2]);
/** 沿線 s 公尺往前看，被輪胎牆擋到的詞：[{word, from, to（沿線公尺）, hid（擋掉幾成）}] */
function tornWords(s, faces) {
  const see = seeWall(s), words = new Map();
  for (const t of faces.text) for (const w of GRID) {
    const [u, v] = mix(t.u, w), k = Math.floor(u), hitWord = WORDS.find(([, a, b]) => u - k > a && u - k < b);
    if (!hitWord || v < 0.15 || v > 0.75) continue; // 只看字，不看底下的海浪
    const at = mix(t.s.map((x) => [x]), w)[0], how = see(mix(t.p, w), t.n);
    if (!how) continue;
    const key = `${k}:${hitWord[0]}:${at > 2990}`, o = words.get(key) || words.set(key, { word: hitWord[0], from: at, to: at, all: 0, tyre: 0 }).get(key);
    o.all++; if (how === 'tyre') o.tyre++;
    o.from = Math.min(o.from, at); o.to = Math.max(o.to, at);
  }
  return [...words.values()].filter((o) => o.tyre).map((o) => ({ word: o.word, from: o.from, to: o.to, hid: o.tyre / o.all, n: o.all }));
}

const TYRE_BLANK = [2918.85, 2947.64]; // 最後一個彎右側改素面的範圍（輪胎牆在 2,919～2,944 公尺）
const EYES = [2880, 2890, 2900, 2910, 2920, 2930, 2940, 2950, 2960];

test('coast_last_bend_no_text_behind_tyres', () => {
  const tyres = worldObjects((m) => /tire_wall/.test(m.name)).filter((o) => { const l = locateIn(o.pos[0], o.pos[2], 2880, 2990); return l.side > 0 && l.d < 16; });
  assert.ok(tyres.length >= 5, `最後一個彎右側要有輪胎牆，只找到 ${tyres.length} 個`);
  const faces = wallFaces(2880, LAP - 2, 1), bad = [];
  assert.ok(faces.text.length > 150, `右側只找到 ${faces.text.length} 個字樣三角形`);
  for (const s of EYES) for (const w of tornWords(s, faces)) bad.push(`從 ${s} 公尺看 ${w.from.toFixed(0)}～${w.to.toFixed(0)} 公尺的「${w.word}」被擋 ${(w.hid * 100).toFixed(0)}%`);
  assert.equal(bad.length, 0, `被輪胎牆擋成殘字：${bad.join('、')}`);
});

test('coast_last_bend_blank_edges_on_separators', () => {
  const { text, plain } = wallFaces(2890, 2980, 1), runs = [];
  for (const [a, b] of text.map((t) => { const u = t.u.map(([x]) => x); return [Math.min(...u), Math.max(...u)]; }).sort((a, b) => a[0] - b[0])) {
    if (runs.length && a <= runs.at(-1)[1] + 0.003) runs.at(-1)[1] = Math.max(runs.at(-1)[1], b);
    else runs.push([a, b]);
  }
  assert.equal(runs.length, 2, `右側的字要剛好分成素面之前、之後兩段，現在 ${runs.length} 段`);
  for (const u of [runs[0][1], runs[1][0]]) assert.ok(SEPS.some((c) => Math.abs(u - Math.floor(u) - c) < 0.002), `素面的交界切到字（第 ${u.toFixed(4)} 輪）`);
  // 素面從頭到尾接得起來，深藍與米白相間
  const list = plain.map((t) => {
    const c = t.col;
    return { t, from: Math.min(...t.s), to: Math.max(...t.s), look: c[2] - c[0] > 60 ? '深藍' : c[0] > 225 && c[2] > 200 ? '米白' : `其他（${c.map((v) => v.toFixed(0))}）` };
  }).sort((a, b) => a.from - b.from);
  assert.ok(list.length, '找不到素面護牆');
  assert.deepEqual([...new Set(list.map((q) => q.look))].sort(), ['深藍', '米白'].sort(), '素面要是深藍配米白');
  let end = list[0].from;
  for (const q of list) { assert.ok(q.from < end + 0.3, `${end.toFixed(1)}～${q.from.toFixed(1)} 公尺沒有牆面`); end = Math.max(end, q.to); }
  assert.ok(Math.abs(list[0].from - TYRE_BLANK[0]) < 0.5 && Math.abs(end - TYRE_BLANK[1]) < 0.5, `素面在 ${list[0].from.toFixed(1)}～${end.toFixed(1)} 公尺`);
  // 只改真的被擋到的：素面頭尾各一個詞（約 4 公尺）的範圍裡，都有被輪胎牆擋到的地方
  const see = EYES.map(seeWall), covered = (a, b) => list.some(({ t }) => GRID.some((w) => { const s = mix(t.s.map((x) => [x]), w)[0]; return s > a && s < b && see.some((f) => f(mix(t.p, w), t.n) === 'tyre'); }));
  assert.ok(covered(TYRE_BLANK[0], TYRE_BLANK[0] + 4) && covered(TYRE_BLANK[1] - 4, TYRE_BLANK[1]), '素面留太長：頭或尾的那個詞沒有被輪胎牆擋到');
});

test('coast_last_bend_plain_wall_seen_from_shots', () => {
  // 對照圖的四個鏡位（2,900～2,930 公尺）：輪胎牆上方露出來的是素面護牆
  const { plain } = wallFaces(TYRE_BLANK[0], TYRE_BLANK[1], 1);
  for (const s of [2900, 2910, 2920, 2930]) {
    const see = seeWall(s), n = { tyre: 0, seen: 0 };
    for (const t of plain) for (const w of GRID) { const how = see(mix(t.p, w), t.n); if (how) n[how]++; }
    assert.ok(n.tyre > 20 && n.seen > 20, `從 ${s} 公尺看，素面護牆露出 ${n.seen} 點、被輪胎牆擋 ${n.tyre} 點`);
  }
});

// ---- 三連髮夾右側的三處輪胎牆（US-042）：做法跟最後一個彎一樣，被擋住的詞改素面（Ken 2026-12-24 選 1A）
const HAIRPIN_EYES = [[1630, 1820], [2000, 2110]].flatMap(([a, b]) => Array.from({ length: (b - a) / 10 + 1 }, (_, i) => a + i * 10));
const lookOf = (c) => (c[2] - c[0] > 60 ? '深藍' : c[0] > 225 && c[2] > 200 ? '米白' : `其他（${c.map((v) => v.toFixed(0))}）`);
/** 右側護牆在 from～to 公尺的素面，由前往後排：[{t, from, to, look}] */
const plainRun = (faces, from, to) => faces.plain.map((t) => ({ t, from: Math.min(...t.s), to: Math.max(...t.s), look: lookOf(t.col) })).filter((q) => q.to > from - 6 && q.from < to + 6).sort((a, b) => a.from - b.from);
/** 牆面實際長度：一塊牆面是兩個三角形，各量水平長度 */
const wallLength = (list) => list.reduce((sum, { t: { p } }) => sum + Math.max(...[0, 1, 2].map((i) => Math.hypot(p[i][0] - p[(i + 1) % 3][0], p[i][2] - p[(i + 1) % 3][2]))), 0) / 2;

test('coast_hairpin_no_text_behind_tyres', () => {
  const tyres = worldObjects((m) => /tire_wall/.test(m.name)).map((o) => locateIn(o.pos[0], o.pos[2], 1460, 2160)).filter((l) => l.side > 0 && l.d < 16);
  for (const [a, b] of HAIRPIN_BLANKS) assert.ok(tyres.filter((l) => l.s > a && l.s < b).length >= 4, `${a}～${b} 公尺右側要有輪胎牆`);
  const faces = wallFaces(1460, 2160, 1), bad = [];
  assert.ok(faces.text.length > 400, `右側只找到 ${faces.text.length} 個字樣三角形`);
  // 隔著山坡看到的對面髮夾：整個詞都被地形遮住的不算殘字
  const land = worldObjects((m) => m.name === 'Terrain').flatMap((o) => o.tris);
  assert.ok(land.length > 5000, '模型裡要找得到地形');
  for (const s of HAIRPIN_EYES) {
    const torn = tornWords(s, faces);
    if (!torn.length) continue;
    const { eye } = frameAt(s), see = seeWall(s), hill = byBearing(land.filter((t) => t.some((p) => Math.hypot(p[0] - eye[0], p[2] - eye[2]) < 170)), eye);
    for (const w of torn) {
      const open = faces.text.some((t) => GRID.some((g) => {
        const at = mix(t.s.map((x) => [x]), g)[0], p = mix(t.p, g);
        return at >= w.from && at <= w.to && see(p, t.n) && !hill(p).some((q) => hit(eye, sub(p, eye), q) < 0.99);
      }));
      if (open) bad.push(`從 ${s} 公尺看 ${w.from.toFixed(0)}～${w.to.toFixed(0)} 公尺的「${w.word}」被擋 ${(w.hid * 100).toFixed(0)}%`);
    }
  }
  assert.equal(bad.length, 0, `被輪胎牆擋成殘字：${bad.join('、')}`);
});

test('coast_hairpin_blank_edges_on_separators', () => {
  const faces = wallFaces(1460, 2160, 1), runs = [];
  for (const [a, b] of faces.text.map((t) => { const u = t.u.map(([x]) => x); return [Math.min(...u), Math.max(...u)]; }).sort((a, b) => a[0] - b[0])) {
    if (runs.length && a <= runs.at(-1)[1] + 0.003) runs.at(-1)[1] = Math.max(runs.at(-1)[1], b);
    else runs.push([a, b]);
  }
  assert.equal(runs.length, HAIRPIN_BLANKS.length + 1, `右側的字要剛好被三處素面分成四段，現在 ${runs.length} 段`);
  for (const u of runs.flat().slice(1, -1)) assert.ok(SEPS.some((c) => Math.abs(u - Math.floor(u) - c) < 0.002), `素面的交界切到字（第 ${u.toFixed(4)} 輪）`);
  const last = wallLength(plainRun(wallFaces(2890, 2980, 1), ...TYRE_BLANK)) / 7; // 最後一個彎每格實際多寬
  for (const [a, b] of HAIRPIN_BLANKS) {
    const list = plainRun(faces, a, b), tag = `${a}～${b} 公尺`;
    assert.ok(list.length, `${tag}找不到素面護牆`);
    let end = list[0].from;
    for (const q of list) { assert.ok(q.from < end + 0.6, `${end.toFixed(1)}～${q.from.toFixed(1)} 公尺沒有牆面`); end = Math.max(end, q.to); }
    assert.ok(Math.abs(list[0].from - a) < 0.8 && Math.abs(end - b) < 0.8, `${tag}的素面在 ${list[0].from.toFixed(1)}～${end.toFixed(1)} 公尺`);
    // 七格深藍、米白相間，兩頭深藍，每格跟最後一個彎差不多寬
    const panels = list.map((q) => ({ look: q.look, mid: (q.from + q.to) / 2 })).sort((x, y) => x.mid - y.mid).map((q) => q.look).filter((v, i, all) => v !== all[i - 1]);
    assert.deepEqual(panels, ['深藍', '米白', '深藍', '米白', '深藍', '米白', '深藍'], `${tag}的格子`);
    const wide = wallLength(list) / 7;
    assert.ok(Math.abs(wide / last - 1) < 0.1, `${tag}每格 ${wide.toFixed(2)} 公尺，最後一個彎是 ${last.toFixed(2)} 公尺`);
    // 只改真的被擋到的：頭尾各一個詞的範圍裡，都有被輪胎牆擋到的地方
    const see = HAIRPIN_EYES.filter((s) => s > a - 120 && s < b).map(seeWall);
    const covered = (from, to) => list.some(({ t }) => GRID.some((w) => { const s = mix(t.s.map((x) => [x]), w)[0]; return s > from && s < to && see.some((f) => f(mix(t.p, w), t.n) === 'tyre'); }));
    assert.ok(covered(a, a + 4) && covered(b - 4, b), `${tag}留太長：頭或尾的那個詞沒有被輪胎牆擋到`);
  }
});

test('coast_hairpin_plain_wall_seen_from_shots', () => {
  // 對照圖的六個鏡位：輪胎牆上方露出來的是素面護牆
  const faces = wallFaces(1460, 2160, 1);
  for (const [s, k] of [[1700, 0], [1740, 0], [1790, 1], [1810, 1], [2060, 2], [2090, 2]]) {
    const see = seeWall(s), n = { tyre: 0, seen: 0 }, [a, b] = HAIRPIN_BLANKS[k];
    for (const { t } of plainRun(faces, a, b)) for (const w of GRID) { const how = see(mix(t.p, w), t.n); if (how) n[how]++; }
    assert.ok(n.tyre > 20 && n.seen > 20, `從 ${s} 公尺看，${a}～${b} 公尺的素面露出 ${n.seen} 點、被輪胎牆擋 ${n.tyre} 點`);
  }
});

// ---- 畫面小修（BUG-018）：轉彎箭頭牌要有支柱與底座、矮望遠鏡要認得出來、矮石跟崖壁一樣有稜角與分層
test('coast_arrow_signs_on_post_and_base', () => {
  const bad = [], signs = worldObjects((m) => /arrow_sign_a/.test(m.name));
  assert.equal(signs.length, 44, '斷崖海岸的轉彎箭頭牌要剛好 44 塊');
  for (const o of signs) {
    const V = o.tris.flat(), [x, , z] = o.pos, ground = groundAt(x, z), l = locate(x, z), name = `${l.s.toFixed(0)} 公尺${sideName(l.side)}側`;
    const out = (p) => Math.hypot(p[0] - x, p[2] - z), panel = V.filter((p) => out(p) > 0.5), low = Math.min(...panel.map((p) => p[1])), high = Math.max(...V.map((p) => p[1]));
    if (low - ground < 0.8) { bad.push(`${name}牌面離地 ${(low - ground).toFixed(2)}`); continue; }
    // 牌面：3.3 × 2.2 公尺，箭頭尖端在半高、朝著路（彎的方向）
    const tip = panel.reduce((a, b) => (Math.abs(b[1] - low - 1.1) < 0.03 && out(b) > out(a) ? b : a), [x, 0, z]), far = Math.max(...panel.map(out)), [rx, , rz] = P(Math.round(l.s / path.step));
    if (Math.abs(high - low - 2.2) > 0.03 || Math.abs(far - Math.hypot(1.65, 0.33)) > 0.03 || Math.abs(out(tip) - far) > 0.03) bad.push(`${name}牌面大小變了：高 ${(high - low).toFixed(2)}、半寬 ${far.toFixed(2)}`);
    if (((tip[0] - x) * (rx - x) + (tip[2] - z) * (rz - z)) / out(tip) / Math.hypot(rx - x, rz - z) < 0.7) bad.push(`${name}箭頭方向反了`);
    // 底座：看得到、每一點都插進地裡；支柱從地面一路接到牌面
    const stand = o.tris.filter((t) => t.every((p) => out(p) < 0.5 && p[1] < low + 0.02)), base = stand.flat().filter((p) => out(p) > 0.3);
    if (!base.length || Math.max(...base.map((p) => p[1] - groundAt(p[0], p[2]))) < 0.1) bad.push(`${name}底座沒露出地面`);
    const foot = base.filter((p) => p[1] < ground);
    if (foot.length < 6 || foot.some((p) => p[1] > groundAt(p[0], p[2]))) bad.push(`${name}底座懸空`);
    let top = ground;
    for (const [a, b] of stand.map((t) => [Math.min(...t.map((p) => p[1])), Math.max(...t.map((p) => p[1]))]).sort((a, b) => a[0] - b[0])) if (a <= top + 0.02) top = Math.max(top, b);
    if (low - top > 0.02) bad.push(`${name}支柱只到 ${(top - ground).toFixed(2)}，沒接到牌面`);
  }
  assert.equal(bad.length, 0, `arrow sign has no post：${bad.join('、')}`);
});

test('coast_low_scope_tripod_and_eyepiece', () => {
  const tris = colored('coast_scope_low_a'), V = tris.flat(), H = Math.max(...V.map((p) => p[1])) - Math.min(...V.map((p) => p[1]));
  assert.ok(H <= 0.9, `總高 ${H.toFixed(2)}，上限 0.9`);
  // 離地 14 公分切一刀：剛好三隻腳，彼此隔開
  const cut = tris.flatMap((t) => [0, 1, 2].flatMap((i) => { const a = t[i], b = t[(i + 1) % 3], k = (0.14 - a[1]) / (b[1] - a[1]); return k >= 0 && k <= 1 ? [Math.atan2(a[2] + (b[2] - a[2]) * k, a[0] + (b[0] - a[0]) * k)] : []; })).sort((a, b) => a - b);
  const legs = cut.filter((a, i) => (i ? a - cut[i - 1] : a + 2 * Math.PI - cut[cut.length - 1]) > 0.8).length;
  assert.equal(legs, 3, `scope has no tripod：離地 14 公分處有 ${legs} 隻腳`);
  // 鏡筒沿 X：鏡口高、目鏡低，而且目鏡明顯比較細
  const L = Math.min(...V.map((p) => p[0])), R = Math.max(...V.map((p) => p[0])), up = V.filter((p) => p[1] > 0.2); // 0.2 以上才是鏡筒，不算腳
  const ends = [up.filter((p) => p[0] < Math.min(...up.map((q) => q[0])) + 0.1), up.filter((p) => p[0] > Math.max(...up.map((q) => q[0])) - 0.1)].map((e) => ({ y: avg(e)[1], r: Math.max(...e.map((p) => Math.abs(p[2]))) })).sort((a, b) => a.y - b.y);
  assert.ok(R - L > 1.2 && ends[1].y - ends[0].y > 0.3, `鏡筒要斜斜朝天，兩端只差 ${(ends[1].y - ends[0].y).toFixed(2)}`);
  assert.ok(ends[1].r > ends[0].r * 1.4, `目鏡（半徑 ${ends[0].r.toFixed(2)}）要比鏡口（${ends[1].r.toFixed(2)}）細`);
});

test('coast_low_rocks_angular_strata', () => {
  const strata = readFileSync(at('tools/blender/island_kit.py'), 'utf8').match(/^STRATA = \((.*)\)/m)[1].match(/#[0-9a-f]{6}/g).map(hexLin), hue = (c) => c.map((v) => v / Math.max(...c)); // 崖壁的顏色；只比色相，明暗是烘上去的
  for (const name of ['coast_rocks_low_a', 'coast_rocks_low_b']) {
    const m = glb.g.meshes.find((q) => q.name === name), [q] = m.primitives, k = glb.g.nodes.find((n) => n.mesh === glb.g.meshes.indexOf(m)).scale || [1, 1, 1];
    const V = glb.read(q.attributes.POSITION).map((p) => p.map((v, i) => v * k[i])), NV = glb.read(q.attributes.NORMAL), C = glb.read(q.attributes.COLOR_0), I = glb.read(q.indices).map((i) => i[0]);
    const ys = V.map((p) => p[1]), H = Math.max(...ys) - Math.min(...ys), ledges = [];
    let area = 0, sharp = 0, match = 0;
    for (let i = 0; i < I.length; i += 3) {
      const t = [I[i], I[i + 1], I[i + 2]], n = cross(sub(V[t[1]], V[t[0]]), sub(V[t[2]], V[t[0]])), a = Math.hypot(...n), c = avg(t.map((j) => C[j]));
      if (c[1] > c[0] || a < 1e-6) continue; // 石縫裡的草
      area += a;
      if (t.every((j) => dot(NV[j], n) / a / Math.hypot(...NV[j]) > Math.cos(8 * Math.PI / 180))) sharp += a; // 每個面是平的，邊才有稜角
      if (strata.some((s) => Math.max(...hue(s).map((v, j) => Math.abs(v - hue(c)[j]))) < 0.05)) match += a;
      if (n[1] / a > 0.85) ledges.push(avg(t.map((j) => V[j]))[1]);
    }
    assert.ok(H <= 0.9, `${name} 高 ${H.toFixed(2)}，上限 0.9`);
    assert.ok(sharp > area * 0.9, `rocks too smooth：${name} 只有 ${(sharp / area * 100).toFixed(0)}% 的面有稜角`);
    assert.ok(match > area * 0.95, `${name} 只有 ${(match / area * 100).toFixed(0)}% 是崖壁的顏色`);
    const steps = ledges.sort((a, b) => a - b).filter((y, i, l) => !i || y - l[i - 1] > 0.04).length;
    assert.ok(steps >= 3, `${name} 只有 ${steps} 層平台`);
  }
});
