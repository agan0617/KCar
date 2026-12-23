// 快速測試（test/*.test.mjs）要維持幾秒跑完：重畫天空圖這種慢的檢查放 test/full/。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const here = dirname(fileURLToPath(import.meta.url));
// 拿掉整行註解：註解可以提到腳本名稱
const code = (f) => readFileSync(join(here, f), 'utf8').split(/\r?\n/).filter((l) => !/^\s*\/\//.test(l)).join('\n');

// 呼叫天空腳本要同時有腳本名稱與執行外部程式的模組。
// 只提到名稱（例如檢查 README 有沒有寫）可以；共用的輔助程式（test/*.mjs）連名稱都不能有，免得繞一層去呼叫。
test('quick_tests_do_not_redraw_sky', () => {
  const files = readdirSync(here).filter((f) => f.endsWith('.mjs'));
  const quick = files.filter((f) => f.endsWith('.test.mjs')), helpers = files.filter((f) => !f.endsWith('.test.mjs'));
  assert.ok(quick.includes('sky.test.mjs'));
  const runs = /(from|import|require)\s*\(?\s*['"](node:)?child_process['"]/;
  assert.deepEqual(quick.filter((f) => { const s = code(f); return /make_sky/.test(s) && runs.test(s); }), [], '快速測試會重畫天空圖，要移到 test/full/');
  assert.deepEqual(helpers.filter((f) => /make_sky/.test(code(f))), [], '快速測試的共用輔助程式提到天空腳本');
  assert.deepEqual(files.filter((f) => /(from|import)\s*\(?\s*['"]\.\/full\//.test(code(f))), [], '快速測試引用了 test/full/ 的東西');
});
