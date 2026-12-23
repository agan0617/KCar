// 電腦車手的駕駛規則（規格 7.3 急彎一定甩、提早放開方向鍵，7.5 不走的捷徑、甩進捷徑，7.7 卡住判斷）與 sim.mjs race 的輸出。
// 多半不跑整場：車的位置、車速由測試直接擺，只看 AutoDriver 按了什麼、選了什麼。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { Track } from '../js/track.js';
import { Kart } from '../js/kart.js';
import { AutoDriver } from '../js/bot.js';
import { P } from '../js/tuning.js';
import { rivalSkill } from '../js/race.js';
import { readTrackData } from '../server/load_track.mjs';
import { TRACKS, aiLevel } from '../js/tracks.js';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const TICK = 1 / 60; // 電腦每秒決策 60 次
const loadTrack = (id) => new Track(readTrackData(root, id));

// ------------------------------------------------------------ AC1：急彎一定甩
// 假賽道：1000 m 之前朝正前方，之後轉 angle 弧度。車停在 s＝985，看的是 993～1026.5 m 之間的轉角，剛好是 angle
function cornerDriver({ angle, spd = 30, skill = {}, roll = 0.999 }) {
  const c = { angle };
  const track = {
    length: 1e6, n: 1, step: 1e6, gap: [0], halfWidth: 6, shortcuts: null,
    pointAt: (s) => { const a = s < 1000 ? 0 : c.angle; return { x: 0, y: 0, z: s, tx: Math.sin(a), tz: Math.cos(a) }; },
    project: (x, z, hint, out) => Object.assign(out || {}, { s: z, d: x, i: 0, y: 0, grade: 0, tx: 0, tz: 1, hw: 6 }),
  };
  const kart = new Kart(track);
  kart.place(985, 0);
  kart.spd = spd;
  const driver = new AutoDriver(kart, { drift: 0.9, ...skill }, () => roll);
  return { c, driver, think: () => { driver.think(TICK); return driver.input.driftHeld; } };
}

test('bot_sharp_turn_always_drifts', async (t) => {
  for (const sign of [1, -1]) {
    const side = sign > 0 ? '左彎' : '右彎';
    await t.test(`sharp_${sign > 0 ? 'left' : 'right'}`, () => {
      const q = cornerDriver({ angle: sign * 1.25 });
      assert.equal(q.think(), true, `${side} 1.25 rad：亂數決定不甩，還是要甩`);
      assert.equal(q.driver.input.steer, -sign, `${side} 要往彎內按`);
    });
    await t.test(`medium_${sign > 0 ? 'left' : 'right'}`, () => {
      for (const a of [0.8, 1.0, 1.15]) assert.equal(cornerDriver({ angle: sign * a }).think(), false, `${side} ${a} rad：亂數決定不甩就不甩`);
      assert.equal(cornerDriver({ angle: sign * 1.0, roll: 0 }).think(), true, `${side} 1.0 rad：亂數決定甩就甩`);
      assert.equal(cornerDriver({ angle: sign * 0.7, roll: 0 }).think(), false, `${side} 0.7 rad：不到 0.75 不用甩`);
    });
    await t.test(`tightening_${sign > 0 ? 'left' : 'right'}`, () => {
      const q = cornerDriver({ angle: sign * 1.0 });
      assert.equal(q.think(), false);
      q.c.angle = sign * 1.15;
      assert.equal(q.think(), false, '還沒超過 1.2 rad，維持不甩');
      q.c.angle = sign * 1.3;
      assert.equal(q.think(), true, `${side}從 1.0 變成 1.3 rad：改成甩`);
    });
  }
  await t.test('decision_kept_until_straight', () => {
    // 決定不甩之後，就算下一次亂數會甩，也要等前方轉角小於 0.3 rad 才重新決定
    let roll = 0.999;
    const q = cornerDriver({ angle: 1.0 });
    q.driver.rng = () => roll;
    q.think();
    roll = 0;
    assert.equal(q.think(), false);
    q.c.angle = 0.2; q.think();
    q.c.angle = 1.0;
    assert.equal(q.think(), true);
  });
  await t.test('drift_rate_zero_never_drifts', () => {
    for (const roll of [0, 0.999]) {
      const q = cornerDriver({ angle: 1.5, skill: { drift: 0 }, roll });
      for (let i = 0; i < 30; i++) assert.equal(q.think(), false, '甩尾率 0：再急的彎也不甩');
    }
  });
  await t.test('slow_car_does_not_drift', () => {
    assert.equal(cornerDriver({ angle: 1.5, spd: 17 }).think(), false, '車速不到 18 m/s 不甩');
  });
});

