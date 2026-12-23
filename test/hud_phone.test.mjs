// 手機橫向的時速數字：車在空中又側滑約 25 度時，也不能壓到自己車尾的號碼牌。
// 不靠電腦車手剛好開成那樣：直接擺出實際壓到那幾幀的車身與鏡頭（櫻花古都離開捷徑後 s＝931～944 錄下來的）。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openGame } from './game_harness.mjs';

// 車尾號碼牌的四角（車身座標；跟 test/hud.test.mjs 同一組，出處 tools/blender/build_kart.py「號碼牌」）
const PLATE = [[-0.125, 0.3875], [0.125, 0.3875], [-0.125, 0.5225], [0.125, 0.5225]];
// 角度都相對車的行進方向（弧度）；back、side、up＝鏡頭在車後、車側、車上方幾公尺；shake＝落地後鏡頭晃動的幅度
const POSES = [
  { spd: 16.67, slip: 0.4326, camYaw: 0.7063, back: 3.786, side: -4.288, up: 1.962, shake: 0.36 },
  { spd: 15.39, slip: 0.4486, camYaw: 0.7763, back: 3.384, side: -4.566, up: 2.020, shake: 0.39 },
  { spd: 15.39, slip: 0.4347, camYaw: 0.7196, back: 3.626, side: -4.304, up: 2.063, shake: 0.36 },
  { spd: 15.39, slip: 0.4214, camYaw: 0.6673, back: 3.852, side: -4.054, up: 2.108, shake: 0.33 },
  { spd: 15.39, slip: 0.4087, camYaw: 0.6190, back: 4.061, side: -3.816, up: 2.157, shake: 0.30 },
];

const overlap = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
const show = (b) => `x ${b.x0.toFixed(0)}～${b.x1.toFixed(0)}、y ${b.y0.toFixed(0)}～${b.y1.toFixed(0)}`;

function plateBox(game) {
  const p = PLATE.map(([x, y]) => game.project(x, y, -1.215));
  const xs = p.map((v) => v[0]), ys = p.map((v) => v[1]);
  return { x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) };
}
/** 文字佔的整個框（含行高） */
function textBox(t) {
  const x0 = t.x - t.anchor.x * t.width, y0 = t.y - t.anchor.y * t.height;
  return { x0, x1: x0 + t.width, y0, y1: y0 + t.height };
}

/** 把車定在空中的姿勢 p 走 n 幀（每幀都擺回去，鏡頭照遊戲自己的算法晃），每幀後呼叫 each */
function holdPose(game, p, n, each) {
  game.start('time');
  game.frames(200); // 倒數完、開始比賽
  const G = game.G, k = G.race.player.kart;
  const { x, z, phi } = k, y = k.y + 3, fx = Math.sin(phi), fz = Math.cos(phi);
  const put = () => {
    Object.assign(k, { x, y, z, phi, h: phi + p.slip, spd: p.spd, vy: 0.5, air: true, drift: false, boostT: 0, nitroT: 0, pitch: -0.147, roll: -0.148 });
    G.camYaw = phi + p.camYaw;
    G.camPos.set(x - fx * p.back + fz * p.side, y + p.up, z - fz * p.back - fx * p.side);
    G.kick = 0.13;
    G.lastSpd = p.spd;
    G.shake = p.shake;
  };
  put();
  game.frames(40, put); // 車身傾斜與視角追到定位
  game.frames(n, () => { each(k); put(); });
}

// 一個測試檔只能開一次遊戲，兩支測試共用
let opened = null;
const sharedGame = () => (opened ||= openGame({ track: 'sakura', w: 844, h: 390 }));

