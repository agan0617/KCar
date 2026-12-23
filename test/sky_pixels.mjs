// 天空測試共用：把 JPG 解成 RGB 像素（要 Python、Pillow）。快速測試也用這支，所以這裡只讀圖、不畫圖。
import { spawnSync } from 'node:child_process';

export const PYTHON = process.env.PYTHON || 'python';

// 一個 Python 解完全部（一張開一個，光啟動就佔掉大半時間）；同時解 4 張
const CODE = `
import sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
def load(p):
    im = Image.open(p).convert("RGB")
    return im.width.to_bytes(4, "little") + im.height.to_bytes(4, "little") + im.tobytes()
with ThreadPoolExecutor(4) as ex:
    for b in ex.map(load, sys.argv[1:]):
        sys.stdout.buffer.write(b)
`;

// 回傳跟 files 同順序的 [{ w, h, d }]，d 是逐列的 RGB
export function readPixels(files) {
  const r = spawnSync(PYTHON, ['-I', '-c', CODE, ...files], { maxBuffer: 1 << 30 });
  if (r.error || r.status !== 0) throw new Error(`讀不到天空圖：${r.error || r.stderr}`);
  let at = 0;
  return files.map(() => {
    const w = r.stdout.readUInt32LE(at), h = r.stdout.readUInt32LE(at + 4), d = r.stdout.subarray(at + 8, at + 8 + w * h * 3);
    at += 8 + w * h * 3;
    return { w, h, d };
  });
}