// ------------------------------------------------------------ 共用：把車擺在主線或捷徑上，不跑物理
function onMain(kart, s) {
  const tr = kart.track, p = tr.pointAt(s);
  kart.dist += s - kart.lastS;
  Object.assign(kart, { x: p.x, y: p.y, z: p.z, lastS: s });
  kart.h = kart.phi = Math.atan2(p.tx, p.tz);
}

function onShortcut(kart, sc, m) {
  const f = Math.min(m / sc.spacing, sc.pts.length / 3 - 1.001), i = Math.floor(f), u = f - i;
  const at = (a) => sc.pts[i * 3 + a] + (sc.pts[(i + 1) * 3 + a] - sc.pts[i * 3 + a]) * u;
  Object.assign(kart, { x: at(0), y: at(1), z: at(2) });
  kart.h = kart.phi = Math.atan2(sc.pts[(i + 1) * 3] - sc.pts[i * 3], sc.pts[(i + 1) * 3 + 2] - sc.pts[i * 3 + 2]);
}

/** 從入口前 100 m 沿主線開到入口；回傳駕駛，看它有沒有打算走捷徑（st.sc） */
function approach(track, sc, skill, roll = 0) {
  const kart = new Kart(track);
  kart.place(sc.from - 100, 0);
  kart.spd = 30;
  const driver = new AutoDriver(kart, skill, () => roll);
  driver.think(TICK, [], false); // 跟比賽一樣先經過倒數
  for (let s = sc.from - 100; s < sc.from; s += 30 * TICK) { onMain(kart, s); driver.think(TICK); }
  return { kart, driver, takes: driver.st.sc === sc };
}

// ------------------------------------------------------------ AC2：卡住判斷
test('bot_stuck_uses_shortcut_progress', async (t) => {
  const track = loadTrack('volcano'), sc = track.shortcuts[0];
  const len = sc.spacing * (sc.pts.length / 3 - 1);
  const V = 12; // 沿石橋 12 m/s，主線進度（dist）固定不動
  const enter = () => {
    const q = approach(track, sc, { shortcut: 1 });
    assert.ok(q.takes, '指定一定走捷徑，卻沒打算走石橋');
    q.kart.spd = V;
    q.ride = (from, to) => { for (let m = from; m < to; m += V * TICK) { onShortcut(q.kart, sc, m); q.driver.think(TICK); } };
    return q;
  };
  /** 車不動，回傳幾秒後重生（最多等 6 秒） */
  const waitRespawn = (q) => {
    const n = q.kart.respawns || 0;
    q.kart.spd = 0;
    for (let i = 1; i <= 360; i++) { q.driver.think(TICK); if ((q.kart.respawns || 0) > n) return i * TICK; }
    return Infinity;
  };

  await t.test('moving_on_bridge_is_not_stuck', () => {
    const q = enter(), secs = (len - 10) / V;
    assert.ok(secs > 6, `石橋太短，測不到 3 秒的判斷（${secs.toFixed(1)} 秒）`);
    q.ride(0, len - 10);
    assert.equal(q.kart.respawns || 0, 0, '沿石橋穩定前進，不該重生');
  });
  await t.test('stopped_on_bridge_respawns', () => {
    const q = enter();
    q.ride(0, len / 2);
    assert.equal(q.kart.respawns || 0, 0, '還在前進就重生了');
    const s = waitRespawn(q);
    // 停下前最多有 6 m（0.5 秒）還沒算進「有前進」
    assert.ok(s > 2.4 && s < 3.2, `停在石橋上 ${s.toFixed(2)} 秒後重生，應該約 3 秒`);
    assert.equal(q.driver.stuckN, 1, '卡住次數沒有加 1');
  });
  await t.test('leaving_shortcut_restarts_count', () => {
    // 橋上停 2 秒後離開捷徑（被撞到主線上）：重新計算，再停約 3 秒才重生
    const q = enter();
    q.ride(0, len / 2);
    for (let i = 0; i < 120; i++) q.driver.think(TICK);
    assert.equal(q.kart.respawns || 0, 0);
    onMain(q.kart, sc.to + 60);
    const s = waitRespawn(q);
    assert.ok(s > 2.9 && s < 3.2, `離開捷徑後 ${s.toFixed(2)} 秒重生，應該重新算約 3 秒`);
  });
  await t.test('takeover_mid_race_is_not_stuck', () => {
    // 多人連線的代駕車（7.8）比賽中途才接手，沒經過倒數：一直往前開就不該重生
    const kart = new Kart(track);
    kart.place(100, 0);
    kart.spd = 30;
    const driver = new AutoDriver(kart, {}, () => 0.5);
    for (let s = 100; s < 280; s += 30 * TICK) { onMain(kart, s); driver.think(TICK); }
    assert.equal(kart.respawns || 0, 0);
  });
  await t.test('main_line_and_countdown', () => {
    const kart = new Kart(track);
    kart.place(100, 0);
    const driver = new AutoDriver(kart, {}, () => 0.5);
    for (let i = 0; i < 600; i++) driver.think(TICK, [], false);
    assert.equal(kart.respawns || 0, 0, '倒數中不計');
    const s = waitRespawn({ kart, driver });
    assert.ok(s > 2.9 && s < 3.2, `主線上停住 ${s.toFixed(2)} 秒後重生，應該約 3 秒`);
  });
});

