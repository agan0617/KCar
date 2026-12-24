// 櫻花古都樣稿（US-009）：起點到第一個彎的場景。直接讀 GLB 的內容（面數、頂點色、法線、貼圖、擺放位置）與 layout。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { THEMES } from '../js/themes.js';
import { fileURLToPath } from 'node:url';
import { Track } from '../js/track.js';
import { Kart } from '../js/kart.js';
import { readTrackData } from '../server/load_track.mjs';

const at = (p) => new URL(`../${p}`, import.meta.url);
const json = (p) => JSON.parse(readFileSync(at(p), 'utf8'));
const FIRST_TURN_END = 216; // 第一個彎出彎的沿線距離（公尺）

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
  const tris = (m) => m.primitives.reduce((s, q) => s + g.accessors[q.indices].count / 3, 0);
  /** 每個擺出來的物件：{mesh, pos}（instancing 展開） */
  const placed = [];
  for (const nd of g.nodes) {
    if (nd.mesh === undefined) continue;
    const ins = nd.extensions?.EXT_mesh_gpu_instancing;
    const base = nd.translation || [0, 0, 0];
    const list = ins ? read(ins.attributes.TRANSLATION) : [[0, 0, 0]];
    for (const t of list) placed.push({ mesh: g.meshes[nd.mesh], pos: t.map((v, i) => v + base[i]) });
  }
  return { g, read, tris, placed, bytes: b.length, mat: (q) => g.materials[q.material], total: placed.reduce((s, o) => s + tris(o.mesh), 0) };
}
const glb = loadGlb('assets/sakura.glb');
const path = json('assets/sakura_path.json');

/** 離中心線最近的取樣：沿線距離（起點線前是負的）、左右（-1／1）、離中心線多遠、半路寬 */
function locate(x, z) {
  let best = { d: Infinity };
  const n = path.pts.length / 3, P = (i) => path.pts.slice(((i + n) % n) * 3, ((i + n) % n) * 3 + 3);
  for (let i = 0; i < n; i++) {
    const [px, , pz] = P(i), d = Math.hypot(x - px, z - pz);
    if (d < best.d) best = { d, i };
  }
  const [ax, , az] = P(best.i), [bx, , bz] = P(best.i + 1);
  const s = best.i * path.step;
  return { s: s > path.length / 2 ? s - path.length : s, side: (bx - ax) * (z - az) - (bz - az) * (x - ax) >= 0 ? 1 : -1, d: best.d, hw: path.hw[best.i] };
}

test('sakura_mountains_have_ridges', () => {
  const ms = glb.g.meshes.filter((m) => m.primitives.some((q) => /^Mountain/.test(glb.mat(q).name)));
  assert.ok(ms.length >= 3, `遠山至少 3 種山形，現在 ${ms.length}`);
  assert.ok(glb.placed.filter((o) => ms.includes(o.mesh)).length >= 12, '賽道外圍至少擺 12 座');
  for (const m of ms) {
    assert.ok(glb.tris(m) >= 200, `${m.name} 只有 ${glb.tris(m)} 個三角形`);
    const v = m.primitives.flatMap((q) => glb.read(q.attributes.POSITION));
    const xs = v.map((p) => p[0]), x0 = Math.min(...xs), w = Math.max(...xs) - x0;
    const crest = Array(16).fill(0); // 沿長邊切 16 段，每段最高的點＝稜線
    for (const p of v) { const k = Math.min(15, Math.floor((p[0] - x0) / w * 16)); crest[k] = Math.max(crest[k], p[1]); }
    const top = Math.max(...crest), step = crest.slice(1).map((c, i) => c - crest[i]).filter((c) => Math.abs(c) > top * 0.03);
    const turns = step.slice(1).filter((c, i) => Math.sign(c) !== Math.sign(step[i])).length;
    assert.ok(turns >= 2, `${m.name} 的稜線只有一個尖（${crest.map((c) => c.toFixed(0))}）`);
    assert.ok(m.primitives.every((q) => q.attributes.COLOR_0 !== undefined), `${m.name} 要有植被色（頂點色）`);
  }
});

