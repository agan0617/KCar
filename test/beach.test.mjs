// 椰林海灘新場景（US-019）：遠山、椰子樹、起點到第一個彎的護牆與佈置。直接讀 GLB 的內容與 layout 量。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { THEMES } from '../js/themes.js';
import { readPixels } from './sky_pixels.mjs';

const at = (p) => new URL(`../${p}`, import.meta.url);
const json = (p) => JSON.parse(readFileSync(at(p), 'utf8'));
const FIRST_TURN_END = 320; // 第一個彎出彎的沿線距離（公尺）；護牆只到 206 公尺，之後是開放沙灘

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
const glb = loadGlb('assets/beach.glb');
const path = json('assets/beach_path.json');
const layout = json('tools/blender/beach_layout.json');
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

/** 車開得到的地面高度（碰撞用的三角形） */
const groundTris = new Float32Array(new Uint8Array(Buffer.from(json('assets/beach_col.json').tris, 'base64')).buffer);
function groundAt(x, z) {
  let y = -Infinity;
  for (let i = 0; i < groundTris.length; i += 9) {
    const [ax, ay, az, bx, by, bz, cx, cy, cz] = groundTris.subarray(i, i + 9), d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
    if (Math.abs(d) < 1e-9) continue;
    const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
    if (u >= -1e-6 && v >= -1e-6 && u + v <= 1 + 1e-6) y = Math.max(y, u * ay + v * by + (1 - u - v) * cy);
  }
  return y;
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
  const th = THEMES.beach, t = Math.min(1, Math.max(0, (dist - th.fog[0]) / (th.fog[1] - th.fog[0])));
  const f = t * t * (3 - 2 * t) * (th.mountainFog ?? 1), h = hexLin(th.horizon);
  return c.map((v, i) => v + (h[i] - v) * f);
}

test('beach_mountains_wide_and_round', () => {
  const ms = placedMountains();
  assert.ok(ms.length >= 12, `外圍的遠山至少 12 座、一座一個物件，現在 ${ms.length}`);
  for (const o of ms) {
    assert.ok(o.tri.length >= 200, `${o.name} 只有 ${o.tri.length} 個三角形`);
    for (const [axis, label] of [[0, '長邊'], [2, '短邊']]) {
      const { w, H } = halfWidth(o, axis);
      assert.ok(w >= 1.5 * H, `${o.name} 從${label}看太尖：高 ${H.toFixed(0)}、半高處寬 ${w.toFixed(0)}（${(w / H).toFixed(2)} 倍）`);
    }
  }
});

test('beach_mountains_color_and_layers', () => {
  const ms = placedMountains().sort((a, b) => a.dist - b.dist), h = hexLin(THEMES.beach.horizon).map(srgb);
  assert.ok(ms.length >= 12, `外圍的遠山至少 12 座，現在 ${ms.length}`);
  for (const o of ms) {
    const ys = o.pos.map((p) => p[1]), y0 = Math.min(...ys), H = Math.max(...ys) - y0;
    const c = fogged(avg(o.col.filter((_, i) => ys[i] > y0 + 0.35 * H && ys[i] < y0 + 0.65 * H)), o.dist).map(srgb);
    const d = Math.hypot(...c.map((v, i) => v - h[i]));
    assert.ok(d >= 40, `${o.name} 山腰 ${c.map((v) => v.toFixed(0))} 跟地平線 ${h.map((v) => v.toFixed(0))} 只差 ${d.toFixed(0)}`);
  }
  const gaps = ms.slice(1).map((o, i) => o.dist - ms[i].dist), cut = gaps.indexOf(Math.max(...gaps)) + 1;
  assert.ok(gaps[cut - 1] >= 100, `前後兩層離中心的距離要拉開，現在最大間隔 ${gaps[cut - 1].toFixed(0)} 公尺`);
  const layers = [ms.slice(0, cut), ms.slice(cut)];
  for (const l of layers) assert.ok(l.length >= 5, `每層至少 5 座，現在 ${layers.map((q) => q.length)}`);
  const [near, back] = layers.map((l) => lum(avg(l.map((o) => fogged(avg(o.col), o.dist)))));
  assert.ok(near < back, `前層亮度 ${near.toFixed(3)} 要比後層 ${back.toFixed(3)} 低`);
});

