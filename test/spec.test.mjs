// 規格書（docs/spec.html）跟現行程式對得上：賽道數、圈數、電腦強度表、甩尾結束條件、版本標示；3.1.2 起再加長賽道長度、代駕極速、點煞側滑角、電腦空中轉向。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^spec_ai_strength_table_matches_rivalSkill$" test/spec.test.mjs   （只跑一支）
//
// 只比對「程式裡查得到的事實」（js/tracks.js、js/race.js、js/version.js），不比對文案。
// 本文只寫現況，所以〈版本歷史〉那一節（記的是過去改了什麼）不列入本文的字句檢查。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { TRACKS, aiLevel } from '../js/tracks.js';
import { rivalSkill } from '../js/race.js';
import { VERSION } from '../js/version.js';
import { P } from '../js/tuning.js';
import { Track } from '../js/track.js';
import { readTrackData } from '../server/load_track.mjs';
import { THEMES } from '../js/themes.js';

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

// 版本歷史裡指定規格版本那一列的 HTML（新版加在上面後，舊版的檢查改找自己那一列）
const historyRowOf = (ver) => {
  const start = history.indexOf(`<tr><td>${ver}</td>`);
  assert.ok(start >= 0, `版本歷史沒有 ${ver} 那一列`);
  return history.slice(start, history.indexOf('</td></tr>', start));
};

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
// 版本歷史最上面可以有「待實作」的列（遊戲版本填下一版）；最新一列「已實作」的遊戲版本是那版規格出來時的紀錄，
// 之後只修正遊戲、沒改規格時 js/version.js 會比它新，但不會比它舊
test('spec_game_version_matches_version_js', () => {
  const top = meta('規格版本');
  const rows = historyRows();
  const [newest] = rows;
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部「對應遊戲版本」跟 js/version.js 不同');
  const done = rows.findIndex((r) => /<span class="tag[^"]*">已實作<\/span>/.test(historyRowOf(r.spec)));
  assert.ok(done >= 0, '版本歷史沒有已實作的列');
  assert.ok(cmpVer(rows[done].game, VERSION) <= 0, `最新一列已實作的 ${rows[done].spec} 遊戲版本 ${rows[done].game} 比 js/version.js 的 ${VERSION} 新`);
  for (const r of rows.slice(0, done)) assert.ok(cmpVer(r.game, VERSION) > 0, `${r.spec} 還沒實作，遊戲版本 ${r.game} 應該比現在的 ${VERSION} 新`);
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

const NOT_TAKEN = '—（不走，7.5）';
const signed = (s) => Number(s.replace('−', '-')); // 規格的負號是「−」

// AC4：7.2 的 d 取 tracks.js 的 ai（沒寫＝星等），實際值表列滿每一條賽道，數字等於 race.js 的 rivalSkill
// 極速調整值那一欄等於 tracks.js 的 speedAdj（沒寫＝0）；表上的極速倍率已經加上調整值，直接跟 rivalSkill 算出的比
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
    const [adjCell, ...cells] = cellsRaw.split('</td><td>');
    assert.equal(cells.length, 6, `${name} 的欄數不對`);
    const adj = signed(adjCell);
    assert.equal(adj, meta.speedAdj ?? 0, `${name} 的極速調整值跟 tracks.js 不同：${adjCell}`);
    const sk = [0, 1, 2].map((i) => rivalSkill(aiLevel(meta), i, meta.speedAdj));
    const cols = [
      ['極速倍率', (k) => k.speed], ['甩尾率', (k) => k.drift], ['控角率', (k) => k.angle],
      ['氮氣率', (k) => k.nitro], ['走線準度', (k) => k.line], ['捷徑率', (k) => Math.max(0, k.line - 0.6) * 2],
    ];
    cols.forEach(([label, f], c) => {
      // 電腦不走捷徑的賽道（7.5）：捷徑率那格寫「不走」，不跟公式比；是哪兩條由 spec_shortcut_rate_not_taken 檢查
      if (label === '捷徑率' && cells[c] === NOT_TAKEN) return;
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

// ============================================================ 規格 3.1.2（US-002）：照程式補正 4 處規格
// 數字一律從程式算：tuning.js 的預設參數、server/server.mjs 的代駕、js/bot.js 的空中轉向、中心線量出來的一圈長度。

const DEG = Math.PI / 180;
const newestHistoryRow = () => {
  const start = history.indexOf('<tbody>') + '<tbody>'.length;
  return history.slice(start, history.indexOf('</td></tr>', start));
};

// 4.4 的甩尾轉向：車頭轉速目標＝max(0, driftTurn ＋ driftTurnSteer × 內外 ＋ 點煞加成)；穩定側滑角≈路線轉速 ÷ driftGrip，最大 driftSlipMax
const driftRate = (rel, brake) => Math.max(0, P.driftTurn + P.driftTurnSteer * rel + (brake ? P.brakeYaw : 0));
const steadySlipDeg = (rel, brake) => Math.min(P.driftSlipMax, driftRate(rel, brake) / P.driftGrip / DEG);

// 照 kart.js 的逐步更新（120 Hz）：從 rel0 的穩定甩尾，同一瞬間把方向改成 rel1 並按下點煞，回傳側滑角的最高值（度）
function brakeTransientPeakDeg(rel0, rel1) {
  const dt = 1 / 120;
  let steer = rel0, w = driftRate(rel0, false), slip = w / P.driftGrip, peak = 0;
  w += P.brakeKick * P.yawResp; // 按下瞬間甩頭
  for (let i = 0; i < 3 / dt; i++) {
    steer += (rel1 - steer) * Math.min(1, P.steerResponse * dt);
    w += (driftRate(steer, true) - w) * (1 - Math.exp(-P.yawResp * dt));
    slip = Math.min((slip + w * dt) * Math.exp(-P.driftGrip * dt), P.driftSlipMax * DEG);
    peak = Math.max(peak, slip / DEG);
  }
  return peak;
}

// AC1：3.1.2 只改規格、遊戲不變：最新一列是 3.1.2、遊戲版本就是 js/version.js、寫明遊戲不變；4.5 的點煞參數就是 tuning.js 的預設值
test('spec_3_1_2_game_unchanged', () => {
  const r312 = historyRows().find((r) => r.spec === '3.1.2');
  assert.ok(r312, '版本歷史沒有 3.1.2 那一列');
  assert.equal(r312.game, historyRows().find((r) => r.spec === '3.1.1').game, '3.1.2 的遊戲版本跟 3.1.1 不同（這一版遊戲不變）');
  assert.ok(text(historyRowOf('3.1.2')).includes('遊戲不變'), '3.1.2 那一列沒寫「遊戲不變」');
  const s45 = text(section('4.5'));
  assert.ok(s45.includes(`${P.brakeKick}（brakeKick）× ${P.yawResp} ＝${+(P.brakeKick * P.yawResp).toFixed(2)} rad/s`), '4.5 按下瞬間的甩頭跟 tuning.js 不同');
  assert.ok(s45.includes(`＋${P.brakeYaw} rad/s（brakeYaw）`), '4.5 按住時的轉速加成跟 tuning.js 不同');
  assert.ok(s45.includes(`每秒減 ${P.brakeDrag} m/s（brakeDrag）`), '4.5 點煞掉速跟 tuning.js 不同');
});

// AC2：6.1 與 13.6 的長賽道一圈上限是 4.4 公里；10 條賽道（以中心線量）都符合 6.1 的長度與圈數規則
test('spec_long_track_length_limit_4_4_km', async (t) => {
  const s61 = text(section('6.1'));
  const s136 = text(section('13.6'));
  const range = (s, key, where) => {
    const li = s.split('\n').find((l) => l.includes(key));
    assert.ok(li, `${where} 找不到「${key}」`);
    const m = /一圈 ([\d.]+)～([\d.]+) 公里/.exec(li);
    assert.ok(m, `${where} 的長賽道要求沒有「一圈 X～Y 公里」：${li}`);
    return [Number(m[1]), Number(m[2])];
  };
  const [lo, hi] = range(s61, '長賽道（6.8～6.12）的共通要求', '6.1');
  await t.test('limit_is_4_4', () => {
    assert.equal(hi, 4.4, `6.1 長賽道一圈上限寫 ${hi} 公里`);
    assert.deepEqual(range(s136, '長賽道（6.8～6.12）符合 6.1', '13.6'), [lo, hi], '13.6 的長賽道一圈範圍跟 6.1 不同');
  });
  await t.test('all_tracks_fit', () => {
    const m = /一圈 ([\d.]+) 公里以下的賽道跑 (\d+) 圈；([\d.]+) 公里以上的長賽道跑 (\d+) 圈/.exec(s61);
    assert.ok(m, '6.1 找不到圈數規則');
    const [shortMax, shortLaps, longMin, longLaps] = m.slice(1).map(Number);
    assert.equal(longMin, lo, '6.1 圈數規則的長賽道下限跟長賽道共通要求不同');
    for (const meta of TRACKS) {
      const km = new Track(readTrackData(root, meta.id)).length / 1000;
      if (meta.laps === longLaps) assert.ok(km >= lo && km <= hi, `${meta.name} 一圈 ${km.toFixed(3)} 公里，不在 6.1 的 ${lo}～${hi} 公里內`);
      else {
        assert.equal(meta.laps, shortLaps, `${meta.name} 的圈數 ${meta.laps} 不在 6.1 的規則裡`);
        assert.ok(km <= shortMax, `${meta.name} 一圈 ${km.toFixed(3)} 公里，超過 6.1 短賽道的 ${shortMax} 公里`);
      }
    }
  });
});

// AC3：7.8 寫明代駕車極速倍率固定 1、不套追趕（7.4 只作用在空位電腦），完賽後 0.85；跟 server/server.mjs 一致
test('spec_mp_substitute_driver_top_speed', () => {
  const src = readFileSync(join(root, 'server/server.mjs'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(src, /if \(r\.finishT != null\) k\.topMul = 0\.85;/, 'server.mjs 完賽後的極速倍率不是 0.85');
  assert.match(src, /else if \(r\.bot && lead > -1e9\) k\.topMul = r\.skill\.speed \+ Math\.max\(-0\.03, Math\.min\(0\.05, \(lead - k\.dist\) \/ 600\)\);/, 'server.mjs 的追趕不是只給空位電腦');
  assert.match(src, /else k\.topMul = r\.bot \? r\.skill\.speed : 1;/, 'server.mjs 代駕車的極速倍率不是固定 1');
  const s78 = text(section('7.8'));
  assert.ok(s78.includes('代駕車的極速倍率固定 1，不套追趕機制'), '7.8 沒寫「代駕車的極速倍率固定 1，不套追趕機制」');
  assert.ok(s78.includes('極速倍率固定 0.85'), '7.8 沒寫已完賽的車極速倍率固定 0.85');
  assert.ok(text(section('7.4')).includes('只作用在空位電腦'), '7.4 沒寫明多人連線的追趕只作用在空位電腦');
});

// AC4：4.5、4.7 的點煞側滑角照 tuning.js 算：外拉＋點煞在甜蜜區間內，不按／內切＋點煞超過上限；起點煞的短暫推高也照算
test('spec_point_brake_slip_angles_match_tuning', async (t) => {
  const s47 = section('4.7');
  const rows = [...s47.matchAll(/<tr><td>([^<]+)<\/td><td class="num">([^<]+)<\/td><td class="num">([^<]+)<\/td><td>([^<]+)<\/td><\/tr>/g)]
    .map((m) => m.slice(1).map(text));
  const ops = { '外拉': [-1, false], '不按方向': [0, false], '內切': [1, false], '外拉＋點煞': [-1, true], '不按方向＋點煞': [0, true], '內切＋點煞': [1, true] };
  await t.test('table_rows', () => {
    assert.deepEqual(rows.map((r) => r[0]).sort(), Object.keys(ops).sort(), '4.7 對照表要把點煞依方向拆成三列（外拉／不按方向／內切＋點煞）');
  });
  await t.test('table_values', () => {
    for (const [name, rate, slip, band] of rows) {
      assert.ok(ops[name], `4.7 對照表有不認得的一列「${name}」`);
      const [rel, brake] = ops[name];
      const want = driftRate(rel, brake);
      assert.ok(Math.abs(Number(rate) - want) < 1e-9, `4.7 ${name} 的路線轉速寫 ${rate}，tuning.js 算出 ${want}`);
      const deg = steadySlipDeg(rel, brake);
      if (deg >= P.driftSlipMax) assert.equal(slip, `${P.driftSlipMax}°（到上限）`, `4.7 ${name} 的側滑角應該到 ${P.driftSlipMax}° 上限`);
      else {
        const m = /^約 (\d+)°$/.exec(slip);
        assert.ok(m && Math.abs(Number(m[1]) - deg) <= 0.5, `4.7 ${name} 的側滑角寫 ${slip}，tuning.js 算出 ${deg.toFixed(1)}°`);
      }
      const inBand = deg >= P.driftBandMin && deg <= P.driftBandMax;
      assert.ok(band.startsWith(inBand ? '是' : '否'), `4.7 ${name} 在甜蜜區間？寫「${band}」，算出來${inBand ? '在' : '不在'}`);
      if (!inBand) assert.ok(band.includes(deg > P.driftBandMax ? '高於上限' : '低於下限'), `4.7 ${name} 掉出區間的方向寫錯：${band}`);
    }
    // 確認算出來的結果就是 Ken 決定照寫的現況
    assert.ok(steadySlipDeg(-1, true) >= P.driftBandMin && steadySlipDeg(-1, true) <= P.driftBandMax, '外拉＋點煞照 tuning.js 算不在甜蜜區間');
    assert.ok(steadySlipDeg(0, true) > P.driftBandMax && steadySlipDeg(1, true) > P.driftBandMax, '不按／內切＋點煞照 tuning.js 算沒超過上限');
  });
  await t.test('section_4_5', () => {
    const s45 = text(section('4.5'));
    assert.ok(!s45.includes('點煞時側滑角會超過甜蜜區間上限'), '4.5 還寫點煞一定超過甜蜜區間上限');
    assert.ok(s45.includes(`外拉＋點煞`) && s45.includes(`約 ${Math.round(steadySlipDeg(-1, true))}°`), `4.5 沒寫外拉＋點煞的穩定側滑角約 ${Math.round(steadySlipDeg(-1, true))}°`);
    const peak = Math.max(brakeTransientPeakDeg(-1, -1), brakeTransientPeakDeg(0, -1), brakeTransientPeakDeg(1, -1));
    assert.ok(s45.includes(`約 ${Math.round(peak)}°`), `4.5 沒寫起點煞瞬間甩頭讓外拉＋點煞的側滑角短暫衝到約 ${Math.round(peak)}°`);
  });
  await t.test('section_13_4', () => {
    assert.ok(!text(section('13.4')).includes('外拉或點煞時指針離開綠區'), '13.4 還寫點煞（不論方向）一定離開綠區');
  });
});

// AC5：7.3 的「空中」跟 js/bot.js 一致：只在沒打算甩尾時空中不按方向，甩尾中（含起甩小跳）照常按
test('spec_bot_air_steering_matches_bot_js', () => {
  const src = readFileSync(join(root, 'js/bot.js'), 'utf8').replace(/\r\n/g, '\n');
  const a = src.indexOf('    if (st.drifting) {');
  const b = src.indexOf("    } else {\n      this.set('drift', false);", a);
  assert.ok(a > 0 && b > a, 'bot.js 找不到甩尾中／沒甩尾兩段');
  assert.ok(!src.slice(a, b).includes('k.air'), 'bot.js 甩尾中那段有看空中');
  assert.match(src.slice(b), /this\.set\('left', !k\.air && err > 0\.04\);/, 'bot.js 沒甩尾時空中不按方向的寫法變了');
  const m = /<tr><td>空中<\/td><td>(.*?)<\/td><\/tr>/.exec(section('7.3'));
  assert.ok(m, '7.3 找不到「空中」這一列');
  const row = text(m[1]);
  assert.ok(row.includes('沒打算甩尾時不按方向'), `7.3 空中沒寫「沒打算甩尾時不按方向」：${row}`);
  assert.ok(row.includes('在空中也一樣'), `7.3 空中沒寫甩尾中在空中也照常按方向：${row}`);
});

// AC6：頂部規格 3.1.2、對應遊戲 3.0.1、最後更新 2026-12-10，頁尾一致，版本歷史最上面是 3.1.2（已實作、遊戲 3.0.1）
test('spec_version_3_1_2', () => {
  // 頂部、頁尾跟最新一列一致由 spec_version_header_footer_history_consistent 檢查；這裡只檢查 3.1.2 自己那一列
  assert.ok(cmpVer(meta('規格版本'), '3.1.2') >= 0, '頂部規格版本比 3.1.2 舊');
  assert.deepEqual(historyRows().find((r) => r.spec === '3.1.2'), { spec: '3.1.2', date: '2026-12-10', game: '3.0.1' });
  const row = historyRowOf('3.1.2');
  assert.ok(row.includes('<span class="tag ok">已實作</span>'), '3.1.2 的狀態不是「已實作」');
  assert.ok(text(row).includes('照程式補正 4 處規格'), '3.1.2 那一列沒寫「照程式補正 4 處規格」');
});

// ============================================================ 規格 3.1.3（US-003）：操作說明的點煞照實際寫
// 8.7 技巧裡點煞的說明要跟 4.5、4.7 一致：外拉＋點煞仍在綠區，不按方向或往彎內壓＋點煞才掉出綠區；代價是掉速。

// 8.7 技巧清單裡，以「<strong>名稱</strong>」開頭的那一條（純文字）
function helpTip(name) {
  const s87 = section('8.7');
  const m = new RegExp(`<li><strong>${name}</strong>([\\s\\S]*?)</li>`).exec(s87);
  assert.ok(m, `8.7 技巧找不到「${name}」那一條`);
  return text(m[1]);
}

// AC1：只改規格：3.1.3 這一版遊戲程式不動，4.5／4.7 依據的參數仍是 tuning.js 的預設值、對應遊戲版本仍是 js/version.js
test('spec_3_1_3_spec_only', () => {
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同（3.1.3 只改規格，遊戲不動）');
  const r = historyRows().find((x) => x.spec === '3.1.3');
  assert.ok(r, '版本歷史沒有 3.1.3 那一列');
  assert.equal(r.game, '3.0.2', '3.1.3 的遊戲版本應是 3.0.2（遊戲內說明在 3.0.2 照改）');
  const s47 = text(section('4.7'));
  for (const [op, rel] of [['外拉＋點煞', -1], ['不按方向＋點煞', 0], ['內切＋點煞', 1]]) {
    assert.ok(s47.includes(op + +driftRate(rel, true).toFixed(2)), `4.7 ${op} 的路線轉速跟 tuning.js 不同`);
  }
});

// AC2：8.7 點煞那條跟 4.5、4.7 一致：寫明代價是掉速；外拉＋點煞仍在綠區；不按方向或往彎內壓＋點煞會掉出綠區；不再寫點煞一定掉出綠區
test('spec_help_point_brake_matches_physics', async (t) => {
  const lo = P.driftBandMin, hi = P.driftBandMax;
  await t.test('physics_backs_the_text', () => {
    const out = steadySlipDeg(-1, true);
    assert.ok(out >= lo && out <= hi, `外拉＋點煞 ${out.toFixed(1)}° 不在 ${lo}～${hi}°`);
    assert.ok(steadySlipDeg(0, true) > hi, '不按方向＋點煞沒有超過甜蜜區間上限');
    assert.ok(steadySlipDeg(1, true) > hi, '內切＋點煞沒有超過甜蜜區間上限');
  });
  await t.test('brake_tip', () => {
    const tip = helpTip('點煞');
    assert.ok(tip.includes('掉速'), '點煞那條沒寫代價是掉速');
    assert.match(tip, /外拉[^。；]*綠區/, '點煞那條沒寫往外拉時還在綠區');
    assert.doesNotMatch(tip, /外拉[^。；]*掉出綠區/, '點煞那條寫成外拉＋點煞會掉出綠區');
    assert.match(tip, /不按方向[^。；]*彎內[^。；]*掉出綠區/, '點煞那條沒寫不按方向或往彎內壓＋點煞會掉出綠區');
  });
  await t.test('no_blanket_claim', () => {
    const s87 = text(section('8.7'));
    assert.ok(!s87.includes('掉速、掉出綠區'), '8.7 還寫點煞「掉速、掉出綠區」');
    assert.ok(!s87.includes('都會掉出綠區'), '8.7 還寫「都會掉出綠區」');
    assert.ok(!/點煞角度太大/.test(s87), '8.7 還寫「點煞角度太大」（沒分方向）');
    const t1 = helpTip('甩尾與綠區');
    assert.match(t1, /不按方向或往彎內壓都在綠區/, '甩尾與綠區那條沒寫不按方向、往彎內壓在綠區');
    assert.match(t1, /外拉[^。；]*掉出綠區/, '甩尾與綠區那條沒寫只往外拉會掉出綠區');
  });
});

// AC3：規格 3.1.3：頂部、頁尾、版本歷史最上面一列；3.1.3 的遊戲版本 3.0.2
// （3.1.3 的狀態與頂部「對應遊戲版本」改由 US-005 的 spec_3_1_3_implemented_in_3_0_2 檢查：US-003 時是待實作／3.0.1，US-005 升版後是已實作／3.0.2）
// （3.1.4 起頂部、頁尾、最上面一列換成新版：頂部與頁尾跟最新一列一致由 spec_version_header_footer_history_consistent 檢查，這裡只檢查 3.1.3 自己那一列）
test('spec_version_3_1_3', () => {
  assert.ok(cmpVer(meta('規格版本'), '3.1.3') >= 0, '頂部規格版本比 3.1.3 舊');
  assert.deepEqual(historyRows().find((r) => r.spec === '3.1.3'), { spec: '3.1.3', date: '2026-12-10', game: '3.0.2' });
  const row = historyRowOf('3.1.3');
  assert.ok(text(row).includes('遊戲內點煞說明照實際行為改（Ken 2026-12-10 要求）'), '3.1.3 那一列沒寫「遊戲內點煞說明照實際行為改（Ken 2026-12-10 要求）」');
  assert.ok(text(row).includes('8.7'), '3.1.3 那一列沒寫改了 8.7');
});

// ============================================================ US-005：升版號 3.0.2（遊戲內點煞說明照實際改，規格 3.1.3）

// （之後的版本會再升版號：目前版本只檢查不比 3.0.2 舊，3.0.2 這個數字只在 3.1.3、3.1.4 自己那一列檢查）

// AC1：js/version.js 不比 3.0.2 舊
test('version_js_is_3_0_2', () => {
  assert.ok(cmpVer(VERSION, '3.0.2') >= 0, `js/version.js 的 ${VERSION} 比 3.0.2 舊`);
});

// AC2：頂部對應遊戲版本不比 3.0.2 舊；版本歷史 3.1.3 那列已實作、遊戲版本 3.0.2；12.4 寫的目前版本號與首頁顯示就是 js/version.js
test('spec_3_1_3_implemented_in_3_0_2', () => {
  assert.ok(cmpVer(meta('對應遊戲版本'), '3.0.2') >= 0, '頂部對應遊戲版本比 3.0.2 舊');
  const r = historyRows().find((x) => x.spec === '3.1.3');
  assert.ok(r, '版本歷史沒有 3.1.3 那一列');
  assert.equal(r.game, '3.0.2', '3.1.3 那一列的遊戲版本不是 3.0.2');
  const row = historyRowOf('3.1.3');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.1.3 的狀態不是「已實作」');
  assert.doesNotMatch(row, /待實作/, '3.1.3 那一列還標「待實作」');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC3：版本一致：頂部對應遊戲版本就是 js/version.js（不比 3.0.2 舊）；3.1.4 那一列的遊戲版本是 3.0.2，它與更舊的列沒有待實作的，本文不再寫舊版號 3.0.1
test('spec_and_game_version_consistent_3_0_2', () => {
  assert.ok(cmpVer(VERSION, '3.0.2') >= 0, `js/version.js 的 ${VERSION} 比 3.0.2 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const rows = historyRows();
  // 3.2.0 起最上面可以有待實作的新版：這裡看 3.1.4（3.0.2 的最後一版規格）那一列與它以下的舊版
  const at = rows.findIndex((r) => r.spec === '3.1.4');
  assert.ok(at >= 0, '版本歷史沒有 3.1.4 那一列');
  assert.equal(rows[at].game, '3.0.2', '3.1.4 那一列的遊戲版本不是 3.0.2');
  for (const r of rows.slice(at)) assert.doesNotMatch(historyRowOf(r.spec), /<span class="tag[^"]*">待實作<\/span>/, `版本歷史 ${r.spec} 還是待實作`);
  assert.ok(!text(body).includes('3.0.1'), '本文還寫著舊版號 3.0.1');
});

// ============================================================ 規格 3.1.4（US-007）：7.6 起步噴照程式寫明代駕車沒有

// AC1：只改規格：3.1.4 這一版遊戲不變，頂部對應遊戲版本仍是 js/version.js（不比 3.0.2 舊），3.1.4 那一列已實作、遊戲版本 3.0.2、寫明遊戲不變
test('spec_3_1_4_spec_only', () => {
  assert.ok(cmpVer(VERSION, '3.0.2') >= 0, `js/version.js 的 ${VERSION} 比 3.0.2 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const r = historyRows().find((x) => x.spec === '3.1.4');
  assert.ok(r, '版本歷史沒有 3.1.4 那一列');
  assert.equal(r.game, '3.0.2', '3.1.4 那一列的遊戲版本不是 3.0.2');
  assert.equal(r.game, historyRows().find((x) => x.spec === '3.1.3').game, '3.1.4 的遊戲版本跟 3.1.3 不同（這一版遊戲不變）');
  assert.ok(text(historyRowOf('3.1.4')).includes('遊戲不變'), '3.1.4 那一列沒寫「遊戲不變」');
});

// AC2：7.6 寫明單機競賽電腦與多人連線空位電腦有起步噴、代駕車沒有；跟 js/main.js（單機：所有非玩家）、server/server.mjs（只有 r.bot）一致
test('spec_start_boost_bots_match_server', () => {
  const server = readFileSync(join(root, 'server/server.mjs'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(server, /if \(r\.bot && tick === R\.goTick && Math\.random\(\) < 0\.3 \+ R\.meta\.difficulty \* 0\.12\) k\.addBoost\(P\.startBoost, 1\.0, 'start'\);/, 'server.mjs 的電腦起步噴不是只給空位電腦（r.bot）');
  const main = readFileSync(join(root, 'js/main.js'), 'utf8').replace(/\r\n/g, '\n');
  assert.match(main, /for \(const r of race\.racers\) if \(!r\.isPlayer && Math\.random\(\) < 0\.3 \+ G\.meta\.difficulty \* 0\.12\) r\.kart\.addBoost\(P\.startBoost, 1\.0, 'start'\);/, 'main.js 單機電腦的起步噴不是給所有電腦');
  const s76 = text(section('7.6'));
  assert.ok(s76.includes('單機競賽的電腦與多人連線的空位電腦，每場在 GO 時以「0.3 ＋ 星等 × 0.12」的機率觸發起步噴'), '7.6 沒寫明單機競賽的電腦與多人連線的空位電腦有起步噴');
  assert.ok(s76.includes('多人連線的代駕車（7.8）沒有起步噴'), '7.6 沒寫明代駕車沒有起步噴');
  assert.ok(!s76.includes('多人連線中的電腦'), '7.6 還寫「多人連線中的電腦」（會被讀成代駕車也有）');
});

// AC3：3.1.4 那一列：2026-12-10、已實作、遊戲 3.0.2
// （3.2.0 起頂部、頁尾、最上面一列換成新版：三處一致由 spec_version_header_footer_history_consistent 檢查，這裡只檢查 3.1.4 自己那一列）
test('spec_version_3_1_4', () => {
  assert.ok(cmpVer(meta('規格版本'), '3.1.4') >= 0, '頂部規格版本比 3.1.4 舊');
  assert.ok(cmpVer(meta('對應遊戲版本'), '3.0.2') >= 0, '頂部對應遊戲版本比 3.0.2 舊');
  assert.deepEqual(historyRows().find((r) => r.spec === '3.1.4'), { spec: '3.1.4', date: '2026-12-10', game: '3.0.2' });
  const row = historyRowOf('3.1.4');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.1.4 的狀態不是「已實作」');
  assert.match(row, /<\/td><td>7\.6<\/td><td>/, '3.1.4 那一列的章節不是 7.6');
  assert.ok(text(row).includes('7.6 起步噴照程式寫明代駕車沒有（Ken 2026-12-10），遊戲不變'), '3.1.4 那一列沒寫「7.6 起步噴照程式寫明代駕車沒有（Ken 2026-12-10），遊戲不變」');
});

// AC4：3.1.4 之後整份規格仍跟遊戲一致：3.1.4 與更舊的版本沒有待實作的列、3.1.4 比底下各列都新、從 3.1.4 往下最新一列已實作的遊戲版本是 3.0.2
// （整張表最新一列已實作的遊戲版本就是 js/version.js，由 spec_game_version_matches_version_js 檢查）
test('spec_3_1_4_consistent_with_game', () => {
  const rows = historyRows();
  const at = rows.findIndex((r) => r.spec === '3.1.4');
  assert.ok(at >= 0, '版本歷史沒有 3.1.4 那一列');
  for (const r of rows.slice(0, at)) assert.ok(cmpVer(r.spec, '3.1.4') > 0, `${r.spec} 排在 3.1.4 上面，但不比它新`);
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.1.4', r.spec) > 0, `3.1.4 不比 ${r.spec} 新`);
  for (const r of rows.slice(at)) assert.doesNotMatch(historyRowOf(r.spec), /<span class="tag[^"]*">待實作<\/span>/, `版本歷史 ${r.spec} 還是待實作`);
  const done = rows.slice(at).find((r) => /<span class="tag[^"]*">已實作<\/span>/.test(historyRowOf(r.spec)));
  assert.equal(done.game, '3.0.2', '從 3.1.4 往下最新一列已實作的遊戲版本不是 3.0.2');
  assert.equal(footer().spec, meta('規格版本'), '頁尾的規格版本跟頂部不同');
});

// ============================================================ 規格 3.2.0（US-010）：天空改成卡通風格，取代照片天空

// AC1：11.2 的 3D 場景寫明卡通天空與標準、本文不再寫照片天空；各賽道的天空列滿 tracks.js 每一條，時段天氣跟 6.2 的主題一致
test('spec_cartoon_sky_standard', () => {
  const s112 = section('11.2');
  const at = s112.indexOf('<li><strong>3D 場景</strong>');
  assert.ok(at >= 0, '11.2 沒有「3D 場景」');
  const scene = text(s112.slice(at, s112.indexOf('<li><strong>卡丁車</strong>')));
  assert.ok(scene.includes('卡通天空'), '3D 場景沒寫卡通天空');
  assert.ok(!text(body).includes('照片天空'), '本文還寫「照片天空」');
  for (const w of ['看不出是照片', '飽和、乾淨的漸層', '圓潤、成團', '兩到三階明暗', '每個主題一張', '陰影倒向太陽的反方向', '霧的顏色跟天空的地平線同色', '整體明亮鮮豔', '看得清楚路面、路邊與車']) {
    assert.ok(scene.includes(w), `3D 場景的天空標準沒寫「${w}」`);
  }
  const rows = [...s112.matchAll(/<tr><td>(.*?)<\/td><td>(.*?)<\/td><td>(.*?)<\/td><\/tr>/g)].map((m) => m.slice(1).map(text));
  assert.deepEqual(rows.map((r) => r[0]).sort(), TRACKS.map((t) => t.name).sort(), '各賽道的天空沒有剛好列滿 tracks.js 的賽道');
  const themes = new Map(trackTable().map((c) => [c[0], c[3]]));
  for (const [name, when, look] of rows) {
    const theme = themes.get(name);
    const word = ['白天', '午後', '傍晚', '清晨', '夜晚', '陰天', '晴天', '火燒雲'].find((w) => theme.includes(w));
    assert.ok(word && when.includes(word), `${name} 的天空「${when}」跟 6.2 的主題「${theme}」不一致`);
    assert.ok(look.length > 0, `${name} 沒寫天空的樣子`);
  }
});

// AC2：13.11 有卡通天空的驗收標準（風格、主題、太陽、霧、接縫、清晰度），每條都寫怎麼看或怎麼量，量的那幾條有數字門檻
test('spec_cartoon_sky_acceptance', () => {
  const items = [...section('13.11').matchAll(/<li><strong>(天空[^<]*)<\/strong>（(怎麼[看量])：([\s\S]*?)<\/li>/g)].map((m) => ({ name: m[1], how: m[2], what: text(m[3]) }));
  const all = [...section('13.11').matchAll(/<li><strong>天空/g)];
  assert.equal(items.length, all.length, '13.11 有天空的驗收標準沒寫怎麼看或怎麼量');
  for (const [name, how, need] of [
    ['天空風格', '怎麼看', ['漸層', '圓潤成團', '兩到三階明暗', '像照片']],
    ['天空的主題', '怎麼看', ['時段、天氣、顏色']],
    ['天空的太陽與陰影', '怎麼量', ['sunDir', '小於 10 度', '太陽的反方向']],
    ['天空與霧、遠景', '怎麼量', ['horizon', '小於 12', '遠山']],
    ['天空的接縫', '怎麼量', ['最左與最右', '小於 3']],
    ['天空下的清晰度', '怎麼看', ['路面', '車', '夜晚、陰天、火山']],
  ]) {
    const it = items.find((x) => x.name === name);
    assert.ok(it, `13.11 沒有「${name}」`);
    assert.equal(it.how, how, `「${name}」沒寫「${how}」`);
    for (const w of need) assert.ok(it.what.includes(w), `「${name}」沒寫「${w}」`);
  }
});

// AC3：版本歷史有 3.2.0 一列（2026-12-22、遊戲版本 3.1.0），排在所有舊版上面；頂部、頁尾、最上面一列一致
// 狀態跟著 js/version.js：遊戲還沒到 3.1.0 是「待實作」，到了是「已實作」
test('spec_version_3_2_0', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.0') >= 0, `頂部規格版本 ${top} 比 3.2.0 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.0');
  assert.ok(at >= 0, '版本歷史沒有 3.2.0 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.0', date: '2026-12-22', game: '3.1.0' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.0', r.spec) > 0, `3.2.0 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.0');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)[1];
  assert.equal(status, cmpVer(VERSION, '3.1.0') < 0 ? '待實作' : '已實作', '3.2.0 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>11\.2、13\.11<\/td><td>/, '3.2.0 那一列的章節不是 11.2、13.11');
  assert.ok(text(row).includes('天空改成卡通風格'), '3.2.0 那一列沒寫「天空改成卡通風格」');
});

// ============================================================ 規格 3.2.1（US-013）：遠山的顏色可以跟天空分開，由每條賽道自己設定

// AC1：11.2 光線一致：霧色跟地平線同色照舊；遠山可以跟天空分開、每條賽道自己設定吃多少霧；淡進天空只限沒設的賽道
test('spec_mountain_color_per_track', () => {
  const m = /<li><strong>光線一致<\/strong>：([\s\S]*?)<\/li>/.exec(section('11.2'));
  assert.ok(m, '11.2 沒有「光線一致」');
  const s = text(m[1]);
  for (const w of ['霧的顏色跟天空的地平線同色', '遠山的顏色可以跟天空分開', '一眼看得出是山', '由每條賽道自己設定', 'mountainFog', '沒設的賽道遠山淡進天空']) {
    assert.ok(s.includes(w), `11.2 光線一致沒寫「${w}」`);
  }
  assert.ok(!s.includes('霧和遠景的顏色'), '11.2 還規定遠景一律跟地平線同色');
});

// AC2：13.11「天空與霧、遠景」：霧色的量法照舊；設了 mountainFog 的賽道量遠山山腰跟 horizon 的色差（至少 40）；沒設的照舊淡進天空
test('spec_mountain_color_acceptance', () => {
  const m = /<li><strong>天空與霧、遠景<\/strong>（怎麼量：([\s\S]*?)<\/li>/.exec(section('13.11'));
  assert.ok(m, '13.11 沒有「天空與霧、遠景」，或沒寫怎麼量');
  const s = text(m[1]), at = s.indexOf('設了 mountainFog 的賽道'), un = s.indexOf('沒設的賽道');
  assert.ok(at >= 0, '沒寫「設了 mountainFog 的賽道」');
  assert.ok(un > at, '沒寫「沒設的賽道」怎麼量');
  assert.ok(s.slice(0, at).includes('相差小於 12'), '霧色 horizon 相差小於 12 的量法不見了');
  for (const w of ['櫻花古都', '照遊戲的霧算完後', '遠山山腰', '跟 horizon 相差至少 40', '0～255', '直線距離']) {
    assert.ok(s.slice(at, un).includes(w), `設了 mountainFog 的賽道沒寫「${w}」`);
  }
  assert.ok(s.slice(un).includes('遠山淡進天空，沒有硬邊'), '沒設的賽道沒寫照舊淡進天空');
});

// AC3：版本歷史有 3.2.1 一列（2026-12-22、遊戲版本 3.1.0），排在所有舊版上面；頂部、頁尾、最上面一列一致
// 狀態跟著 js/version.js：遊戲還沒到 3.1.0 是「待實作」，到了是「已實作」
test('spec_version_3_2_1', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.1') >= 0, `頂部規格版本 ${top} 比 3.2.1 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.1');
  assert.ok(at >= 0, '版本歷史沒有 3.2.1 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.1', date: '2026-12-22', game: '3.1.0' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.1', r.spec) > 0, `3.2.1 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.1');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)[1];
  assert.equal(status, cmpVer(VERSION, '3.1.0') < 0 ? '待實作' : '已實作', '3.2.1 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>11\.2、13\.11<\/td><td>/, '3.2.1 那一列的章節不是 11.2、13.11');
  assert.ok(text(row).includes('遠山的顏色可以跟天空分開'), '3.2.1 那一列沒寫「遠山的顏色可以跟天空分開」');
});

// ============================================================ US-015：升版號 3.1.0（新車、卡通天空、遠山，規格 3.2.0 與 3.2.1）
// 之後還會升版：目前版本只檢查不比 3.1.0 舊，其餘跟 js/version.js 比；3.1.0 這個數字只在 3.2.0、3.2.1 自己那一列檢查。

// AC1：js/version.js 升到 3.1.0；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致，本文不再寫舊版號 3.0.2
test('version_3_1_0_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.1.0') >= 0, `js/version.js 的 ${VERSION} 比 3.1.0 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
  assert.ok(!text(body).includes('3.0.2'), '本文還寫著舊版號 3.0.2');
});

// AC2：版本歷史 3.2.0、3.2.1 兩列已實作、遊戲版本 3.1.0；整張表沒有遊戲已經出了卻還標待實作的列
// （3.2.1 與更舊的列一律不能待實作；之後新加在上面的規格可以待實作，但遊戲版本要比 js/version.js 新）
test('spec_3_2_0_and_3_2_1_implemented_in_3_1_0', () => {
  const rows = historyRows();
  for (const ver of ['3.2.0', '3.2.1']) {
    const r = rows.find((x) => x.spec === ver);
    assert.ok(r, `版本歷史沒有 ${ver} 那一列`);
    assert.equal(r.game, '3.1.0', `${ver} 那一列的遊戲版本不是 3.1.0`);
    assert.match(historyRowOf(ver), /<span class="tag ok">已實作<\/span>/, `${ver} 的狀態不是「已實作」`);
  }
  for (const r of rows) {
    if (!/<span class="tag[^"]*">待實作<\/span>/.test(historyRowOf(r.spec))) continue;
    assert.ok(cmpVer(r.spec, '3.2.1') > 0, `版本歷史 ${r.spec} 還是待實作`);
    assert.ok(cmpVer(r.game, VERSION) > 0, `${r.spec} 標待實作，但遊戲已經是 ${VERSION}`);
  }
});

// ============================================================ US-020：升版號 3.2.0（椰林海灘新場景、櫻花古都後段、車與雪地小修，規格 3.2.2）
// 之後還會升版：目前版本只檢查不比 3.2.0 舊，其餘跟 js/version.js 比；3.2.0（遊戲）只在規格 3.2.2 自己那一列檢查。

// AC1：js/version.js 升到 3.2.0；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_0_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.0') >= 0, `js/version.js 的 ${VERSION} 比 3.2.0 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史有 3.2.2 一列（2026-12-23、遊戲版本 3.2.0、已實作），排在所有舊版上面；頂部、頁尾、最上面一列一致
test('spec_version_3_2_2', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.2') >= 0, `頂部規格版本 ${top} 比 3.2.2 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  assert.equal(rows[0].date, meta('最後更新'), '版本歷史最上面一列的日期跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.2');
  assert.ok(at >= 0, '版本歷史沒有 3.2.2 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.2', date: '2026-12-23', game: '3.2.0' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.2', r.spec) > 0, `3.2.2 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.2');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.2 的狀態不是「已實作」');
  assert.match(row, /<\/td><td>8\.1、13\.11<\/td><td>/, '3.2.2 那一列的章節不是 8.1、13.11');
  for (const w of ['椰林海灘換成新場景做法', 'mountainFog']) assert.ok(text(row).includes(w), `3.2.2 那一列沒寫「${w}」`);
});

// AC3：13.11 的 mountainFog 名單就是程式裡真的設了的賽道（天空與霧用 layout 的 look，沒寫就用 theme）；
// 斷崖海岸只有 Blender 物件共用椰林海灘的主題，天空與霧是自己的 coast 設定。
// 規格 3.2.6 起名單有斷崖海岸，遊戲 3.3.0 才實作：在那之前 js/themes.js 的 coast 設了沒設都可以，3.3.0 起一定要設；
// 規格 3.2.7 加的楓紅峽谷同一個做法，遊戲 3.4.0 起一定要設
test('spec_mountain_fog_track_list', () => {
  const m = /<li><strong>天空與霧、遠景<\/strong>([\s\S]*?)<\/li>/.exec(section('13.11'));
  assert.ok(m, '13.11 沒有「天空與霧、遠景」');
  const s = text(m[1]);
  const list = /設了 mountainFog 的賽道（目前是([^）]+)）/.exec(s);
  assert.ok(list, '13.11 沒列出設了 mountainFog 的賽道');
  const lookOf = (id) => { const d = readTrackData(root, id); return THEMES[d.look] ? d.look : d.theme; };
  const names = TRACKS.filter((t) => THEMES[lookOf(t.id)].mountainFog !== undefined).map((t) => t.name);
  for (const n of ['櫻花古都', '雪國山道', '椰林海灘']) assert.ok(names.includes(n), `js/themes.js 的${n}沒設 mountainFog`);
  const since = { 斷崖海岸: '3.3.0', 楓紅峽谷: '3.4.0' };
  const pending = Object.keys(since).filter((n) => cmpVer(VERSION, since[n]) < 0);
  const settled = (a) => a.filter((n) => !pending.includes(n)).sort();
  assert.deepEqual(settled(list[1].split('、')), settled(names), '13.11 的名單跟 js/themes.js 設了 mountainFog 的賽道不同');
  assert.equal(readTrackData(root, 'coast').theme, 'beach', '斷崖海岸的物件主題不是椰林海灘的 beach');
  assert.equal(lookOf('coast'), 'coast', '斷崖海岸的天空與霧不是自己的 coast 設定');
  for (const w of ['斷崖海岸的 Blender 物件', '共用椰林海灘的主題', '自己的 coast 設定']) {
    assert.ok(s.includes(w), `13.11 的斷崖海岸沒寫「${w}」`);
  }
});

// 8.1：車速、集氣條的位置照 js/hud.js（BUG-004 之後車速移到集氣條左端上方）
test('spec_hud_speed_and_gauge_position', () => {
  const s = section('8.1');
  assert.ok(s.includes('<tr><td>車速</td><td>集氣條左端上方</td>'), '8.1 車速的位置不是「集氣條左端上方」');
  assert.ok(s.includes('<tr><td>集氣條</td><td>畫面下方中央</td>'), '8.1 集氣條的位置不是「畫面下方中央」');
});

// ============================================================ 規格 3.2.3（US-021）：電腦車手少卡住、火山難度照現況
const has = (s, words, where) => { for (const w of words) assert.ok(s.includes(w), `${where}沒寫「${w}」`); };

// AC1：7.3 急彎一定甩、7.5 電腦不走的三條捷徑、7.7 在捷徑上看沿捷徑前進的距離
test('spec_bot_sharp_turn_shortcut_stuck_rules', async (t) => {
  await t.test('sharp_turn_always_drifts', () => {
    const m = /<tr><td>判斷要不要甩<\/td><td>(.*?)<\/td><\/tr>/.exec(section('7.3'));
    assert.ok(m, '7.3 找不到「判斷要不要甩」這一列');
    const s = text(m[1]);
    has(s, [
      '轉角 > 1.2 rad（約 69°）一定甩', '0.75～1.2 rad（約 43°～69°）以甩尾率決定甩不甩',
      '這段期間轉角變成大於 1.2 rad，就改成甩', '甩尾率設成 0 時', '完全不甩',
    ], '7.3 ');
    assert.ok(!s.includes('決定不甩就這個彎都不甩'), '7.3 還寫「決定不甩就這個彎都不甩」');
    for (const [rad, deg] of [[1.2, 69], [0.75, 43]]) assert.equal(Math.round(rad * 180 / Math.PI), deg, `${rad} rad 換算的度數不對`);
  });
  await t.test('three_shortcuts_not_taken', () => {
    const first = /<li>(.*?)<\/li>/.exec(section('7.5'));
    has(text(first[1]), [
      '電腦不走三條捷徑', '熔岩火山的窄石橋（6.7）', '斷崖海岸的兩條（燈塔草坡小徑、漁村巷弄，6.8）', '經過入口照主線開', '玩家不受影響',
    ], '7.5 第一條');
  });
  await t.test('stuck_uses_shortcut_progress', () => {
    const s = text(section('7.7'));
    has(s, [
      '3 秒內前進不到 6 公尺就自己重生', '在主線上看沿主線的累計距離', '開上捷徑後看沿捷徑前進的距離', '離開捷徑時重新計算', '倒數中不計',
    ], '7.7 ');
    assert.ok(!s.includes('3 秒內累計前進不到'), '7.7 還寫只看累計距離的舊規則');
  });
});

// AC2：13.6 卡住次數的上限、13.7 火山「普通」拿第 1 的上限
test('spec_stuck_and_volcano_win_limits', () => {
  const s136 = text(section('13.6'));
  has(s136, [
    '斷崖海岸、楓紅峽谷、天際高架、雪峰速降、雲海絕嶺：各 200 場，平均每 5 場不超過 1 次（200 場 40 次以內）',
    '熔岩火山：200 場，平均每 10 場不超過 3 次（200 場 60 次以內）',
    '「完美」「普通」分開算', '四台車合計', '掉進缺口的比例在 1% 以內',
  ], '13.6 ');
  assert.ok(!s136.includes('跑完全程不卡住'), '13.6 還寫「跑完全程不卡住」');
  const s137 = text(section('13.7'));
  has(s137, [
    'node tools/sim.mjs race beach volcano 200', '「普通」自動駕駛拿第 1 的場次過半',
    '熔岩火山（★5）上「普通」自動駕駛拿第 1 不超過四成（200 場 80 場以內）',
    '7.5 列的三條不走', '雲海絕嶺（★5）走捷徑的比例明顯高於椰林海灘（★1）',
    'node tools/sim.mjs race beach volcano 200 adj=1',
  ], '13.7 ');
  assert.ok(!s137.includes('拿不到第 1'), '13.7 還寫火山「普通」拿不到第 1');
});

// AC3：7.2 的表只有斷崖海岸、熔岩火山的捷徑率是「不走」，其他賽道照公式（跟 rivalSkill 比）
test('spec_shortcut_rate_not_taken', () => {
  const s = section('7.2');
  has(text(s), ['遇到該甩、但還不到「一定甩」的彎，會甩的機率（7.3）', '每次經過捷徑入口走捷徑的機率（電腦不走的捷徑見 7.5）'], '7.2 ');
  const rows = [...s.matchAll(/<tr><td>([^（<]+)（[\d.]+）<\/td><td>(.*?)<\/td><\/tr>/g)];
  const rate = new Map(rows.map((r) => [r[1], r[2].split('</td><td>').at(-1)]));
  assert.equal(rate.size, TRACKS.length, '7.2 實際值表的列數跟 tracks.js 不同');
  for (const meta of TRACKS) {
    const cell = rate.get(meta.name);
    if (['coast', 'volcano'].includes(meta.id)) { assert.equal(cell, NOT_TAKEN, `${meta.name}的捷徑率不是「${NOT_TAKEN}」`); continue; }
    const vals = cell.split('／').map(Number);
    assert.equal(vals.length, 3, `${meta.name}的捷徑率要寫三個數：${cell}`);
    vals.forEach((v, i) => {
      const want = Math.max(0, rivalSkill(aiLevel(meta), i).line - 0.6) * 2;
      assert.ok(Math.abs(v - want) <= 0.005 + 1e-9, `${meta.name}捷徑率第 ${i + 1} 位：規格寫 ${v}，程式算出 ${want}`);
    });
  }
});

// AC4：版本歷史有 3.2.3 一列（2026-12-23、遊戲版本 3.2.1），狀態跟著 js/version.js；頂部、頁尾、最上面一列一致
test('spec_version_3_2_3', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.3') >= 0, `頂部規格版本 ${top} 比 3.2.3 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.3');
  assert.ok(at >= 0, '版本歷史沒有 3.2.3 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.3', date: '2026-12-23', game: '3.2.1' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.3', r.spec) > 0, `3.2.3 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.3');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.2.1') < 0 ? '待實作' : '已實作', '3.2.3 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>7\.2、7\.3、7\.5、7\.7、8\.2、13\.6、13\.7<\/td><td>/, '3.2.3 那一列的章節不對');
  has(text(row), ['電腦車手少卡住，火山難度照現況寫', '彈出文字的讓位照現行程式寫'], '3.2.3 那一列');
});

// AC5：8.2 寫明彈出文字會讓開，而且跟 js/hud.js 的 popupY() 一樣（hud.js 要 PixiJS，Node 不能 import，取那個方法的原始碼來跑）
test('spec_popup_gives_way', () => {
  has(text(section('8.2')), [
    '不同類的彈出文字快疊到時，新出現的那則自動往上或往下讓開', '已經在畫面上的不會被推開',
    '平常位置比對方高的往上讓，上面放不下才改往下', '平常位置比對方低的往下讓',
  ], '8.2 ');
  const src = readFileSync(join(root, 'js/hud.js'), 'utf8').replace(/\r\n/g, '\n');
  const a = src.indexOf('\n  popupY(size, life, dy) {');
  const b = src.indexOf('\n  }\n', a);
  assert.ok(a > 0 && b > a, 'js/hud.js 找不到 popupY()');
  const rise = Number(/const POPUP_RISE = ([\d.]+);/.exec(src)[1]);
  const { popupY } = new Function('POPUP_RISE', `return {${src.slice(a, b)}\n  }};`)(rise);
  const put = (H, dy, others) => popupY.call({ scale: 1, H, popups: others.map((p) => ({ t: 0, size: 40, ...p })) }, 40, 1, dy);
  const old = { y: 300, dy: 0 };
  assert.equal(put(1000, 0, []), 300, '沒有別的文字時不在平常的高度');
  assert.equal(put(1000, 200, [old]), 500, '離得夠遠時不該讓');
  assert.ok(put(1000, -20, [old]) < 280, '平常位置較高的沒往上讓');
  assert.ok(put(1000, 20, [old]) > 320, '平常位置較低的沒往下讓');
  assert.ok(put(200, -20, [{ y: 60, dy: 0 }]) > 60, '上面放不下時沒改往下');
});

// ============================================================ US-023：升版號 3.2.1（電腦車手少卡住，規格 3.2.3）
// 之後還會升版：目前版本只檢查不比 3.2.1 舊，其餘跟 js/version.js 比；3.2.1（遊戲）只在規格 3.2.3 自己那一列檢查。規格 3.2.1 是另一個編號，跟這裡無關。

// AC1：js/version.js 升到 3.2.1；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_1_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.1') >= 0, `js/version.js 的 ${VERSION} 比 3.2.1 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史 3.2.3 那一列已實作（2026-12-23、遊戲版本 3.2.1）
test('spec_3_2_3_implemented_in_3_2_1', () => {
  const r = historyRows().find((x) => x.spec === '3.2.3');
  assert.deepEqual(r, { spec: '3.2.3', date: '2026-12-23', game: '3.2.1' });
  const row = historyRowOf('3.2.3');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.3 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.3 那一列還標「待實作」');
});

// ============================================================ 規格 3.2.4（US-024）：電腦車手掉頭不拉回、待定數字定案

// AC1：7.7 倒退超過 6 公尺重新計時、連續 8 秒沒超過最遠位置就重生、重生後重新計算；13.7 也寫 3 秒與 8 秒
test('spec_bot_turnaround_and_time_limit', () => {
  has(text(section('7.7')), [
    '3 秒內前進不到 6 公尺就自己重生', '每倒退超過 6 公尺，就從倒退後的位置重新計時',
    '不管是不是在掉頭，連續 8 秒沒有超過之前到過的最遠位置，就重生',
    '開上、離開捷徑時重新計算，重生（不論原因）後也重新計算',
  ], '7.7 ');
  const s137 = text(section('13.7'));
  has(s137, ['停住不動，約 3 秒會自己重生', '正在掉頭的不會馬上拉回', '連續 8 秒沒超過之前到過的最遠位置也會重生（7.7）'], '13.7 ');
  assert.ok(!s137.includes('卡住 3 秒內會自己重生'), '13.7 還寫不分掉頭、3 秒內一律重生');
});

// AC2：13.6 每條賽道都有卡住上限（每幾場幾次跟 200 場的總數要算得起來）；跳台掉進缺口 1% 以內（3.2.5 起沒有待修的跳台）
test('spec_stuck_limits_all_tracks_and_jump_rate', () => {
  const s = text(section('13.6'));
  has(s, ['電腦車手在每條賽道都跑得完，而且很少卡住', '7.7 的 3 秒與 8 秒兩種都算'], '13.6 ');
  const limit = new Map();
  for (const m of s.matchAll(/([^\s：]+)：(?:各 )?200 場，平均每 (\d+) 場不超過 (\d+) 次（200 場 (\d+) 次以內）/g)) {
    assert.equal(200 / Number(m[2]) * Number(m[3]), Number(m[4]), `13.6 ${m[1]}的平均跟 200 場的總數算不起來`);
    for (const name of m[1].split('、')) {
      assert.ok(!limit.has(name), `13.6 ${name}的卡住上限寫了兩次`);
      limit.set(name, Number(m[4]));
    }
  }
  const want = { volcano: 60, snow: 60, city: 80 }; // 其他賽道都是 40
  assert.deepEqual(Object.fromEntries(limit), Object.fromEntries(TRACKS.map((t) => [t.name, want[t.id] ?? 40])));

  has(s, [
    '掉進缺口的比例在 1% 以內', '比例＝掉進次數 ÷ 印出的飛越次數', '每個跳台分開算，「完美」「普通」也分開算、各 200 場',
  ], '13.6 ');
  assert.ok(!s.includes('標準待定'), '13.6 還有「標準待定」');
  assert.ok(!s.includes('待修'), '13.6 還有標待修的跳台');
});

// AC3：6.2 參考圈速＝QA 實測各圈（最快一圈捨去小數、最慢一圈進位），寫明量的遊戲版本；第 1 章的圈速範圍＝6.2 的最小到最大
// 之後重量圈速：把 LAPS 與 LAPS_GAME 換成新的實測值
const LAPS_GAME = '3.2.3';
const LAPS = {
  beach: [44.9, 42.4, 40.2], sakura: [45.0, 39.7, 45.1], snow: [52.3, 52.6, 48.7], city: [47.6, 46.2, 47.3], volcano: [54.4, 50.7, 50.4],
  coast: [71.8, 70.2], canyon: [86.8, 86.7], skyway: [83.4, 82.0], alpine: [101.0, 99.2], summit: [104.4, 102.9],
};
test('spec_reference_lap_times_measured', () => {
  const rows = trackTable();
  const all = new Map();
  for (const { id, name, laps } of TRACKS) {
    assert.equal(LAPS[id].length, laps, `${name}的實測圈數不對`);
    const lo = Math.floor(Math.min(...LAPS[id])), hi = Math.ceil(Math.max(...LAPS[id]));
    assert.equal(rows.find((r) => r[1] === id)?.[11], `${lo}～${hi}`, `6.2 ${name}的參考圈速跟實測不同`);
    all.set(laps, [...(all.get(laps) ?? []), lo, hi]);
  }
  assert.ok(text(section('6.2')).includes(`目前的數字以遊戲 ${LAPS_GAME} 量，每條賽道跑一場`), `6.2 沒寫圈速以遊戲 ${LAPS_GAME} 量`);
  const cell = text(/<tr><th>一場多長<\/th><td>(.*?)<\/td><\/tr>/.exec(body)[1]);
  for (const [laps, label] of [[3, '短賽道'], [2, '長賽道']]) {
    const v = all.get(laps);
    assert.ok(cell.includes(`${label}一圈約 ${Math.min(...v)}～${Math.max(...v)} 秒`), `第 1 章${label}的圈速範圍跟 6.2 不同：${cell}`);
  }
});

// AC4：7.2 設計目標寫熔岩火山最難、6.12 是最長的一條；本文只有熔岩火山寫「最難」
test('spec_only_volcano_is_hardest', () => {
  has(text(section('7.2')), ['熔岩火山最難，「普通」自動駕駛多半贏不了（13.7）', '雲海絕嶺不特別要求'], '7.2 ');
  assert.ok(text(section('6.7')).includes('最難的一條'), '6.7 熔岩火山沒寫「最難的一條」');
  assert.match(section('6.12'), /<p>最長的一條。/, '6.12 雲海絕嶺沒寫「最長的一條」');
  const rest = text(body.replace(section('6.7'), '')).replaceAll('熔岩火山最難', '');
  const at = rest.indexOf('最難');
  assert.equal(at, -1, `熔岩火山以外還有地方寫「最難」：${rest.slice(Math.max(0, at - 30), at + 30)}`);
});

// AC5：版本歷史有 3.2.4 一列（2026-12-23、遊戲版本 3.2.2），狀態跟著 js/version.js；頂部、頁尾、最上面一列一致
test('spec_version_3_2_4', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.4') >= 0, `頂部規格版本 ${top} 比 3.2.4 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.4');
  assert.ok(at >= 0, '版本歷史沒有 3.2.4 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.4', date: '2026-12-23', game: '3.2.2' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.4', r.spec) > 0, `3.2.4 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.4');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.2.2') < 0 ? '待實作' : '已實作', '3.2.4 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>1、6\.2、6\.12、7\.2、7\.7、13\.6、13\.7<\/td><td>/, '3.2.4 那一列的章節不對');
  has(text(row), ['電腦車手掉頭不再被當成卡住，待定數字定案', '6.12 雲海絕嶺改寫成最長的一條'], '3.2.4 那一列');
});

