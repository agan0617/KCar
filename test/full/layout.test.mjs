// 完整測試（收工與合併前才跑，一條賽道約 30～60 秒）：每條賽道的 layout 過 tools/check_layout2.py 的檢查
// （彎道半徑、立體交叉高差、坡度、跳台、捷徑、hazard 位置）。不用開 Blender。
//
//   node --test --test-reporter=tap "test/full/*.test.mjs"
//
// 俯視圖寫到系統暫存目錄，不留在 repo 裡。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { tmpdir } from 'node:os';
import { TRACKS } from '../../js/tracks.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const PYTHON = process.env.PYTHON || 'python';

for (const meta of TRACKS) {
  test(`layout_check_${meta.id}`, () => {
    const r = spawnSync(PYTHON, ['-X', 'utf8', 'tools/check_layout2.py', meta.id], {
      cwd: root,
      encoding: 'utf8',
      env: { ...process.env, LAYOUT_PNG_DIR: join(tmpdir(), 'kcar_layout_test') },
      timeout: 300000,
    });
    assert.equal(r.error, undefined, `跑不起 ${PYTHON}：${r.error && r.error.message}`);
    const out = `${r.stdout}\n${r.stderr}`;
    assert.equal(r.status, 0, `${meta.id} 的 layout 檢查沒過：\n${out.split('\n').filter((l) => /❌|有問題|Error|Traceback/.test(l)).join('\n') || out.slice(-2000)}`);
    assert.match(out, /結果：OK/, `${meta.id}：沒看到「結果：OK」`);
  });
}