test('beach_palms_smooth_and_shaded', () => {
  const ms = [...new Set(glb.placed.map((o) => o.mesh))].filter((m) => /^beach_palm_/.test(m.name));
  assert.ok(ms.length >= 3, `椰子樹至少 3 種造型，現在 ${ms.length}`);
  const shapes = new Set();
  for (const m of ms) {
    let same = 0, shared = 0, curved = 0, faces = 0;
    const L = [], ys = [];
    for (const q of m.primitives) {
      assert.ok(q.attributes.COLOR_0 !== undefined, `${m.name} 沒有烘明暗（頂點色）`);
      const V = glb.read(q.attributes.POSITION), Nm = glb.read(q.attributes.NORMAL), idx = glb.read(q.indices).map((c) => c[0]), seen = new Map();
      const dot = (a, b) => a.reduce((s, c, j) => s + c * b[j], 0);
      V.forEach((p, i) => { // 同一個位置的法線要一致；平面著色每個面各自一個方向
        const k = p.map((c) => c.toFixed(3)).join();
        if (!seen.has(k)) return seen.set(k, Nm[i]);
        shared++;
        if (dot(Nm[i], seen.get(k)) > 0.98) same++;
      });
      for (let i = 0; i < idx.length; i += 3) { // 平滑的曲面，一個三角形三個角的法線會不同
        faces++;
        const [a, b, c] = idx.slice(i, i + 3).map((j) => Nm[j]);
        if (Math.min(dot(a, b), dot(b, c), dot(a, c)) < 0.999) curved++;
      }
      L.push(...glb.read(q.attributes.COLOR_0).map(lum));
      ys.push(...V.map((p) => p[1]));
    }
    assert.ok(shared === 0 || same / shared > 0.95, `${m.name} 不是平滑法線（${same}/${shared}）`);
    assert.ok(curved / faces > 0.6, `${m.name} 多半是平面著色（${curved}/${faces}）`);
    L.sort((a, b) => a - b);
    const lo = L[Math.floor(L.length * 0.1)], hi = L[Math.floor(L.length * 0.9)];
    assert.ok(hi / lo > 1.5, `${m.name} 的明暗差太少（${lo.toFixed(2)}～${hi.toFixed(2)}）`);
    shapes.add(`${glb.tris(m)}:${(Math.max(...ys) - Math.min(...ys)).toFixed(1)}`);
  }
  assert.ok(shapes.size >= 3, `至少 3 種不同的造型，現在 ${shapes.size}`);
});

