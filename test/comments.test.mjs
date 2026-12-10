// 程式註解寫的數字跟程式本身一致（BUG-003：追趕機制的註解寫「最多 ±5%」，實際夾在 −3%～+5%）。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^catchup_comment_matches_clamp$" test/comments.test.mjs   （只跑一支）
//
// 讀原始碼：找追趕加成的夾值 Math.max(下限, Math.min(上限, …))，看它正上方連續的 // 註解，
// 寫了「最多」的那一行要寫出「慢 下限%」「快 上限%」，而且不能寫 ±。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8').replace(/\r\n/g, '\n');

const CLAMP = /topMul = .*Math\.max\((-[\d.]+),\s*Math\.min\(([\d.]+),/;

// 回傳每個追趕夾值：{ file, line, lo, hi, comments: [正上方連續的註解] }
function catchupClamps(file) {
  const lines = read(file).split('\n');
  const out = [];
  lines.forEach((l, i) => {
    const m = l.match(CLAMP);
    if (!m) return;
    const comments = [];
    for (let j = i - 1; j >= 0; j--) {
      const t = lines[j].trim();
      if (t.startsWith('//')) comments.unshift(t);
      else if (t.startsWith('const ') || t === '') continue; // 註解跟夾值之間隔著算差距的那一行
      else break;
    }
    out.push({ file, line: i + 1, lo: Number(m[1]), hi: Number(m[2]), comments });
  });
  return out;
}

test('catchup_comment_matches_clamp', () => {
  const race = catchupClamps('js/race.js');
  assert.equal(race.length, 1, 'js/race.js 應該有一個追趕夾值');
  const all = [...race, ...catchupClamps('server/server.mjs')];
  let checked = 0;
  for (const c of all) {
    const slow = Math.round(-c.lo * 100);
    const fast = Math.round(c.hi * 100);
    for (const cm of c.comments.filter((t) => t.includes('最多'))) {
      checked++;
      const where = `${c.file}:${c.line} 的註解「${cm}」`;
      assert.ok(!cm.includes('±'), `${where} 寫了 ±，但實際是慢 ${slow}%、快 ${fast}%`);
      assert.ok(cm.includes(`慢 ${slow}%`) && cm.includes(`快 ${fast}%`), `${where} 應寫明最多慢 ${slow}%、快 ${fast}%`);
    }
  }
  assert.ok(checked >= 1, 'js/race.js 追趕夾值上方應有寫「最多」的註解');
});