// ============================================================ US-026：升版號 3.2.2（電腦車手掉頭不拉回，規格 3.2.4）
// 之後還會升版：目前版本只檢查不比 3.2.2 舊，其餘跟 js/version.js 比；3.2.2（遊戲）只在規格 3.2.4 自己那一列檢查。規格 3.2.2 是另一個編號，跟這裡無關。

// AC1：js/version.js 升到 3.2.2；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_2_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.2') >= 0, `js/version.js 的 ${VERSION} 比 3.2.2 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史 3.2.4 那一列已實作（2026-12-23、遊戲版本 3.2.2）
test('spec_3_2_4_implemented_in_3_2_2', () => {
  const r = historyRows().find((x) => x.spec === '3.2.4');
  assert.deepEqual(r, { spec: '3.2.4', date: '2026-12-23', game: '3.2.2' });
  const row = historyRowOf('3.2.4');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.4 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.4 那一列還標「待實作」');
});

// ============================================================ 規格 3.2.5（US-028）：電腦修方向、進捷徑、極速調整值
const rowOf = (num, name) => {
  const m = new RegExp(`<tr><td>${name}</td><td>(.*?)</td></tr>`).exec(section(num));
  assert.ok(m, `${num} 找不到「${name}」這一列`);
  return text(m[1]);
};