test('beach_first_section_wall_and_dressing', () => {
  // 路邊：layout 指定的佈置，模型裡真的有擺，左右每 20 公尺至少一件
  const kinds = new Set((layout.dressing?.rows || []).flatMap((r) => r.kind)), cells = new Set();
  assert.ok(kinds.size >= 10, `佈置至少 10 種，現在 ${kinds.size}`);
  for (const o of glb.placed) {
    if (!kinds.has(o.mesh.name.replace(/^beach_/, '')) || /^beach_palm_/.test(o.mesh.name)) continue; // 樹不算佈置
    const l = locate(o.pos[0], o.pos[2]);
    if (l.s >= 0 && l.s < FIRST_TURN_END && l.d - l.hw <= 25) cells.add(`${l.side}:${Math.floor(l.s / 20)}`);
  }
  for (const side of [-1, 1]) {
    for (let k = 0; k * 20 < FIRST_TURN_END; k++) assert.ok(cells.has(`${side}:${k}`), `${sideName(side)}側 ${k * 20}～${k * 20 + 20} 公尺沒有佈置物`);
  }
  // 開放沙灘（車開得到）上的東西要矮，而且坐在沙面上，不能埋進去也不能浮著
  const open = new Set(layout.dressing.rows.filter((r) => r.on === 'open').flatMap((r) => r.kind));
  const on = glb.placed.filter((o) => open.has(o.mesh.name.replace(/^beach_/, '')));
  assert.ok(on.length >= 20, `開放沙灘上只有 ${on.length} 件`);
  for (const o of on) {
    const top = Math.max(...o.mesh.primitives.flatMap((q) => glb.read(q.attributes.POSITION).map((p) => p[1]))) * o.scale[1];
    assert.ok(top <= 0.95, `${o.mesh.name} 高 ${top.toFixed(2)} 公尺，擋得到車的視線`);
    const dy = o.pos[1] - groundAt(o.pos[0], o.pos[2]);
    assert.ok(Math.abs(dy) < 0.15, `${o.mesh.name}（${o.pos.map((v) => v.toFixed(0))}）離沙面 ${dy.toFixed(2)} 公尺`);
  }
  // 護牆：有護牆的那一段（0～206 公尺）內側是有字樣的貼圖，而且有厚度
  const hits = { '-1': new Set(), 1: new Set() }, across = [];
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name)) continue;
      const V = glb.read(q.attributes.POSITION);
      if (/Cap/.test(m.name)) {
        for (const p of V) if (p[0] > 480 && p[0] < 560 && Math.abs(p[2]) < 40) across.push(Math.abs(p[2] - P(Math.round((600 - p[0]) / path.step))[2]));
        continue;
      }
      const tex = m.pbrMetallicRoughness.baseColorTexture;
      assert.ok(tex, '護牆字樣的材質要有貼圖');
      assert.match(glb.g.images[glb.g.textures[tex.index].source].name, /beach_wall/, '字樣要用海灘自己的');
      const uv = glb.read(q.attributes.TEXCOORD_0).map((t) => t[0]);
      assert.ok(Math.max(...uv) - Math.min(...uv) > 5, '字樣要沿著護牆重複，不是整面拉伸');
      for (const p of V) {
        const l = locate(p[0], p[2]);
        if (l.s >= 0 && l.s < 200) hits[l.side].add(Math.floor(l.s / 10));
      }
    }
  }
  for (const side of [-1, 1]) assert.equal(hits[side].size, 20, `${sideName(side)}側護牆 0～200 公尺只有 ${hits[side].size * 10} 公尺有字樣`);
  assert.ok(Math.max(...across) - Math.min(...across) >= 0.6, '護牆要有厚度');
});

test('beach_landmark_within_budget', () => {
  // 大地標放進去之後，仍在檔案大小與規格 12.1 的面數預算內
  const o = glb.placed.find((q) => q.mesh.name === 'beach_octopus_a');
  assert.ok(o, '要有大章魚地標');
  const ys = o.mesh.primitives.flatMap((q) => glb.read(q.attributes.POSITION).map((p) => p[1]));
  assert.ok((Math.max(...ys) - Math.min(...ys)) * o.scale[1] >= 30, '地標要夠大，遠遠就看得到');
  assert.ok(glb.bytes <= 8_000_000, `beach.glb ${glb.bytes} bytes，上限 8,000,000`);
  assert.ok(glb.total <= 1_500_000, `總面數 ${glb.total}，上限 1,500,000`);
});

/** 護牆貼圖橘色區塊裡，跟底色不同的每一塊連在一起的圖形（貼著範圍邊緣的是分隔斜紋，不算） */
function coralShapes({ w, d }) {
  const X0 = 1440, X1 = w - 1, Y0 = 10, Y1 = 104; // 上面是黃邊、下面是海浪
  const px = (x, y) => d.subarray((y * w + x) * 3, (y * w + x) * 3 + 3);
  const ink = (x, y) => { const c = px(x, y); return Math.hypot(c[0] - 255, c[1] - 107, c[2] - 74) > 60; };
  const seen = new Set(), out = [];
  for (let y = Y0; y <= Y1; y++) for (let x = X0; x <= X1; x++) {
    if (seen.has(y * w + x) || !ink(x, y)) continue;
    const o = { x0: x, x1: x, y0: y, y1: y, n: 0, yellow: [] }, todo = [[x, y]];
    seen.add(y * w + x);
    while (todo.length) {
      const [a, b] = todo.pop(), c = px(a, b);
      o.n++;
      o.x0 = Math.min(o.x0, a); o.x1 = Math.max(o.x1, a); o.y0 = Math.min(o.y0, b); o.y1 = Math.max(o.y1, b);
      if (Math.hypot(c[0] - 255, c[1] - 201, c[2] - 51) < 30) o.yellow.push(a);
      for (const [e, f] of [[a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]]) {
        if (e < X0 || e > X1 || f < Y0 || f > Y1 || seen.has(f * w + e) || !ink(e, f)) continue;
        seen.add(f * w + e);
        todo.push([e, f]);
      }
    }
    out.push(o);
  }
  const edge = (o) => o.x0 === X0 || o.x1 === X1 || o.y0 === Y0 || o.y1 === Y1;
  return out.filter((o) => !edge(o) && o.n >= 8);
}