// ------------------------------------------------------------ 規格 3.2.4：掉頭不算卡住，但 8 秒沒超過最遠位置就重生
const TURN_V = 12; // 掉頭、來回時的車速（m/s）

/**
 * 在一條線上（主線或捷徑）移動車子。put(m) 把車擺在 m 公尺處；
 * go(to) 以 v 開到 to，回傳途中有沒有重生；swing(near, far, secs) 在 near、far 之間來回，回傳幾秒後重生（沒重生是 Infinity）
 */
function rider(kart, driver, put, m) {
  const count = () => kart.respawns || 0;
  const q = { kart, driver, m };
  const tick = (to, v) => {
    const d = to - q.m, step = v * TICK;
    q.m = Math.abs(d) <= step ? to : q.m + Math.sign(d) * step;
    put(q.m);
    kart.spd = v;
    driver.think(TICK);
  };
  q.go = (to, v = TURN_V) => { const n = count(); while (q.m !== to && count() === n) tick(to, v); return count() > n; };
  q.swing = (near, far, secs) => {
    const n = count();
    let to = far;
    for (let i = 1; i <= Math.round(secs / TICK); i++) {
      if (q.m === to) to = to === far ? near : far;
      tick(to, TURN_V);
      if (count() > n) return i * TICK;
    }
    return Infinity;
  };
  q.stop = (secs) => {
    const n = count();
    kart.spd = 0;
    for (let i = 1; i <= Math.round(secs / TICK); i++) { driver.think(TICK); if (count() > n) return i * TICK; }
    return Infinity;
  };
  return q;
}

/** 主線上，位置用累計距離（從 start 起算） */
function mainRider(track, start = 100) {
  const kart = new Kart(track);
  kart.place(start, 0);
  kart.dist = start;
  const driver = new AutoDriver(kart, { shortcut: 0 }, () => 0.5);
  driver.think(TICK, [], false); // 跟比賽一樣先經過倒數
  return rider(kart, driver, (m) => onMain(kart, m), start);
}

/** 熔岩火山的石橋上，位置用沿捷徑的距離（從入口起算），先開到 m */
function bridgeRider(track, m) {
  const sc = track.shortcuts[0];
  const { kart, driver, takes } = approach(track, sc, { shortcut: 1 });
  assert.ok(takes, '指定一定走捷徑，卻沒打算走石橋');
  const q = rider(kart, driver, (x) => onShortcut(kart, sc, x), 0);
  assert.equal(q.go(m), false, '沿石橋往前開就重生了');
  assert.ok(driver.st.scOn, '沒開上石橋');
  return q;
}

const about8 = (s, what) => assert.ok(s >= 7.8 && s <= 8.3, `${what}：${s.toFixed(2)} 秒重生，應該約 8 秒`);
const about3 = (s, what) => assert.ok(s >= 2.4 && s <= 3.2, `${what}：${s.toFixed(2)} 秒重生，應該約 3 秒`);

test('bot_turnaround_is_not_stuck', async (t) => {
  const track = loadTrack('volcano');
  await t.test('reverse_20m_then_forward', () => {
    const q = mainRider(track);
    q.go(160);
    assert.equal(q.go(140), false, '倒退 20 m 時重生了');
    assert.equal(q.go(190), false, '掉頭後往前開時重生了');
    assert.equal(q.driver.stuckN || 0, 0);
  });
  await t.test('stop_after_reversing_restarts_3s', () => {
    // 倒退 20 m 後停住：從倒退後的位置重新計時，約 3 秒重生，不用等 8 秒
    const q = mainRider(track);
    q.go(160);
    q.go(140);
    about3(q.stop(9), '倒退後停住');
    assert.equal(q.driver.stuckN, 1);
  });
});

