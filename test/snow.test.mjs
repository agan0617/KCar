// 雪國山道的遠山（US-014）：直接讀 GLB，把每一座山跟它的雪頂拆出來，照遊戲的霧算顏色（規格 13.11「天空與霧、遠景」）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { THEMES } from '../js/themes.js';

const at = (p) => new URL(`../${p}`, import.meta.url);
const TH = THEMES.snow;
const lin = (c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const srgb = (c) => 255 * (c <= 0.0031308 ? c * 12.92 : 1.055 * c ** (1 / 2.4) - 0.055);
const HORIZON = [1, 3, 5].map((i) => lin(parseInt(TH.horizon.slice(i, i + 2), 16) / 255));
const lum = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];

/** 讀出材質名符合 re 的三角形，照「有沒有共用頂點」拆成一塊一塊：{tris: [[p, p, p]…], color（線性）, mat} */
function pieces(re) {
  const b = readFileSync(at('assets/snow.glb')), n = b.readUInt32LE(12), g = JSON.parse(b.subarray(20, 20 + n).toString('utf8')), bin = n + 28;
  const read = (i) => {
    const a = g.accessors[i], v = g.bufferViews[a.bufferView], k = { SCALAR: 1, VEC3: 3 }[a.type];
    const [sz, get] = { 5126: [4, 'readFloatLE'], 5125: [4, 'readUInt32LE'], 5123: [2, 'readUInt16LE'], 5121: [1, 'readUInt8'] }[a.componentType];
    const o = bin + (v.byteOffset || 0) + (a.byteOffset || 0);
    return Array.from({ length: a.count }, (_, r) => Array.from({ length: k }, (_, c) => b[get](o + r * (v.byteStride || k * sz) + c * sz)));
  };
  const out = [];
  for (const nd of g.nodes) {
    for (const q of g.meshes[nd.mesh]?.primitives ?? []) {
      const m = g.materials[q.material];
      if (!re.test(m.name)) continue;
      assert.ok(!nd.translation && !nd.rotation && !nd.scale && !nd.extensions && !q.attributes.COLOR_0, '遠山要用世界座標、材質單色，這支測試才算得對');
      const pos = read(q.attributes.POSITION), idx = read(q.indices).flat(), up = new Map();
      const key = (i) => pos[i].map((v) => v.toFixed(2)).join();
      const root = (k) => { while (up.has(k) && up.get(k) !== k) k = up.get(k); return k; };
      for (let i = 0; i < idx.length; i += 3) for (const j of [1, 2]) up.set(root(key(idx[i])), root(key(idx[i + j])));
      const by = new Map();
      for (let i = 0; i < idx.length; i += 3) {
        const r = root(key(idx[i]));
        if (!by.has(r)) by.set(r, []);
        by.get(r).push([0, 1, 2].map((j) => pos[idx[i + j]]));
      }
      const color = (m.pbrMetallicRoughness.baseColorFactor ?? [1, 1, 1]).slice(0, 3);
      for (const tris of by.values()) out.push({ tris, color, mat: m.name });
    }
  }
  return out;
}

const top = (o) => o.tris.flat().reduce((a, p) => (p[1] > a[1] ? p : a));

/** 每座遠山配上自己的雪頂；dist＝離賽道中心多遠 */
function mountains() {
  const pts = JSON.parse(readFileSync(at('assets/snow_path.json'), 'utf8')).pts;
  const mid = (k) => { const v = pts.filter((_, i) => i % 3 === k); return (Math.min(...v) + Math.max(...v)) / 2; };
  const cx = mid(0), cz = mid(2), caps = pieces(/^(Mountain)?Snow$/);
  return pieces(/^Mountain\d/).map((o, i) => {
    const p = top(o), ys = o.tris.flat().map((v) => v[1]), y0 = Math.min(...ys);
    const cap = caps.filter((c) => Math.hypot(top(c)[0] - p[0], top(c)[2] - p[2]) < 3);
    return { ...o, name: `第 ${i + 1} 座`, cap, y0, H: p[1] - y0, dist: Math.hypot(p[0] - cx, p[2] - cz) };
  });
}

/** 照遊戲的霧（three.js 線性霧：smoothstep，在線性色彩混合）；只有材質名 Mountain 開頭的少吃霧 */
function fogged(color, mat, dist) {
  const t = Math.min(1, Math.max(0, (dist - TH.fog[0]) / (TH.fog[1] - TH.fog[0])));
  const f = t * t * (3 - 2 * t) * (/^Mountain/.test(mat) ? TH.mountainFog ?? 1 : 1);
  return color.map((v, i) => v + (HORIZON[i] - v) * f);
}

