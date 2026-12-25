// 手機橫向的時速數字：車在空中又側滑約 25 度時，也不能壓到自己車尾的號碼牌。
// 不靠電腦車手剛好開成那樣：直接擺出實際壓到那幾幀的車身與鏡頭（櫻花古都離開捷徑後 s＝931～944 錄下來的）。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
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

// 時速數字與 km/h 看得到的上緣（含描邊）在文字下緣往上幾個單位（再乘縮放）：瀏覽器實際畫出來量的，四種尺寸 65.2～65.7、21.9～22.6
const INK_TOP = { speed: 66, kmh: 23 };
/** 時速文字看得到的部分；假字寬不含描邊，左右各加 4 單位 */
function speedInk(t, top, s) {
  const b = textBox(t);
  return { x0: b.x0 - 4 * s, x1: b.x1 + 4 * s, y0: t.y - top * s, y1: t.y };
}
/** 記下甩尾量表這一幀畫的東西佔的框（底框、分條、指針；指針描邊多 1 像素） */
function watchMeter(m) {
  let box = null;
  const own = { clear: m.clear, rect: m.rect, roundRect: m.roundRect };
  const add = (x, y, w, h, pad) => {
    const b = { x0: x - pad, x1: x + w + pad, y0: y - pad, y1: y + h + pad };
    box = box ? { x0: Math.min(box.x0, b.x0), x1: Math.max(box.x1, b.x1), y0: Math.min(box.y0, b.y0), y1: Math.max(box.y1, b.y1) } : b;
  };
  m.clear = function () { box = null; return own.clear.call(this); };
  m.rect = function (x, y, w, h) { add(x, y, w, h, 0); return own.rect.call(this, x, y, w, h); };
  m.roundRect = function (x, y, w, h, r) { add(x, y, w, h, w < 10 ? 1 : 0); return own.roundRect.call(this, x, y, w, h, r); };
  return { box: () => box, stop: () => Object.assign(m, own) };
}

test('bug012_speed_text_clear_of_drift_meter', async () => {
  const game = await sharedGame();
  const { hud } = game, sizes = [[1280, 720], [844, 390], [667, 375], [640, 360]];
  const seen = sizes.map(() => ({ drift: 0, end: 0, tier: 0 })), problems = new Set();
  const meter = watchMeter(hud.meter);
  try {
    game.start('time');
    // 自動駕駛真的甩尾；四種尺寸輪流，每幀換一種
    for (let i = 0; i < 60 * 40; i++) {
      const [w, h] = sizes[i % 4], n = seen[i % 4], at = `${w}x${h}`;
      game.resize(w, h);
      game.frames(1);
      const k = game.G.race.player.kart, m = meter.box(), s = hud.scale;
      if (!k.drift && k.driftEndT >= 0.6) { assert.equal(m, null, `${at}：沒在甩尾卻還有量表`); continue; }
      n[k.drift ? 'drift' : 'end']++;
      const speed = speedInk(hud.tSpeed, INK_TOP.speed, s), kmh = speedInk(hud.tKmh, INK_TOP.kmh, s);
      for (const [name, b] of [['時速數字', speed], ['km/h', kmh]]) {
        if (overlap(b, m)) problems.add(`${at} ${name}壓到甩尾量表 ${(m.y1 - b.y0).toFixed(1)} 像素`);
      }
      // 還是緊貼在車速上方（規格 8.1），不會為了讓開跑到畫面中間擋住車
      assert.ok(speed.y0 - m.y1 < 8, `${at}：量表離時速數字 ${(speed.y0 - m.y1).toFixed(1)} 像素，太高`);
      // 段數文字也跟著移，在量表旁邊或上方，不碰到量表
      if (hud.tMeter.text) {
        const t = textBox(hud.tMeter);
        n.tier++;
        n.top = t.y0;
        assert.ok(t.x1 <= m.x0 || t.y1 <= m.y0 + 5, `${at}：段數文字壓到量表`);
      }
    }
  } finally { meter.stop(); }
  seen.forEach((n, i) => assert.ok(n.drift > 20 && n.end > 5 && n.tier > 3, `${sizes[i].join('x')}：甩尾中 ${n.drift} 幀、結束後 ${n.end} 幀、有段數 ${n.tier} 幀，樣本不夠`));
  assert.deepEqual([...problems], [], '時速文字壓到甩尾量表');

  // 彈出文字全部同時出現（小噴、擦牆、集氣完成、切換畫質）也不碰到量表與段數文字
  sizes.forEach(([w, h], i) => {
    game.start('time');
    game.resize(w, h);
    for (const p of hud.popups.splice(0)) p.o.destroy();
    for (const [size, dy] of [[54, 0], [28, 50], [28, 100], [22, 140]]) hud.popup('字', '#ffffff', size, 1, dy);
    const low = Math.max(...hud.popups.map((p) => p.y + p.size * 0.55 * hud.scale));
    for (const p of hud.popups.splice(0)) p.o.destroy();
    assert.ok(low < seen[i].top, `${w}x${h}：彈出文字（下緣 y ${low.toFixed(0)}）壓到段數文字（上緣 y ${seen[i].top.toFixed(0)}）`);
  });
});

