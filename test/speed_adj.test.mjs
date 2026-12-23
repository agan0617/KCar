// 每條賽道的電腦極速調整值（規格 7.2、7.4、7.8、13.7；US-030）：單機跑真的 main.js、多人連真的 server、模擬工具跑真的 sim.mjs。
//
//   node --test --test-reporter=tap test/speed_adj.test.mjs
//   node --test --test-reporter=tap --test-name-pattern="^rival_speed_matches_spec_7_2$" test/speed_adj.test.mjs   （只跑一支）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { TRACKS, aiLevel } from '../js/tracks.js';
import { Track } from '../js/track.js';
import { Race } from '../js/race.js';
import { Kart } from '../js/kart.js';
import { PROTO } from '../js/net/shared.js';
import { VERSION } from '../js/version.js';
import { readTrackData } from '../server/load_track.mjs';
import { openGame } from './game_harness.mjs';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (p) => readFileSync(join(root, p), 'utf8').replace(/\r\n/g, '\n');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const DT = 1 / 120;
const near = (got, want, tol, what) => assert.ok(Math.abs(got - want) <= tol + 1e-9, `${what}：是 ${got}，應該是 ${want}`);
const catchUp = (gap) => Math.max(-0.03, Math.min(0.05, gap / 600)); // 規格 7.4

/** 規格 7.2 的實際值表：賽道 id → { adj, speed: [Mochi, Azuki, Kinako] } */
const SPEC = (() => {
  const html = read('docs/spec.html');
  const at = html.indexOf('<h3>7.2 ');
  const s = html.slice(at, html.indexOf('<h3', at + 4));
  const out = {};
  for (const [, name, cells] of s.matchAll(/<tr><td>([^（<]+)（[\d.]+）<\/td><td>(.*?)<\/td><\/tr>/g)) {
    const [adj, speed] = cells.split('</td><td>');
    out[TRACKS.find((t) => t.name === name).id] = { adj: Number(adj.replace('−', '-')), speed: speed.split('／').map(Number) };
  }
  assert.deepEqual(Object.keys(out), TRACKS.map((t) => t.id), '7.2 實際值表的賽道跟 tracks.js 不同');
  return out;
})();
const TABLE_TOL = 0.0005; // 表上寫到小數第三位

// ------------------------------------------------------------ 真的 server
async function withServer(fn) {
  const port = await new Promise((resolve, reject) => {
    const s = createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => { const { port: p } = s.address(); s.close(() => resolve(p)); });
  });
  const server = spawn(process.execPath, ['server/server.mjs', '--port', String(port)], { cwd: root, stdio: 'ignore' });
  const clients = [];
  try {
    let up = false;
    for (let i = 0; i < 100 && !up; i++) {
      try { up = (await fetch(`http://127.0.0.1:${port}/version`)).ok; } catch { await sleep(100); }
    }
    assert.ok(up, 'server 10 秒內沒起來');
    await fn(async (name) => { const c = await connect(port, name); clients.push(c); return c; });
  } finally {
    for (const c of clients) c.ws.close();
    server.kill();
  }
}

async function connect(port, name) {
  const ws = new WebSocket(`ws://127.0.0.1:${port}/ws`);
  const waits = [];
  const c = {
    ws,
    send: (m) => ws.send(JSON.stringify(m)),
    /** 等到下一則符合的訊息 */
    next: (t, ok = () => true) => new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error(`${name} 10 秒內沒收到 ${t}`)), 10000);
      waits.push({ t, ok, resolve: (m) => { clearTimeout(timer); resolve(m); } });
    }),
  };
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data);
    if (m.t === 'prep') c.send({ t: 'loaded' });
    const i = waits.findIndex((w) => w.t === m.t && w.ok(m));
    if (i >= 0) waits.splice(i, 1)[0].resolve(m);
  };
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = () => reject(new Error('連不上 server')); });
  const hi = c.next('welcome');
  c.send({ t: 'hello', ver: VERSION, proto: PROTO, name });
  await hi;
  return c;
}

/** 快照裡每個座位的極速倍率、累計距離、誰在開（h 真人／b 空位電腦／a 代駕） */
const seatsOf = (snap) => snap.r.map(([seat, state, , , , , ctrl]) => {
  const k = {};
  Kart.prototype.setState.call(k, state);
  return { seat, ctrl, topMul: k.topMul, dist: k.dist };
});

// ------------------------------------------------------------ AC1
test('rival_speed_matches_spec_7_2', async (t) => {
  await t.test('adjust_in_tracks_js', () => {
    for (const meta of TRACKS) assert.equal(meta.speedAdj ?? 0, SPEC[meta.id].adj, `${meta.name}：tracks.js 的極速調整值跟 7.2 不同`);
  });

  await t.test('online_empty_seats', () => withServer(async (join_) => {
    const me = await join_('甲');
    for (const meta of TRACKS) {
      const room = me.next('room');
      me.send({ t: 'create', track: meta.id });
      await room;
      const snap = me.next('snap');
      me.send({ t: 'start' });
      const seats = seatsOf(await snap); // 倒數中，車都還停在起跑格
      const lead = seats[0].dist;
      assert.deepEqual(seats.map((s) => s.ctrl), ['h', 'b', 'b', 'b']);
      seats.slice(1).forEach((s, i) => near(s.topMul - catchUp(lead - s.dist), SPEC[meta.id].speed[i], TABLE_TOL, `多人 ${meta.name} 第 ${i + 1} 位空位電腦的極速倍率`));
      me.send({ t: 'leave' });
    }
  }));

  await t.test('single_player', async () => {
    const game = await openGame({ track: TRACKS[0].id });
    for (const meta of TRACKS) {
      await game.selectTrack(meta.id);
      const check = (where) => {
        const { racers, track } = game.G.race;
        assert.equal(track.name, meta.name, `${where}：賽道沒換過來`);
        const rivals = racers.filter((r) => !r.isPlayer);
        assert.equal(rivals.length, 3);
        rivals.forEach((r, i) => near(r.baseSpeed, SPEC[meta.id].speed[i], TABLE_TOL, `單機 ${meta.name} ${r.name} 的極速倍率（${where}）`));
      };
      check('首頁');
      game.KR.start('race');
      check('競賽');
    }
  });
});

