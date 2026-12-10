# 文字 → 參考圖（Flux，HF Space gokaygokay/Flux-TRELLIS）
# 用法：python gen_img.py <輸出目錄> <名稱> <seed> "<prompt>"
import sys, shutil, os
from gradio_client import Client
out, name, seed, prompt = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
os.makedirs(out, exist_ok=True)
c = Client('gokaygokay/Flux-TRELLIS', verbose=False)
p = c.predict(prompt, seed, False, 1024, 1024, 3.5, api_name='/generate_flux_image')
dst = os.path.join(out, f'{name}.png' if str(p).lower().endswith('.png') else f'{name}{os.path.splitext(str(p))[1]}')
shutil.copy(p, dst)
print(dst)