/** 車模型（assets/kart.glb）最外圍的頂點（車身座標）：很多個方向各取最遠的一點 */
function kartShell() {
  const b = readFileSync(new URL('../assets/kart.glb', import.meta.url)), n = b.readUInt32LE(12);
  const g = JSON.parse(b.subarray(20, 20 + n).toString('utf8')), pts = [];
  for (const nd of g.nodes) {
    if (nd.mesh === undefined) continue;
    assert.ok(!nd.rotation && !nd.scale && !nd.matrix && !nd.children, `${nd.name} 不只有平移，頂點位置要另外算`);
    const move = nd.translation || [0, 0, 0]; // 車的節點都在最上層，只有平移
    for (const q of g.meshes[nd.mesh].primitives) {
      const a = g.accessors[q.attributes.POSITION], v = g.bufferViews[a.bufferView];
      const o = 28 + n + (v.byteOffset || 0) + (a.byteOffset || 0), step = v.byteStride || 12;
      for (let i = 0; i < a.count; i++) pts.push(move.map((c, k) => c + b.readFloatLE(o + i * step + k * 4)));
    }
  }
  const out = new Set(), N = 400;
  for (let i = 0; i < N; i++) {
    const y = 1 - 2 * (i + 0.5) / N, r = Math.sqrt(1 - y * y), dx = r * Math.cos(i * 2.399963), dz = r * Math.sin(i * 2.399963);
    let far = -Infinity, best = null;
    for (const p of pts) { const d = p[0] * dx + p[1] * y + p[2] * dz; if (d > far) { far = d; best = p; } }
    out.add(best);
  }
  return [...out];
}
/** 車在螢幕上 y0～y1 這一帶佔的左右範圍（用外框凸包算，只會多算不會少算）；不在這一帶回傳 null */
function kartSpan(game, shell, y0, y1) {
  const xs = [], p = shell.map((v) => game.project(...v));
  for (let i = 0; i < p.length; i++) {
    if (p[i][1] >= y0 && p[i][1] <= y1) xs.push(p[i][0]);
    // 凸包跟水平線的交點，最左最右一定落在某兩點的連線上
    for (let j = 0; j < i; j++) for (const y of [y0, y1]) {
      if ((p[i][1] - y) * (p[j][1] - y) < 0) xs.push(p[i][0] + (p[j][0] - p[i][0]) * (y - p[i][1]) / (p[j][1] - p[i][1]));
    }
  }
  return xs.length ? { x0: Math.min(...xs), x1: Math.max(...xs), y0, y1 } : null;
}