test('beach_wall_sun_clear_of_splash', () => {
  const file = at('assets_src/tex/beach_wall.png');
  const b = readFileSync(at('assets/beach.glb')), img = glb.g.images.find((i) => i.name === 'beach_wall'), v = glb.g.bufferViews[img.bufferView];
  const o = 28 + b.readUInt32LE(12) + (v.byteOffset || 0);
  assert.ok(b.subarray(o, o + v.byteLength).equals(readFileSync(file)), 'beach.glb 裡的護牆字樣不是現在這張 beach_wall.png，要重產賽道');
  const shapes = coralShapes(readPixels([fileURLToPath(file)])[0]);
  const ys = shapes.flatMap((s) => s.yellow);
  assert.ok(ys.length > 100, '橘色區塊裡要有完整的太陽（黃色光芒不能碰到分隔斜紋）');
  const sun = [Math.min(...ys), Math.max(...ys)];
  const letters = shapes.filter((s) => s.x1 > sun[1] + 1); // 太陽的圓心在光芒範圍內
  const left = Math.min(...letters.map((s) => s.x0));
  assert.ok(left - sun[1] >= 8, `sun overlaps SPLASH：太陽到 x=${sun[1]}，字從 x=${left} 開始，中間至少要隔 8 像素`);
  assert.equal(letters.length, 8, 'S、P、L、A、S、H 六個字母加驚嘆號兩塊，每塊都要獨立、完整，不能碰到兩側的分隔斜紋');
});

// ---- 護牆字樣前面不能有木圍欄（BUG-006）
test('beach_fence_not_over_wall_text', () => {
  const sub = (a, b) => a.map((v, k) => v - b[k]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  /** 從 o 沿 d 射出，碰到三角形的位置（d 的倍數）；沒碰到回 Infinity */
  const hit = (o, d, t) => {
    const e = sub(t[1], t[0]), f = sub(t[2], t[0]), h = cross(d, f), a = dot(e, h);
    if (Math.abs(a) < 1e-9) return Infinity;
    const s = sub(o, t[0]), u = dot(s, h) / a, q = cross(s, e), v = dot(d, q) / a, r = dot(f, q) / a;
    return u < 0 || v < 0 || u + v > 1 || r <= 0 ? Infinity : r;
  };
  const wood = [], wall = [], text = [];
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const name = glb.mat(q).name;
      if (!/^(Fence|WallBanner)/.test(name)) continue;
      const V = glb.read(q.attributes.POSITION).map((p) => p.map((v, k) => v * o.scale[k] + o.pos[k])), I = glb.read(q.indices).map((i) => i[0]);
      for (let i = 0; i < I.length; i += 3) {
        const t = [V[I[i]], V[I[i + 1]], V[I[i + 2]]];
        (name === 'Fence' ? wood : wall).push(t);
        if (!/^(Fence|WallBannerCap)/.test(name)) text.push(t);
      }
    }
  }
  assert.ok(wood.length > 1000 && text.length > 100, '模型裡要找得到木圍欄與護牆字樣');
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
  // 沿整圈每 8 公尺站在路中間、追車鏡頭的高度往前看 60 公尺：看得到的字不能被木圍欄蓋住（貼在同一面上也算蓋住）
  const REACH = 60, blocked = new Map();
  let seen = 0;
  for (let i = 0; i < N; i += 4) {
    const c = P(i), fwd = sub(P(i + 1), c), eye = [c[0], c[1] + 2.4, c[2]];
    const near = (list) => list.filter((t) => Math.hypot(t[0][0] - c[0], t[0][2] - c[2]) < REACH + 12);
    const wood1 = near(wood), wall1 = near(wall);
    for (const { p, n } of spots) {
      const d = sub(p, eye), len = Math.hypot(...d);
      if (len > REACH || dot(d, fwd) <= 0 || dot(n, d) >= 0) continue;
      seen++;
      if (!wood1.some((t) => hit(eye, d, t) < 1 + 0.05 / len)) continue;
      if (wall1.some((t) => hit(eye, d, t) < 1 - 0.05 / len)) continue; // 本來就被護牆自己遮住
      const l = locate(p[0], p[2]), key = `${sideName(l.side)}側 ${Math.round(l.s)} 公尺`;
      blocked.set(key, (blocked.get(key) || 0) + 1);
    }
  }
  assert.ok(seen > 1000, `整圈只看到 ${seen} 點字樣`);
  assert.equal(blocked.size, 0, `fence covers wall text：${[...blocked].map(([k, v]) => `${k}（${v} 點）`).join('、')}`);
});

