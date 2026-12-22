// 櫻花古都樣稿（US-009）：起點到第一個彎的場景。直接讀 GLB 的內容（面數、頂點色、法線、貼圖、擺放位置）與 layout。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { THEMES } from '../js/themes.js';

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
    const [sz, get] = { 5126: [4, 'readFloatLE'], 5125: [4, 'readUInt32LE'], 5123: [2, 'readUInt16LE'], 5121: [1, 'readUInt8'] }[a.componentType];
    const max = a.normalized ? { 5123: 65535, 5121: 255 }[a.componentType] : 1;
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