test('sakura_tree_crowns_smooth_and_shaded', () => {
  const leafy = (q) => /Foliage|Leaves|Needle|JpSakura|JpMaple/.test(glb.mat(q).name) && !/Bark/.test(glb.mat(q).name) && glb.mat(q).alphaMode !== 'MASK';
  const used = new Set(glb.placed.map((o) => o.mesh));
  for (const kind of ['sakura', 'maple', 'pine']) {
    const ms = glb.g.meshes.filter((m) => used.has(m) && m.name.startsWith(`sakura_${kind}_`));
    assert.ok(ms.length >= 3, `${kind} 至少 3 種造型，現在 ${ms.length}`);
    for (const m of ms) {
      const qs = m.primitives.filter(leafy);
      assert.ok(qs.length, `${m.name} 找不到樹冠`);
      for (const q of qs) {
        const P = glb.read(q.attributes.POSITION), N = glb.read(q.attributes.NORMAL);
        const seen = new Map();
        let same = 0, shared = 0;
        P.forEach((p, i) => { // 同一個位置的法線要一致，才是平滑的（平面著色每個面各自一個方向）
          const k = p.map((c) => c.toFixed(3)).join();
          if (!seen.has(k)) return seen.set(k, N[i]);
          shared++;
          if (N[i].reduce((s, c, j) => s + c * seen.get(k)[j], 0) > 0.98) same++;
        });
        assert.ok(shared === 0 || same / shared > 0.95, `${m.name} 的樹冠不是平滑法線（${same}/${shared}）`);
        assert.ok(q.attributes.COLOR_0 !== undefined, `${m.name} 的樹冠沒有烘明暗`);
        const L = glb.read(q.attributes.COLOR_0).map((c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]).sort((a, b) => a - b);
        const lo = L[Math.floor(L.length * 0.1)], hi = L[Math.floor(L.length * 0.9)];
        assert.ok(hi / lo > 1.25, `${m.name} 的樹冠明暗差太少（${lo.toFixed(2)}～${hi.toFixed(2)}）`);
      }
    }
  }
});

test('sakura_roadside_dressing_every_20m', () => {
  const layout = json('tools/blender/sakura_layout.json');
  const items = (layout.dressing?.items || []).filter((it) => it.side && it.s >= 0 && it.s <= FIRST_TURN_END);
  assert.ok(items.length, 'layout 要有路邊佈置（dressing.items）');
  const cells = new Set();
  for (const it of items) { // layout 寫的每一件，模型裡真的有擺，而且在路邊 25 公尺內
    const hit = glb.placed.filter((o) => o.mesh.name === `sakura_${it.kind}`).map((o) => locate(o.pos[0], o.pos[2]))
      .find((l) => l.side === it.side && Math.abs(l.s - it.s) < 5);
    assert.ok(hit, `layout 的 ${it.kind}（s=${it.s}，side=${it.side}）在模型裡找不到`);
    if (hit.d - hit.hw <= 25) cells.add(`${it.side}:${Math.floor(it.s / 20)}`);
  }
  for (const side of [-1, 1]) {
    for (let k = 0; k * 20 < FIRST_TURN_END; k++) {
      assert.ok(cells.has(`${side}:${k}`), `${side < 0 ? '左' : '右'}側 ${k * 20}～${k * 20 + 20} 公尺沒有佈置物`);
    }
  }
});

test('sakura_first_section_wall_has_banner_texture', () => {
  const hits = { '-1': new Set(), 1: new Set() };
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (m.name !== 'WallBanner') continue;
      const tex = m.pbrMetallicRoughness.baseColorTexture;
      assert.ok(tex, '護牆字樣的材質要有貼圖');
      const img = glb.g.images[glb.g.textures[tex.index].source];
      assert.match(img.name, /sakura_wall/);
      const uv = glb.read(q.attributes.TEXCOORD_0).map((t) => t[0]);
      assert.ok(Math.max(...uv) - Math.min(...uv) > 5, '字樣要沿著護牆重複，不是整面拉伸');
      for (const p of glb.read(q.attributes.POSITION)) {
        const l = locate(p[0], p[2]);
        if (l.s >= 0 && l.s < FIRST_TURN_END - 6) hits[l.side].add(Math.floor(l.s / 10));
      }
    }
  }
  for (const side of [-1, 1]) assert.ok(hits[side].size >= 21, `${side < 0 ? '左' : '右'}側護牆只有 ${hits[side].size * 10} 公尺有字樣`);
});