test('bot_no_gain_8s_respawns', async (t) => {
  const track = loadTrack('volcano');
  await t.test('swing_behind_farthest', () => {
    const q = mainRider(track);
    q.go(160);
    about8(q.swing(152, 142, 20), '在最遠位置後方 8～18 m 來回');
    assert.equal(q.driver.stuckN, 1, '卡住次數沒有加 1');
  });
  await t.test('swing_from_any_position', () => {
    // 計時起點落在來回範圍的哪裡都一樣：最遠位置每次差 0.5 m
    for (let far = 160; far < 167; far += 0.5) {
      const q = mainRider(track);
      q.go(far);
      about8(q.swing(far - 8, far - 18, 20), `最遠 ${far} m，在後方 8～18 m 來回`);
    }
  });
  await t.test('small_gain_restarts_8s', () => {
    // 來回 6 秒後只超過最遠位置 1 m，8 秒就要重新算
    const q = mainRider(track);
    q.go(160);
    assert.equal(q.swing(152, 142, 6), Infinity, '還不到 8 秒就重生');
    assert.equal(q.go(161), false);
    about8(q.swing(153, 143, 20), '超過最遠位置 1 m 之後再來回');
    assert.equal(q.driver.stuckN, 1);
  });
});

test('bot_stuck_timers_on_shortcut', async (t) => {
  const track = loadTrack('volcano'), sc = track.shortcuts[0];
  await t.test('reverse_20m_then_forward', () => {
    const q = bridgeRider(track, 120);
    assert.equal(q.go(100), false, '在石橋上倒退 20 m 時重生了');
    assert.ok(q.driver.st.scOn, '倒退 20 m 還在石橋上，不該當成離開捷徑');
    assert.equal(q.go(150), false, '在石橋上掉頭後往前開時重生了');
    assert.equal(q.driver.stuckN || 0, 0);
  });
  await t.test('stop_after_reversing_restarts_3s', () => {
    const q = bridgeRider(track, 120);
    q.go(100);
    about3(q.stop(9), '在石橋上倒退後停住');
  });
  await t.test('swing_behind_farthest', () => {
    const q = bridgeRider(track, 120);
    about8(q.swing(112, 102, 20), '在石橋上最遠位置後方 8～18 m 來回');
    assert.equal(q.driver.stuckN, 1, '卡住次數沒有加 1');
  });
  // 石橋上來回約 7 秒後離開，兩個時間都從頭算
  const leave = () => {
    const b = bridgeRider(track, 120);
    assert.equal(b.swing(112, 102, 7), Infinity, '在石橋上還不到 8 秒就重生');
    const m = sc.to + 100;
    onMain(b.kart, m);
    const q = rider(b.kart, b.driver, (x) => onMain(b.kart, x), m);
    b.driver.think(TICK); b.driver.think(TICK); // 發現已離開捷徑
    assert.ok(!b.driver.st.scOn, '已經回到主線');
    return { q, m };
  };
  await t.test('leaving_restarts_8s', () => {
    const { q, m } = leave();
    about8(q.swing(m - 8, m - 18, 20), '離開捷徑後在主線來回');
    assert.equal(q.driver.stuckN, 1);
  });
  await t.test('leaving_restarts_3s', () => {
    const { q } = leave();
    const s = q.stop(9);
    assert.ok(s > 2.9 && s < 3.2, `離開捷徑後停住 ${s.toFixed(2)} 秒重生，應該重新算約 3 秒`);
  });
});

test('bot_respawn_restarts_stuck_timers', async (t) => {
  const track = loadTrack('volcano');
  await t.test('after_7s_without_gain', () => {
    const q = mainRider(track);
    q.go(160);
    assert.equal(q.swing(152, 142, 7), Infinity, '還不到 8 秒就重生');
    q.go(142);
    q.kart.respawn(); // 掉進熔岩或缺口也是呼叫這個
    q.m = q.kart.lastS;
    // 慢慢開（5 m/s），要 3 秒多才會超過舊的最遠位置：舊的 8 秒沒清掉就會接著重生
    assert.equal(q.go(200, 5), false, '重生後正常往前開，接著又重生');
    assert.equal(q.driver.stuckN || 0, 0, '別的原因重生不算卡住');
  });
  await t.test('after_stop_restarts_3s', () => {
    // 停 2.5 秒後因別的原因重生，再停 1 秒才起步：舊的 3 秒沒清掉就會接著重生
    const q = mainRider(track);
    q.go(160);
    assert.equal(q.stop(2.4), Infinity);
    q.kart.respawn();
    q.m = q.kart.lastS;
    assert.equal(q.stop(1), Infinity, '重生後停 1 秒又重生');
    assert.equal(q.go(200), false);
  });
  await t.test('after_respawn_on_shortcut', () => {
    // 從石橋掉進熔岩，重生在主線：照樣重新計算
    const b = bridgeRider(track, 120);
    assert.equal(b.swing(112, 102, 7), Infinity, '在石橋上還不到 8 秒就重生');
    b.kart.respawn();
    const n = b.kart.respawns, s = b.kart.lastS;
    const q = rider(b.kart, b.driver, (x) => onMain(b.kart, x), s);
    assert.equal(q.go(s + 60, 5), false, '重生後正常往前開，接著又重生');
    assert.equal(b.kart.respawns, n);
  });
});

