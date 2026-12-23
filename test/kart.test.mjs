// 卡丁車模型（assets/kart.glb）的驗收：外殼一體成形、AO 有烘且遊戲有用到、胎紋與臉部分區、面數與檔案大小。
// 直接在 Node 用遊戲的 GLTFLoader 讀模型；three 的網址對照（index.html 的 importmap）用 registerHooks 補上。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync, statSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { registerHooks } from 'node:module';

const at = (p) => new URL(`../${p}`, import.meta.url);
registerHooks({
  resolve(spec, ctx, next) {
    if (spec === 'three') return next(at('lib/three/three.module.js').href, ctx);
    if (spec.startsWith('three/addons/')) return next(at('lib/three/addons/' + spec.slice(13)).href, ctx);
    return next(spec, ctx);
  },
});
globalThis.self ??= globalThis; // GLTFLoader 找 URL 用
const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');

const PARTS = ['Body', 'Driver', 'Wheel_FL', 'Wheel_FR', 'Wheel_RL', 'Wheel_RR'];
const WHEELS = PARTS.slice(2);
const RIVAL = { kart: '#2f80ed', hoodie: '#ffcc00', fur: '#3b2f2f', cream: '#e8c9a0' };

async function load() {
  const b = readFileSync(at('assets/kart.glb'));
  const g = await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), '');
  return g.scene;
}
/** 名稱對到的物件底下的 mesh（一個材質一個） */
function meshesOf(scene, name) {
  const o = scene.getObjectByName(name);
  assert.ok(o, `模型裡要有 ${name}`);
  const out = [];
  o.traverse((m) => { if (m.isMesh) out.push(m); });
  return out;
}
const triCount = (m) => (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3;

/** 相連的塊：位置相同的點視為同一點（匯出會依法線拆點），回傳每塊的三角形數，大的在前 */
function islands(meshes) {
  const ids = new Map(), up = [];
  const find = (i) => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  const first = [];
  for (const m of meshes) {
    const p = m.geometry.attributes.position, ix = m.geometry.index;
    for (let t = 0; t < ix.count; t += 3) {
      const v = [0, 1, 2].map((k) => {
        const i = ix.getX(t + k), key = [p.getX(i), p.getY(i), p.getZ(i)].map((c) => Math.round(c * 1e4)).join();
        if (!ids.has(key)) { ids.set(key, up.length); up.push(up.length); }
        return ids.get(key);
      });
      up[find(v[1])] = find(v[0]);
      up[find(v[2])] = find(v[0]);
      first.push(v[0]);
    }
  }
  const n = new Map();
  for (const v of first) n.set(find(v), (n.get(find(v)) || 0) + 1);
  return [...n.values()].sort((a, b) => b - a);
}

test('kart_shell_is_one_piece', async () => {
  const red = meshesOf(await load(), 'Body').filter((m) => m.material.name === 'KartRed');
  const parts = islands(red);
  const all = parts.reduce((a, b) => a + b, 0);
  assert.ok(parts[0] > all / 2, `KartRed 最大的一塊 ${parts[0]} 個三角形，要超過全部 ${all} 的一半`);
});

test('kart_ao_is_baked_and_used_by_game', async () => {
  const { prepareKart, recolorKart } = await import('../js/kart_model.js');
  const own = prepareKart(await load());
  for (const [who, scene] of [['Komugi', own], ['對手', recolorKart(own.clone(true), RIVAL)]]) {
    for (const name of PARTS) {
      let lo = 1, hi = 0;
      for (const m of meshesOf(scene, name)) {
        const c = m.geometry.attributes.color;
        assert.ok(c, `${name} 的 ${m.material.name} 沒有頂點色`);
        assert.equal(m.material.vertexColors, true, `${who}：${name} 的 ${m.material.name} 沒有用到頂點色`);
        for (let i = 0; i < c.count; i++) { lo = Math.min(lo, c.getX(i)); hi = Math.max(hi, c.getX(i)); }
      }
      assert.ok(hi - lo >= 0.3, `${name} 的 AO 最暗 ${lo.toFixed(2)}、最亮 ${hi.toFixed(2)}，要差 0.3 以上`);
    }
  }
  // 換色真的換到，而且沒有動到 Komugi 自己的車
  const redOf = (s) => meshesOf(s, 'Body').find((m) => m.material.name === 'KartRed').material.color.getHexString();
  assert.notEqual(redOf(own), '2f80ed');
  assert.equal(redOf(recolorKart(own.clone(true), RIVAL)), '2f80ed');
  // 遊戲載入車子走的就是這兩個函式
  const world = readFileSync(at('js/world.js'), 'utf8');
  assert.match(world, /prepareKart\(kartG\.scene\)/);
  assert.match(world, /recolorKart\(model, colors\)/);
});

test('kart_tread_and_face_regions', async () => {
  const scene = await load();
  // 胎紋：胎面（中線附近、靠外圈的點）的半徑有高有低，繞一圈高低交替很多次
  for (const name of WHEELS) {
    const tire = meshesOf(scene, name).filter((m) => m.material.name === 'KartTire');
    assert.ok(tire.length, `${name} 沒有輪胎材質`);
    const pts = [];
    for (const m of tire) {
      const p = m.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) pts.push([p.getX(i), Math.hypot(p.getY(i), p.getZ(i)), Math.atan2(p.getZ(i), p.getY(i))]);
    }
    const R = Math.max(...pts.map((q) => q[1])), W = Math.max(...pts.map((q) => Math.abs(q[0])));
    const top = pts.filter((q) => Math.abs(q[0]) < W * 0.8 && q[1] > R - 0.006).map((q) => q[2]).sort((a, b) => a - b);
    const low = pts.filter((q) => Math.abs(q[0]) < W * 0.8 && q[1] < R - 0.012 && q[1] > R * 0.85);
    assert.ok(low.length >= 10, `${name} 沒有凹下去的胎紋溝`);
    const gaps = top.filter((a, i) => i > 0 && a - top[i - 1] > 0.03).length;
    assert.ok(gaps >= 10, `${name} 胎面一圈只有 ${gaps} 個胎紋間隔`);
  }
  // 臉：眼睛／鼻、口鼻、耳朵內側、後腦的深色毛各有自己的材質，而且長在對的位置
  const drv = meshesOf(scene, 'Driver');
  const ptsOf = (mat) => {
    const out = [];
    for (const m of drv.filter((x) => x.material.name === mat)) {
      const p = m.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) out.push([p.getX(i), p.getY(i), p.getZ(i)]);
    }
    assert.ok(out.length, `駕駛沒有 ${mat} 這個分區`);
    return out;
  };
  const fur = ptsOf('ShibaFur'), top = Math.max(...fur.map((p) => p[1])), low = Math.min(...fur.map((p) => p[1]));
  const mid = (low + top) / 2;
  const eyes = ptsOf('ShibaNose');
  assert.ok(eyes.some((p) => p[0] > 0.1 && p[2] > 0.2) && eyes.some((p) => p[0] < -0.1 && p[2] > 0.2), '左右眼睛');
  assert.ok(ptsOf('EyeShine').length > 0);
  assert.ok(ptsOf('ShibaCream').some((p) => Math.abs(p[0]) < 0.08 && p[2] > 0.4 && p[1] > 0.6 && p[1] < mid), '口鼻');
  assert.ok(ptsOf('ShibaEarInner').some((p) => p[1] > mid + 0.1), '耳朵內側');
  assert.ok(ptsOf('ShibaFurDark').filter((p) => p[2] < -0.15).length >= 20, '後腦的毛色分區');
});