// ------------------------------------------------------------ AC2
test('speed_adjust_only_on_rivals_before_finish', async (t) => {
  const newRace = (opts = {}) => {
    const meta = TRACKS.find((m) => m.id === 'snow');
    const track = new Track(readTrackData(root, meta.id));
    return new Race(track, { mode: 'race', laps: meta.laps, difficulty: aiLevel(meta), speedAdj: meta.speedAdj, rng: () => 0.5, ...opts });
  };
  const idle = { steer: 0, throttle: 0, braking: false, driftHeld: false, jet: false, pressed: () => false };

  await t.test('catch_up_on_adjusted_speed', () => {
    for (const gap of [0, 12, 300, -6, -300]) {
      const race = newRace();
      race.racers.filter((r) => !r.isPlayer).forEach((r) => { r.kart.dist = 500; });
      race.player.kart.dist = 500 + gap;
      race.step(DT, idle, true);
      race.racers.filter((r) => !r.isPlayer).forEach((r, i) => near(r.kart.topMul, SPEC.snow.speed[i] + catchUp(gap), TABLE_TOL, `玩家領先 ${gap} m，${r.name} 的極速倍率`));
    }
  });
  await t.test('finished_rival_0_85_player_1', () => {
    for (const playerSkill of [null, {}]) {
      const race = newRace({ playerSkill });
      race.racers[0].finishT = 100;
      race.step(DT, idle, true);
      assert.equal(race.racers[0].kart.topMul, 0.85, '電腦完賽後');
      assert.equal(race.player.kart.topMul, 1, playerSkill ? '自動駕駛的玩家' : '玩家');
    }
  });
  await t.test('online_player_and_substitute_1', () => withServer(async (join_) => {
    const a = await join_('甲'), b = await join_('乙');
    const room = a.next('room');
    a.send({ t: 'create', track: 'snow' });
    const { code } = await room;
    const both = a.next('room', (m) => m.players.length === 2);
    b.send({ t: 'join', code });
    await both;
    const first = a.next('snap');
    a.send({ t: 'start' });
    assert.deepEqual(seatsOf(await first).map((s) => [s.ctrl, s.ctrl === 'h' ? s.topMul : null]), [['h', 1], ['h', 1], ['b', null], ['b', null]]);
    // 乙離開，座位交給電腦代駕
    const sub = a.next('snap', (m) => seatsOf(m)[1].ctrl === 'a');
    b.send({ t: 'leave' });
    const seats = seatsOf(await sub);
    assert.equal(seats[0].topMul, 1, '真人玩家的極速倍率');
    assert.equal(seats[1].topMul, 1, '代駕車的極速倍率');
    seats.slice(2).forEach((s, i) => near(s.topMul - catchUp(seats[0].dist - s.dist), SPEC.snow.speed[i], TABLE_TOL, `第 ${i + 1} 位空位電腦的極速倍率`));
  }));
});

// ------------------------------------------------------------ AC3
test('sim_race_adj_sets_player_speed', () => {
  const speeds = (...args) => {
    const r = spawnSync(process.execPath, [join(root, 'tools/sim.mjs'), 'race', 'beach', 'volcano', '1', ...args], { encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
    return r.stdout.split(/\r?\n/).filter((l) => /^\w/.test(l)).map((l) => {
      const m = /^(\w+) .*玩家=(完美|普通).*玩家極速倍率 ([\d.]+)/.exec(l);
      assert.ok(m, `沒印玩家的極速倍率：${l}`);
      return [m[1], m[2], Number(m[3])];
    });
  };
  const want = (f) => ['beach', 'volcano'].flatMap((id) => ['完美', '普通'].map((who) => [id, who, f(id)]));
  assert.deepEqual(speeds(), want(() => 1), '不加 adj=1');
  assert.deepEqual(speeds('adj=1'), want((id) => Number((1 + SPEC[id].adj).toFixed(3))), '加 adj=1');
});

// ------------------------------------------------------------ AC4
test('readme_speed_adjust_and_adj_option', () => {
  const lines = read('README.md').split('\n');
  const about = lines.find((l) => l.startsWith('電腦車手用跟玩家同一套物理'));
  assert.ok(about, 'README 找不到介紹電腦車手的那段');
  assert.ok(about.includes('賽道越難，牠們甩尾角度控制得越好、走線越準；極速則是每條賽道分開調'), 'README 沒寫極速是每條賽道分開調');
  assert.ok(!about.includes('牠們越強（極速'), 'README 還寫賽道越難極速越高');
  const usage = lines.find((l) => /^node tools\/sim\.mjs race .*\badj=1\b/.test(l));
  assert.ok(usage, 'README 的模擬工具沒有 adj=1 的指令');
  assert.match(usage, /#.*玩家的極速.*極速調整值/, 'README 沒寫 adj=1 做什麼');
});