/** (x, z) 正上方看下來，山面有多高；不在山上回 -Infinity */
function heightAt(tris, x, z) {
  let y = -Infinity;
  for (const [a, b, c] of tris) {
    const d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2]);
    if (Math.abs(d) < 1e-6) continue;
    const u = ((b[2] - c[2]) * (x - c[0]) + (c[0] - b[0]) * (z - c[2])) / d, v = ((c[2] - a[2]) * (x - c[0]) + (a[0] - c[0]) * (z - c[2])) / d;
    if (u >= -1e-4 && v >= -1e-4 && u + v <= 1 + 1e-4) y = Math.max(y, u * a[1] + v * b[1] + (1 - u - v) * c[1]);
  }
  return y;
}

test('snow_mountains_stand_out_from_horizon', () => {
  const ms = mountains(), h = HORIZON.map(srgb);
  assert.ok(ms.length >= 12, `外圍至少 12 座，現在 ${ms.length}`);
  for (const o of ms) {
    const c = fogged(o.color, o.mat, o.dist), s = c.map(srgb), d = Math.hypot(...s.map((v, i) => v - h[i]));
    const say = `${o.name}（離中心 ${o.dist.toFixed(0)} 公尺）山腰 ${s.map((v) => v.toFixed(0))}、地平線 ${h.map((v) => v.toFixed(0))}`;
    assert.ok(d >= 40, `${say}，只差 ${d.toFixed(0)}`);
    assert.ok(lum(c) < lum(HORIZON), `${say}，山要比較暗`);
    assert.ok(s[2] > s[1] && s[1] > s[0], `${say}，山要偏藍灰`);
  }
});

test('snow_mountains_snowcaps_brighter_and_visible', () => {
  for (const o of mountains()) {
    assert.equal(o.cap.length, 1, `${o.name}要有一片雪頂`);
    const [cap] = o.cap, snow = lum(fogged(cap.color, cap.mat, o.dist)), waist = lum(fogged(o.color, o.mat, o.dist));
    assert.ok(snow > waist, `${o.name}雪頂亮度 ${snow.toFixed(3)} 要比山腰 ${waist.toFixed(3)} 高`);
    assert.ok(Math.min(...cap.tris.flat().map((p) => p[1])) >= o.y0 + 0.65 * o.H - 1, `${o.name}的雪蓋到山腰了`);
    // 雪要露在山面外：每一片雪的中心都比正下方的山面高，埋進山裡就看不到（底面朝下的那片不算）
    const y1 = Math.min(...cap.tris.flat().map((p) => p[1])) + 0.5;
    for (const t of cap.tris.filter((q) => q.some((p) => p[1] > y1))) {
      const [x, y, z] = [0, 1, 2].map((k) => (t[0][k] + t[1][k] + t[2][k]) / 3), m = heightAt(o.tris, x, z);
      assert.ok(y > m, `${o.name}有一片雪埋在山裡 ${(m - y).toFixed(1)} 公尺`);
    }
  }
});

// 雪地（US-018）：遊戲的雪地顏色＝主題底色（Ground）或材質色（EdgeSnow）× 頂點色 × 細節圖（平均 1）
test('snow_ground_is_white_not_grey_brown', () => {
  const b = readFileSync(at('assets/snow.glb')), n = b.readUInt32LE(12), g = JSON.parse(b.subarray(20, 20 + n).toString('utf8')), bin = n + 28;
  const hex = (h) => [1, 3, 5].map((i) => lin(parseInt(h.slice(i, i + 2), 16) / 255));
  const seen = new Set();
  for (const nd of g.nodes) {
    for (const q of g.meshes[nd.mesh]?.primitives ?? []) {
      const m = g.materials[q.material];
      if (!['Ground', 'EdgeSnow'].includes(m.name)) continue;
      const tag = `${nd.name}／${m.name}`, a = g.accessors[q.attributes.COLOR_0], v = g.bufferViews[a.bufferView];
      const k = { VEC3: 3, VEC4: 4 }[a.type], [sz, get, top] = { 5123: [2, 'readUInt16LE', 65535], 5121: [1, 'readUInt8', 255] }[a.componentType];
      const base = m.name === 'Ground' ? hex(TH.ground.base) : m.pbrMetallicRoughness.baseColorFactor;
      let warm = 0;
      const sum = [0, 0, 0];
      for (let i = 0; i < a.count; i++) {
        const o = bin + (v.byteOffset || 0) + (a.byteOffset || 0) + i * (v.byteStride || k * sz);
        const c = [0, 1, 2].map((j) => b[get](o + j * sz) / top * base[j]);
        c.forEach((x, j) => { sum[j] += x / a.count; });
        if (c[2] < c[0]) warm++;
      }
      assert.equal(warm, 0, `${tag}：${a.count} 個點有 ${warm} 個偏紅褐（藍低於紅）`);
      const l = srgb(lum(sum));
      assert.ok(l >= 200, `${tag}：平均亮度 ${l.toFixed(0)}，要 200 以上`);
      assert.ok(srgb(Math.max(...sum)) < 250, `${tag}：平均色接近全白，雪地會過曝`);
      seen.add(tag);
    }
  }
  assert.ok(seen.size >= 3, `雪地有地形、路邊等好幾塊，只找到 ${[...seen]}`);
});