test('sakura_landmark_shade_within_budget', () => {
  // 新場景（大地標、貼地陰影）放進去之後，仍在 8 MB 與規格 12.1 的面數預算內
  const statue = glb.placed.find((o) => o.mesh.name === 'sakura_shiba_a');
  assert.ok(statue, '要有招福大柴犬地標');
  assert.ok(glb.g.meshes.some((m) => m.primitives.some((q) => glb.mat(q).name === 'ContactShade' && glb.mat(q).alphaMode === 'BLEND')), '要有貼地陰影');
  assert.ok(glb.bytes <= 8 * 1024 * 1024, `sakura.glb ${(glb.bytes / 1048576).toFixed(2)} MB`);
  const others = readdirSync(at('assets/')).filter((f) => f.endsWith('.glb') && !/^(sakura|kart|testbed)/.test(f)).map((f) => loadGlb(`assets/${f}`).total);
  assert.ok(glb.total <= Math.max(...others) * 1.3, `總面數 ${glb.total}，上限 ${Math.max(...others) * 1.3}`);
});

// ---- 遠山修形（US-012）：照 GLB 內容把每一座擺出來的遠山攤開（含擺放的縮放），再照遊戲的霧算顏色
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const srgb = (c) => 255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
const hexLin = (h) => [1, 3, 5].map((i) => lin(parseInt(h.slice(i, i + 2), 16) / 255));
const avg = (list) => [0, 1, 2].map((i) => list.reduce((s, c) => s + c[i], 0) / list.length);
const lum = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

/** 每一座遠山：山形（已乘縮放的頂點與三角形）、線性頂點色、離賽道中心多遠 */
function placedMountains() {
  const { g, read, mat } = glb, X = [], Z = [];
  for (let i = 0; i < path.pts.length; i += 3) { X.push(path.pts[i]); Z.push(path.pts[i + 2]); }
  const mid = (v) => (Math.min(...v) + Math.max(...v)) / 2, cx = mid(X), cz = mid(Z), out = [];
  for (const nd of g.nodes) {
    const m = g.meshes[nd.mesh];
    if (!m || !m.primitives.every((q) => /^Mountain/.test(mat(q).name))) continue;
    const pos = [], col = [], tri = [];
    for (const q of m.primitives) {
      const o = pos.length, idx = read(q.indices);
      pos.push(...read(q.attributes.POSITION));
      col.push(...read(q.attributes.COLOR_0).map((c) => c.slice(0, 3)));
      for (let i = 0; i < idx.length; i += 3) tri.push([idx[i][0] + o, idx[i + 1][0] + o, idx[i + 2][0] + o]);
    }
    const at = nd.extensions?.EXT_mesh_gpu_instancing?.attributes;
    const T = at ? read(at.TRANSLATION) : [[0, 0, 0]], S = at?.SCALE !== undefined ? read(at.SCALE) : T.map(() => [1, 1, 1]);
    const nt = nd.translation || [0, 0, 0], ns = nd.scale || [1, 1, 1];
    T.forEach((t, k) => {
      const s = S[k].map((v, i) => v * ns[i]), p = t.map((v, i) => v * ns[i] + nt[i]);
      out.push({ name: `${m.name}#${k}`, pos: pos.map((v) => v.map((c, i) => c * s[i])), col, tri, dist: Math.hypot(p[0] - cx, p[2] - cz) });
    });
  }
  return out;
}

/** 從側面看的輪廓在一半高度處，主峰那一段連續有多寬（axis：輪廓的水平方向，0＝長邊看過去、2＝短邊看過去） */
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

