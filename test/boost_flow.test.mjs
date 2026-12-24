// 加速帶的發光箭頭往前流（BUG-015，規格 4.13）：用真的 js/world.js 載入每條賽道的箭頭板，讓時間往前走，看箭頭圖案往哪裡移。
// 模型的 +Z 就是前進方向（每一塊的朝向由 boost.test.mjs 檢查）。只有顯示卡、畫布、貼圖下載換成假的。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { TRACKS } from '../js/tracks.js';

const at = (p) => new URL(`../${p}`, import.meta.url);
const js = (s) => 'data:text/javascript,' + encodeURIComponent(s);
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === 'three') {
      if (!ctx.parentURL?.endsWith('/js/world.js')) return next(at('lib/three/three.module.js').href, ctx);
      return { url: js(`export * from '${at('lib/three/three.module.js')}'; import { Texture } from '${at('lib/three/three.module.js')}';
        export class PMREMGenerator { fromScene() { return { texture: new Texture() }; } }
        export class TextureLoader { async loadAsync() { return new Texture(); } }`), shortCircuit: true };
    }
    if (spec === 'three/addons/loaders/GLTFLoader.js' && ctx.parentURL?.endsWith('/js/world.js')) {
      return { url: js('export class GLTFLoader { loadAsync(url) { return globalThis.__loadGlb(url); } }'), shortCircuit: true };
    }
    if (spec.startsWith('three/addons/')) return next(at('lib/three/addons/' + spec.slice(13)).href, ctx);
    return next(spec, ctx);
  },
});

const fake = () => new Proxy(function () {}, { get: (o, k) => (k === Symbol.toPrimitive ? () => 0 : fake()), set: () => true, apply: () => fake() });
globalThis.self ??= globalThis; // GLTFLoader 找 URL 用
globalThis.document = { createElement: () => ({ getContext: fake }) };
globalThis.matchMedia = () => ({ matches: false });
globalThis.Image = class { set src(v) { queueMicrotask(() => this.onerror()); } };
globalThis.fetch = async (url) => ({ ok: true, json: async () => JSON.parse(readFileSync(at(url), 'utf8')) });

const THREE = await import('three');
const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
/** 讀模型；賽道只留加速帶箭頭板的節點，其他不載（快，也不用解貼圖） */
globalThis.__loadGlb = async (url) => {
  const b = readFileSync(at(url)), n = b.readUInt32LE(12), g = JSON.parse(b.subarray(20, 20 + n).toString('utf8'));
  if (!url.endsWith('kart.glb')) g.scenes[g.scene || 0].nodes = g.nodes.flatMap((nd, i) => (/boost_arrow/.test(g.meshes[nd.mesh]?.name) ? [i] : []));
  const text = Buffer.from(JSON.stringify(g)), pad = Buffer.concat([text, Buffer.alloc((4 - (text.length % 4)) % 4, 32)]);
  const head = Buffer.from(b.subarray(0, 20)), rest = b.subarray(20 + n);
  head.writeUInt32LE(20 + pad.length + rest.length, 8);
  head.writeUInt32LE(pad.length, 12);
  const all = Buffer.concat([head, pad, rest]);
  return new GLTFLoader().parseAsync(all.buffer.slice(all.byteOffset, all.byteOffset + all.length), '');
};
const { createWorld } = await import('../js/world.js');

const IDS = [...TRACKS.map((t) => t.id), 'testbed'];
const PITCH = 1.9; // 一個箭頭到下一個箭頭（公尺，模型自己的尺寸）
let shared;
const getWorld = () => (shared ??= createWorld({ capabilities: { getMaxAnisotropy: () => 1 }, shadowMap: {} }));

