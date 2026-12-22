// 卡通天空（規格 3.2.0 的 11.2、13.11）：assets/sky/ 全部由 tools/art/make_sky.py 用程式畫，跟 js/themes.js 的霧色、陽光方向對得上。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^sky_sun_matches_sundir$" test/sky.test.mjs   （只跑一支）
//
// 要 Python（numpy、Pillow）：重跑腳本、把 JPG 解成像素。每支都先確認量的是「腳本畫出來的那張」，不是別的來源的圖。
import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { THEMES } from '../js/themes.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const PYTHON = process.env.PYTHON || 'python';
const SCRIPT = join(root, 'tools/art/make_sky.py');
const SKY = join(root, 'assets/sky');
const IDS = Object.keys(THEMES);
const read = (p) => readFileSync(join(root, p), 'utf8').replace(/\r\n/g, '\n');

let tmp = null;
after(() => { if (tmp) rmSync(tmp, { recursive: true, force: true }); });

// 重跑腳本（只跑一次，全部主題）：不給任何來源圖
let made = null;
function regenerate() {
  if (!made) {
    tmp = mkdtempSync(join(tmpdir(), 'kcar-sky-'));
    const r = spawnSync(PYTHON, ['-I', '-X', 'utf8', SCRIPT, '--out', tmp], { cwd: tmp, encoding: 'utf8' });
    made = { ok: r.status === 0, err: r.error ? String(r.error) : r.stderr };
  }
  assert.ok(made.ok, `make_sky.py 沒跑成功：${made.err}`);
  return tmp;
}

// 解成 RGB 像素
function pixels(file) {
  const code = 'import sys\nfrom PIL import Image\nim=Image.open(sys.argv[1]).convert("RGB")\nsys.stdout.buffer.write(im.width.to_bytes(4,"little")+im.height.to_bytes(4,"little")+im.tobytes())';
  const r = spawnSync(PYTHON, ['-I', '-c', code, file], { maxBuffer: 1 << 28 });
  assert.equal(r.status, 0, `讀不到 ${file}：${r.stderr}`);
  return { w: r.stdout.readUInt32LE(0), h: r.stdout.readUInt32LE(4), d: r.stdout.subarray(8) };
}

// 遊戲用的那一張；確認跟腳本重跑的結果相同才拿來量
const checked = new Map();
function cartoonSky(id) {
  if (!checked.has(id)) {
    const a = pixels(join(SKY, `${id}.jpg`)), b = pixels(join(regenerate(), `${id}.jpg`));
    assert.deepEqual([a.w, a.h], [b.w, b.h], `${id}.jpg 的大小跟腳本產生的不同`);
    let sum = 0, max = 0;
    for (let i = 0; i < a.d.length; i++) { const e = Math.abs(a.d[i] - b.d[i]); sum += e; if (e > max) max = e; }
    // 同一台機器逐位元相同；留一點餘裕給不同版本的 JPEG 函式庫
    assert.ok(sum / a.d.length < 0.2 && max <= 24, `${id}.jpg 不是腳本產生的那張（平均差 ${(sum / a.d.length).toFixed(2)}、最大差 ${max}）`);
    checked.set(id, a);
  }
  return checked.get(id);
}

const hex = (s) => [1, 3, 5].map((i) => parseInt(s.slice(i, i + 2), 16));

// AC1：13 張都由腳本產生、重跑結果相同、不讀照片，單張 300 KB 以內
test('sky_images_reproducible_from_script', () => {
  assert.equal(IDS.length, 13);
  assert.deepEqual(readdirSync(SKY).sort(), IDS.map((id) => `${id}.jpg`).sort(), 'assets/sky 的檔案跟主題對不起來');
  const src = readFileSync(SCRIPT, 'utf8');
  assert.ok(!/np\.load|Image\.open|\.hdr|\.exr/i.test(src), '天空腳本還在讀圖檔');
  for (const id of IDS) {
    cartoonSky(id);
    const kb = statSync(join(SKY, `${id}.jpg`)).size / 1024;
    assert.ok(kb <= 300, `${id}.jpg 有 ${kb.toFixed(0)} KB，超過 300 KB`);
  }
});