test('kart_budget_triangles_and_size', async () => {
  const scene = await load();
  let n = 0, draws = 0;
  scene.traverse((m) => {
    if (!m.isMesh) return;
    n += triCount(m);
    draws++;
    assert.ok(m.geometry.attributes.color, `${m.material.name} 沒有 AO：量的不是這一版的模型`);
  });
  // 同場多台車，一個材質一次繪製：細節變多，繪製次數要比舊車（41 次）少
  assert.ok(draws <= 36, `一台車 ${draws} 次繪製，上限 36`);
  assert.ok(n >= 12000 && n <= 25000, `整台車 ${n} 個三角形，要在 12000～25000`);
  const mb = statSync(at('assets/kart.glb')).size / 1024 / 1024;
  assert.ok(mb <= 2.5, `kart.glb ${mb.toFixed(2)} MB，上限 2.5 MB`);
});

// ---------------------------------------------------------------- US-018：保險桿不插輪胎、App 圖示跟著新車

/** 保險桿：KartWhite 裡相連、伸到車頭最前面的那一塊；回傳密集取樣的表面點（世界座標，間距 1 公分內） */
function bumperPoints(scene) {
  scene.updateMatrixWorld(true);
  const tris = [];
  for (const m of meshesOf(scene, 'Body').filter((x) => x.material.name === 'KartWhite')) {
    const p = m.geometry.attributes.position, ix = m.geometry.index;
    for (let t = 0; t < ix.count; t += 3) tris.push([0, 1, 2].map((k) => m.localToWorld(m.position.clone().fromBufferAttribute(p, ix.getX(t + k)))));
  }
  const up = new Map(), key = (v) => v.toArray().map((c) => Math.round(c * 1e4)).join();
  const root = (k) => { while (up.has(k) && up.get(k) !== k) k = up.get(k); return k; };
  for (const t of tris) for (const v of t.slice(1)) up.set(root(key(t[0])), root(key(v)));
  const front = tris.flat().reduce((a, b) => (b.z > a.z ? b : a));
  const mine = tris.filter((t) => root(key(t[0])) === root(key(front)));
  const out = [];
  for (const [a, b, c] of mine) {
    const n = Math.ceil(Math.max(a.distanceTo(b), b.distanceTo(c), c.distanceTo(a)) / 0.01);
    for (let i = 0; i <= n; i++) for (let j = 0; i + j <= n; j++) out.push(a.clone().multiplyScalar((n - i - j) / n).addScaledVector(b, i / n).addScaledVector(c, j / n));
  }
  return out;
}

