// 規格書（docs/spec.html）跟現行程式對得上：賽道數、圈數、電腦強度表、甩尾結束條件、版本標示。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^spec_ai_strength_table_matches_rivalSkill$" test/spec.test.mjs   （只跑一支）
//
// 只比對「程式裡查得到的事實」（js/tracks.js、js/race.js、js/version.js），不比對文案。
// 本文只寫現況，所以〈版本歷史〉那一節（記的是過去改了什麼）不列入本文的字句檢查。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { TRACKS, aiLevel } from '../js/tracks.js';
import { rivalSkill } from '../js/race.js';
import { VERSION } from '../js/version.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const html = readFileSync(join(root, 'docs/spec.html'), 'utf8');

const HISTORY_AT = html.indexOf('<h2>附錄. 版本歷史</h2>');
const body = html.slice(0, HISTORY_AT); // 本文（不含版本歷史）
const history = html.slice(HISTORY_AT);

const text = (s) => s.replace(/<[^>]+>/g, '').replace(/&gt;/g, '>').replace(/&lt;/g, '<').replace(/&amp;/g, '&');

// 取 <h3 ...>N.N 標題</h3> 到下一個 h2／h3 之間的 HTML
function section(num) {
  const m = new RegExp(`<h3[^>]*>${num.replace('.', '\\.')} `).exec(html);
  assert.ok(m, `規格書找不到 ${num} 節`);
  const rest = html.slice(m.index + m[0].length);
  const end = rest.search(/<h[23][ >]/);
  return rest.slice(0, end < 0 ? undefined : end);
}

function meta(label) {
  const m = new RegExp(`<dt>${label}</dt><dd>([^<（]+)`).exec(html);
  assert.ok(m, `頂部找不到「${label}」`);
  return m[1].trim();
}

function footer() {
  const m = /<footer>KCar 企劃規格 · 規格版本 ([\d.]+)（現行）· (\d{4}-\d{2}-\d{2})<\/footer>/.exec(html);
  assert.ok(m, '頁尾格式不對（要是「KCar 企劃規格 · 規格版本 X（現行）· YYYY-MM-DD」）');
  return { spec: m[1], date: m[2] };
}

function historyRows() {
  const rows = [...history.matchAll(/<tr><td>([\d.]+)<\/td><td>(\d{4}-\d{2}-\d{2})<\/td><td>([\d.]*)<\/td>/g)]
    .map((m) => ({ spec: m[1], date: m[2], game: m[3] }));
  assert.ok(rows.length > 0, '版本歷史沒有任何一列');
  return rows;
}

const cmpVer = (a, b) => {
  const pa = a.split('.').map(Number), pb = b.split('.').map(Number);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const d = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (d) return d;
  }
  return 0;
};

// 6.2 賽道總覽：每列 [名稱, 代號, 難度, 主題, 一圈, 圈數, 半寬, 高低差, 爬升, 跳台, 捷徑省, 參考圈速]
function trackTable() {
  return [...section('6.2').matchAll(/<tr><td>(.*?)<\/tr>/g)].map((m) => m[1].split(/<\/td><td[^>]*>/).map(text));
}

// AC1：遊戲沒改，規格書標的遊戲版本就是 js/version.js；頂部、頁尾、版本歷史最新一列指的是同一版規格
test('spec_game_version_matches_version_js', () => {
  const top = meta('規格版本');
  const [newest] = historyRows();
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部「對應遊戲版本」跟 js/version.js 不同');
  assert.equal(newest.game, VERSION, '版本歷史最新一列的遊戲版本跟 js/version.js 不同');
  assert.equal(newest.spec, top, '版本歷史最新一列的規格版本跟頂部不同');
  assert.equal(footer().spec, top, '頁尾的規格版本跟頂部不同');
});