// AC2：最左與最右一欄平均色差小於 3；天頂那一列顏色一致（不然抬頭會看到放射狀花紋）
test('sky_edges_wrap_seamlessly', () => {
  for (const id of IDS) {
    const { w, h, d } = cartoonSky(id);
    let sum = 0;
    for (let y = 0; y < h; y++) for (let c = 0; c < 3; c++) sum += Math.abs(d[y * w * 3 + c] - d[(y * w + w - 1) * 3 + c]);
    const diff = sum / (h * 3);
    assert.ok(diff < 3, `${id}：左右邊緣平均差 ${diff.toFixed(2)}`);
    for (let c = 0; c < 3; c++) {
      let lo = 255, hi = 0;
      for (let x = 0; x < w; x++) { const v = d[x * 3 + c]; if (v < lo) lo = v; if (v > hi) hi = v; }
      assert.ok(hi - lo <= 12, `${id}：天頂那一列顏色差 ${hi - lo}`);
    }
  }
});

// AC3：地平線（仰角 0～2 度）的平均顏色跟 horizon（霧色）平均差小於 12
test('sky_horizon_matches_fog_color', () => {
  for (const id of IDS) {
    const { w, h, d } = cartoonSky(id);
    const y0 = Math.floor((0.5 - 2 / 180) * h), y1 = h / 2;
    const s = [0, 0, 0];
    for (let i = y0 * w * 3; i < y1 * w * 3; i++) s[i % 3] += d[i];
    const mean = s.map((v) => v / ((y1 - y0) * w)), want = hex(THEMES[id].horizon);
    const diff = mean.reduce((t, v, i) => t + Math.abs(v - want[i]), 0) / 3;
    assert.ok(diff < 12, `${id}：天空地平線 ${mean.map(Math.round)}、horizon ${want}，平均差 ${diff.toFixed(1)}`);
  }
});

// AC4：日間主題天空圖最亮處（2 度見方的平均）的方位跟 sunDir 差小於 10 度
test('sky_sun_matches_sundir', () => {
  const day = IDS.filter((id) => !THEMES[id].night);
  assert.ok(day.length >= 10);
  for (const id of day) {
    const { w, h, d } = cartoonSky(id);
    const n = Math.round(w / 180);
    let best = -1, bx = 0;
    // 高仰角的像素橫向被拉寬，方格的寬度跟著放大
    for (let y = 0; y + n <= h / 2; y += n >> 1) {
      const nx = Math.min(w, Math.round(n / Math.max(0.05, Math.cos((0.5 - (y + n / 2) / h) * Math.PI))));
      for (let x = 0; x < w; x += n >> 1) {
        let s = 0, k = 0;
        for (let j = 0; j < n; j += 3) for (let i = 0; i < nx; i += 3) {
          const p = ((y + j) * w + ((x + i) % w)) * 3;
          s += 0.2126 * d[p] + 0.7152 * d[p + 1] + 0.0722 * d[p + 2];
          k++;
        }
        if (s / k > best) { best = s / k; bx = x + nx / 2; }
      }
    }
    const az = (bx / w - 0.5) * 360, [sx, , sz] = THEMES[id].sunDir, want = (Math.atan2(sz, sx) * 180) / Math.PI;
    const diff = Math.abs(((az - want + 540) % 360) - 180);
    assert.ok(diff < 10, `${id}：天空最亮處方位 ${az.toFixed(1)}°、sunDir ${want.toFixed(1)}°，差 ${diff.toFixed(1)}°`);
  }
});

// AC5：README 的〈天空〉與素材來源寫的是腳本產生的卡通天空
test('readme_sky_is_script_generated', () => {
  const lines = read('README.md').split('\n');
  const sky = lines.find((l) => l.startsWith('- **天空**'));
  assert.ok(sky, 'README 找不到〈天空〉那一條');
  const part = sky.split('**地面')[0];
  for (const w of ['卡通天空', 'make_sky.py', 'assets/sky/']) assert.ok(part.includes(w), `README 的天空說明沒寫「${w}」`);
  assert.ok(!/Poly Haven|HDRI|照片天空/.test(part), 'README 的天空說明還寫照片天空');
  const credits = lines.slice(lines.findIndex((l) => l.startsWith('使用的第三方素材')));
  const poly = credits.find((l) => l.includes('Poly Haven'));
  assert.ok(poly && poly.includes('assets/tex/'), '素材來源要保留 Poly Haven 的地面材質');
  assert.ok(!/天空|assets\/sky/.test(poly), '素材來源還把天空寫成 Poly Haven 的');
  assert.ok(credits.some((l) => l.includes('assets/sky/') && l.includes('make_sky.py')), '素材來源沒寫天空是腳本產生的');
  assert.ok(existsSync(SCRIPT));
});