/** 照遊戲的霧（three.js 的線性霧：smoothstep(near, far, 距離)，在線性色彩混合）算完後的顏色；遠山另乘主題的 mountainFog */
function fogged(c, dist) {
  const th = THEMES.sakura, t = Math.min(1, Math.max(0, (dist - th.fog[0]) / (th.fog[1] - th.fog[0])));
  const f = t * t * (3 - 2 * t) * (th.mountainFog ?? 1), h = hexLin(th.horizon);
  return c.map((v, i) => v + (h[i] - v) * f);
}

test('sakura_mountains_wide_at_half_height', () => {
  const ms = placedMountains();
  assert.ok(ms.length >= 12, `外圍至少 12 座，現在 ${ms.length}`);
  for (const o of ms) {
    for (const [axis, label] of [[0, '長邊'], [2, '短邊']]) {
      const { w, H } = halfWidth(o, axis);
      assert.ok(w >= 1.5 * H, `${o.name} 從${label}看太尖：高 ${H.toFixed(0)}、半高處寬 ${w.toFixed(0)}（${(w / H).toFixed(2)} 倍）`);
    }
  }
});

test('sakura_mountains_stand_out_from_horizon', () => {
  const h = hexLin(THEMES.sakura.horizon).map(srgb);
  for (const o of placedMountains()) {
    const ys = o.pos.map((p) => p[1]), y0 = Math.min(...ys), H = Math.max(...ys) - y0;
    const c = fogged(avg(o.col.filter((_, i) => ys[i] > y0 + 0.35 * H && ys[i] < y0 + 0.65 * H)), o.dist).map(srgb);
    const d = Math.hypot(...c.map((v, i) => v - h[i]));
    assert.ok(d >= 40, `${o.name}（離中心 ${o.dist.toFixed(0)} 公尺）山腰 ${c.map((v) => v.toFixed(0))} 跟地平線 ${h.map((v) => v.toFixed(0))} 只差 ${d.toFixed(0)}`);
  }
  // 少吃霧的設定，遊戲真的有拿去用（材質名 Mountain 開頭的才套）
  assert.match(readFileSync(at('js/world.js'), 'utf8'), /\^Mountain[^\n]*theme\.mountainFog/);
});

test('sakura_mountains_two_layers_near_darker', () => {
  const ms = placedMountains().sort((a, b) => a.dist - b.dist);
  const gaps = ms.slice(1).map((o, i) => o.dist - ms[i].dist), cut = gaps.indexOf(Math.max(...gaps)) + 1;
  assert.ok(gaps[cut - 1] >= 100, `前後兩層離中心的距離要拉開，現在最大間隔 ${gaps[cut - 1].toFixed(0)} 公尺`);
  const layers = [ms.slice(0, cut), ms.slice(cut)];
  for (const l of layers) assert.ok(l.length >= 6, `每層至少 6 座才圍得成一圈，現在 ${layers.map((q) => q.length)}`);
  const [near, back] = layers.map((l) => avg(l.map((o) => fogged(avg(o.col), o.dist))));
  assert.ok(lum(near) < lum(back), `前層亮度 ${lum(near).toFixed(3)} 要比後層 ${lum(back).toFixed(3)} 低`);
  assert.ok(near[1] > near[0] && near[1] > near[2], `前層要偏綠：${near.map((v) => srgb(v).toFixed(0))}`);
  assert.ok(back[2] > back[0] && back[2] > back[1], `後層要偏藍紫：${back.map((v) => srgb(v).toFixed(0))}`);
});

// ---- 整圈的佈置（US-017）
const layout = json('tools/blender/sakura_layout.json');
const CELL = 20, CELLS = Math.floor(path.length / CELL); // 最後不滿 20 公尺的零頭併進最後一格
const cellOf = (s) => Math.min(CELLS - 1, Math.floor(s / CELL));
const sideName = (d) => (d < 0 ? '左' : '右');