// AC2：本文不再寫死 5 條賽道、3 圈；寫到賽道數的地方都等於 tracks.js 的條數，6.2 的圈數等於 tracks.js
test('spec_track_count_and_laps_match_tracks_js', async (t) => {
  const plain = text(body);
  await t.test('no_stale_phrases', () => {
    for (const s of ['5 條賽道', '固定 3 圈', '目前都是 3 圈', '目前等於星等', '規定圈數（3 圈）', '一場 3 圈', '完成 3 圈', '3 圈的圈速', 'LAP 3/3']) {
      assert.ok(!plain.includes(s), `本文還有「${s}」`);
    }
    assert.ok(!/<th>圈數<\/th><td>\d+ 圈<\/td>/.test(body), '模式的「圈數」欄寫死了圈數，要照賽道設定');
  });
  await t.test('track_count_everywhere', () => {
    const counts = [...plain.matchAll(/(\d+) 條賽道/g)].map((m) => Number(m[1]));
    assert.ok(counts.length >= 2, '本文應該至少在第 1 章與 13.1 寫到賽道條數');
    for (const n of counts) assert.equal(n, TRACKS.length, `本文寫「${n} 條賽道」，tracks.js 有 ${TRACKS.length} 條`);
  });
  await t.test('laps_column_matches', () => {
    const rows = trackTable();
    assert.equal(rows.length, TRACKS.length, '6.2 賽道總覽的列數跟 tracks.js 不同');
    for (const meta of TRACKS) {
      const row = rows.find((r) => r[1] === meta.id);
      assert.ok(row, `6.2 沒有 ${meta.id}`);
      assert.equal(row[0], meta.name, `${meta.id} 名稱不同`);
      assert.equal(Number(row[5]), meta.laps, `${meta.name} 的圈數跟 tracks.js 不同`);
    }
  });
});

// AC3：13.4 的甩尾結束條件跟 4.4 一樣：放開甩尾鍵就結束，不管方向鍵
test('spec_drift_release_ends_drift', () => {
  const s44 = text(section('4.4'));
  const s134 = text(section('13.4'));
  assert.ok(s44.includes('甩尾鍵放開就結束，不管方向鍵'), '4.4 的甩尾結束條件不是「放開甩尾鍵就結束」');
  assert.ok(!s134.includes('兩者都放開'), '13.4 還寫「兩者都放開才結束」');
  assert.ok(!s134.includes('甩尾不結束'), '13.4 還寫壓著方向鍵甩尾不結束');
  assert.ok(/放開甩尾鍵就結束甩尾，方向鍵還壓著彎內也一樣/.test(s134), '13.4 沒有「放開甩尾鍵就結束甩尾，方向鍵還壓著彎內也一樣」');
});

// AC4：7.2 的 d 取 tracks.js 的 ai（沒寫＝星等），實際值表列滿每一條賽道，數字等於 race.js 的 rivalSkill
test('spec_ai_strength_table_matches_rivalSkill', () => {
  const s = section('7.2');
  assert.ok(/<code>ai<\/code>/.test(s) && text(s).includes('沒寫＝星等'), '7.2 沒寫明 d 取 tracks.js 的 ai（沒寫＝星等）');
  const rows = [...s.matchAll(/<tr><td>([^（<]+)（([\d.]+)）<\/td><td>(.*?)<\/td><\/tr>/g)];
  assert.equal(rows.length, TRACKS.length, `7.2 實際值表有 ${rows.length} 列，tracks.js 有 ${TRACKS.length} 條`);
  const names = rows.map((r) => r[1]);
  assert.deepEqual(names, TRACKS.map((m) => m.name), '7.2 實際值表的賽道順序要跟 6.1 首頁卡片順序（tracks.js）一樣');
  const near = (shown, want, what) => {
    const dec = (shown.split('.')[1] || '').length;
    assert.ok(Math.abs(Number(shown) - want) <= 0.5 * 10 ** -dec + 1e-9, `${what}：規格寫 ${shown}，rivalSkill 算出 ${want}`);
  };
  for (const [, name, d, cellsRaw] of rows) {
    const meta = TRACKS.find((m) => m.name === name);
    assert.equal(Number(d), aiLevel(meta), `${name} 的 d 跟 aiLevel 不同`);
    const cells = cellsRaw.split('</td><td>');
    assert.equal(cells.length, 6, `${name} 的欄數不對`);
    const sk = [0, 1, 2].map((i) => rivalSkill(aiLevel(meta), i));
    const cols = [
      ['極速倍率', (k) => k.speed], ['甩尾率', (k) => k.drift], ['控角率', (k) => k.angle],
      ['氮氣率', (k) => k.nitro], ['走線準度', (k) => k.line], ['捷徑率', (k) => Math.max(0, k.line - 0.6) * 2],
    ];
    cols.forEach(([label, f], c) => {
      const vals = cells[c].split('／');
      if (vals.length === 1) {
        // 三位一樣時只寫一個數（氮氣率）
        for (const k of sk) near(vals[0], f(k), `${name} ${label}`);
      } else {
        assert.equal(vals.length, 3, `${name} ${label} 要寫 Mochi／Azuki／Kinako 三個數`);
        vals.forEach((v, i) => near(v, f(sk[i]), `${name} ${label}（第 ${i + 1} 位）`));
      }
    });
  }
});