// ------------------------------------------------------------ 規格 3.2.5：提早放開方向鍵（7.3）、甩進捷徑（7.5）
/**
 * 一圈 5000 m 的假賽道，主線筆直朝正前方（+z），車由測試直接擺。
 * gapAt：缺口起點（長 20 m）。shortcut：{ from, head(m) }，捷徑從主線上的 from 開始、長 120 m，head 是離入口 m 公尺處的方向（左正）
 */
function straightDriver({ gapAt = null, shortcut = null, name = '假賽道', skill = {}, roll = 0.999 } = {}) {
  const n = 5000, gap = new Uint8Array(n);
  if (gapAt !== null) for (let i = 0; i < 20; i++) gap[(gapAt + i) % n] = 1;
  let sc = null;
  if (shortcut) {
    const pts = [0, 0, shortcut.from];
    for (let i = 0; i < 60; i++) {
      const a = shortcut.head(i * 2);
      pts.push(pts[i * 3] + 2 * Math.sin(a), 0, pts[i * 3 + 2] + 2 * Math.cos(a));
    }
    sc = { from: shortcut.from, to: shortcut.from + 120, hw: 4, pts, spacing: 2 };
  }
  const track = {
    name, length: n, n, step: 1, gap, halfWidth: 6, shortcuts: sc && [sc],
    pointAt: (s) => ({ x: 0, y: 0, z: s, tx: 0, tz: 1 }),
    project: (x, z, hint, out) => Object.assign(out || {}, { s: z, d: x, i: 0, y: 0, grade: 0, tx: 0, tz: 1, hw: 6 }),
  };
  const kart = new Kart(track);
  kart.place(1000, 0);
  const driver = new AutoDriver(kart, { shortcut: 1, ...skill }, () => roll);
  const q = { kart, driver, sc };
  /** 把車擺在主線 s 公尺處，路線與車頭都朝 heading */
  q.main = (s, spd = 30, heading = 0) => Object.assign(kart, { x: 0, z: s, lastS: s, spd, h: heading, phi: heading, w: 0, steer: 0 });
  /** 把車擺在捷徑第 i 個點上，路線跟捷徑方向差 off */
  q.onSc = (i, spd = 30, off = 0) => {
    q.main(sc.from + i * 2, spd, shortcut.head(i * 2) + off);
    Object.assign(kart, { x: sc.pts[i * 3], z: sc.pts[i * 3 + 2] });
  };
  /** 決定走捷徑（入口前 60 m） */
  q.decide = () => { q.main(sc.from - 60); driver.think(TICK); assert.equal(driver.st.sc, sc, '沒有決定走捷徑'); };
  /** 車已經在甩；side：1 往左、-1 往右 */
  q.drifting = (side) => {
    Object.assign(kart, { drift: true, driftDir: -side });
    Object.assign(driver.st, { drifting: true, dir: -side, t0: driver.t, care: false });
    driver.set('up', true); driver.set('drift', true);
  };
  q.think = () => { driver.think(TICK); return driver.input; };
  return q;
}

/** 車頭正往正前方轉（side：1 是左轉中），照規格 7.3 的公式現在放開會差 left 就停（正：還沒轉到，負：轉過頭） */
function turning(kart, side, left) {
  const lag = 0.15; // 車頭現在離正前方多少
  const rate = P.steerRate * (1 - P.steerHighLoss * Math.min(1, kart.spd / P.maxSpeed)) * Math.min(1, kart.spd / 5);
  Object.assign(kart, { h: -side * lag, phi: -side * (lag + 0.05), steer: -side, w: side * (lag - left - rate / P.steerResponse) * P.yawResp });
}
/** 擺成「車頭正往正前方轉、現在放開剛好停在目標」，回傳有沒有提早放開方向鍵 */
function releasesEarly(q, s) {
  q.main(s);
  turning(q.kart, 1, 0);
  const steer = q.think().steer;
  assert.ok(steer === 0 || steer === -1, `不該按右（steer ${steer}）`);
  return steer === 0;
}