/** 現在畫出來的三角形，[[x, y, z] × 3] */
function triangles(geo) {
  const p = geo.attributes.position, ix = geo.index, end = Math.min(geo.drawRange.start + geo.drawRange.count, ix ? ix.count : p.count), out = [];
  for (let i = geo.drawRange.start; i < end; i += 3) out.push([0, 1, 2].map((k) => { const v = ix ? ix.getX(i + k) : i + k; return [p.getX(v), p.getY(v), p.getZ(v)]; }));
  return out;
}
const area = (ts) => ts.reduce((s, [a, b, c]) => s + ((b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2])) / 2, 0); // 朝上的是正的
/** 沿著板子縱向（x 固定）每 1 公分看一格有沒有箭頭 */
function strip(ts, x) {
  const out = [];
  for (let z = -2.9; z < 2.9; z += 0.01) {
    out.push(ts.some((t) => {
      const s = t.map((a, i) => { const b = t[(i + 1) % 3]; return (b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0]); });
      return s.every((v) => v >= 0) !== s.every((v) => v <= 0);
    }));
  }
  return out;
}
/** 圖案從 a 到 b 往 +Z 移了幾公分（-94～95 之間最像的；一樣像取移動少的） */
function moved(a, b) {
  let best = -1, at = 0;
  for (let k = 0; k <= 95; k++) {
    for (const d of k ? [k, -k] : [0]) {
      let same = 0, n = 0;
      for (let i = Math.max(0, d); i < b.length && i - d < a.length; i++) { n++; if (a[i - d] === b[i]) same++; }
      if (same / n > best + 1e-9) { best = same / n; at = d; }
    }
  }
  return { cm: at, like: best };
}

/** 這條賽道的箭頭（發光）與底板 */
async function pads(id) {
  const world = await getWorld();
  await world.loadTrack(id);
  const glow = new Set(), base = new THREE.Box3();
  world.scene.traverse((o) => {
    if (/TrackBoostGlow$/.test(o.material?.name) && o.visible) glow.add(o.geometry);
    if (/TrackBoostBase$/.test(o.material?.name)) base.union(new THREE.Box3().setFromBufferAttribute(o.geometry.attributes.position));
  });
  assert.ok(glow.size > 0, `${id}：場景裡沒有加速帶的發光箭頭`);
  return { base, glow: [...glow], show: (t) => world.update(1 / 60, t, new THREE.Vector3()) };
}

test('boost_arrows_flow_forward', async () => {
  const bad = [];
  for (const id of IDS) {
    const { glow, show } = await pads(id);
    for (const geo of glow) {
      // 60 fps 走 1 秒：每一格都往前、步幅一樣大，循環接回去那一格也不例外
      let last = null, sum = 0;
      for (let f = 0; f <= 60; f++) {
        show(100 + f / 60);
        const now = strip(triangles(geo), 0.6);
        if (last) {
          const m = moved(last, now);
          sum += m.cm;
          if (!(m.cm > 0 && m.cm < PITCH * 25 && m.like > 0.97)) { bad.push(`${id}：第 ${f} 格加速帶箭頭沒有往前進方向流動（移了 ${m.cm} 公分，相似度 ${m.like.toFixed(2)}）`); break; }
        }
        last = now;
      }
      if (!bad.length && !(sum > 300)) bad.push(`${id}：1 秒只流了 ${sum} 公分，站在旁邊看不出在動`);
    }
  }
  assert.deepEqual(bad, [], bad.join('\n'));
});

test('boost_arrows_flow_stays_on_board_and_bright', async () => {
  const bad = [];
  for (const id of IDS) {
    const { base, glow, show } = await pads(id);
    for (const geo of glow) {
      const seen = new Set();
      for (let f = 0; f < 60; f++) {
        show(f / 60);
        const ts = triangles(geo), at = `${id} 第 ${f} 格`, a = area(ts);
        seen.add(ts.flat(2).map((v) => v.toFixed(3)).join());
        for (const [x, y, z] of ts.flat()) {
          if (!(x >= base.min.x && x <= base.max.x && z >= base.min.z && z <= base.max.z && y > base.max.y + 0.005)) { bad.push(`${at}：箭頭超出底板 (${x.toFixed(2)}, ${y.toFixed(3)}, ${z.toFixed(2)})`); break; }
        }
        // 3.2.5 是三個完整的箭頭，每個兩片、每片寬 1.25、沿路深 0.6（內側）～0.6（外側）
        if (!(a > 3 * 2 * 1.25 * 0.6 * 0.98)) bad.push(`${at}：發光的面積只剩 ${a.toFixed(2)} 平方公尺，比三個箭頭少`);
      }
      if (seen.size < 10) bad.push(`${id}：加速帶箭頭是靜止的`);
    }
  }
  assert.deepEqual(bad, [], bad.slice(0, 20).join('\n'));
});