// AC1：7.3 提早放開方向鍵的算法與兩種使用路段、捷徑上不甩尾又超速才放油門；7.5 入口繼續甩與主動甩的條件
test('spec_bot_early_release_and_shortcut_drift', async (t) => {
  await t.test('early_release', () => {
    const s = rowOf('7.3', '提早放開方向鍵');
    has(s, [
      '差 0.04 rad 以內就先放開', '會轉過頭超過 0.04 rad 就按反方向',
      `最後方向＝車頭方向 ＋ 車頭轉速 ÷ ${P.yawResp}（yawResp）＋ 車頭轉速目標（4.3）÷ ${P.steerResponse}（steerResponse）`,
      '① 前方 300 公尺內有跳台缺口', '② 決定走捷徑起（7.5，入口前 45～90 公尺），到離開捷徑為止', '其他路段照現在的路線方向修',
      '空中、甩尾中、回正中（4.6）、車速 3 m/s 以下不用這個算法', '走線準度造成的週期擺動照加',
    ], '7.3 提早放開方向鍵');
  });
  await t.test('throttle_on_shortcut', () => {
    const s = rowOf('7.3', '油門');
    has(s, ['一律按油門，含甩尾中', '只有在捷徑上不甩尾、又超過安全車速（7.5）時才放開'], '7.3 油門');
    has(rowOf('7.3', '放開甩尾'), ['走捷徑時改照 7.5'], '7.3 放開甩尾');
    const s75 = text(section('7.5'));
    has(s75, ['不甩尾時超過就放油門'], '7.5 ');
    assert.ok(!s75.includes('，超過就放油門'), '7.5 還寫不分甩尾、超速就放油門');
  });
  await t.test('drift_into_shortcut', () => {
    const items = [...section('7.5').matchAll(/<li>(.*?)<\/li>/g)].map((m) => text(m[1]));
    const find = (head) => { const s = items.find((x) => x.startsWith(head)); assert.ok(s, `7.5 沒有「${head}」開頭的一條`); return s; };
    has(find('決定走時，離入口 30 公尺起改瞄捷徑上的點'), ['路線方向跟捷徑方向差多少', '離車最近的點再往前 12 公尺'], '7.5 方向差');
    has(find('正在甩尾就繼續甩'), ['直到路線方向對準捷徑才放開', '往彎內還差不到 0.2 rad（約 11°）', '已經轉過頭，就放開'], '7.5 繼續甩');
    has(find('主動甩'), [
      '離入口 30 公尺起、到開上捷徑（離捷徑路線 6 公尺內）之前', '沒在甩尾、車速 > 18 m/s、方向差 > 0.6 rad（約 34°）',
      '不看甩尾率，也不顧甜蜜區間', '櫻花古都不用這一條', '甩尾率設成 0 時', '也不用',
    ], '7.5 主動甩');
    for (const [rad, deg] of [[0.2, 11], [0.6, 34]]) assert.equal(Math.round(rad / DEG), deg, `${rad} rad 換算的度數不對`);
    assert.ok(!items.some((s) => s.includes('收掉甩尾')), '7.5 還寫進捷徑前收掉甩尾');
  });
});