test('bot_releases_steer_early', async (t) => {
  for (const side of [1, -1]) {
    const steerFor = (gapAt, left, change = {}, spd = 30) => {
      const q = straightDriver({ gapAt });
      q.main(1000, spd);
      turning(q.kart, side, left);
      Object.assign(q.kart, change);
      return q.think().steer * -side || 0; // 1：還按著原本的方向，-1：按反方向（|| 0：把 -0 變成 0）
    };
    await t.test(`turning_${side > 0 ? 'left' : 'right'}`, () => {
      for (const left of [0.03, 0, -0.03]) {
        assert.equal(steerFor(1200, left), 0, `前方有缺口、會停在目標 ${left} rad：要先放開`);
        assert.equal(steerFor(null, left), 1, '沒有缺口也不走捷徑：照路線方向修，還按著');
      }
      assert.equal(steerFor(1200, 0.05), 1, '放開還差 0.05 rad：繼續按');
      assert.equal(steerFor(1200, -0.05), -1, '放開會轉過頭 0.05 rad：按反方向');
    });
    await t.test(`not_used_${side > 0 ? 'left' : 'right'}`, () => {
      assert.equal(steerFor(1200, 0, { straighten: true }), 1, '回正中照路線方向修');
      assert.equal(steerFor(1200, 0, {}, 3), 1, '車速 3 m/s 以下照原本的修');
      assert.equal(steerFor(1200, 0, { air: true }), 0, '空中不按方向');
      assert.equal(steerFor(1200, -0.05, { air: true }), 0, '空中不按方向');
    });
  }
});

test('bot_early_release_only_near_gap_or_shortcut', async (t) => {
  await t.test('gap_within_300m', () => {
    assert.ok(releasesEarly(straightDriver({ gapAt: 1299 }), 1000), '缺口前 299 m 要用');
    assert.ok(!releasesEarly(straightDriver({ gapAt: 1301 }), 1000), '缺口前 301 m 不用');
    assert.ok(!releasesEarly(straightDriver({ gapAt: 970 }), 1000), '缺口已經在後面不用');
  });
  await t.test('gap_across_start_line', () => {
    assert.ok(releasesEarly(straightDriver({ gapAt: 199 }), 4900), '跨過起點線 299 m 要用');
    assert.ok(!releasesEarly(straightDriver({ gapAt: 201 }), 4900), '跨過起點線 301 m 不用');
  });
  await t.test('from_decision_until_leaving_shortcut', () => {
    const q = straightDriver({ shortcut: { from: 2000, head: () => 0 } });
    assert.ok(!releasesEarly(q, 1900), '還沒決定走捷徑不用');
    assert.ok(releasesEarly(q, 1940), '決定走捷徑就用');
    for (const s of [1980, 2004, 2050, 2100]) assert.ok(releasesEarly(q, s), `${s} m 還在走捷徑，要用`);
    assert.ok(q.driver.st.scOn, '沒開上捷徑');
    assert.ok(!releasesEarly(q, 2119), '離開捷徑後不用');
    assert.equal(q.driver.st.sc, null);
  });
  await t.test('shortcut_not_taken', () => {
    const q = straightDriver({ shortcut: { from: 2000, head: () => 0 }, skill: { shortcut: 0 } });
    for (const s of [1940, 1980, 2004]) assert.ok(!releasesEarly(q, s), '決定不走捷徑就不用');
  });
});

test('bot_drift_into_shortcut_until_aligned', async (t) => {
  for (const side of [1, -1]) {
    // 捷徑往旁邊岔 0.8 rad，主線筆直：照主線的規則跟照捷徑的規則結果不同
    const holds = (left, place) => {
      const q = straightDriver({ shortcut: { from: 2000, head: () => side * 0.8 } });
      q.decide();
      place(q, -side * left);
      q.drifting(side);
      return q.think().driftHeld;
    };
    const before = (q, off) => q.main(1975, 25, side * 0.8 + off);
    const on = (q, off) => { q.main(1975, 25, side * 0.8); q.think(); q.onSc(4, 25, off); };
    for (const [where, place] of [['before_entry', before], ['on_shortcut', on]]) {
      await t.test(`${where}_${side > 0 ? 'left' : 'right'}`, () => {
        for (const left of [0.3, 0.21]) assert.equal(holds(left, place), true, `往彎內還差 ${left} rad：繼續甩`);
        for (const left of [0.19, 0.1, 0, -0.1, -0.5]) assert.equal(holds(left, place), false, `往彎內還差 ${left} rad：放開`);
      });
    }
  }
});

