// README.md 的甩尾說明跟規格 8.7（技巧第 1、4 條）與遊戲內操作說明（js/controls.js）同義。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^readme_drift_tip_matches_spec_8_7$" test/readme.test.mjs   （只跑一支）
//
// README 不必逐字照抄，所以比的是幾個關鍵子句：每個子句要同時出現在規格 8.7、遊戲說明與 README 的甩尾表那一條。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8').replace(/\r\n/g, '\n');
const strip = (s) => s.replace(/<[^>]+>/g, '');
const readme = read('README.md');
const spec = read('docs/spec.html');
const controls = read('js/controls.js');

// 規格 8.7 第 1 條（甩尾與綠區）與第 4 條（點煞）的關鍵子句
const CLAUSES = [
  '不按方向或往彎內壓都在綠區',
  '只往外拉，角度太小會掉出綠區',
  '代價是掉速',
  '點煞時同時往外拉，指針還在綠區',
  '不按方向或往彎內壓再點煞，角度太大會掉出綠區',
];

// README「玩法」裡講甩尾表的那一條
function readmeDriftTip() {
  const line = readme.split('\n').find((l) => l.startsWith('- 甩尾中畫面下方有甩尾表'));
  assert.ok(line, 'README 找不到「- 甩尾中畫面下方有甩尾表」那一條');
  return line;
}

function spec87() {
  const at = spec.indexOf('<h3>8.7 ');
  assert.ok(at >= 0, '規格找不到 8.7');
  return strip(spec.slice(at, spec.indexOf('<h3>', at + 4)));
}

function gameHelp() {
  const at = controls.indexOf('export function openHelp');
  assert.ok(at >= 0, 'js/controls.js 找不到 openHelp');
  return strip(controls.slice(at));
}

// AC1：只改 README——遊戲內說明（BUG-002 已照規格改）就是 README 要對齊的現況，README 補上它的每個子句
test('readme_drift_tip_matches_game_help', () => {
  const help = gameHelp();
  const tip = readmeDriftTip();
  for (const c of CLAUSES) {
    assert.ok(help.includes(c), `遊戲內操作說明應有「${c}」`);
    assert.ok(tip.includes(c), `README 甩尾說明應跟遊戲內說明一樣寫到「${c}」`);
  }
});

// AC2：README 的甩尾說明跟規格 8.7 第 1、4 條一致，且不再寫點煞一定掉出綠區
test('readme_drift_tip_matches_spec_8_7', () => {
  const sec = spec87();
  const tip = readmeDriftTip();
  for (const c of CLAUSES) {
    assert.ok(sec.includes(c), `規格 8.7 應有「${c}」`);
    assert.ok(tip.includes(c), `README 甩尾說明應寫到規格 8.7 的「${c}」`);
  }
  assert.ok(!/往外拉、點煞會掉出綠區/.test(tip), 'README 甩尾說明不應再寫「往外拉、點煞會掉出綠區」');
});

// AC3（全部測試全過）的一部分：整份 README 都不再有「點煞會掉出綠區」這種不分方向的說法
// 規格 6.12：雲海絕嶺是最長的一條；最難的是熔岩火山（7.2）
test('readme_summit_is_longest_not_hardest', () => {
  const rows = readme.split('\n').filter((l) => /^\| [^|]+ \| ★+ \| [\d.]+ km \|/.test(l)).map((l) => l.split('|').map((c) => c.trim()));
  const summit = rows.find((c) => c[1] === '雲海絕嶺');
  assert.ok(summit, 'README 賽道表找不到雲海絕嶺');
  assert.ok(!summit.join().includes('最難'), `雲海絕嶺還寫「最難」：${summit[5]}`);
  assert.ok(summit[5].startsWith('最長：'), `雲海絕嶺沒寫「最長」：${summit[5]}`);
  assert.equal(Math.max(...rows.map((c) => parseFloat(c[3]))), parseFloat(summit[3]), '賽道表裡有比雲海絕嶺更長的');
});

test('readme_no_unconditional_brake_out_of_zone', () => {
  const bad = readme.split('\n').filter((l) => /點煞會掉出綠區/.test(l));
  assert.deepEqual(bad, [], 'README 不應寫點煞一定掉出綠區（規格 8.7：外拉＋點煞仍在綠區）');
});
