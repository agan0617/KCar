// 櫻花古都樣稿（US-009）：起點到第一個彎的場景。直接讀 GLB 的內容（面數、頂點色、法線、貼圖、擺放位置）與 layout。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';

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
