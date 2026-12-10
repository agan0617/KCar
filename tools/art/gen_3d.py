# 參考圖 → 3D glb（TRELLIS.2，HF Space prithivMLmods/TRELLIS.2-Text-to-3D）
# 用法：python gen_3d.py <參考圖> <輸出 glb> [面數上限=40000] [貼圖=1024]
import sys, shutil, os, time
from gradio_client import Client, handle_file
img, dst = sys.argv[1], sys.argv[2]
faces = int(sys.argv[3]) if len(sys.argv) > 3 else 40000
texs = int(sys.argv[4]) if len(sys.argv) > 4 else 1024
t0 = time.time()
# token：環境變數 HF_TOKEN 優先，沒有才讀本機檔（不印出）
tok = os.environ.get('HF_TOKEN') or open(r'D:\GitHub\Komugi\secrets\hf_token.txt', encoding='utf-8').read().strip()
c = Client('prithivMLmods/TRELLIS.2-Text-to-3D', token=tok, verbose=False)
try:
    c.predict(api_name='/start_session')
except Exception as e:
    print('start_session:', e)
pre = c.predict(handle_file(img), api_name='/preprocess_image')
print('preprocessed', pre, f'{time.time()-t0:.0f}s', flush=True)
r = c.predict(handle_file(pre), 0, '1024', faces, texs, api_name='/generate_3d')
glb = r[1] if isinstance(r, (list, tuple)) else r
if isinstance(glb, dict):
    glb = glb.get('value') or glb.get('path')
os.makedirs(os.path.dirname(dst), exist_ok=True)
shutil.copy(glb, dst)
print(dst, os.path.getsize(dst), f'{time.time()-t0:.0f}s')