// ---- 遠山山腳：沙灘與草地的交界是清楚、圓潤的色塊邊（BUG-007）
test('beach_foothill_edge_crisp', () => {
  const sand = (c) => c[0] > c[1]; // 沙色紅多於綠，草地相反
  const ms = placedMountains().filter((o) => o.col.some(sand));
  assert.ok(ms.length >= 5, `前層的海島山腳要有沙灘，現在 ${ms.length} 座`);
  const key = (p) => p.map((v) => v.toFixed(2)).join();
  for (const o of ms) {
    // 過渡寬度：同一個三角形裡有沙色也有草綠，顏色就會從這一角漸層到那一角
    let wide = 0;
    const side = [new Map(), new Map()]; // 沙灘、草地各自的三角形邊
    for (const t of o.tri) {
      t.forEach((a, k) => {
        const b = t[(k + 1) % 3], pa = o.pos[a], pb = o.pos[b];
        if (sand(o.col[a]) !== sand(o.col[b])) wide = Math.max(wide, Math.hypot(...pa.map((v, i) => v - pb[i])));
        else side[sand(o.col[a]) ? 0 : 1].set([key(pa), key(pb)].sort().join('|'), [pa, pb]);
      });
    }
    assert.ok(wide <= 3, `foothill edge too blurry：${o.name} 沙灘到草地的過渡寬 ${wide.toFixed(1)} 公尺，上限 3 公尺`);
    // 交界線：兩邊共用的邊。要連得起來，而且從上面看轉折平緩，不是鋸齒
    const next = new Map();
    let len = 0;
    for (const [k, [a, b]] of side[0]) {
      if (!side[1].has(k)) continue;
      len += Math.hypot(a[0] - b[0], a[2] - b[2]);
      for (const [p, q] of [[a, b], [b, a]]) next.set(key(p), [...(next.get(key(p)) || []), [q[0] - p[0], q[2] - p[2]]]);
    }
    assert.ok(len >= 500, `${o.name} 沙灘與草地的交界線只有 ${len.toFixed(0)} 公尺`);
    const turns = [...next.values()].filter((v) => v.length === 2).map(([a, b]) => 180 - Math.acos(Math.max(-1, Math.min(1, (a[0] * b[0] + a[1] * b[1]) / Math.hypot(...a) / Math.hypot(...b)))) * 180 / Math.PI);
    const sharp = turns.filter((v) => v > 40).length;
    assert.ok(sharp <= turns.length * 0.05, `${o.name} 的交界線有 ${sharp}/${turns.length} 個轉折超過 40 度，看起來是鋸齒`);
  }
});

// ---- 畫面小修（BUG-010）
const vertsOf = (o, re = /./) => o.mesh.primitives.filter((q) => re.test(glb.mat(q).name)).flatMap((q) => glb.read(q.attributes.POSITION).map((p) => p.map((v, k) => v * o.scale[k] + o.pos[k])));

test('beach_roadside_dressed_after_420', () => {
  // 420 公尺之後到終點：左右兩側路邊 25 公尺內，每 40 公尺至少一件佈置物（樹、石頭與撒出來的草不算）
  const kinds = new Set(layout.dressing.rows.flatMap((r) => r.kind).filter((k) => !/^palm_/.test(k))), cells = new Set(), starts = [];
  for (let a = 420; a + 40 < path.length; a += 40) starts.push(a);
  starts.push(path.length - 40); // 最後一格貼著終點線
  for (const o of glb.placed) {
    if (!kinds.has(o.mesh.name.replace(/^beach_/, ''))) continue;
    const l = locate(o.pos[0], o.pos[2]), s = (l.s + path.length) % path.length;
    if (l.d - l.hw <= 25) starts.forEach((a) => s >= a && s < a + 40 && cells.add(`${l.side}:${a}`));
  }
  const empty = [];
  for (const side of [-1, 1]) {
    for (const a of starts) if (!cells.has(`${side}:${a}`)) empty.push(`${sideName(side)}側 ${Math.round(a)}`);
  }
  assert.equal(empty.length, 0, `roadside empty after 420 m：${empty.join('、')}（每格 40 公尺）沒有佈置物`);
});