// AC2：7.2 的公式含極速調整值；每條賽道的調整值是核准的數字，極速倍率＝0.905 ＋ 0.09t − 0.015i ＋ 調整值
const SPEED_ADJ = {
  beach: -0.012, sakura: 0, coast: -0.008, snow: -0.025, canyon: -0.018, city: -0.005, skyway: -0.003, alpine: -0.038, volcano: -0.037, summit: 0,
};
test('spec_speed_adjust_column_matches_formula', () => {
  const s = section('7.2');
  has(text(s), [
    '0.905 ＋ 0.09t − 0.015i ＋ 賽道的極速調整值', '每條賽道一個數字，三位對手都加同一個，負的就是變慢', '只影響電腦車的極速',
    '玩家的車、代駕車（7.8）與完賽後的 0.85 倍都不套用', '追趕機制（7.4）的加減算在調整後的倍率上',
  ], '7.2 ');
  assert.ok(s.includes('<th>賽道（d）</th><th>極速調整值</th><th>極速倍率</th>'), '7.2 實際值表沒有「極速調整值」欄');
  const rows = [...s.matchAll(/<tr><td>([^（<]+)（([\d.]+)）<\/td><td>(.*?)<\/td><\/tr>/g)];
  assert.equal(rows.length, TRACKS.length, '7.2 實際值表的列數跟 tracks.js 不同');
  for (const { id, name } of TRACKS) {
    const [, , d, cells] = rows.find((r) => r[1] === name) ?? assert.fail(`7.2 沒有${name}`);
    const [adj, speed] = cells.split('</td><td>');
    assert.equal(signed(adj), SPEED_ADJ[id], `${name}的極速調整值不對`);
    const shown = speed.split('／');
    assert.equal(shown.length, 3, `${name}的極速倍率要寫三個數`);
    shown.forEach((v, i) => {
      const want = 0.905 + 0.09 * (Number(d) - 1) / 4 - 0.015 * i + SPEED_ADJ[id];
      assert.ok(Math.abs(Number(v) - want) <= 0.0005 + 1e-9, `${name}極速倍率第 ${i + 1} 位：規格寫 ${v}，公式加調整值是 ${want}`);
    });
  }
});

