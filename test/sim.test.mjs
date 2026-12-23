// 快速測試：無頭模擬（不開瀏覽器、不連網路），每一項改動都要過。
//
//   node --test --test-reporter=tap "test/*.test.mjs"
//   node --test --test-reporter=tap --test-name-pattern="^time_trial_finishes_beach$" test/sim.test.mjs   （只跑一支）
//
// 測試名只能用英數字與底線（loop-engine 用測試名挑單支測試）；一律放在最外層，不要包 describe。
// 這裡驗的是「整條路走得通」：每條賽道完美自動駕駛跑得完、競賽四台車都有在跑、同一個種子結果一樣。
// 手感與強度的數字（圈速、名次分布）不在這裡定死，看 tools/sim.mjs 的輸出、照規格書判斷。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { Track } from '../js/track.js';
import { readTrackData } from '../server/load_track.mjs';
import { Race } from '../js/race.js';
import { TRACKS, aiLevel } from '../js/tracks.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const DT = 1 / 120;
const MAX_CLOCK = 900; // 一場超過 15 分鐘還沒跑完就當卡住

function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

// 跟 tools/sim.mjs 的 run() 同一套：倒數 3 秒，然後跑到玩家完賽
function run(meta, mode, seed, playerSkill = {}) {
  const track = new Track(readTrackData(root, meta.id));
  const race = new Race(track, { mode, laps: meta.laps, difficulty: aiLevel(meta), speedAdj: meta.speedAdj, rng: rng(seed), playerSkill });
  let t = 0;
  while (t < 3) { race.step(DT, null, false); t += DT; }
  while (race.player.finishT == null && race.clock < MAX_CLOCK) race.step(DT, null, true);
  return race;
}

test('track_list_is_valid', () => {
  assert.ok(TRACKS.length > 0, '賽道清單是空的');
  const ids = new Set();
  for (const meta of TRACKS) {
    assert.match(meta.id, /^[a-z0-9]+$/, `賽道 id 只能小寫英數：${meta.id}`);
    assert.ok(!ids.has(meta.id), `賽道 id 重複：${meta.id}`);
    ids.add(meta.id);
    assert.ok(Number.isInteger(meta.laps) && meta.laps >= 1, `${meta.id} 的圈數不對：${meta.laps}`);
  }
});

for (const meta of TRACKS) {
  test(`time_trial_finishes_${meta.id}`, () => {
    const race = run(meta, 'time', 1);
    const p = race.player;
    assert.notEqual(p.finishT, null, `${meta.id}：完美自動駕駛 ${MAX_CLOCK} 秒內沒跑完（卡住或掉出賽道）`);
    assert.equal(p.laps.length, meta.laps, `${meta.id}：圈數記錄 ${p.laps.length}，應該是 ${meta.laps}`);
    for (const lap of p.laps) assert.ok(Number.isFinite(lap) && lap > 0, `${meta.id}：圈速不合理 ${lap}`);
  });

  test(`race_rivals_move_${meta.id}`, () => {
    const race = run(meta, 'race', 101);
    assert.notEqual(race.player.finishT, null, `${meta.id}：競賽模式玩家（自動駕駛）沒跑完`);
    assert.equal(race.racers.length, 4, '競賽應該有 4 台車');
    const total = meta.laps * race.track.length;
    for (const r of race.racers) {
      if (r.isPlayer) continue;
      // 玩家完賽時，電腦至少要跑完全程的一半（卡在起跑線、倒著開都會掉到這裡）
      assert.ok(r.kart.dist > total * 0.5, `${meta.id}：電腦 ${r.name} 只跑了 ${r.kart.dist.toFixed(0)} m／全程 ${total.toFixed(0)} m`);
    }
  });
}

test('sim_is_deterministic', () => {
  // 重播與多人連線都靠「同樣的輸入跑出同樣的結果」
  const meta = TRACKS[0];
  const a = run(meta, 'race', 7);
  const b = run(meta, 'race', 7);
  assert.deepEqual(a.player.laps, b.player.laps, '同一個種子跑兩次，玩家圈速不一樣');
  assert.deepEqual(a.racers.map((r) => r.kart.dist), b.racers.map((r) => r.kart.dist), '同一個種子跑兩次，各車位置不一樣');
});