/** layout 控制點的沿線距離（最近的取樣），以及每個取樣點左右有沒有護牆 */
const walledAt = (() => {
  const n = path.pts.length / 3, near = (x, z, from) => {
    let b = [Infinity, 0];
    for (let i = from; i < n; i++) { const d = Math.hypot(path.pts[i * 3] - x, path.pts[i * 3 + 2] - z); if (d < b[0]) b = [d, i]; }
    return b[1];
  };
  // 8 字交叉只有平面座標相近，控制點本身都在線上，直接取最近的取樣
  const at = layout.points.map((q) => near(q.p[0], q.p[1], 0));
  const out = { '-1': Array(n), 1: Array(n) };
  layout.points.forEach((q, k) => {
    const end = k + 1 < at.length ? at[k + 1] : n;
    assert.ok(end > at[k], `控制點 ${k} 的沿線距離沒有往前`);
    for (let i = at[k]; i < end; i++) {
      out[-1][i] = (q.wallL ?? layout.defaults.wallL) !== 'none';
      out[1][i] = (q.wallR ?? layout.defaults.wallR) !== 'none';
    }
  });
  return out;
})();

/** 一個物件在賽道的哪幾格旁邊：垂直投影到每一段路（8 字交叉的上下兩層用高度分開） */
function besideCells(pos) {
  const n = path.pts.length / 3, hit = new Set(); // 前後各放寬一個取樣（2 公尺）：彎道外側相鄰兩段的投影之間有空隙
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n, [ax, ay, az] = path.pts.slice(i * 3, i * 3 + 3);
    const tx = path.pts[j * 3] - ax, tz = path.pts[j * 3 + 2] - az, dx = pos[0] - ax, dz = pos[2] - az;
    if (Math.hypot(dx, dz) - path.hw[i] > 25 || Math.abs(pos[1] - ay) > 7) continue;
    const u = (dx * tx + dz * tz) / (tx * tx + tz * tz);
    if (u >= -1 && u < 2) hit.add(`${tx * dz - tz * dx >= 0 ? 1 : -1}:${cellOf(i * path.step)}`);
  }
  return hit;
}

test('sakura_whole_lap_dressing_every_20m', () => {
  const d = layout.dressing, kinds = new Set([...d.items, ...(d.rows || [])].flatMap((r) => r.kind));
  // 路面設施、貼在護牆上的小柱子不算；撒的樹石也不算，只認 layout 指定的那幾種
  const cells = new Set();
  for (const o of glb.placed) {
    const k = o.mesh.name.replace(/^(sakura|common)_/, '');
    if (kinds.has(k)) for (const c of besideCells(o.pos)) cells.add(c);
  }
  const bad = [];
  for (const side of [-1, 1]) {
    for (let k = 0; k < CELLS; k++) {
      const why = (d.exempt || []).find((e) => e.side === side && e.from <= k * CELL && e.to >= (k + 1) * CELL);
      if (why) { // 放不了的要寫原因，而且那一格真的是開放路肩（車開得到，放東西會撞）
        assert.ok(why.why?.length > 5, '放不了的路段要寫原因');
        const i0 = Math.ceil(k * CELL / path.step), i1 = Math.floor((k + 1) * CELL / path.step);
        for (let i = i0 + 2; i < i1 - 2; i++) assert.ok(!walledAt[side][i], `${sideName(side)}側 ${k * CELL} 公尺有護牆，不能列為放不了`);
      } else if (!cells.has(`${side}:${k}`)) bad.push(`${sideName(side)}${k * CELL}`);
    }
  }
  assert.deepEqual(bad, [], `這些 20 公尺路段沒有佈置物：${bad.join('、')}`);
});