// AC3：圈速以遊戲 3.2.3（或之後重量的版本）量；6.2 等於 LAPS 的範圍，第 1 章的圈速範圍等於 6.2 的最小到最大，一場的時間也對得上
test('spec_lap_times_since_3_2_3', () => {
  const ver = /目前的數字以遊戲 ([\d.]+) 量/.exec(text(section('6.2')))?.[1];
  assert.ok(ver && cmpVer(ver, '3.2.3') >= 0, `6.2 的圈速以遊戲 ${ver} 量，比 3.2.3 舊`);
  const cell = text(/<tr><th>一場多長<\/th><td>(.*?)<\/td><\/tr>/.exec(body)[1]);
  const rows = trackTable();
  for (const [laps, label] of [[3, '短賽道'], [2, '長賽道']]) {
    const group = TRACKS.filter((x) => x.laps === laps);
    const ranges = group.map(({ id, name }) => {
      const r = rows.find((x) => x[1] === id)[11].split('～').map(Number);
      assert.deepEqual(r, [Math.floor(Math.min(...LAPS[id])), Math.ceil(Math.max(...LAPS[id]))], `6.2 ${name}的參考圈速跟實測不同`);
      return r;
    });
    const m = new RegExp(`${label}一圈約 (\\d+)～(\\d+) 秒、一場約 ([\\d.]+)～([\\d.]+) 分鐘`).exec(cell);
    assert.ok(m, `第 1 章沒寫${label}的圈速與一場時間：${cell}`);
    assert.deepEqual([Number(m[1]), Number(m[2])], [Math.min(...ranges.map((r) => r[0])), Math.max(...ranges.map((r) => r[1]))], `第 1 章${label}的圈速範圍跟 6.2 不同`);
    const total = group.map(({ id }) => LAPS[id].reduce((a, b) => a + b) / 60);
    assert.ok(Math.min(...total) >= Number(m[3]) - 0.25 && Math.max(...total) <= Number(m[4]) + 0.25, `第 1 章${label}一場的時間跟實測 ${total.map((x) => x.toFixed(2))} 分鐘對不上`);
  }
});