test('beach_wall_end_joins_fence', () => {
  // 護牆末端接木圍欄的地方：有收邊柱蓋住接縫，圍欄跟牆頭一樣高、上緣同一個顏色
  const wall = glb.placed.flatMap((o) => vertsOf(o, /^WallBannerCap$/)), posts = glb.placed.filter((o) => o.mesh.name === 'beach_wallpost_a');
  const board = glb.placed.filter((o) => /^Fence/.test(o.mesh.name) && !/^FencePost/.test(o.mesh.name)).flatMap((o) => vertsOf(o, /^Fence$/));
  const cap = layout.dressing.walls[0].cap, joints = [];
  assert.ok(board.length > 1000, '模型裡要找得到木圍欄');
  assert.equal(layout.dressing.fence?.rail, cap, 'fence joint：圍欄上緣要跟護牆蓋子同色');
  for (const p of board) {
    const near = wall.filter((w) => Math.hypot(w[0] - p[0], w[2] - p[2]) < 1.5);
    if (near.length && !joints.some((j) => Math.hypot(j.p[0] - p[0], j.p[2] - p[2]) < 4)) joints.push({ p, wallTop: Math.max(...near.map((w) => w[1])) });
  }
  assert.ok(joints.length >= 2, `護牆接木圍欄的地方至少起點兩側，只找到 ${joints.length} 處`);
  for (const { p, wallTop } of joints) {
    const l = locate(p[0], p[2]), at_ = `${sideName(l.side)}側 ${Math.round(l.s)} 公尺`;
    const d = Math.min(...posts.map((o) => Math.hypot(o.pos[0] - p[0], o.pos[2] - p[2])));
    assert.ok(d <= 1.5, `fence joint：${at_} 沒有收邊柱，最近的在 ${d.toFixed(1)} 公尺外`);
    const top = Math.max(...board.filter((b) => Math.hypot(b[0] - p[0], b[2] - p[2]) < 1.5).map((b) => b[1]));
    assert.ok(Math.abs(top - wallTop) <= 0.25, `fence joint：${at_} 圍欄比牆頭低 ${(wallTop - top).toFixed(2)} 公尺`);
  }
});

test('beach_arch_themed_same_opening', () => {
  // 跨路拱門：海灘自己的造型與顏色，開口的寬高跟原本的（common 的 arch_a：半寬 8.0、下緣 8.61）一樣
  const arches = glb.placed.filter((o) => /_arch_a$/.test(o.mesh.name));
  assert.equal(arches.length, 2, '兩座跨路拱門');
  for (const o of arches) {
    assert.equal(o.mesh.name, 'beach_arch_a', 'plain arch：拱門還是共用的素面灰白造型');
    const V = o.mesh.primitives.flatMap((q) => glb.read(q.attributes.POSITION));
    const inner = Math.min(...V.filter((p) => p[1] < 8).map((p) => Math.abs(p[0])));
    const under = Math.min(...V.filter((p) => Math.abs(p[0]) < 7.9).map((p) => p[1]));
    assert.ok(Math.abs(inner - 8) <= 0.1, `開口半寬 ${inner.toFixed(2)}，要是 8.0`);
    assert.ok(Math.abs(under - 8.61) <= 0.05, `開口高 ${under.toFixed(2)}，要是 8.61`);
    const hues = new Set(o.mesh.primitives.filter((q) => q.attributes.COLOR_0 !== undefined).flatMap((q) => glb.read(q.attributes.COLOR_0))
      .filter((c) => Math.max(...c.slice(0, 3)) - Math.min(...c.slice(0, 3)) > 0.25).map((c) => (c[0] > c[2] ? (c[1] > c[0] * 0.45 ? '黃' : '橘') : '藍綠')));
    assert.ok(hues.size >= 3, `拱門要有海灘的橘、黃、藍綠，現在只有 ${[...hues].join('、') || '灰白'}`);
  }
});

