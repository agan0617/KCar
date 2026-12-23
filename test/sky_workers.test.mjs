// 重畫天空圖的工具同時開幾個程序（US-027）：--workers → 環境變數 KCAR_SKY_WORKERS → 預設 2，不超過 CPU 數。
//
//   node --test --test-reporter=tap test/sky_workers.test.mjs
//
// 只測算程序數與讀參數的 tools/art/sky_args.py，不會畫圖。畫圖的腳本有沒有用它、README 的說明在 test/sky.test.mjs。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { PYTHON } from './sky_pixels.mjs';

const ART = join(dirname(fileURLToPath(import.meta.url)), '..', 'tools', 'art');
const CODE = `
import json, sys
sys.path.insert(0, sys.argv[1])
import sky_args
for argv, env, cpus in json.loads(sys.argv[2]):
    print(sky_args.parse_args(['hills'], 'out', argv, env, cpus).workers)
`;
// cases：[命令列參數, 環境變數, CPU 數]…，一個 Python 依序算完
const run = (cases) => spawnSync(PYTHON, ['-I', '-B', '-X', 'utf8', '-c', CODE, ART, JSON.stringify(cases)], { encoding: 'utf8' });

// AC1：三種來源的先後，與不超過 CPU 數
test('sky_workers_option_env_default', () => {
  const cases = [
    ['有給 --workers', ['--workers', '5'], {}, 16, 5],
    ['--workers 蓋過環境變數', ['--workers', '3', 'hills'], { KCAR_SKY_WORKERS: '6' }, 16, 3],
    ['--workers 有給時不看環境變數的值', ['--workers', '3'], { KCAR_SKY_WORKERS: 'abc' }, 16, 3],
    ['沒給時用環境變數', ['hills'], { KCAR_SKY_WORKERS: '6' }, 16, 6],
    ['都沒有時是 2', [], {}, 16, 2],
    ['環境變數是空的當作沒設', [], { KCAR_SKY_WORKERS: '' }, 16, 2],
    ['--workers 不超過 CPU 數', ['--workers', '99'], {}, 4, 4],
    ['環境變數不超過 CPU 數', [], { KCAR_SKY_WORKERS: '99' }, 4, 4],
    ['預設不超過 CPU 數', [], {}, 1, 1],
  ];
  const r = run(cases.map(([, ...c]) => c.slice(0, 3)));
  assert.equal(r.status, 0, `算程序數失敗：${r.error || r.stderr}`);
  const got = r.stdout.trim().split(/\r?\n/).map(Number);
  assert.deepEqual(cases.map((c, i) => [c[0], got[i]]), cases.map((c) => [c[0], c[4]]));
});

// AC2：0、負數、不是數字：講清楚是哪個設定、要填什麼、現在填了什麼，並以非 0 結束
test('sky_workers_rejects_bad_values', () => {
  for (const bad of ['0', '-1', 'abc', '2.5']) {
    for (const [from, argv, env] of [['--workers', ['--workers', bad], {}], ['KCAR_SKY_WORKERS', [], { KCAR_SKY_WORKERS: bad }]]) {
      const r = run([[argv, env, 16]]);
      const last = (r.stderr || '').trim().split(/\r?\n/).pop();
      assert.ok(r.status > 0, `${from}＝${bad} 應該以非 0 結束，實際 ${r.status}`);
      assert.equal(r.stdout, '', `${from}＝${bad} 不應該算出程序數`);
      assert.ok(last.includes(from) && last.includes('要是 1 以上的整數') && last.includes(`「${bad}」`), `${from}＝${bad} 的錯誤看不懂：${last}`);
      assert.ok(!r.stderr.includes('Traceback'), `${from}＝${bad} 印出程式的錯誤堆疊`);
    }
  }
});