test('bug017_tier_text_clear_of_own_kart', async () => {
  const game = await sharedGame();
  const { hud } = game, shell = kartShell();
  const sizes = [[1280, 720], [844, 390], [667, 375], [640, 360], [568, 320]];
  const seen = sizes.map(() => ({ n: 0, onKart: 0, worst: 0, top: Infinity })), problems = new Set();
  const meter = watchMeter(hud.meter);
  try {
    game.start('time');
    // 自動駕駛真的甩尾；五種尺寸輪流，每幀換一種，看甩尾結束後 0.6 秒內的每一幀
    for (let i = 0; i < 60 * 75; i++) {
      const [w, h] = sizes[i % 5], n = seen[i % 5], at = `${w}x${h}`;
      game.resize(w, h);
      game.frames(1);
      if (!hud.tMeter.text) continue;
      const s = hud.scale, b = textBox(hud.tMeter), pad = 1.2 * s; // 描邊：16 級字的描邊 2.24，一半露在字外
      const t = { x0: b.x0 - pad, x1: b.x1 + pad, y0: b.y0, y1: b.y1 }; // 上下的行高已經比描邊多
      n.n++;
      n.top = Math.min(n.top, t.y0);
      const kart = kartSpan(game, shell, t.y0, t.y1);
      if (kart && overlap(t, kart)) { n.onKart++; n.worst = Math.max(n.worst, Math.min(t.x1, kart.x1) - Math.max(t.x0, kart.x0)); }
      const m = meter.box(), gp = hud.gaugePos, left = gp.x - gp.w / 2 - 30 * s;
      for (const [name, o] of [
        ['時速數字', speedInk(hud.tSpeed, INK_TOP.speed, s)], ['km/h', speedInk(hud.tKmh, INK_TOP.kmh, s)],
        ['甩尾量表', m],
        ['集氣條與氮氣圓點', { x0: left - 3, x1: left + gp.w + 64 * s + 2, y0: gp.y - 12 * s - 2, y1: gp.y + 12 * s + 2 }],
      ]) if (overlap(t, o)) problems.add(`${at} 段數文字（${show(t)}）壓到${name}（${show(o)}）`);
      for (const o of hud.touchButtons) { // 按鈕是圓的：量圓心到文字框最近的距離，外圈線再多 1.5
        const d = Math.hypot(o.c.x - Math.max(t.x0, Math.min(t.x1, o.c.x)), o.c.y - Math.max(t.y0, Math.min(t.y1, o.c.y)));
        if (d < o.r + 1.5) problems.add(`${at} 段數文字（${show(t)}）壓到觸控鈕 ${o.name}`);
      }
      if (t.x0 < 0 || t.y0 < 0 || t.x1 > w || t.y1 > h) problems.add(`${at} 段數文字（${show(t)}）跑出畫面`);
    }
  } finally { meter.stop(); }
  seen.forEach((n, i) => assert.ok(n.n > 30, `${sizes[i].join('x')}：有段數文字的只有 ${n.n} 幀，樣本不夠`));
  const hit = seen.map((n, i) => n.onKart && `${sizes[i].join('x')} ${n.n} 幀裡 ${n.onKart} 幀，最寬 ${n.worst.toFixed(0)} 像素`).filter(Boolean);
  assert.deepEqual(hit, [], '段數文字疊到自己的車');
  assert.deepEqual([...problems], [], '段數文字壓到別的東西');

  // 彈出文字全部同時出現（小噴、擦牆、集氣完成、切換畫質）也不碰到
  sizes.forEach(([w, h], i) => {
    game.resize(w, h);
    for (const p of hud.popups.splice(0)) p.o.destroy();
    for (const [size, dy] of [[54, 0], [28, 50], [28, 100], [22, 140]]) hud.popup('字', '#ffffff', size, 1, dy);
    const low = Math.max(...hud.popups.map((p) => p.y + p.size * 0.55 * hud.scale));
    for (const p of hud.popups.splice(0)) p.o.destroy();
    assert.ok(low < seen[i].top, `${w}x${h}：彈出文字（下緣 y ${low.toFixed(0)}）壓到段數文字（上緣 y ${seen[i].top.toFixed(0)}）`);
  });
});