test('kart_front_bumper_clears_tires', async () => {
  const scene = await load(), pts = bumperPoints(scene);
  const xs = pts.map((p) => p.x);
  assert.ok(Math.min(...xs) < -0.5 && Math.max(...xs) > 0.5, '量到的要是整支前保險桿');
  // 前輪轉角照遊戲的程式：main.js 的 steerVis，方向打到底（steer＝±1）
  const full = +/const steerVis = [^;]*: k\.steer \* ([\d.]+);/.exec(readFileSync(at('js/main.js'), 'utf8'))[1];
  assert.ok(full > 0.3);
  for (const name of ['Wheel_FL', 'Wheel_FR']) {
    const w = scene.getObjectByName(name), c = w.getWorldPosition(w.position.clone());
    // 輪子會滾，輪胎用整圈掃過的外形量：中心距離 x 處的最大半徑（把胎紋的邊也切細）
    const BIN = 0.01, prof = new Map();
    for (const m of meshesOf(scene, name).filter((x) => x.material.name === 'KartTire')) {
      const p = m.geometry.attributes.position, ix = m.geometry.index;
      for (let t = 0; t < ix.count; t++) {
        const a = ix.getX(t), b = ix.getX(t % 3 === 2 ? t - 2 : t + 1);
        for (let k = 0; k <= 30; k++) {
          const f = k / 30, q = [0, 1, 2].map((i) => p.getComponent(a, i) * (1 - f) + p.getComponent(b, i) * f), s = Math.round(q[0] / BIN);
          prof.set(s, Math.max(prof.get(s) ?? 0, Math.hypot(q[1], q[2])));
        }
      }
    }
    for (const turn of [0, 0.5, 1, -0.5, -1]) {
      const h = turn * full;
      let gap = Infinity;
      for (const p of pts) {
        const dx = p.x - c.x, dz = p.z - c.z, x = dx * Math.cos(h) - dz * Math.sin(h), z = dx * Math.sin(h) + dz * Math.cos(h), r = Math.hypot(p.y - c.y, z);
        for (const [s, R] of prof) gap = Math.min(gap, r <= R ? Math.abs(x - s * BIN) - BIN / 2 : Math.hypot(x - s * BIN, r - R));
      }
      assert.ok(gap > 0.01, `${name} 轉 ${h.toFixed(2)} 弧度時，保險桿離輪胎 ${(gap * 100).toFixed(1)} 公分，要超過 1 公分`);
    }
  }
});

/** PNG 的尺寸與 tEXt 欄位 */
function png(p) {
  const b = readFileSync(at(p)), text = {};
  assert.equal(b.subarray(1, 4).toString('latin1'), 'PNG', p);
  for (let i = 8; i < b.length; i += 12 + b.readUInt32BE(i)) {
    if (b.subarray(i + 4, i + 8).toString('latin1') !== 'tEXt') continue;
    const [k, v] = b.subarray(i + 8, i + 8 + b.readUInt32BE(i)).toString('latin1').split('\0');
    text[k] = v;
  }
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), text };
}

test('app_icons_rendered_from_current_kart', () => {
  const sha = createHash('sha256').update(readFileSync(at('assets/kart.glb'))).digest('hex');
  for (const n of [192, 512]) {
    const i = png(`icons/icon-${n}.png`);
    assert.deepEqual([i.w, i.h], [n, n]);
    assert.equal(i.text['kart-sha256'], sha, `icon-${n}.png 不是用現在的 kart.glb 算的，要重跑 tools/blender/render_icon.py`);
  }
  // 網頁（與 manifest，有的話）引用的圖示都在
  const html = readFileSync(at('index.html'), 'utf8'), links = [...html.matchAll(/<link\b[^>]*>/g)].map((m) => m[0]);
  const href = (l) => /href="([^"]+)"/.exec(l)[1];
  const used = links.filter((l) => /rel="[^"]*icon[^"]*"/.test(l)).map(href);
  for (const f of links.filter((l) => /rel="manifest"/.test(l)).map(href)) used.push(...JSON.parse(readFileSync(at(f), 'utf8')).icons.map((i) => i.src));
  assert.ok(used.length > 0, '網頁要有圖示');
  for (const f of used) assert.ok(existsSync(at(f)), `引用的圖示 ${f} 不存在`);
});