test('beach_wall_flowers_clear_of_stripes', () => {
  // 護牆貼圖白色區塊（椰林海灘）：兩朵花各自獨立，跟斜紋、字至少隔 8 像素
  const { w, d } = readPixels([fileURLToPath(at('assets_src/tex/beach_wall.png'))])[0];
  const near = (x, y, c, t) => Math.hypot(d[(y * w + x) * 3] - c[0], d[(y * w + x) * 3 + 1] - c[1], d[(y * w + x) * 3 + 2] - c[2]) < t;
  const PINK = [255, 127, 165], TOL = 24, WHITE = [241, 234, 216], NAVY = [23, 72, 107];
  const span = (c, x0, x1, tol = 40) => {
    const xs = [];
    for (let y = 10; y <= 100; y++) for (let x = x0; x < x1; x++) if (near(x, y, c, tol)) xs.push(x);
    return [Math.min(...xs), Math.max(...xs)];
  };
  const text = span(NAVY, 830, 1400), flowers = [span(PINK, 822, text[0], TOL), span(PINK, text[1], 1402, TOL)]; // 兩側斜紋之間的白底
  for (const [x0, x1] of flowers) {
    assert.ok(x1 - x0 >= 50, '花要夠大');
    assert.ok(x0 - text[1] >= 8 || text[0] - x1 >= 8, `花（${x0}～${x1}）跟字（${text}）太近`);
    for (let y = 10; y <= 100; y++) { // 同一列上，花的左右 8 像素內除了白底不能有別的顏色
      const xs = [];
      for (let x = x0; x <= x1; x++) if (near(x, y, PINK, TOL)) xs.push(x);
      if (!xs.length) continue;
      const a = Math.min(...xs), b = Math.max(...xs);
      for (let k = 3; k <= 8; k++) for (const x of [a - k, b + k]) assert.ok(near(x, y, WHITE, 40), `flower touches stripe：花的邊緣 (${x}, ${y}) 旁邊不是白底`);
    }
  }
});

test('beach_pit_no_floating_props', () => {
  // 跳過的水坑（缺口前後多挖 6 公尺）旁 45 公尺內：每件擺設的底部離正下方的地面不超過 0.5 公尺。
  // 海平面那一層碰撞蓋在整張地圖上，坑裡的地面比它低，所以水面的三角形不算地面。
  const HAZARD = 5, surf = Buffer.from(json('assets/beach_col.json').surf, 'base64'), reach = Math.ceil(6 / path.step) + 1, inPit = new Set(), bad = [];
  path.gap.forEach((v, i) => { if (v) for (let k = -reach; k <= reach; k++) inPit.add((i + k + N) % N); });
  assert.ok(inPit.size > 0 && surf.length * 9 === groundTris.length, '要有水坑、每個三角形要有表面種類');
  const solid = (x, z) => {
    let y = -Infinity;
    for (let i = 0; i < surf.length; i++) {
      if (surf[i] === HAZARD) continue;
      const [ax, ay, az, bx, by, bz, cx, cy, cz] = groundTris.subarray(i * 9, i * 9 + 9), d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
      if (Math.abs(d) < 1e-9) continue;
      const u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d, v = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d;
      if (u >= -1e-6 && v >= -1e-6 && u + v <= 1 + 1e-6) y = Math.max(y, u * ay + v * by + (1 - u - v) * cy);
    }
    return y;
  };
  let seen = 0;
  for (const o of glb.placed) {
    if (!/^(beach|common)_/.test(o.mesh.name)) continue;
    const l = locate(o.pos[0], o.pos[2]), i = Math.round((l.s + path.length) / path.step) % N;
    if (l.d > 45 || !inPit.has(i)) continue;
    seen++;
    const low = vertsOf(o).reduce((m, p) => Math.min(m, p[1]), Infinity), up = low - solid(o.pos[0], o.pos[2]);
    if (up > 0.5) bad.push(`${o.mesh.name}（${o.pos[0].toFixed(0)}, ${o.pos[2].toFixed(0)}）離地 ${up.toFixed(1)} 公尺`);
  }
  assert.ok(seen > 0, '水坑旁邊要量得到東西（椰子樹）');
  assert.equal(bad.length, 0, `props floating over the pit：${bad.join('、')}`);
});
