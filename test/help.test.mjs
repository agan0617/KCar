// 遊戲內「操作說明」的技巧文字跟規格 8.7 一致（規格寫明「文字照寫」的第 1、4 條逐字比對）。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^help_tips_match_spec_8_7$" test/help.test.mjs   （只跑一支）
//
// js/controls.js 會碰 DOM，Node 不能直接 import，所以讀原始碼：
// 把 ${kbd('動作')} 換成規格的〔按鍵名〕、拿掉 HTML 標籤與〔〕兩旁的空白，再跟規格「」裡的文字比。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8').replace(/\r\n/g, '\n');
const spec = read('docs/spec.html');
const controls = read('js/controls.js');

// 規格裡〔〕寫的是按鍵設定的動作名稱
const KEY_NAME = { drift: '甩尾', down: '煞車', nitro: '氮氣', reset: '回到賽道', left: '左', right: '右' };

// 規格 8.7 技巧第 n 條：<li><strong>標題</strong>：「文字」</li>
function specTip(title) {
  const at = spec.indexOf('<h3>8.7 ');
  assert.ok(at >= 0, '規格找不到 8.7');
  const sec = spec.slice(at, spec.indexOf('<h3>', at + 4));
  const m = sec.match(new RegExp(`<li><strong>${title}</strong>：「([^」]*)」</li>`));
  assert.ok(m, `規格 8.7 找不到「${title}」那條的照寫文字`);
  return m[1].replace(/<[^>]+>/g, '');
}

// 遊戲操作說明（openHelp）技巧裡以「<b>標題：</b>」開頭的那一條，換成規格的寫法
function gameTip(title) {
  const at = controls.indexOf('export function openHelp');
  assert.ok(at >= 0, 'js/controls.js 找不到 openHelp');
  const m = controls.slice(at).match(new RegExp(`<li><b>${title}（?[^<]*：</b>([\\s\\S]*?)</li>`));
  assert.ok(m, `操作說明找不到「${title}」那條`);
  return m[1]
    .replace(/\$\{kbd\('(\w+)'\)\}/g, (_, a) => `〔${KEY_NAME[a] ?? a}〕`)
    .replace(/<[^>]+>/g, '')
    .replace(/\s*(〔[^〕]*〕)\s*/g, '$1')
    .trim();
}

test('help_tips_match_spec_8_7', () => {
  assert.equal(gameTip('甩尾與綠區'), specTip('甩尾與綠區'), '技巧第 1 條「甩尾與綠區」要跟規格 8.7 逐字一致');
  assert.equal(gameTip('點煞'), specTip('點煞'), '技巧第 4 條「點煞」要跟規格 8.7 逐字一致');
});