// AC4：13.6 沒有待修、待確認的標記，椰林海灘與櫻花古都的上限定案（雪國、夜城見 US-032）；甩尾時機比多場平均、只列兩條賽道；13.7 用 adj=1 量
test('spec_jump_stuck_timing_and_win_rate_rules', () => {
  const s = text(section('13.6'));
  for (const w of ['待修', '待確認', '捷徑查完再定']) assert.ok(!s.includes(w), `13.6 還有「${w}」`);
  assert.match(s, /椰林海灘、櫻花古都：各 200 場，平均每 5 場不超過 1 次（200 場 40 次以內）。(?!【)/, '13.6 椰林海灘與櫻花古都的上限還標暫定');
  has(s, [
    '圈速落在 6.2 參考圈速附近，且比「不甩尾」快', '比多場平均，不用單獨一場判定',
    '早 15 公尺、早 8 公尺、準時、晚 6 公尺、晚 12 公尺五種，每種至少 50 場', '橫向位置 ±2 公尺、走線 ±1 公尺、起跑車速 0～3 m/s',
    '五種時機用同一組起跑條件', '斷崖海岸：準時最快。', '熔岩火山：準時比兩種太早都快。',
    '其他八條還沒用這個方法量過，不列標準',
  ], '13.6 ');
  assert.equal(TRACKS.length - 2, 8, '賽道數變了，13.6「其他八條」要跟著改');
  assert.ok(!s.includes('時機太早或太晚」都快'), '13.6 還寫每條賽道都要準時最快');
  has(text(section('13.7')), [
    'node tools/sim.mjs race beach volcano 200 adj=1', '讓模擬玩家的極速也加上同一條賽道的極速調整值（7.2）', '這一條只判過不過，場數不代表真人的難度',
  ], '13.7 ');
});