test('sakura_all_walls_have_banner_texture', () => {
  const plain = glb.g.materials.map((m) => m.name).filter((n) => /^Wall/.test(n) && !/^WallBanner/.test(n));
  assert.deepEqual(plain, [], '還有純色塊的護牆');
  const n = path.pts.length / 3, hits = { '-1': new Set(), 1: new Set() };
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name) || /Cap/.test(m.name)) continue;
      const tex = m.pbrMetallicRoughness.baseColorTexture;
      assert.ok(tex, `${m.name} 沒有貼圖`);
      assert.match(glb.g.images[glb.g.textures[tex.index].source].name, /sakura_wall/);
      const uv = glb.read(q.attributes.TEXCOORD_0).map((t) => t[0]);
      assert.ok(Math.max(...uv) - Math.min(...uv) > 5, `${m.name} 的字樣要沿著護牆重複`);
      for (const p of glb.read(q.attributes.POSITION)) {
        for (let i = 0; i < n; i++) {
          const j = (i + 1) % n, ax = path.pts[i * 3], az = path.pts[i * 3 + 2], tx = path.pts[j * 3] - ax, tz = path.pts[j * 3 + 2] - az;
          const dx = p[0] - ax, dz = p[2] - az, r = Math.hypot(dx, dz);
          if (r > path.hw[i] + 7 || Math.abs(p[1] - path.pts[i * 3 + 1]) > 4 || Math.abs(dx * tx + dz * tz) > path.step ** 2 * 1.5) continue;
          hits[tx * dz - tz * dx >= 0 ? 1 : -1].add(i);
        }
      }
    }
  }
  for (const side of [-1, 1]) {
    const need = [...Array(n).keys()].filter((i) => walledAt[side][i] && walledAt[side][(i + 1) % n]);
    const miss = need.filter((i) => ![-2, -1, 0, 1, 2].some((d) => hits[side].has((i + d + n) % n))).map((i) => Math.round(i * path.step));
    assert.ok(need.length > 100);
    assert.deepEqual(miss, [], `${sideName(side)}側這些位置（公尺）的護牆沒有字樣`);
  }
});

test('sakura_file_under_8_million_bytes_and_tri_budget', () => {
  assert.ok(glb.bytes <= 8_000_000, `sakura.glb ${glb.bytes} bytes，上限 8,000,000`);
  const others = readdirSync(at('assets/')).filter((f) => f.endsWith('.glb') && !/^(sakura|kart|testbed)/.test(f)).map((f) => loadGlb(`assets/${f}`).total);
  assert.ok(glb.total <= Math.max(...others) * 1.3, `總面數 ${glb.total}，上限 ${Math.max(...others) * 1.3}`);
});

// ---- 整圈護牆的字不能被木圍欄或路邊佈置擋住、陡坡上的樹要看得到樹幹（BUG-011）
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
        name: m.name.replace(/^(sakura|common)_/, ''), pos: place(t, nt, nr, ns), r: far * Math.max(...S[i]),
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