// AC5：頂部、頁尾、版本歷史最新一列的規格版本與日期一致，最新一列確實是最新版
test('spec_version_header_footer_history_consistent', () => {
  const top = meta('規格版本');
  const updated = meta('最後更新');
  const f = footer();
  const rows = historyRows();
  assert.equal(f.spec, top, '頁尾規格版本跟頂部不同');
  assert.equal(f.date, updated, '頁尾日期跟頂部「最後更新」不同');
  assert.equal(rows[0].spec, top, '版本歷史最新一列跟頂部規格版本不同');
  assert.equal(rows[0].date, updated, '版本歷史最新一列的日期跟頂部「最後更新」不同');
  for (const r of rows.slice(1)) assert.ok(cmpVer(rows[0].spec, r.spec) > 0, `版本歷史最上面 ${rows[0].spec} 不比 ${r.spec} 新`);
  assert.ok(cmpVer(top, '3.1.1') >= 0, `規格版本 ${top} 比 3.1.1 舊`);
});

// AC6：第 1 章的「一場多長」跟 6.2 賽道總覽算得出來的一致（短賽道跑 3 圈、長賽道跑 2 圈的長度與圈速範圍）
test('spec_overview_matches_track_table', () => {
  const m = /<tr><th>一場多長<\/th><td>(.*?)<\/td><\/tr>/.exec(body);
  assert.ok(m, '第 1 章找不到「一場多長」');
  const cell = text(m[1]);
  const rows = trackTable();
  const groups = new Map();
  for (const meta of TRACKS) {
    const r = rows.find((x) => x[1] === meta.id);
    assert.ok(r, `6.2 沒有 ${meta.id}`);
    const [lo, hi] = r[11].split('～').map(Number);
    const g = groups.get(meta.laps) || { km: [], lo: [], hi: [] };
    g.km.push(Number(r[4]) / 1000); g.lo.push(lo); g.hi.push(hi);
    groups.set(meta.laps, g);
  }
  assert.ok(groups.size >= 2, 'tracks.js 應該有 3 圈與 2 圈兩種賽道');
  for (const [laps, g] of groups) {
    const km = `${Math.min(...g.km).toFixed(1)}～${Math.max(...g.km).toFixed(1)} 公里`;
    const sec = `${Math.min(...g.lo)}～${Math.max(...g.hi)} 秒`;
    assert.ok(cell.includes(km), `「一場多長」沒寫到 ${laps} 圈賽道的長度 ${km}：${cell}`);
    assert.ok(cell.includes(`跑 ${laps} 圈`), `「一場多長」沒寫到「跑 ${laps} 圈」：${cell}`);
    assert.ok(cell.includes(sec), `「一場多長」沒寫到 ${laps} 圈賽道的圈速 ${sec}：${cell}`);
  }
});