// AC5：版本歷史有 3.2.5 一列（2026-12-23、遊戲版本 3.2.3），狀態跟著 js/version.js；頂部、頁尾、最上面一列一致
test('spec_version_3_2_5', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.5') >= 0, `頂部規格版本 ${top} 比 3.2.5 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.5');
  assert.ok(at >= 0, '版本歷史沒有 3.2.5 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.5', date: '2026-12-23', game: '3.2.3' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.5', r.spec) > 0, `3.2.5 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.5');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.2.3') < 0 ? '待實作' : '已實作', '3.2.5 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>1、6\.2、7\.2、7\.3、7\.5、7\.7、13\.6、13\.7<\/td><td>/, '3.2.5 那一列的章節不對');
  has(text(row), ['電腦車手不再掉下跳台、捷徑走得完，極速調低維持難度', '櫻花古都不主動甩'], '3.2.5 那一列');
});

// ============================================================ 規格 3.2.5（US-032）：火山甩尾時機、雪國與夜城的卡住上限定案
// 13.6 裡以某條（幾條）賽道開頭的列點
const itemsOf136 = (name) => [...section('13.6').matchAll(/<li>([^<]*)<\/li>/g)].map((m) => text(m[1])).filter((s) => s.startsWith(`${name}：`));

// AC1：熔岩火山只要求準時比兩種太早都快，太晚的不列標準並寫原因；斷崖海岸仍是準時最快
test('spec_volcano_drift_timing_early_only', () => {
  const timing = itemsOf136('熔岩火山').filter((s) => s.includes('準時'));
  assert.equal(timing.length, 1, '13.6 熔岩火山的甩尾時機要剛好一條');
  has(timing[0], [
    '熔岩火山：準時比兩種太早都快。', '太晚的兩種不列標準', '電腦駕駛改了開法後', '晚 12 公尺起甩比準時快', 'QA 2026-12-23', '300 場快 1.23 ± 0.80 秒',
  ], '13.6 熔岩火山的甩尾時機');
  for (const w of ['不比兩種太晚慢', '誤差範圍內']) assert.ok(!timing[0].includes(w), `13.6 熔岩火山還拿太晚的當標準：「${w}」`);
  assert.deepEqual(itemsOf136('斷崖海岸'), ['斷崖海岸：準時最快。']);
});

// AC2：雪國山道 200 場 60 次、霓虹夜城 200 場 80 次，都定案
test('spec_snow_city_stuck_limits_final', () => {
  assert.deepEqual(itemsOf136('雪國山道'), ['雪國山道：200 場，平均每 10 場不超過 3 次（200 場 60 次以內）。']);
  assert.deepEqual(itemsOf136('霓虹夜城'), ['霓虹夜城：200 場，平均每 5 場不超過 2 次（200 場 80 次以內）。']);
  assert.ok(!text(section('13.6')).includes('暫定'), '13.6 還有【暫定】');
});

// AC3：版本歷史 3.2.5 那一列寫到這兩件事；遊戲 3.2.3 還沒出就是待實作，出了才改已實作
test('spec_history_3_2_5_timing_and_limits', () => {
  const row = historyRowOf('3.2.5');
  has(text(row), [
    '熔岩火山的甩尾時機只要求準時比太早快，太晚的不列標準', '雪國山道、霓虹夜城的卡住上限定案（200 場 60 次、80 次以內）',
  ], '3.2.5 那一列');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.2.3') < 0 ? '待實作' : '已實作', '3.2.5 的狀態跟 js/version.js 對不上');
});

// ============================================================ US-031：升版號 3.2.3（電腦修方向、進捷徑、極速調整，椰林海灘畫面；規格 3.2.5）
// 之後還會升版：目前版本只檢查不比 3.2.3 舊，其餘跟 js/version.js 比；3.2.3（遊戲）只在規格 3.2.5 自己那一列檢查。規格 3.2.3 是另一個編號，跟這裡無關。

// AC1：js/version.js 升到 3.2.3；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_3_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.3') >= 0, `js/version.js 的 ${VERSION} 比 3.2.3 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史 3.2.5 那一列已實作（2026-12-23、遊戲版本 3.2.3）
test('spec_3_2_5_implemented_in_3_2_3', () => {
  const r = historyRows().find((x) => x.spec === '3.2.5');
  assert.deepEqual(r, { spec: '3.2.5', date: '2026-12-23', game: '3.2.3' });
  const row = historyRowOf('3.2.5');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.5 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.5 那一列還標「待實作」');
});

// ============================================================ US-033：升版號 3.2.4（椰林海灘、櫻花古都、甩尾量表的畫面小修；規格內容沒改，仍是 3.2.5）
// 之後還會升版：目前版本只檢查不比 3.2.4 舊，其餘跟 js/version.js 比。這裡的 3.2.4 是遊戲版本，跟規格 3.2.4 是不同編號。

// AC1：js/version.js 升到 3.2.4；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_4_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.4') >= 0, `js/version.js 的 ${VERSION} 比 3.2.4 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：遊戲升到 3.2.4 以後，版本歷史 3.2.5 那一列仍是當時的紀錄（已實作、2026-12-23、遊戲版本 3.2.3），不跟著目前版本改
test('spec_3_2_5_row_kept_after_game_3_2_4', () => {
  assert.ok(cmpVer(VERSION, '3.2.4') >= 0, `遊戲還沒升到 3.2.4（js/version.js 是 ${VERSION}）`);
  const r = historyRows().find((x) => x.spec === '3.2.5');
  assert.deepEqual(r, { spec: '3.2.5', date: '2026-12-23', game: '3.2.3' });
  const row = historyRowOf('3.2.5');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.5 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.5 那一列還標「待實作」');
});

// ============================================================ US-034：升版號 3.2.5（加速帶箭頭、櫻花護牆的字；規格內容沒改）
// 之後還會升版：目前版本只檢查不比 3.2.5 舊，其餘跟 js/version.js 比。這裡的 3.2.5 是遊戲版本，跟規格 3.2.5 是不同編號，只是剛好同號。

// AC1：js/version.js 升到 3.2.5；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_2_5_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.2.5') >= 0, `js/version.js 的 ${VERSION} 比 3.2.5 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// ============================================================ 規格 3.2.6（US-035）：每條賽道面數與檔案上限固定、斷崖海岸換新場景

// 12.1 寫的上限：{ tris: 總面數, bytes: 檔案大小 }
function trackBudget() {
  const s = text(section('12.1'));
  const m = /每條賽道的模型（assets\/<id>\.glb）總面數不超過 ([\d,]+) 個三角形，檔案不超過 ([\d,]+) bytes/.exec(s);
  assert.ok(m, '12.1 沒寫每條賽道模型的總面數與檔案大小上限');
  const [tris, bytes] = m.slice(1).map((v) => Number(v.replaceAll(',', '')));
  return { tris, bytes };
}

// AC1：12.1 是固定上限，不再跟著現有賽道最多那條放寬
test('spec_track_budget_fixed_limit', () => {
  assert.deepEqual(trackBudget(), { tris: 1_500_000, bytes: 8_000_000 });
  const s = text(section('12.1'));
  has(s, ['總面數包含地形、路面與場景物件，重複擺放的物件每一件都算'], '12.1 ');
  assert.doesNotMatch(s, /1\.3 ?倍/, '12.1 還有 1.3 倍的規定');
  assert.ok(!text(body).includes('現有賽道最多那條'), '本文還有跟著現有賽道放寬的上限');
});

/** GLB 的總面數：重複擺放的（EXT_mesh_gpu_instancing）每一件都算。只讀檔頭的 JSON */
function glbTris(file) {
  const b = readFileSync(file);
  const g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString('utf8'));
  const tris = (m) => m.primitives.reduce((n, q) => n + g.accessors[q.indices ?? q.attributes.POSITION].count / 3, 0);
  return g.nodes.filter((n) => n.mesh !== undefined).reduce((sum, n) => {
    const ins = n.extensions?.EXT_mesh_gpu_instancing?.attributes;
    return sum + tris(g.meshes[n.mesh]) * (ins ? g.accessors[ins.TRANSLATION].count : 1);
  }, 0);
}