test('bot_starts_drift_into_shortcut', async (t) => {
  /** 在入口前 dist 公尺，路線跟捷徑差 diff；回傳駕駛的輸入 */
  const enter = ({ side = 1, diff = 0.7, spd = 25, dist = 25, head, name, skill } = {}) => {
    const q = straightDriver({ shortcut: { from: 2000, head: head || (() => side * diff) }, name, skill });
    q.decide();
    q.main(2000 - dist, spd);
    q.think();
    return q;
  };
  const drifts = (o) => enter(o).driver.input.driftHeld;
  for (const side of [1, -1]) {
    await t.test(`toward_shortcut_${side > 0 ? 'left' : 'right'}`, () => {
      const q = enter({ side });
      assert.equal(q.driver.input.driftHeld, true, '差 0.7 rad、25 m/s 要主動甩');
      assert.equal(q.driver.input.steer, -side, '要往捷徑那邊甩');
      assert.equal(q.driver.input.throttle, 1);
    });
  }
  await t.test('ignores_drift_rate_and_sweet_spot', () => {
    const q = enter({ skill: { drift: 0.01, angle: 1 } });
    assert.equal(q.driver.input.driftHeld, true, '不看甩尾率（亂數 0.999）');
    assert.equal(q.driver.st.care, false, '不顧甜蜜區間');
  });
  await t.test('direction_taken_12m_ahead', () => {
    assert.equal(drifts({ head: (m) => (m < 10 ? 0 : 0.7) }), true, '往前 12 m 處已經轉了 0.7 rad');
    assert.equal(drifts({ head: (m) => (m < 16 ? 0 : 0.7) }), false, '往前 12 m 處還是直的');
  });
  await t.test('does_not_drift', () => {
    assert.equal(drifts(), true);
    assert.equal(drifts({ diff: 0.5 }), false, '只差 0.5 rad');
    assert.equal(drifts({ spd: 15 }), false, '車速 15 m/s');
    assert.equal(drifts({ dist: 35 }), false, '離入口還有 35 m');
    assert.equal(drifts({ name: '櫻花古都' }), false, '櫻花古都不主動甩');
    assert.equal(drifts({ skill: { drift: 0 } }), false, '甩尾率 0 不主動甩');
    const q = enter({ diff: 0.5 });
    q.onSc(4, 25, -0.7);
    assert.equal(q.think().driftHeld, false, '已經開上捷徑');
    assert.ok(q.driver.st.scOn);
  });
});

test('bot_shortcut_throttle', () => {
  // 25 m 內轉 1 rad：安全車速 √(28 × 25 ÷ 約 0.9) ≈ 27 m/s
  const onBend = (spd, drifting) => {
    const q = straightDriver({ shortcut: { from: 2000, head: (m) => m * 0.04 } });
    q.decide();
    q.main(1975, spd);
    if (drifting) q.drifting(1);
    q.think();
    q.onSc(2, spd);
    return q.think();
  };
  assert.equal(onBend(35, false).throttle, 0, '不甩尾、超過安全車速：放開油門');
  assert.equal(onBend(15, false).throttle, 1, '不甩尾、沒超過：照踩');
  const input = onBend(35, true);
  assert.equal(input.driftHeld, true, '還沒對準捷徑，要繼續甩');
  assert.equal(input.throttle, 1, '甩尾中照踩油門');
});

// ------------------------------------------------------------ AC3：不走的三條捷徑
test('bot_skips_three_shortcuts', () => {
  const NOT_TAKEN = ['volcano', 'coast'];
  let skipped = 0;
  for (const meta of TRACKS) {
    const track = loadTrack(meta.id), d = aiLevel(meta), skip = NOT_TAKEN.includes(meta.id);
    const drivers = [
      ...[0, 1, 2].map((i) => [`電腦 ${i + 1}`, rivalSkill(d, i)]),
      ['代駕車', rivalSkill(Math.min(5, d + 1), 1)], // server.mjs 給真人座位的代駕
      ['自動駕駛（完美）', {}],
    ];
    for (const sc of track.shortcuts || []) {
      const where = `${meta.name} ${sc.from.toFixed(0)} m 的捷徑`;
      if (skip) skipped++;
      for (const [who, skill] of drivers) {
        const rate = Math.max(0, (skill.line ?? 1) - 0.6) * 2;
        assert.equal(approach(track, sc, skill, 0).takes, !skip && rate > 0, `${where}，${who}，亂數 0`);
        if (skip || rate <= 0) continue;
        assert.ok(approach(track, sc, skill, rate - 0.01).takes, `${where}，${who}：亂數小於捷徑率 ${rate.toFixed(2)} 要走`);
        assert.ok(!approach(track, sc, skill, rate + 0.01).takes, `${where}，${who}：亂數大於捷徑率 ${rate.toFixed(2)} 不走`);
      }
      assert.ok(approach(track, sc, { shortcut: 1 }, 0.999).takes, `${where}：sc=1 一定走`);
      assert.ok(!approach(track, sc, { shortcut: 0 }, 0).takes, `${where}：sc=0 不走`);
    }
  }
  assert.equal(skipped, 3, '電腦不走的捷徑應該剛好三條');
});

