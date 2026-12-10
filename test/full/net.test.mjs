// 完整測試（收工與合併前才跑，一場要 2～3 分鐘，是真的照時間跑）：多人連線整條路
// 開一個 server（模擬單向延遲 20ms＋抖動 10ms），用 tools/nettest.mjs 開 2 個假玩家跑完一場椰林海灘，
// 要收得到結算、沒有人斷線。回滾修正量只印出來，不當門檻（看 README〈同步做法〉的實測值判斷）。
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:net';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((resolve, reject) => {
    const s = createServer();
    s.once('error', reject);
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
  });
}

function collect(child) {
  let out = '';
  child.stdout.on('data', (d) => { out += d; });
  child.stderr.on('data', (d) => { out += d; });
  return () => out;
}

test('net_race_two_players', { timeout: 420000 }, async () => {
  const port = await freePort();
  const server = spawn(process.execPath, ['server/server.mjs', '--port', String(port), '--lag', '20', '--jitter', '10'], { cwd: root });
  const serverOut = collect(server);
  try {
    // 等 server 起來（/version 回得到）
    let up = false;
    for (let i = 0; i < 50 && !up; i++) {
      try { up = (await fetch(`http://127.0.0.1:${port}/version`)).ok; } catch { await sleep(200); }
    }
    assert.ok(up, `server 10 秒內沒起來：\n${serverOut().slice(-2000)}`);

    const client = spawn(process.execPath, ['tools/nettest.mjs', '2', 'beach', String(port)], { cwd: root });
    const out = collect(client);
    const code = await new Promise((resolve) => client.on('close', resolve));
    const text = out();
    console.log(text.split('\n').filter((l) => /回滾修正|名次/.test(l)).join('\n'));
    assert.equal(code, 0, `nettest 結束碼 ${code}：\n${text.slice(-2000)}`);
    assert.doesNotMatch(text, /沒收到結算/, `沒收到結算（逾時）：\n${text.slice(-2000)}`);
    assert.match(text, /名次：/, `沒有名次：\n${text.slice(-2000)}`);
    assert.doesNotMatch(text, /、斷線/, `有假玩家斷線：\n${text.slice(-2000)}`);
    assert.doesNotMatch(text, /錯誤/, `server 回錯誤：\n${text.slice(-2000)}`);
  } finally {
    server.kill();
  }
});