test('sakura_wall_text_not_blocked', () => {
  const mats = (m) => m.primitives.map((q) => glb.mat(q).name);
  const d = layout.dressing, kinds = new Set([...d.items, ...(d.rows || []), ...(d.late || [])].flatMap((r) => r.kind));
  const isDressing = (m) => kinds.has(m.name.replace(/^(sakura|common)_/, ''));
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

test('sakura_wall_words_restored', () => {
  // PAGODA HILL、HANAMI、RIVERSIDE 這三段護牆要印字，不能是素面（BUG-014）。座標是護牆字樣面的走向（x, z）
  const SPOTS = {
    '左 484 公尺': [[425.8, -123.7], [427.1, -123.9], [428.4, -124.3], [429.3, -124.6]],
    '左 -723 公尺': [[278.8, -46], [276, -48.8], [273.2, -51.7], [272.1, -52.7]],
    '右 253 公尺': [[243.8, -38.2], [244.9, -39.2], [248.4, -39.2], [252, -39.2]],
  };
  const faces = []; // 字樣面的每個三角形：平面上的三個點。貼圖座標沒有沿牆變化的是素面，不算
  for (const o of glb.placed) {
    for (const q of o.mesh.primitives) {
      const m = glb.mat(q);
      if (!/^WallBanner/.test(m.name) || /Cap/.test(m.name) || !m.pbrMetallicRoughness.baseColorTexture) continue;
      const V = glb.read(q.attributes.POSITION), U = glb.read(q.attributes.TEXCOORD_0), I = glb.read(q.indices).map((i) => i[0]);
      for (let k = 0; k < I.length; k += 3) {
        const t = [I[k], I[k + 1], I[k + 2]], u = t.map((i) => U[i][0]);
        if (Math.max(...u) - Math.min(...u) > 0.001) faces.push(t.map((i) => [V[i][0], V[i][2]]));
      }
    }
  }
  assert.ok(faces.length > 1000, '模型裡要找得到護牆字樣');
  const gap = ([x, z], [ax, az], [bx, bz]) => {
    const dx = bx - ax, dz = bz - az, u = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
    return Math.hypot(x - ax - dx * u, z - az - dz * u);
  };
  const bad = [];
  for (const [name, line] of Object.entries(SPOTS)) {
    let all = 0, plain = 0;
    for (let k = 0; k + 1 < line.length; k++) { // 沿牆每 10% 一點，0.3 公尺內要有字樣面
      for (let u = 0.05; u < 1; u += 0.1) {
        const p = line[k].map((v, a) => v + (line[k + 1][a] - v) * u);
        all++;
        if (!faces.some((t) => [0, 1, 2].some((i) => gap(p, t[i], t[(i + 1) % 3]) < 0.3))) plain++;
      }
    }
    if (plain) bad.push(`${name}（${plain}/${all} 點）`);
  }
  assert.deepEqual(bad, [], `wall words missing：${bad.join('、')}`);
});

test('sakura_slope_trees_show_trunk', () => {
  // 土堤上抬高的樹（佈置檔的 dressing.ground）全部檢查：樹根要在地面上，從路上看得到樹幹
  const REPORTED = [[261.9, -43.1], [269.4, -35.1], [276.6, -26.7]]; // 回報的那幾棵，不在佈置檔裡也要檢查
  const lifted = layout.dressing.ground || [], TREES = [...lifted, ...REPORTED.filter(([x, z]) => !lifted.some((p) => Math.hypot(p[0] - x, p[1] - z) < 0.5))];
  const ground = worldObjects((m) => /^(Terrain|Verge)$/.test(m.name)).flatMap((o) => o.tris);
  const trees = worldObjects((m) => /^sakura_/.test(m.name));
  assert.ok(ground.length > 1000 && trees.length > 50, '模型裡要找得到地形與櫻花樹');
  const n = path.pts.length / 3, bad = lifted.length >= 10 ? [] : [`佈置檔只抬了 ${lifted.length} 棵，土堤上半埋的有 10 棵`];
  for (const [x, z] of TREES) {
    const t = trees.find((o) => Math.hypot(o.pos[0] - x, o.pos[2] - z) < 0.5);
    assert.ok(t, `(${x}, ${z}) 這棵樹不見了，位置不能動`);
    // 樹根那一圈（半徑 0.35 公尺）最低的地面比樹根高多少：坡很陡，只看正中央會差到一公尺
    const floor = [[0, 0], [0.35, 0], [-0.35, 0], [0, 0.35], [0, -0.35]].map(([a, b]) => 200 - Math.min(...ground.map((g) => hit([t.pos[0] + a, 200, t.pos[2] + b], [0, -1, 0], g))));
    const deep = Math.min(...floor) - t.pos[1], trunk = [t.pos[0], t.pos[1] + 1.4, t.pos[2]];
    let shown = false; // 100 公尺內的路上，至少有一個位置看得到樹幹
    for (let i = 0; i < n && !shown; i += 4) {
      const eye = [path.pts[i * 3], path.pts[i * 3 + 1] + 2.4, path.pts[i * 3 + 2]], v = sub(trunk, eye);
      shown = Math.hypot(...v) < 100 && !ground.some((g) => hit(eye, v, g) < 1 - 0.5 / Math.hypot(...v));
    }
    if (deep > 0.3 || deep < -0.1 || !shown) bad.push(`(${x}, ${z}) 樹根在地面下 ${deep.toFixed(1)} 公尺${shown ? '' : '、樹幹被土堤遮住'}`);
  }
  assert.deepEqual(bad, [], `tree half buried：${bad.join('；')}`);
});

test('sakura_no_invisible_wall', () => {
  // 所見即所得：車撞得到的牆，旁邊一定要看得到圍欄、護牆或物件。用遊戲的物理從整圈往兩側開，記下撞到的每一段
  const track = new Track(readTrackData(fileURLToPath(new URL('..', import.meta.url)), 'sakura')), col = track.col, W = col.walls;
  const touched = new Map(), orig = col.eachWallHit;
  col.eachWallHit = function (x, z, y, r, fn) {
    return orig.call(this, x, z, y, r, (nx, nz, depth) => {
      const px = x - nx * (r - depth), pz = z - nz * (r - depth); // 車碰到牆的那一點
      touched.set(`${px.toFixed(0)},${pz.toFixed(0)}`, [px, y, pz]);
      fn(nx, nz, depth);
    });
  };
  const inp = { steer: 0, throttle: 1, braking: false, pressed: () => false, held: () => false, released: () => false };
  for (let s = 0; s < track.length; s += 5) {
    for (const side of [-1, 1]) {
      for (const [turn, spd] of [[0.35, 32], [0.8, 25], [1.4, 25], [2.3, 20]]) {
        const k = new Kart(track);
        k.place(s, side * 3);
        k.h -= side * turn; // 車頭往路外轉
        k.phi = k.h;
        k.spd = spd;
        k.vx = Math.sin(k.h) * spd;
        k.vz = Math.cos(k.h) * spd;
        for (let i = 0; i < 360; i++) k.step(1 / 120, inp, true);
      }
    }
  }
  assert.ok(W.length > 1000 && touched.size > 1000, `整圈只碰到 ${touched.size} 處牆`);
  // 看得到的直立東西：地面、路面、貼地陰影、水以外的全部三角形，按 2 公尺格子放
  const CELL2 = 2, grid = new Map();
  for (const o of worldObjects((m) => !/^(Terrain|Verge|Road|Curb|Shortcut|StartLine|Boost|Water|ContactShade|Mountain)/.test(m.name))) {
    for (const t of o.tris) {
      const n = Math.max(1, Math.ceil(Math.max(...[0, 1, 2].map((k) => Math.hypot(t[k][0] - t[(k + 1) % 3][0], t[k][2] - t[(k + 1) % 3][2]))) / 1));
      for (let a = 0; a <= n; a++) for (let b = 0; a + b <= n; b++) {
        const p = [0, 1, 2].map((k) => t[0][k] + ((t[1][k] - t[0][k]) * a + (t[2][k] - t[0][k]) * b) / n), key = `${Math.floor(p[0] / CELL2)},${Math.floor(p[2] / CELL2)}`;
        (grid.get(key) || grid.set(key, []).get(key)).push(p);
      }
    }
  }
  // 已知例外：立體交叉下方的陡坡有兩段邊界本來就沒畫圍欄（另列一個 bug 處理），離這兩條線 1 公尺內的先不算
  const KNOWN = [[[268.1, -55.8], [267.5, -51.6]], [[286.4, -75.9], [304.1, -77.1]]];
  const known = (x, z) => KNOWN.some(([[ax, az], [bx, bz]]) => {
    const dx = bx - ax, dz = bz - az, u = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)));
    return Math.hypot(x - ax - dx * u, z - az - dz * u) < 1;
  });
  // 碰到的那一點 1.5 公尺內要有東西
  const bad = [];
  for (const [x, y, z] of touched.values()) {
    if (known(x, z)) continue;
    let ok = false;
    for (let a = -1; a <= 1 && !ok; a++) for (let b = -1; b <= 1 && !ok; b++) {
      ok = (grid.get(`${Math.floor(x / CELL2) + a},${Math.floor(z / CELL2) + b}`) || []).some((p) => Math.hypot(p[0] - x, p[2] - z) < 1.5 && Math.abs(p[1] - y) < 3);
    }
    if (!ok) { const l = locate(x, z); bad.push(`${sideName(l.side)}側 ${Math.round(l.s)} 公尺（${x.toFixed(0)}, ${z.toFixed(0)}）`); }
  }
  assert.deepEqual(bad, [], `invisible wall：${bad.join('、')}`);
});