// ------------------------------------------------------------ AC4：sim.mjs race 的輸出
function simRace(...args) {
  const r = spawnSync(process.execPath, [join(root, 'tools', 'sim.mjs'), 'race', ...args], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  // 每組（賽道 × 完美／普通）一行名次，後面跟著縮排的捷徑、跳台
  const groups = [];
  for (const line of r.stdout.split(/\r?\n/).filter(Boolean)) {
    if (!/^\s/.test(line)) groups.push({ id: line.split(/\s/)[0], head: line, shortcuts: [], jumps: [] });
    else if (line.includes('捷徑')) groups.at(-1).shortcuts.push(line);
    else if (line.includes('跳台')) groups.at(-1).jumps.push(line);
    else assert.fail(`看不懂的輸出：${line}`);
  }
  return groups;
}

function parseShortcut(line) {
  assert.match(line, /^\s+捷徑\d（\d+ m）走上去／經過入口 /);
  const n = Object.fromEntries([...line.matchAll(/(Mochi|Azuki|Kinako|玩家|電腦合計) (\d+)\/(\d+)/g)].map((m) => [m[1], [+m[2], +m[3]]]));
  assert.deepEqual(Object.keys(n).sort(), ['Mochi', 'Azuki', 'Kinako', '玩家', '電腦合計'].sort(), `少了哪台車：${line}`);
  for (const [who, [take, pass]] of Object.entries(n)) assert.ok(take <= pass, `${who} 走上去比經過入口還多：${line}`);
  for (const i of [0, 1]) assert.equal(n['電腦合計'][i], n.Mochi[i] + n.Azuki[i] + n.Kinako[i], `電腦合計不對：${line}`);
  return n;
}

test('sim_race_prints_stuck_shortcut_jump_counts', () => {
  const groups = simRace('volcano', 'city', '1');
  assert.deepEqual(groups.map((g) => g.id), ['city', 'city', 'volcano', 'volcano']);
  for (const g of groups) {
    const track = loadTrack(g.id), laps = TRACKS.find((m) => m.id === g.id).laps;
    const m = /卡住重生共 (\d+) 次，每場平均 (\d+\.\d\d) 次（四台合計）$/.exec(g.head);
    assert.ok(m, `沒印每場平均卡住重生次數：${g.head}`);
    assert.equal(+m[2], +m[1], '只跑 1 場，平均要等於總次數');
    assert.equal(g.shortcuts.length, track.shortcuts.length, `${g.id} 的捷徑行數不對`);
    for (const line of g.shortcuts) {
      const n = parseShortcut(line);
      assert.equal(n['玩家'][1], laps, `玩家跑 ${laps} 圈，經過入口次數不對：${line}`);
      if (g.id === 'volcano') for (const [who, [take]] of Object.entries(n)) assert.equal(take, 0, `${who} 走了火山石橋`);
    }
    assert.equal(g.jumps.length, g.id === 'volcano' ? 2 : 0, `${g.id} 的跳台行數不對`);
    for (const line of g.jumps) {
      const j = /^\s+跳台\d（\d+ m）飛越 (\d+) 次，其中掉進缺口 (\d+) 次$/.exec(line);
      assert.ok(j, `跳台的格式不對：${line}`);
      assert.ok(+j[1] >= laps, `四台車跑 ${laps} 圈，飛越次數太少：${line}`);
      assert.ok(+j[2] <= +j[1], `掉進缺口比飛越還多：${line}`);
    }
  }
});

test('sim_race_sc1_player_takes_every_shortcut', () => {
  for (const g of simRace('volcano', '1', 'sc=1')) {
    const n = parseShortcut(g.shortcuts[0]);
    assert.ok(n['玩家'][0] > 0, 'sc=1：玩家的自動駕駛要走火山石橋');
    assert.equal(n['電腦合計'][0], 0, 'sc=1 只管玩家的自動駕駛，電腦照規格不走');
  }
});

test('readme_lists_shortcuts_not_taken', () => {
  const line = readFileSync(join(root, 'README.md'), 'utf8').split(/\r?\n/).find((l) => l.startsWith('電腦車手用跟玩家同一套物理'));
  assert.ok(line, 'README 找不到介紹電腦車手的那段');
  for (const w of ['熔岩火山的窄石橋', '斷崖海岸的燈塔草坡小徑與漁村巷弄', '三條不走']) assert.ok(line.includes(w), `README 沒寫「${w}」`);
});
