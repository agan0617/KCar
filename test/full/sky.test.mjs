// 完整測試（收工與合併前才跑，約 20 秒）：重畫全部天空圖，逐張跟 assets/sky/ 比對。
//
//   node --test --test-reporter=tap test/full/sky.test.mjs
//
// 要 Python（numpy、Pillow）。make_sky.py 自己會同時畫幾張（預設 2 張，用環境變數 KCAR_SKY_WORKERS 改），這裡不再另外開。
// 天空圖本身的檢查（接縫、霧色、太陽方位）在 test/sky.test.mjs，直接量 assets/sky/ 的圖。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, readdirSync, rmSync, statSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { THEMES } from '../../js/themes.js';
import { PYTHON, readPixels } from '../sky_pixels.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const SCRIPT = join(root, 'tools/art/make_sky.py');
const SKY = join(root, 'assets/sky');
const IDS = Object.keys(THEMES);

// 13 張都由腳本產生、重跑結果相同、不讀照片，單張 300 KB 以內
test('sky_images_reproducible_from_script', () => {
  // 只在完整測試跑：快速測試那邊不能還留著同一支
  assert.doesNotMatch(readFileSync(join(root, 'test/sky.test.mjs'), 'utf8'), /test\('sky_images_reproducible_from_script'/, '快速測試還留著重畫天空的那一支');
  assert.equal(IDS.length, 13);
  assert.deepEqual(readdirSync(SKY).sort(), IDS.map((id) => `${id}.jpg`).sort(), 'assets/sky 的檔案跟主題對不起來');
  const src = readFileSync(SCRIPT, 'utf8');
  assert.ok(!/np\.load|Image\.open|\.hdr|\.exr/i.test(src), '天空腳本還在讀圖檔');

  const tmp = mkdtempSync(join(tmpdir(), 'kcar-sky-'));
  try {
    // 重跑腳本（全部主題）：不給任何來源圖
    const r = spawnSync(PYTHON, ['-I', '-X', 'utf8', SCRIPT, '--out', tmp], { cwd: tmp, encoding: 'utf8' });
    assert.equal(r.status, 0, `make_sky.py 沒跑成功：${r.error || r.stderr}`);
    const now = readPixels(IDS.map((id) => join(SKY, `${id}.jpg`))), redrawn = readPixels(IDS.map((id) => join(tmp, `${id}.jpg`)));
    IDS.forEach((id, k) => {
      const a = now[k], b = redrawn[k];
      assert.deepEqual([a.w, a.h], [b.w, b.h], `${id}.jpg 的大小跟腳本產生的不同`);
      let sum = 0, max = 0;
      for (let i = 0; i < a.d.length; i++) { const e = Math.abs(a.d[i] - b.d[i]); sum += e; if (e > max) max = e; }
      // 同一台機器逐位元相同；留一點餘裕給不同版本的 JPEG 函式庫
      assert.ok(a.d.length > 0 && sum / a.d.length < 0.2 && max <= 24, `${id}.jpg 不是腳本產生的那張（平均差 ${(sum / a.d.length).toFixed(2)}、最大差 ${max}）`);
      const kb = statSync(join(SKY, `${id}.jpg`)).size / 1024;
      assert.ok(kb <= 300, `${id}.jpg 有 ${kb.toFixed(0)} KB，超過 300 KB`);
    });
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
});
