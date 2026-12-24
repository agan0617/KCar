// 斷崖海岸新場景第 1 項（US-036）：遠山、懸崖與海、起點到第一個彎的護牆與佈置、海上的大鯨魚。直接讀 GLB 的內容與 layout 量。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { THEMES } from '../js/themes.js';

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
  assert.ok(glb.total <= 1_350_000, `總面數 ${glb.total}，上限 1,350,000`);
  assert.ok(glb.bytes <= 8_000_000, `coast.glb ${glb.bytes} bytes，上限 8,000,000`);
});
