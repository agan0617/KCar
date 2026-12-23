// 比賽畫面的驗收：在 Node 跑真的 main.js（見 game_harness.mjs），看特效有沒有收掉、HUD 的字有沒有壓到東西。
// 桌機 1280x720 與手機橫向 844x390 都驗。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openGame } from './game_harness.mjs';

const SIZES = [[1280, 720], [844, 390]];
// 車尾號碼牌的四角（車身座標；tools/blender/build_kart.py「號碼牌」：中心 (0, 0.455, -1.215)、寬 0.25、高 0.135）
const PLATE = [[-0.125, 0.3875], [0.125, 0.3875], [-0.125, 0.5225], [0.125, 0.5225]];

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
/** 彈出文字看得到的部分：中文字高約等於字級，加上描邊約 1.1 倍 */
function inkBox(t) {
  const h = t.style.fontSize * t.scale.y * 1.1;
  return { x0: t.x - t.width / 2, x1: t.x + t.width / 2, y0: t.y - h / 2, y1: t.y + h / 2 };
}

/** 開一場，跑到噴射中、模糊與風線與速度線都出現 */
function driveFast(game, mode = 'time') {
  game.start(mode);
  const ok = game.frames(60 * 60, () => {
    const k = game.G.race.player.kart;
    return k.boostT > 0.2 && k.spd > 38 && game.zoomBlur().enabled && game.wind().visible && game.hud.lines.ops > 0;
  });
  assert.ok(ok, '高速噴射時應該有模糊、風線、速度線');
}
function assertClean(game, from) {
  game.frames(5);
  assert.equal(game.G.state, 'title', `${from}：沒有回到首頁`);
  assert.equal(game.zoomBlur().enabled, false, `${from}：首頁背景還是糊的`);
  assert.equal(game.wind().visible, false, `${from}：首頁還留著風線`);
  assert.equal(game.hud.lines.ops, 0, `${from}：首頁還留著速度線`);
}

test('bug004_home_blur_speed_plate_popup', async (t) => {
  const game = await openGame({ track: 'sakura' });

  await t.test('home_is_clean_after_pause', () => {
    driveFast(game);
    game.key('Escape');
    game.frames(3);
    assert.equal(game.G.state, 'paused');
    game.tap('回首頁');
    assertClean(game, '高速中暫停回首頁');
  });

  await t.test('home_is_clean_after_result_and_replay', () => {
    const finish = () => assert.ok(game.frames(60 * 400, () => game.G.state === 'result'), '沒有跑完');
    driveFast(game); // 從首頁再進比賽，特效照常
    finish();
    game.tap('回首頁');
    assertClean(game, '成績頁回首頁');
    driveFast(game);
    finish();
    game.tap('重播');
    assert.ok(game.frames(60 * 60, () => game.zoomBlur().enabled && game.wind().visible), '重播高速時應該有模糊與風線');
    game.key('Escape');
    game.frames(2);
    game.tap('回首頁');
    assertClean(game, '重播後回首頁');
  });

  await t.test('speed_text_never_covers_own_plate', () => {
    for (const [W, H] of SIZES) {
      game.resize(W, H);
      game.start('race');
      let fastest = 0;
      game.frames(60 * 43, () => {
        const k = game.G.race.player.kart, plate = plateBox(game);
        fastest = Math.max(fastest, k.spd);
        for (const [name, el] of [['時速數字', game.hud.tSpeed], ['km/h', game.hud.tKmh]]) {
          const b = textBox(el);
          assert.ok(!overlap(b, plate), `${W}x${H} 車速 ${k.spd.toFixed(1)}：${name}（${show(b)}）壓到號碼牌（${show(plate)}）`);
        }
      });
      assert.ok(fastest > 39, `${W}x${H}：沒有跑到極速（${fastest.toFixed(1)}）`);
    }
  });

  await t.test('nitro_and_jet_popups_do_not_overlap', () => {
    const nitro = { type: 'nitro' }, jet = { type: 'jet', tier: 3 };
    for (const [W, H] of SIZES) {
      game.resize(W, H);
      for (const [first, second, gap] of [[nitro, jet, 0], [jet, nitro, 0], [nitro, jet, 20], [jet, nitro, 20], [nitro, jet, 40], [jet, nitro, 40]]) {
        game.start('time');
        game.frames(200);
        const ev = game.G.race.player.kart.events;
        ev.push(first);
        if (gap) game.frames(gap);
        ev.push(second);
        let both = 0;
        game.frames(70, () => {
          const [a, b] = ['氮氣！', '三段小噴！！'].map((s) => game.hud.popups.find((p) => p.o.text === s));
          if (!a || !b || a.o.alpha < 0.3 || b.o.alpha < 0.3) return;
          both++;
          const A = inkBox(a.o), B = inkBox(b.o);
          assert.ok(!overlap(A, B), `${W}x${H} ${first.type}→${second.type} 隔 ${gap} 幀：「氮氣！」（${show(A)}）跟「三段小噴！！」（${show(B)}）疊在一起`);
          for (const x of [A, B]) assert.ok(x.y0 >= 0 && x.y1 <= H, `${W}x${H}：彈出文字跑出畫面（${show(x)}）`);
        });
        assert.ok(both > 5, `${W}x${H} ${first.type}→${second.type} 隔 ${gap} 幀：兩則沒有同時出現`);
      }
    }
  });
});