// AC2：13.12 要求逐條量；js/tracks.js 每一條賽道的模型都在 12.1 寫的上限內（上限直接讀規格的數字）
test('spec_every_track_glb_within_budget', async (t) => {
  const max = trackBudget();
  has(text(section('13.12')), ['十條賽道的模型逐一量：總面數與檔案大小都在 12.1 的上限內'], '13.12 ');
  assert.equal(TRACKS.length, 10, '13.12 寫十條，js/tracks.js 不是十條');
  for (const { id, name } of TRACKS) {
    await t.test(id, () => {
      const file = join(root, 'assets', `${id}.glb`);
      const tris = glbTris(file), bytes = statSync(file).size;
      assert.ok(tris > 100_000, `${name}只量到 ${tris} 面，量法不對`);
      assert.ok(tris <= max.tris, `${name}總面數 ${tris}，上限 ${max.tris}`);
      assert.ok(bytes <= max.bytes, `${name} ${bytes} bytes，上限 ${max.bytes}`);
    });
  }
});

// AC3：6.8 的危險區與地標、13.11 的 mountainFog 名單與斷崖海岸那句（名單跟 js/themes.js 的比對在 spec_mountain_fog_track_list）
test('spec_coast_new_scene', () => {
  const cell = (name) => {
    const m = new RegExp(`<tr><th>${name}</th><td>(.*?)</td></tr>`).exec(section('6.8'));
    assert.ok(m, `6.8 沒有「${name}」那一列`);
    return text(m[1]);
  };
  assert.equal(cell('危險區'), '海（東岸懸崖下、海灣、漁村外圍）');
  const marks = cell('地標');
  assert.ok(marks.startsWith('海上的大鯨魚'), '6.8 的地標最前面不是海上的大鯨魚');
  has(marks, ['戴船長帽', '會噴水', '水柱是固定造型', '海角燈塔', '海蝕洞', '三連髮夾', '跨過起跑直線的棧橋', '海灣跳台'], '6.8 的地標');

  const m = /<li><strong>天空與霧、遠景<\/strong>([\s\S]*?)<\/li>/.exec(section('13.11'));
  assert.ok(m, '13.11 沒有「天空與霧、遠景」');
  const s = text(m[1]);
  const list = /設了 mountainFog 的賽道（目前是([^）]+)）/.exec(s);
  assert.ok(list, '13.11 沒列出設了 mountainFog 的賽道');
  for (const n of ['櫻花古都', '雪國山道', '椰林海灘', '斷崖海岸']) assert.ok(list[1].split('、').includes(n), `13.11 的名單沒有${n}`);
  has(s, ['斷崖海岸的 Blender 物件（樹、遠山這些模型）共用椰林海灘的主題，天空與霧用 js/themes.js 自己的 coast 設定，所以用 coast 的數字量。'], '13.11 ');
  assert.ok(!s.includes('沒設 mountainFog'), '13.11 還寫斷崖海岸沒設 mountainFog');
});

// AC4：版本歷史有 3.2.6 一列（2026-12-24、遊戲版本 3.3.0），狀態跟著 js/version.js；頂部、頁尾、最上面一列一致
test('spec_version_3_2_6', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.6') >= 0, `頂部規格版本 ${top} 比 3.2.6 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.6');
  assert.ok(at >= 0, '版本歷史沒有 3.2.6 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.6', date: '2026-12-24', game: '3.3.0' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.6', r.spec) > 0, `3.2.6 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.6');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.3.0') < 0 ? '待實作' : '已實作', '3.2.6 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>6\.8、12\.1、13\.11、13\.12<\/td><td>/, '3.2.6 那一列的章節不對');
  has(text(row), ['斷崖海岸換新場景', '1,500,000', '8,000,000'], '3.2.6 那一列');
});

// ============================================================ US-039：升版號 3.3.0（斷崖海岸換新場景、加速帶箭頭會流動；規格 3.2.6）
// 之後還會升版：目前版本只檢查不比 3.3.0 舊，其餘跟 js/version.js 比；3.3.0 只在規格 3.2.6 自己那一列檢查。

// AC1：js/version.js 升到 3.3.0；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_3_0_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.3.0') >= 0, `js/version.js 的 ${VERSION} 比 3.3.0 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史 3.2.6 那一列已實作（2026-12-24、遊戲版本 3.3.0）
test('spec_3_2_6_implemented_in_3_3_0', () => {
  const r = historyRows().find((x) => x.spec === '3.2.6');
  assert.deepEqual(r, { spec: '3.2.6', date: '2026-12-24', game: '3.3.0' });
  const row = historyRowOf('3.2.6');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.6 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.6 那一列還標「待實作」');
});

// ============================================================ US-041：升版號 3.3.1（斷崖海岸兩個彎不再泡水、輪胎牆後的護牆改素面）
// 只是修正，規格內容沒改：規格版本與版本歷史不動。之後還會升版：目前版本只檢查不比 3.3.1 舊，其餘跟 js/version.js 比。

// AC1：js/version.js 升到 3.3.1；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_3_1_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.3.1') >= 0, `js/version.js 的 ${VERSION} 比 3.3.1 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// ============================================================ US-043：升版號 3.3.2（斷崖海岸三連髮夾右側三處護牆改素面）
// 只是修正，規格內容沒改：規格版本與版本歷史不動。之後還會升版：目前版本只檢查不比 3.3.2 舊，其餘跟 js/version.js 比。

// AC1：js/version.js 升到 3.3.2；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_3_2_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.3.2') >= 0, `js/version.js 的 ${VERSION} 比 3.3.2 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// ============================================================ 規格 3.2.7（US-044）：楓紅峽谷換新場景

// AC1：6.9 的第一段、路線、路肩、加速帶、地標
test('spec_canyon_new_scene', () => {
  const s = section('6.9');
  const cell = (name) => {
    const m = new RegExp(`<tr><th>${name}</th><td>(.*?)</td></tr>`).exec(s);
    assert.ok(m, `6.9 沒有「${name}」那一列`);
    return text(m[1]);
  };
  has(text(/<p>(.*?)<\/p>/.exec(s)[1]), ['從吊橋上跨過剛剛的溪邊路（高差約 58 公尺），再迎著瀑布下坡、穿過岩洞、飛越溪流'], '6.9 的第一段');
  const route = cell('路線');
  has(route, [
    '140° 右長甩（平的，約 61 公尺高）→ 60 公尺引道 → 山脊上的窄路（半寬 6、兩側低護欄）→ S 彎，彎的後段接上吊橋 → 吊橋跨峽谷（懸空的橋面約 94 公尺，橋下是溪邊路）→ 緩盲坡直線（半寬 5.5，窄路段，前段在吊橋上）→ 瀑布旁 130° 下坡左彎',
  ], '6.9 的路線');
  assert.doesNotMatch(text(s), /180 ?公尺/, '6.9 還寫橋長 180 公尺');
  assert.equal(cell('路肩'), '預設兩側護牆；溪邊開放河灘；三連髮夾左側、崖頂長甩外側、山脊窄路與瀑布彎外側是低護欄；長甩內側、瀑布彎內側與落地坡開放');
  assert.equal(cell('加速帶'), '4 個：第一個髮夾彎心內側、崖頂長甩出口內側、吊橋前段（S 彎出口，在橋面上）、跳台助跑道');
  assert.equal(cell('地標'), '抱橡果的大松鼠（起跑正前方的山坡上）、三連髮夾斷崖、吊橋（橋塔與吊索）、下坡彎正前方的瀑布、岩洞、楓林');
});

// AC2：13.11 設了 mountainFog 的名單有楓紅峽谷（名單跟 js/themes.js 的比對在 spec_mountain_fog_track_list）
test('spec_canyon_in_mountain_fog_list', () => {
  const list = /設了 mountainFog 的賽道（目前是([^）]+)）/.exec(text(section('13.11')));
  assert.ok(list, '13.11 沒列出設了 mountainFog 的賽道');
  assert.ok(list[1].split('、').includes('楓紅峽谷'), `13.11 的名單沒有楓紅峽谷：${list[1]}`);
});

// AC3：版本歷史有 3.2.7 一列（2026-12-24、遊戲版本 3.4.0），狀態跟著 js/version.js；頂部、頁尾、最上面一列一致
test('spec_version_3_2_7', () => {
  const top = meta('規格版本');
  assert.ok(cmpVer(top, '3.2.7') >= 0, `頂部規格版本 ${top} 比 3.2.7 舊`);
  const rows = historyRows();
  assert.deepEqual(footer(), { spec: top, date: meta('最後更新') }, '頁尾跟頂部不一致');
  assert.equal(rows[0].spec, top, '版本歷史最上面一列跟頂部不同');
  const at = rows.findIndex((r) => r.spec === '3.2.7');
  assert.ok(at >= 0, '版本歷史沒有 3.2.7 那一列');
  assert.deepEqual(rows[at], { spec: '3.2.7', date: '2026-12-24', game: '3.4.0' });
  for (const r of rows.slice(at + 1)) assert.ok(cmpVer('3.2.7', r.spec) > 0, `3.2.7 不比 ${r.spec} 新`);
  const row = historyRowOf('3.2.7');
  const status = /<span class="tag[^"]*">([^<]+)<\/span>/.exec(row)?.[1];
  assert.equal(status, cmpVer(VERSION, '3.4.0') < 0 ? '待實作' : '已實作', '3.2.7 的狀態跟 js/version.js 對不上');
  assert.match(row, /<\/td><td>6\.9、13\.11<\/td><td>/, '3.2.7 那一列的章節不對');
  has(text(row), ['楓紅峽谷換新場景', 'Ken 2026-12-24 同意', '抱橡果的大松鼠', '瀑布', '路線與圈速不變；碰撞只補', '橋柱基座與旁邊兩顆大石頭', '村口兩側護牆的開頭', 'Ken 2026-12-25 同意'], '3.2.7 那一列');
});

// ============================================================ US-048：升版號 3.4.0（楓紅峽谷換新場景；規格 3.2.7）
// 之後還會升版：目前版本只檢查不比 3.4.0 舊，其餘跟 js/version.js 比；3.4.0 只在規格 3.2.7 自己那一列檢查。

// AC1：js/version.js 升到 3.4.0；頂部對應遊戲版本、12.4 寫的目前版本號與首頁顯示都跟它一致
test('version_3_4_0_matches_spec', () => {
  assert.ok(cmpVer(VERSION, '3.4.0') >= 0, `js/version.js 的 ${VERSION} 比 3.4.0 舊`);
  assert.equal(meta('對應遊戲版本'), VERSION, '頂部對應遊戲版本跟 js/version.js 不同');
  const s124 = text(section('12.4'));
  assert.ok(s124.includes(`（目前 ${VERSION}）`), `12.4 寫的目前版本號不是 ${VERSION}`);
  assert.ok(s124.includes(`「v${VERSION}」`), `12.4 寫的首頁版本號不是 v${VERSION}`);
});

// AC2：版本歷史 3.2.7 那一列已實作（2026-12-24、遊戲版本 3.4.0）
test('spec_3_2_7_implemented_in_3_4_0', () => {
  const r = historyRows().find((x) => x.spec === '3.2.7');
  assert.deepEqual(r, { spec: '3.2.7', date: '2026-12-24', game: '3.4.0' });
  const row = historyRowOf('3.2.7');
  assert.match(row, /<span class="tag ok">已實作<\/span>/, '3.2.7 的狀態不是「已實作」');
  assert.doesNotMatch(row, /<span class="tag[^"]*">待實作<\/span>/, '3.2.7 那一列還標「待實作」');
});