test('bug008_phone_speed_text_clear_of_plate_when_airborne', async () => {
  const game = await sharedGame();
  const { hud } = game;
  game.resize(844, 390);
  for (const p of POSES) {
    holdPose(game, p, 120, (k) => {
      assert.ok(k.air && Math.abs(k.slipDeg - 25) < 3, `姿勢沒擺好：空中 ${k.air}、側滑 ${k.slipDeg.toFixed(1)} 度`);
      const plate = plateBox(game);
      for (const [name, el] of [['時速數字', hud.tSpeed], ['km/h', hud.tKmh]]) {
        const b = textBox(el);
        assert.ok(!overlap(b, plate), `844x390 空中側滑 ${k.slipDeg.toFixed(0)} 度：${name}（${show(b)}）壓到號碼牌（${show(plate)}）`);
      }
    });
  }

  // 仍在集氣條左端上方（規格 8.1），也不壓到左右方向鈕
  const gp = hud.gaugePos, left = gp.x - gp.w / 2 - 30 * gp.s, top = gp.y - 7 * gp.s - 3;
  const speed = textBox(hud.tSpeed), kmh = textBox(hud.tKmh);
  assert.ok(speed.x0 < left + gp.w / 4 && speed.x1 > left, `時速數字（${show(speed)}）不在集氣條左端（x ${left.toFixed(0)}）上方`);
  for (const [name, b] of [['時速數字', speed], ['km/h', kmh]]) {
    assert.ok(b.y1 <= top, `${name}（${show(b)}）壓到集氣條（上緣 y ${top.toFixed(0)}）`);
    for (const t of hud.touchButtons.filter((o) => o.name === 'left' || o.name === 'right')) {
      const c = { x0: t.c.x - t.r, x1: t.c.x + t.r, y0: t.c.y - t.r, y1: t.c.y + t.r };
      assert.ok(!overlap(b, c), `${name}（${show(b)}）壓到方向鈕 ${t.name}（${show(c)}）`);
    }
  }

  // 電腦版的位置不動
  game.resize(1280, 720);
  const at = (t) => [t.x, t.y].map((v) => +v.toFixed(2));
  assert.deepEqual(at(hud.tSpeed), [489.03, 657.29], '1280x720 的時速數字位置變了');
  assert.deepEqual(at(hud.tKmh), [540.13, 648], '1280x720 的 km/h 位置變了');
});

test('bug009_small_phone_speed_text_clear_of_right_button', async () => {
  const game = await sharedGame();
  const { hud } = game, STROKE = 2.3; // 描邊往字外多出的像素（52 級字的描邊 7.28，一半露在字外，再乘縮放 0.62）
  const at = (t) => [t.x, t.y].map((v) => +v.toFixed(2));
  const problems = [];
  for (const [w, h] of [[640, 360], [667, 375]]) {
    game.resize(w, h);
    hud.tSpeed.text = '259';
    const right = hud.touchButtons.find((o) => o.name === 'right');
    const btn = { x0: right.c.x - right.r, x1: right.c.x + right.r, y0: right.c.y - right.r, y1: right.c.y + right.r };
    for (const [name, el] of [['時速數字', hud.tSpeed], ['km/h', hud.tKmh]]) {
      const b = textBox(el);
      const out = { x0: b.x0 - STROKE, x1: b.x1 + STROKE, y0: b.y0 - STROKE, y1: b.y1 + STROKE };
      if (overlap(out, btn)) problems.push(`${w}x${h} ${name}左緣（含描邊）x ${out.x0.toFixed(1)}，右方向鈕右緣 x ${btn.x1.toFixed(1)}，疊 ${(btn.x1 - out.x0).toFixed(1)} 像素`);
    }
    // km/h 跟數字一起移：間距跟大畫面一樣是 44 × 縮放
    assert.ok(Math.abs(hud.tKmh.x - hud.tSpeed.x - 44 * hud.scale) < 0.01, `${w}x${h} 時速數字與 km/h 的間距變了`);
  }
  assert.deepEqual(problems, [], '小手機的時速數字疊到右方向鈕');

  // 放得下的畫面照舊
  game.resize(844, 390);
  assert.deepEqual([at(hud.tSpeed), at(hud.tKmh)], [[318.21, 356.03], [345.89, 351]], '844x390 的時速位置變了');
  game.resize(1280, 720);
  assert.deepEqual([at(hud.tSpeed), at(hud.tKmh)], [[489.03, 657.29], [540.13, 648]], '1280x720 的時速位置變了');
});
