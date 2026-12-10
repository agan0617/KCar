// 風格對照圖用的本機伺服器：靜態檔（repo 根目錄）＋ POST /save/<名稱>.png 存圖到 tmp_styleframes/
// 用法：node tools/art/sf_server.mjs  → http://localhost:8765/tools/art/styleframe.html?style=A
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const out = path.join(root, 'tmp_styleframes');
fs.mkdirSync(out, { recursive: true });
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.svg': 'image/svg+xml' };

http.createServer((req, res) => {
  const url = decodeURIComponent(req.url.split('?')[0]);
  if (req.method === 'POST' && url.startsWith('/save/')) {
    const name = path.basename(url.slice(6));
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
      const s = Buffer.concat(chunks).toString();
      fs.writeFileSync(path.join(out, name), Buffer.from(s.replace(/^data:image\/\w+;base64,/, ''), 'base64'));
      res.end('ok');
    });
    return;
  }
  // /res/… → 素材原檔目錄（repo 外）
  const RES = 'D:\\GameResources\\Art\\KCar';
  const base = url.startsWith('/res/') ? RES : root;
  const f = path.join(base, url.startsWith('/res/') ? url.slice(5) : url === '/' ? 'index.html' : url);
  if (!f.startsWith(base) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.statusCode = 404; res.end(); return; }
  res.setHeader('Content-Type', TYPES[path.extname(f)] || 'application/octet-stream');
  res.setHeader('Cache-Control', 'no-store');
  fs.createReadStream(f).pipe(res);
}).listen(8765, () => console.log('http://localhost:8765/'));
