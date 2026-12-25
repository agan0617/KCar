"""賽道產生器 v2（格式見 TRACK_V2.md）：一份 <id>_layout.json → 畫面 GLB、中心線 path.json、碰撞 col.json。

用法（在 repo 根目錄）：
  <Blender>\\blender.exe -b --factory-startup -P tools\\blender\\build_track2.py -- . <賽道 id>
讀 tools\\blender\\<id>_layout.json，輸出 assets\\<id>.glb、assets\\<id>_path.json、assets\\<id>_col.json。

layout 的讀取、中心線取樣、捷徑、立體交叉判定在 tools\\check_layout2.py（檢查工具共用同一份計算）。
這支負責把它們變成模型與碰撞：

- 路面（每點不同寬、側傾）、路緣石、路肩（edge 材質）、開放路肩外接地形的過渡帶（Verge）
- 護牆 wall／低護欄 rail（橋上一律有護欄）、跳台缺口（兩端斷面＋底下深谷＋水）
- 加速帶、捷徑土路、立體交叉（上層做成橋面板＋橋墩，避開下層路面）
- hazard（熔岩、水）、隧道外殼（只有畫面）、地圖邊界牆（車開得到的範圍外緣）
- 地形：貼著路的高度、離路越遠越回到主題的起伏；路底下的地形壓低，不會穿出路面

畫面與碰撞用同一組三角形（路面、路緣石、路肩、過渡帶、加速帶、地形），兩邊永遠對得上。
座標：一律寫遊戲座標（three.js，Y 朝上），建 Blender 物件時才轉；layout 的 p 是 [x, z, y]。
"""
import base64
import bisect
import bpy
import json
import math
import os
import random
import re
import struct
import sys
import time
from mathutils import Matrix, Vector, noise

_SELF = os.path.dirname(os.path.abspath(__file__))
HERE = _SELF
if not os.path.exists(os.path.join(HERE, 'common.py')):  # 開發用副本（tmp_layout\）
    HERE = os.path.join(os.path.dirname(HERE), 'tools', 'blender')
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))  # tools\：check_layout2
if _SELF != HERE:
    sys.path.insert(0, _SELF)  # 開發用副本旁邊若有 check_layout2.py 就用它
from common import (B, Builder, Instances, M, _lin, basis, box, cone, cylinder, export_glb, hexc, mat, reset_scene, sphere)  # noqa: E402
import check_layout2 as L2  # noqa: E402

# 參數：<repo> <賽道 id> [--out <輸出目錄>] [--theme <主題>]（後兩個是測試用：輸出到別處、換主題試撒）
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OPTS = {}
_pos = []
_k = 0
while _k < len(argv):
    if argv[_k].startswith('--') and _k + 1 < len(argv):
        OPTS[argv[_k][2:]] = argv[_k + 1]
        _k += 2
    else:
        _pos.append(argv[_k])
        _k += 1
ROOT = os.path.abspath(_pos[0] if _pos else '.')
TRACK = _pos[1] if len(_pos) > 1 else 'testbed'
OUTDIR = os.path.abspath(OPTS['out']) if 'out' in OPTS else os.path.join(ROOT, 'assets')
LAYOUT = L2.load_layout(TRACK, ROOT)
if not L2.is_v2(LAYOUT):
    raise SystemExit(f'[track2] {TRACK}_layout.json 不是 v2 格式（points 要是物件，見 TRACK_V2.md）')
THEME = OPTS.get('theme', LAYOUT.get('theme', 'hills'))
random.seed(617 + sum(map(ord, TRACK)))
T0 = time.time()


def log(*a):
    print('[track2]', *a, f'({time.time() - T0:.1f}s)', flush=True)


reset_scene()

# ================================================================ 主題（模型顏色；天空、燈光在 js/themes.js）
# terrain：hills 起伏丘陵、dunes 沙丘、flat 平地、sea 小島（外圍沉進海裡）、quay 碼頭
# surf：地形的地面種類（col.json）
THEMES = {
    'hills': dict(ground='#6cc24a', terrain='hills', amp=16, curb=('#e53935', '#f4f4f4'),
                  wall=('#1e88e5', '#fafafa', '#ffd54f'), banner='#1a3fa0', surf='grass',
                  trees=('#43a047', '#7cc95a', '#2e8b3e', '#2f7d55'), mountains=('#6f9a86', '#86a3bd', '#7c8fa8')),
    'beach': dict(ground='#f0d595', terrain='sea', amp=3, curb=('#ff7043', '#ffffff'),
                  wall=('#26c6da', '#ffffff', '#ffb74d'), banner='#00838f', surf='sand',
                  trees=('#2e9b4f', '#4cbb5c', '#2e9b4f', '#4cbb5c'), mountains=('#4caf50', '#66bb6a', '#43a047')),
    'desert': dict(ground='#e2a865', terrain='dunes', amp=12, curb=('#e65100', '#fff3e0'),
                   wall=('#d84315', '#ffe0b2', '#8d6e63'), banner='#bf360c', surf='sand',
                   trees=('#3f9b4f', '#a88b4a', '#3f9b4f', '#a88b4a'), mountains=('#b5552f', '#c96b3c', '#a3462a')),
    'snow': dict(ground='#f2f6fb', terrain='hills', amp=26, curb=('#1e88e5', '#ffffff'),
                 wall=('#e53935', '#fafafa', '#90caf9'), banner='#1565c0', surf='snow',
                 trees=('#2c6b4f', '#2c6b4f', '#2c6b4f', '#2c6b4f'), mountains=('#dfe8f2', '#c9d6e3', '#b8c7d8')),
    'city': dict(ground='#3b404c', terrain='flat', amp=0, curb=('#ffd600', '#222222'),
                 wall=('#ff2e88', '#20232c', '#00e5ff'), banner='#311b92', surf='grass',
                 trees=('#2e7d32', '#388e3c', '#2e7d32', '#1b5e20'), mountains=('#2a2f3a', '#323848', '#262b36')),
    'volcano': dict(ground='#3d3436', terrain='hills', amp=20, curb=('#d50000', '#212121'),
                    wall=('#4e342e', '#ff7043', '#ffab00'), banner='#3e2723', surf='grass',
                    trees=('#4a3b38', '#5d4037', '#4a3b38', '#3e2723'), mountains=('#3a2a28', '#4a3230', '#2e2220')),
    'sakura': dict(ground='#9ccc65', terrain='hills', amp=10, curb=('#e91e63', '#ffffff'),
                   wall=('#d32f2f', '#fafafa', '#f8bbd0'), banner='#ad1457', surf='grass',
                   trees=('#f8bbd0', '#f48fb1', '#fce4ec', '#2f7d55'), mountains=('#8fa8b8', '#a3b4c8', '#7c8fa8')),
    'autumn': dict(ground='#b39b4c', terrain='hills', amp=24, curb=('#d84315', '#fff3e0'),
                   wall=('#6d4c41', '#ffe0b2', '#ff8f00'), banner='#bf360c', surf='grass',
                   trees=('#d84315', '#ff8f00', '#c62828', '#6d8f3a'), mountains=('#8d6e63', '#a1887f', '#795548')),
    'candy': dict(ground='#ffdff0', terrain='hills', amp=9, curb=('#ff4fa3', '#ffffff'),
                  wall=('#ff80ab', '#ffffff', '#80d8ff'), banner='#ec407a', surf='grass',
                  trees=('#ff80ab', '#80d8ff', '#b9f6ca', '#ffd180'), mountains=('#f8bbd0', '#e1bee7', '#b3e5fc')),
    'harbor': dict(ground='#4a4f5a', terrain='quay', amp=0, curb=('#ffd600', '#222222'),
                   wall=('#1e88e5', '#20232c', '#ffca28'), banner='#0d47a1', surf='grass',
                   trees=('#2e7d32', '#388e3c', '#2e7d32', '#1b5e20'), mountains=('#1d2433', '#232b3c', '#1a2030')),
}
TH = THEMES.get(THEME, THEMES['hills'])
NIGHT = THEME in ('city', 'harbor')
TINT = {  # 地面頂點色：(亮處, 暗處, 路邊磨損帶)，sRGB 乘數
    'hills': ((1.0, 1.0, 1.0), (0.74, 0.86, 0.62), (0.86, 0.8, 0.62)),
    'beach': ((1.0, 1.0, 1.0), (0.94, 0.88, 0.78), (0.9, 0.86, 0.78)),
    'desert': ((1.0, 1.0, 1.0), (0.86, 0.7, 0.58), (0.92, 0.84, 0.72)),
    'snow': ((1.0, 1.0, 1.0), (0.82, 0.88, 1.0), (0.8, 0.82, 0.86)),
    'city': ((1.0, 1.0, 1.0), (0.8, 0.82, 0.9), (0.72, 0.72, 0.76)),
    'volcano': ((1.0, 1.0, 1.0), (0.66, 0.58, 0.6), (0.78, 0.68, 0.64)),
    'sakura': ((1.0, 1.0, 1.0), (0.8, 0.9, 0.72), (0.92, 0.86, 0.8)),
    'autumn': ((1.0, 1.0, 1.0), (0.84, 0.7, 0.56), (0.86, 0.78, 0.66)),
    'candy': ((1.0, 1.0, 1.0), (0.74, 0.98, 0.9), (0.96, 0.9, 0.94)),
    'harbor': ((1.0, 1.0, 1.0), (0.84, 0.87, 0.94), (0.74, 0.74, 0.78)),
}.get(THEME, ((1.0, 1.0, 1.0), (0.74, 0.86, 0.62), (0.86, 0.8, 0.62)))

# 地面種類（col.json 的 surf）
SURF = {'road': 0, 'curb': 1, 'grass': 2, 'boost': 3, 'dirt': 4, 'hazard': 5, 'sand': 6, 'snow': 6}
TERRAIN_SURF = SURF.get(TH['surf'], 2)

OPEN_REACH = 40.0    # 開放路肩：路肩外緣再往外多遠內車開得到（地圖邊界牆圍在這裡）
BLEND = 40.0         # 地形從路邊高度漸變回主題起伏的距離
APRON = (1.5, 4.0, 8.0, 13.0, 19.0, 26.0)  # 開放路肩外的過渡帶環（離路肩外緣的距離）
WALL_PROF = [(0, -0.7), (0, 0.72), (0.0525, 0.86), (0.175, 0.96), (0.35, 1.0), (0.525, 0.96), (0.6475, 0.86), (0.7, 0.72), (0.7, -0.7)]
RAIL_PROF = [(0.0, 0.42), (0.0, 0.82), (0.12, 0.82), (0.12, 0.42)]
CURB_PROF = [(0.0, 0.02), (0.5, 0.125), (1.0, 0.05), (1.0, -0.15)]  # (路緣石寬的比例, 高度)
WALL_H, RAIL_H = 1.0, 0.82
WALL_T = 0.7         # 護牆厚度
DECK_T = 1.4         # 橋面板厚度
DECK_EDGE = 0.75     # 橋面板比路肩外緣多出去的寬度（放護欄）

# ================================================================ 賽道模型（取樣、捷徑、交叉）
MD = L2.build_model(LAYOUT)
MAIN = MD['main']
SCS = MD['shortcuts']
STRIPS = MD['strips']
GAPS = MD['gaps']
N = MAIN.n
log(f'{TRACK} ({THEME}) length={MAIN.length:.1f}m samples={N} shortcuts={len(SCS)} gaps={len(GAPS)} '
    f'bridge samples={sum(sum(st.bridge) for st in STRIPS)}')
for c in L2.cluster(MD['crossings']):
    log(f'  crossing: {c["a"]}#{c["ia"]} over {c["b"]}#{c["ib"]} dy={c["dy"]:.1f}m' + ('' if c['dy'] >= L2.MIN_CLEAR else '  !! < 7m'))
if MD['conflicts']:
    log(f'  !! {len(MD["conflicts"])} 處路面重疊但高差不足（請跑 tools/check_layout2.py）')
GAP_OF = {}
for g in GAPS:
    for k in range(g['count']):
        GAP_OF[(g['g0'] + k) % N] = g

smooth = L2.smooth


def lerp3(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


# ---------------------------------------------------------------- hazard 多邊形

def poly_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2


def expand_poly(poly, d):
    n = len(poly)
    ccw = poly_area(poly) > 0
    out = []
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        ns = []
        for a, b in ((p0, p1), (p1, p2)):
            dx, dz = b[0] - a[0], b[1] - a[1]
            ll = math.hypot(dx, dz) or 1.0
            ns.append((dz / ll, -dx / ll) if ccw else (-dz / ll, dx / ll))
        mx, mz = ns[0][0] + ns[1][0], ns[0][1] + ns[1][1]
        ml = math.hypot(mx, mz) or 1.0
        mx, mz = mx / ml, mz / ml
        k = min(2.0, 1.0 / max(0.2, mx * ns[0][0] + mz * ns[0][1]))
        out.append((p1[0] + mx * d * k, p1[1] + mz * d * k))
    return out


def triangulate(poly):
    """ear clipping；回傳頂點索引三元組。"""
    idx = list(range(len(poly)))
    if poly_area(poly) < 0:
        idx.reverse()
    tris = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= 0 and cross(b, c, p) >= 0 and cross(c, a, p) >= 0
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if cross(a, b, c) <= 1e-9:
                continue
            if any(inside(poly[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def sdist(x, z, poly):
    """到多邊形邊界的距離，裡面為負。"""
    dmin = 1e18
    for i in range(len(poly)):
        ax, az = poly[i]
        bx, bz = poly[(i + 1) % len(poly)]
        ex, ez = bx - ax, bz - az
        l2 = ex * ex + ez * ez or 1e-9
        u = max(0.0, min(1.0, ((x - ax) * ex + (z - az) * ez) / l2))
        dmin = min(dmin, math.hypot(x - ax - ex * u, z - az - ez * u))
    return -dmin if L2.point_in_poly(x, z, poly) else dmin


def corr_margin(x, z, reach=40.0):
    """離最近的路肩外緣多遠（橋、缺口不算：hazard 可以在它們底下）。"""
    m = 1e9
    for st in STRIPS:
        for j in st.near(x, z, reach):
            k = st.nxt(j)
            if k is None or not (st.drawn[j] and st.drawn[k]) or st.bridge[j] or st.bridge[k] or st.gap[j] or st.gap[k]:
                continue
            a, b = st.S[j], st.S[k]
            ex, ez = b[0] - a[0], b[2] - a[2]
            l2 = ex * ex + ez * ez or 1e-9
            u = max(0.0, min(1.0, ((x - a[0]) * ex + (z - a[2]) * ez) / l2))
            d = math.hypot(x - a[0] - ex * u, z - a[2] - ez * u) - max(st.eo_max(j), st.eo_max(k))
            m = min(m, d)
    return m


def hz_expand(poly, d):
    """外擴 d 公尺（水岸蓋到斜坡下）；靠近路的地方不外擴（離路肩外緣 6m 內維持 layout 原本的岸線）。"""
    out = []
    full = expand_poly(poly, d)
    for p, q in zip(poly, full):
        dd = d
        for _ in range(8):
            x, z = p[0] + (q[0] - p[0]) * dd / d, p[1] + (q[1] - p[1]) * dd / d
            if corr_margin(x, z) >= 6.0 or dd <= 0:
                break
            dd = max(0.0, dd - 1.0)
        out.append((p[0] + (q[0] - p[0]) * dd / d, p[1] + (q[1] - p[1]) * dd / d))
    return out


def hz_tris(poly):
    """多邊形三角化，壓到路面（路肩外緣內）的部分細分後丟掉。回傳 [((x,z),(x,z),(x,z))]。"""
    out = []

    def rec(a, b, c, depth):
        cxz = ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3)
        size = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
        m = min(corr_margin(*q, reach=size + 40) for q in (a, b, c, cxz))
        if m > 0.3 + 0.05:
            out.append((a, b, c))
            return
        if size < 1.6 or depth > 12:
            if corr_margin(*cxz) > 0.3:
                out.append((a, b, c))
            return
        ab, bc, ca = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2), ((c[0] + a[0]) / 2, (c[1] + a[1]) / 2)
        for t in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)):
            rec(*t, depth + 1)
    for i, j, k in triangulate(poly):
        rec(poly[i], poly[j], poly[k], 0)
    return out


HAZ = []
for hz in LAYOUT.get('hazards', []):
    poly = [(float(p[0]), float(p[1])) for p in hz['poly']]
    HAZ.append({'type': hz.get('type', 'water'), 'poly': poly, 'y': float(hz.get('y', -1.0)),
                'vis': hz_expand(poly, 6.0)})

# ================================================================ 範圍、基準高度
allp = [p for st in STRIPS for p in st.S]
MARGIN = 260 if TH['terrain'] in ('sea', 'quay') else 230
minx = min(p[0] for p in allp) - MARGIN
maxx = max(p[0] for p in allp) + MARGIN
minz = min(p[2] for p in allp) - MARGIN
maxz = max(p[2] for p in allp) + MARGIN
cx, cz = (minx + maxx) / 2, (minz + maxz) / 2
FAR = max(maxx - minx, maxz - minz) / 2 + 160
WATER_Y = -0.6
QUAY = 52.0

# 基準高度：地形要貼合的取樣點高度做反距離加權（粗格子，查的時候雙線性）
_bp = [(st.S[i][0], st.S[i][1], st.S[i][2]) for st in STRIPS for i in range(0, st.n, 3) if st.terr_ok(i)]
BG = 30.0
bnx = int((maxx - minx) / BG) + 2
bnz = int((maxz - minz) / BG) + 2
BASE = []
for iz in range(bnz):
    row = []
    for ix in range(bnx):
        x, z = minx + ix * BG, minz + iz * BG
        num = den = 0.0
        for px, py, pz in _bp:
            w = 1.0 / ((px - x) ** 2 + (pz - z) ** 2 + 900.0)
            num += w * py
            den += w
        row.append(num / den)
    BASE.append(row)


def base(x, z):
    fx, fz = (x - minx) / BG, (z - minz) / BG
    ix = max(0, min(bnx - 2, int(fx)))
    iz = max(0, min(bnz - 2, int(fz)))
    tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
    a = BASE[iz][ix] * (1 - tx) + BASE[iz][ix + 1] * tx
    b = BASE[iz + 1][ix] * (1 - tx) + BASE[iz + 1][ix + 1] * tx
    return a * (1 - tz) + b * tz


def natural(x, z, emin):
    """主題的地形起伏（離路越遠越明顯）。"""
    y = base(x, z)
    mode = TH['terrain']
    amp = TH['amp']
    nz1 = noise.noise(Vector((x * 0.011, z * 0.011, 0.3))) * 0.5 + 0.5
    nz2 = noise.noise(Vector((x * 0.05, z * 0.05, 1.7)))
    k = smooth(4.0, 60.0, emin)
    ex = min(x - minx, maxx - x, z - minz, maxz - z)
    if mode == 'sea':
        # 小島沿著賽道長：離路肩外緣 c 公尺開始沉進海裡，c 隨雜訊變化 → 自然的海岸線（不跟地圖矩形走）
        c = 30.0 + 14.0 * noise.noise(Vector((x * 0.009, z * 0.009, 7.0))) + 5.0 * noise.noise(Vector((x * 0.03, z * 0.03, 2.5)))
        return y + nz2 * 0.3 * k - smooth(c - 14, c + 16, emin) * 7.0
    if mode == 'quay':
        edge = QUAY + noise.noise(Vector((x * 0.012, z * 0.012, 2.0))) * 8
        return y - smooth(edge, edge + 7, emin) * 5.0
    if mode == 'dunes':
        y += k * (abs(noise.noise(Vector((x * 0.018, z * 0.03, 4.0)))) * amp + nz2)
    elif mode != 'flat':
        y += k * max(0.0, nz1 * amp + nz2 * 1.5)
    y += (1 - smooth(0, 120, ex)) * (8 if mode == 'flat' else 55.0)
    return y


PIT_BACK = 6.0  # 深谷往起跳段、落地段底下多挖幾公尺（地形網格 6m 一格，斜坡才不會伸進缺口）


def pit(x, z, h):
    """跳台缺口底下的深谷。"""
    if not GAPS:
        return h
    pr = MAIN.project(x, z, 3, False)
    if pr is None:
        return h
    d, o, a, u, bi = pr
    s = MAIN.s[a] + u * MAIN.step
    g = None
    for gg in GAPS:
        s0 = MAIN.s[gg['lip']] - PIT_BACK
        span = (MAIN.s[gg['land']] - MAIN.s[gg['lip']]) % MAIN.length + 2 * PIT_BACK
        if (s - s0) % MAIN.length <= span:
            g = gg
            break
    if g is None:
        return h
    eo = MAIN.eo_max(bi)
    s = 1 - smooth(eo + 17, eo + 25, d)
    if s <= 0:
        return h
    return min(h, h + (g['pit'] - h) * s)


def hz_lower(x, z, h):
    for hz in HAZ:
        sd = sdist(x, z, hz['poly'])
        if sd > 8:
            continue
        floor = hz['y'] - 1.5 - min(2.0, max(0.0, -sd) * 0.15)
        if h > floor:
            # 路邊 1～7m 內不往下挖（車稍微出界不會一下子騰空掉進水裡）；水面延伸到路肩外 1m 為止
            keep = 1.0 - smooth(1.0, 7.0, corr_margin(x, z))
            h = floor + (h - floor) * max(smooth(0.0, 8.0, sd), keep)
    return h


def _closed_dist(st, side):
    """每個取樣點沿線到「這一側不開放」（有牆、橋、隧道、缺口）的最近距離。"""
    n = st.n
    closed = [st.drawn[i] and (st.gap[i] or st.bridge[i] or st.tunnel[i] or st.wall(i, side) != 'none') for i in range(n)]
    d = [0.0 if c else 1e9 for c in closed]
    order = list(range(2 * n)) if st.closed else list(range(n))
    for k in order:
        i, j = k % n, k % n - 1
        if j < 0 and not st.closed:
            continue
        d[i] = min(d[i], d[j % n] + st.step)
    for k in reversed(order):
        i, j = k % n, k % n + 1
        if j >= n and not st.closed:
            continue
        d[i] = min(d[i], d[j % n] + st.step)
    return d


CLOSED_D = {(st.name, side): _closed_dist(st, side) for st in STRIPS for side in (-1, 1)}


def region(x, z):
    """車開得到的範圍：r ≤ 0 在裡面。回傳 (r, 最近那條路是否為開放路肩, 最近那條路的高度)。
    開放路肩外 OPEN_REACH 公尺；快接到有牆段時 45 度斜收到護牆內面（不留開得進去、出不來的口袋）；
    有牆、橋、隧道那側貼著護牆外緣；缺口兩側留 1.5m。"""
    best = (1e9, False, 0.0)
    for st in STRIPS:
        pr = st.project(x, z, 4, False)
        if pr is None:
            continue
        d, o, a, u, bi = pr
        side = 1 if o >= 0 else -1
        eo = st.eo_max(bi)
        open_ = st.drawn[bi] and not st.gap[bi] and not st.bridge[bi] and not st.tunnel[bi] and st.wall(bi, side) == 'none'
        if open_:
            reach = eo + min(OPEN_REACH, CLOSED_D[(st.name, side)][bi])  # 45 度收到護牆內面（跟牆頭斜收同一條線）
        else:
            reach = eo + (1.5 if st.gap[bi] else WALL_T)
        r = d - reach
        if r < best[0]:
            best = (r, open_, st.S[bi][1])
    for hz in HAZ:  # hazard 整塊圈進來（邊界牆不會穿過熔岩池）
        r = sdist(x, z, hz['poly']) - 10.0
        if r < best[0]:
            best = (r, True, hz['y'])
    return best


BR_STRIPS = [st for st in STRIPS if any(st.bridge)]

# 隧道：每一段的沿線起訖、洞口；隧道上方的地形至少蓋到頂（外殼頂再上 0.7m），往兩側 1:1.7 斜下去像一座山
TUN_RUNS = []
_t = [MAIN.tunnel[i] and MAIN.seg_ok(i) for i in range(N)]
for _i in range(N):
    if _t[_i] and not _t[_i - 1]:
        _k = 0
        while _t[(_i + _k) % N] and _k < N:
            _k += 1
        TUN_RUNS.append({'i0': _i, 'i1': (_i + _k) % N, 's0': MAIN.s[_i], 'len': _k * MAIN.step})
TUN_ROOF = 4.2 + 3.2 + 0.8 + 0.7
PORTAL = 6.0     # 洞口前後幾公尺地形網格挖空（換成精細的補片＋擋土牆）


def tun_at(x, z):
    """(隧道段, 進隧道的沿線距離, 橫向距離, 外殼半寬, 路面高度)；不在隧道附近回 None。"""
    if not TUN_RUNS:
        return None
    pr = MAIN.project(x, z, 3, False)
    if pr is None:
        return None
    d, o, a, u, bi = pr
    s = MAIN.s[a] + u * MAIN.step
    for tr in TUN_RUNS:
        ds = (s - tr['s0'] + PORTAL * 2) % MAIN.length - PORTAL * 2
        if -PORTAL * 2 <= ds <= tr['len'] + PORTAL * 2:
            ii = min(max(bi, 0), N - 1)
            return tr, ds, d, MAIN.eo(ii) + 1.3 + 0.8, MAIN.surface_y(a, u, 0.0)
    return None


def tun_cover(x, z):
    """隧道頂上的地形高度下限；不在隧道段上方回 None。"""
    t = tun_at(x, z)
    if t is None:
        return None
    tr, ds, d, a, y = t
    if ds < 0 or ds > tr['len'] or d > a + 30:
        return None
    return y + TUN_ROOF - max(0.0, d - a) * 0.6


def tun_portal(x, z):
    """這一點在洞口前後 PORTAL 公尺、隧道寬度內（地形網格要挖空）。"""
    t = tun_at(x, z)
    if t is None:
        return False
    tr, ds, d, a, y = t
    return d <= a + 1.5 and (abs(ds) <= PORTAL or abs(ds - tr['len']) <= PORTAL)


def bridge_clamp(x, z, h):
    for st in BR_STRIPS:
        pr = st.project(x, z, 2, False)
        if pr is None:
            continue
        d, o, a, u, bi = pr
        eo = st.eo_max(bi)
        if st.bridge[bi] and d < eo + 6:
            top = st.surface_y(a, u, max(-eo, min(eo, o)))
            h = min(h, top - DECK_T - 0.6)
    return h


def tinfo(x, z):
    """地形高度（貼路、回到主題起伏、深谷、hazard 窪地），以及網格要往下壓的量、離最近路肩外緣的距離。"""
    num, den = 0.0, 1.0
    emin, lower = 1e9, 0.0
    for st in STRIPS:
        pr = st.project(x, z, 3, True)
        if pr is None:
            continue
        d, o, a, u, bi = pr
        side = 1 if o >= 0 else -1
        b = st.nxt(a)
        eo = st.eo(a) + (st.eo(b) - st.eo(a)) * u if b is not None else st.eo(a)
        e = d - eo
        if e < 0:
            E = st.surface_y(a, u, o) - 0.05
        else:
            E = st.surface_y(a, u, side * eo)
        aa = max(e, 0.0) / BLEND
        if aa < 1:
            s = aa * aa * (3 - 2 * aa)
            w = (1 - s) ** 2 / (aa * aa + 1e-4)
            num += w * E
            den += w
        emin = min(emin, e)
        if e < APRON[-1]:
            # 地形網格往下壓：路底下 0.6m、過渡帶底下 0.35m，到過渡帶最外圈歸零（那裡兩者同高、接得起來）
            lower = max(lower, (0.6 - 0.25 * smooth(0, 3, e)) * (1 - smooth(APRON[-1] - 7, APRON[-1], e)))
    h = (num + natural(x, z, emin)) / den
    h = pit(x, z, h)
    h = hz_lower(x, z, h)
    return h, lower, emin


# ================================================================ 材質
m_road = mat('Road', '#5b6170', rough=0.9)
m_ground = mat('Ground', TH['ground'], rough=1.0)
m_curb = (mat('CurbA', TH['curb'][0]), mat('CurbB', TH['curb'][1]))
m_wall_a = mat('WallA', TH['wall'][0], emit=0.6 if NIGHT else 0)
m_wall_b = mat('WallB', TH['wall'][1])
m_wall_top = mat('WallTop', TH['wall'][2], emit=1.0 if NIGHT else 0)
m_chk_b = mat('CheckBlack', '#202020')
m_chk_w = mat('CheckWhite', '#ffffff')
m_boost = mat('Boost', '#ffb300', rough=0.4, emit=0.9)
m_dirt = mat('DirtRoad', '#a8825a', rough=1.0)
EDGE_MAT = {'grass': m_ground, 'sand': mat('EdgeSand', '#e8d29c', rough=1.0),
            'snow': mat('EdgeSnow', '#f4f8fc', rough=1.0), 'dirt': mat('EdgeDirt', '#9c7a52', rough=1.0)}
m_bridge = mat('Bridge', '#c9ced6' if not NIGHT else '#5a6070', rough=0.8)
m_wood = mat('Boardwalk', '#a8794e', rough=0.85)  # 木棧道（viaduct: "wood"）：路面、路肩、橋面板、木樁
m_pier = mat('BridgePier', '#a9afb8' if not NIGHT else '#4a505c', rough=0.85)
m_rail = mat('Rail', '#dfe4ea', rough=0.35, metal=0.6)
m_railpost = mat('RailPost', '#59606b', rough=0.6, metal=0.3)
m_tunnel = mat('Tunnel', '#8a8f99', rough=0.9)
m_tlight = mat('TunnelLight', '#fff3c4', emit=2.0)
m_cliff = mat('Cliff', '#8a7a68', rough=1.0)
FENCE_LOOK = (LAYOUT.get('dressing') or {}).get('fence')  # {rail, plank, post}：木圍欄上色，跟護牆同一套顏色；沒寫就是素木色
m_fence = mat('Fence', '#ffffff' if FENCE_LOOK else '#b07a4a', rough=0.9)
m_metal = mat('Metal', '#b0bec5', rough=0.35, metal=0.6)
m_banner = mat('Banner', TH['banner'])
HZ_MAT = {'lava': lambda: mat('Lava', '#ff5a1f', emit=2.0), 'water': lambda: mat('Water', '#3fb6f5', rough=0.2)}

# ================================================================ 網格建構（畫面＋碰撞同一組三角形）
COL_T, COL_S, COL_W = [], [], []


def col_tri(a, b, c, s):
    COL_T.extend((a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]))
    COL_S.append(s)


def col_wall(p, q, y0, y1):
    COL_W.extend((p[0], p[2], q[0], q[2], y0, y1))


class MB:
    """共用頂點的網格。tri/quad 給 surf 就同時寫進碰撞。"""

    def __init__(self, name, uv=False):
        self.name, self.uv = name, uv
        self.v, self.f, self.fm, self.fuv, self.fs, self.mats = [], [], [], [], [], []
        self.cache = {}

    def V(self, key, p):
        i = self.cache.get(key)
        if i is None:
            i = len(self.v)
            self.v.append((p[0], p[1], p[2]))
            self.cache[key] = i
        return i

    def add(self, p):
        self.v.append((p[0], p[1], p[2]))
        return len(self.v) - 1

    def face(self, idx, m, uv=None, smooth=False):
        if m not in self.mats:
            self.mats.append(m)
        self.f.append(tuple(idx))
        self.fm.append(self.mats.index(m))
        self.fuv.append(uv)
        self.fs.append(smooth)

    def tri(self, a, b, c, m, uv=None, smooth=True, surf=None):
        self.face((a, b, c), m, uv, smooth)
        if surf is not None:
            col_tri(self.v[a], self.v[b], self.v[c], surf)

    def quad(self, a, b, c, d, m, uv=None, smooth=True, surf=None):
        self.tri(a, b, c, m, (uv[0], uv[1], uv[2]) if uv else None, smooth, surf)
        self.tri(a, c, d, m, (uv[0], uv[2], uv[3]) if uv else None, smooth, surf)

    def build(self, color_fn=None):
        if not self.f:
            return None
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([(p[0], -p[2], p[1]) for p in self.v], [], self.f)
        for m in self.mats:
            me.materials.append(m)
        uvl = me.uv_layers.new(name='UVMap') if self.uv else None
        for i, poly in enumerate(me.polygons):
            poly.material_index = self.fm[i]
            poly.use_smooth = self.fs[i]
            if uvl is not None:
                uv = self.fuv[i]
                for k, li in enumerate(poly.loop_indices):
                    uvl.data[li].uv = uv[k] if uv else (0.0, 0.0)
        me.validate()
        me.update()
        if color_fn is not None:
            attr = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
            for i, v in enumerate(me.vertices):
                c = v.co
                r, g, b = color_fn(c.x, c.z, -c.y)
                attr.data[i].color_srgb = (r, g, b, 1.0)
            me.color_attributes.active_color = attr
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def runs(st, fn):
    """沿線把 fn(段) 相同的連續段分組：[(值, [段…], 是否整圈)]，值 None 的略過。"""
    m = st.n if st.closed else st.n - 1
    vals = [fn(i) for i in range(m)]
    if st.closed:
        start = next((k for k in range(m) if vals[k] != vals[k - 1]), None)
        if start is None:
            return [(vals[0], list(range(m)), True)] if vals[0] is not None else []
    else:
        start = 0
    out, cur = [], None
    for kk in range(m):
        k = (start + kk) % m
        v = vals[k]
        if cur is not None and cur[0] == v:
            cur[1].append(k)
        else:
            if cur is not None and cur[0] is not None:
                out.append((cur[0], cur[1], False))
            cur = [v, [k]]
    if cur is not None and cur[0] is not None:
        out.append((cur[0], cur[1], False))
    return out


def clampo(st, i, side, o):
    """彎道內側的偏移不超過轉彎半徑的 85%（免得路肩、護牆自己打結）。"""
    c = st.curv[i] * side
    if c > 1e-6:
        return max(st.hw[i] + st.curb[i], min(o, 0.85 / c))
    return o


def tight(st, i, side):
    c = st.curv[i] * side
    return c > 1e-6 and st.eo(i) + DECK_EDGE >= 0.85 / c


def fwd_yaw(t):
    return math.atan2(-t[2], t[0])


props = Builder('Props')

# ================================================================ 地形網格（先算：過渡帶、橋墩、場景物件都要查高度）
GS = 6.0
gnx = int((maxx - minx) / GS) + 1
gnz = int((maxz - minz) / GS) + 1
H = [[0.0] * gnx for _ in range(gnz)]
EM = [[0.0] * gnx for _ in range(gnz)]
RG = [[0.0] * gnx for _ in range(gnz)]
for iz in range(gnz):
    z = minz + iz * GS
    for ix in range(gnx):
        x = minx + ix * GS
        h, lower, emin = tinfo(x, z)
        h = bridge_clamp(x, z, h) - lower
        tc = tun_cover(x, z)
        if tc is not None:
            h = max(h, tc)
        H[iz][ix] = h
        EM[iz][ix] = emin
        RG[iz][ix] = region(x, z)[0] if emin < OPEN_REACH + 30 else 1e9
log(f'terrain grid {gnx}x{gnz}')


def gh(x, z):
    """地形網格高度（雙線性）。"""
    fx, fz = (x - minx) / GS, (z - minz) / GS
    ix = max(0, min(gnx - 2, int(fx)))
    iz = max(0, min(gnz - 2, int(fz)))
    tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
    a = H[iz][ix] * (1 - tx) + H[iz][ix + 1] * tx
    b = H[iz + 1][ix] * (1 - tx) + H[iz + 1][ix + 1] * tx
    return a * (1 - tz) + b * tz


# 只給某一套天空（layout 的 look，沒寫就是 theme）用的雪地顏色：(亮處, 暗處, 陡坡, 路邊, 水邊)，sRGB 乘數。
# 每一項藍都不低於紅；亮處留一點餘裕，全白會觸發泛光、山坡起伏被洗掉；低處與水邊不塗土色（別的主題塗棕色，雪地塗了像水泥）
SNOW_LOOK = {'snow': ((0.92, 0.93, 0.95), (0.8, 0.85, 0.93), (0.55, 0.65, 0.84), (0.85, 0.88, 0.92), (0.72, 0.8, 0.93))}.get(LAYOUT.get('look', THEME))


def snow_color(x, z, e, slope):
    hi, lo, steep, side, shore = SNOW_LOOK
    n = noise.noise(Vector((x * 0.018, z * 0.018, 9.0))) + 0.5 * noise.noise(Vector((x * 0.06, z * 0.06, 3.0)))
    c = L2.lerp3(hi, lo, smooth(-0.35, 0.45, n))
    c = L2.lerp3(c, steep, min(1.0, slope * 0.9))
    c = L2.lerp3(c, side, 0.65 * (1 - smooth(-1.0, 5.0, e)))
    for hz in HAZ:
        sd = sdist(x, z, hz['poly'])
        if sd < 22:
            c = L2.lerp3(c, shore, 0.8 * (1 - smooth(0, 22, sd)))
    return c


def gcolor(x, z, y, e, slope):
    if SNOW_LOOK:
        return snow_color(x, z, e, slope)
    n = noise.noise(Vector((x * 0.018, z * 0.018, 9.0))) + 0.5 * noise.noise(Vector((x * 0.06, z * 0.06, 3.0)))
    c = L2.lerp3(TINT[0], TINT[1], smooth(-0.35, 0.45, n))
    c = tuple(v * (1 - min(0.35, slope * 0.9)) for v in c)
    c = L2.lerp3(c, TINT[2], 0.65 * (1 - smooth(-1.0, 5.0, e)))
    if THEME == 'autumn':
        c = L2.lerp3(c, (1.0, 0.62, 0.42), 0.55 * smooth(0.25, 0.6, noise.noise(Vector((x * 0.04, z * 0.04, 6.0)))))
    if THEME == 'sakura':
        c = L2.lerp3(c, (1.0, 0.8, 0.86), 0.5 * smooth(0.2, 0.55, noise.noise(Vector((x * 0.035, z * 0.035, 8.0)))))
    if THEME == 'snow':
        c = L2.lerp3(c, (0.78, 0.86, 1.0), smooth(0.2, -0.6, n))
    for hz in HAZ:  # hazard 周圍：熔岩發紅、水邊變暗
        sd = sdist(x, z, hz['poly'])
        if sd < 22:
            k = 1 - smooth(0, 22, sd)
            c = L2.lerp3(c, (1.0, 0.55, 0.38) if hz['type'] == 'lava' else (0.7, 0.66, 0.56), 0.8 * k)
    if GAPS and y < min(g['pit'] for g in GAPS) + 6:
        c = L2.lerp3(c, (0.62, 0.56, 0.5), 0.7)
    return c


CG = [[None] * gnx for _ in range(gnz)]
for iz in range(gnz):
    for ix in range(gnx):
        hx = H[iz][min(gnx - 1, ix + 1)] - H[iz][max(0, ix - 1)]
        hz_ = H[min(gnz - 1, iz + 1)][ix] - H[max(0, iz - 1)][ix]
        slope = math.hypot(hx, hz_) / (2 * GS)
        CG[iz][ix] = gcolor(minx + ix * GS, minz + iz * GS, H[iz][ix], EM[iz][ix], slope)


def cg_at(x, y, z):
    fx, fz = (x - minx) / GS, (z - minz) / GS
    ix = max(0, min(gnx - 2, int(fx)))
    iz = max(0, min(gnz - 2, int(fz)))
    tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
    a = L2.lerp3(CG[iz][ix], CG[iz][ix + 1], tx)
    b = L2.lerp3(CG[iz + 1][ix], CG[iz + 1][ix + 1], tx)
    return L2.lerp3(a, b, tz)


terrain = MB('Terrain')
for iz in range(gnz):
    for ix in range(gnx):
        terrain.add((minx + ix * GS, H[iz][ix], minz + iz * GS))
ncol_terrain = 0
nhole = 0
for iz in range(gnz - 1):
    for ix in range(gnx - 1):
        a = iz * gnx + ix
        b, c, d = a + gnx, a + gnx + 1, a + 1
        inr = min(RG[iz][ix], RG[iz + 1][ix], RG[iz + 1][ix + 1], RG[iz][ix + 1]) <= 9.0
        for tri in ((a, b, c), (a, c, d)):
            if TUN_RUNS:
                gx = sum(terrain.v[q][0] for q in tri) / 3
                gz = sum(terrain.v[q][2] for q in tri) / 3
                if tun_portal(gx, gz):
                    nhole += 1
                    continue
                # 隧道頂上的地形（蓋到外殼頂的那座「山」）車開不到，只留畫面、不進碰撞：
                # 不然疊在上方的路（螺旋、交叉）查地面時會被吸到這層地形上、彈飛（3.0 雪峰速降、天際高架踩到）
                if tun_cover(gx, gz) is not None:
                    terrain.tri(*tri, m_ground, surf=None)
                    continue
            terrain.tri(*tri, m_ground, surf=TERRAIN_SURF if inr else None)
            ncol_terrain += 1 if inr else 0
t_ob = terrain.build()
attr = t_ob.data.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
for iz in range(gnz):
    for ix in range(gnx):
        attr.data[iz * gnx + ix].color_srgb = (*CG[iz][ix], 1.0)
t_ob.data.color_attributes.active_color = attr
log(f'terrain collision tris={ncol_terrain}')

# ================================================================ 路面、路緣石、路肩、過渡帶
road_mb = MB('Road', uv=True)
sc_mb = MB('Shortcut', uv=True)
curb_mb = MB('Curbs')
verge = MB('Verge')
_fcache = {}


def fh(x, z):
    k = (round(x, 3), round(z, 3))
    if k not in _fcache:
        _fcache[k] = tinfo(x, z)[0]
    return _fcache[k]


def main_apron_covers(p):
    pr = MAIN.project(p[0], p[2], 3, False)
    if pr is None:
        return False
    d, o, a, u, bi = pr
    side = 1 if o >= 0 else -1
    return (MAIN.wall(bi, side) == 'none' and not MAIN.bridge[bi] and not MAIN.gap[bi]
            and d < MAIN.eo(bi) + APRON[-1] - 2)


def main_inside(p):
    pr = MAIN.project(p[0], p[2], 3, False)
    return pr is not None and pr[0] < MAIN.eo(pr[4]) + 0.5


def strip_surfaces(st, mb, rmat, rsurf):
    key = st.name
    segs = [i for i in range(st.n if st.closed else st.n - 1) if st.seg_ok(i)]
    for i in segs:
        j = st.nxt(i)
        vi = st.s[i] / 8.0
        vj = (st.s[j] if j != 0 else st.length) / 8.0
        # 路面：三欄（-hw, 0, hw），u 橫跨路寬 0..1、v 沿路每 8 公尺一個循環（同 v1，JS 的路面紋理靠這個）
        ri = [mb.V((key, 'r', i, c), st.point(i, c * st.hw[i])) for c in (-1, 0, 1)]
        rj = [mb.V((key, 'r', j, c), st.point(j, c * st.hw[j])) for c in (-1, 0, 1)]
        wood = getattr(st, 'viaduct', None) and st.viaduct[i] == 'wood'
        for c in range(2):
            u0, u1 = c * 0.5, (c + 1) * 0.5
            mb.quad(ri[c], ri[c + 1], rj[c + 1], rj[c], m_wood if wood else rmat, uv=[(u0, vi), (u1, vi), (u1, vj), (u0, vj)], surf=rsurf)
        for side in (-1, 1):
            # 路緣石
            if st.curb[i] > 0.05 and st.curb[j] > 0.05:
                def cp(ii, k):
                    f, hh = CURB_PROF[k]
                    return curb_mb.V((key, 'c', side, ii, k), st.point(ii, side * (st.hw[ii] + f * st.curb[ii]), hh))
                m = m_curb[i % 2]
                for k in range(3):
                    a, b, c, d = cp(i, k), cp(i, k + 1), cp(j, k + 1), cp(j, k)
                    if side < 0:
                        a, b, c, d = b, a, d, c
                    curb_mb.quad(a, b, c, d, m, surf=SURF['curb'] if k < 2 else None)
            # 路肩（路緣石外緣 → 護牆內面／開放路肩外緣）
            br = st.bridge[i] and st.bridge[j]

            def vo(ii, k):
                inner = st.hw[ii] + st.curb[ii]
                o = inner if k == 0 else max(inner, clampo(st, ii, side, st.eo(ii)))
                return verge.V((key, 'v', side, ii, 0 if k == 0 else 1), st.point(ii, side * o))
            if st.run[i] > 0.05:
                em = (m_wood if wood else m_bridge) if br else EDGE_MAT.get(st.edge[i], m_ground)
                es = SURF['road'] if br else SURF.get(st.edge[i], TERRAIN_SURF)
                a, b, c, d = vo(i, 0), vo(i, 1), vo(j, 1), vo(j, 0)
                if side < 0:
                    a, b, c, d = b, a, d, c
                if st is not MAIN and any(main_inside(verge.v[q]) for q in (a, b, c, d)):
                    pass  # 捷徑的路肩蓋到主線路肩上：不畫（主線路肩已經是 edge 材質）
                else:
                    verge.quad(a, b, c, d, em, surf=es)
            # 過渡帶：開放路肩外面接到地形
            if st.wall(i, side) == 'none' and not (st.bridge[i] or st.bridge[j]):
                def ap(ii, k):
                    if k == 0:
                        return vo(ii, 1)
                    base_o = max(st.hw[ii] + st.curb[ii], clampo(st, ii, side, st.eo(ii)))
                    o = max(base_o, clampo(st, ii, side, st.eo(ii) + APRON[k - 1]))
                    p = st.point(ii, side * o)
                    return verge.V((key, 'a', side, ii, k), (p[0], fh(p[0], p[2]), p[2]))
                for k in range(len(APRON)):
                    a, b, c, d = ap(i, k), ap(i, k + 1), ap(j, k + 1), ap(j, k)
                    if st is not MAIN and all(main_apron_covers(verge.v[q]) for q in (a, b, c, d)):
                        continue  # 捷徑接主線處：主線的過渡帶已經鋪了，不重疊（免得閃面）
                    if side < 0:
                        a, b, c, d = b, a, d, c
                    verge.quad(a, b, c, d, m_ground, surf=TERRAIN_SURF)


strip_surfaces(MAIN, road_mb, m_road, SURF['road'])
m_ice = mat('Ice', '#bfe7ff', rough=0.1)
for sc in SCS:
    if sc.surf == 'ice':  # 冰面捷徑：畫面用 Ice、碰撞當路面（打滑交給 JS 依材質名稱判斷）
        strip_surfaces(sc, sc_mb, m_ice, SURF['road'])
    else:
        strip_surfaces(sc, sc_mb, m_dirt, SURF.get(sc.surf, 4))
road_mb.build()
sc_mb.build()
curb_mb.build()
verge.build(color_fn=cg_at)
log(f'road/curb/verge built (verge verts={len(verge.v)})')

# ================================================================ 護牆、護欄
walls_mb = MB('Walls')
# 精細佈置（layout 的 dressing.walls）：主線的護牆換成有賽事字樣、有厚度的版本，一段路一款字樣。
# 只換畫面：內側面還在同一條線上，碰撞照原本的 col_wall
DRESS = LAYOUT.get('dressing') or {}
BANNER_TOP = 1.06  # 有字樣的護牆頂蓋最高處（BANNER_PROF）
BANNER_PROF = [(0.0, -0.7), (0.0, 0.06), (0.0, 0.76), (-0.07, 0.76), (-0.07, 0.88), (0.0, 0.99), (0.16, 1.06), (0.54, 1.06), (0.70, 0.99),
               (0.70, 0.76), (0.70, -0.7)]
BANNER_SHADE = [0.45, 0.55, 1.0, 0.5, 0.9, 1.0, 1.0, 1.0, 1.0, 0.8, 0.4]
# 這條賽道自己的物件庫與字樣（assets_src/props/<look>.glb、assets_src/tex/<look>_*.png）；沒有就用主題的。
# look 會寫進 _path.json；天空照主題的賽道不要加 look，改寫 dressing.lib
_lib = DRESS.get('lib') or LAYOUT.get('look')
SKIN = _lib if DRESS and os.path.exists(os.path.join(ROOT, 'assets_src', 'props', f'{_lib}.json')) else THEME
if DRESS:
    import sakura_kit
    if SKIN != 'sakura':
        sakura_kit.use(SKIN)  # 護牆字樣讀 assets_src/tex/<主題>_wall.png
for _m, _c in zip((m_wall_a, m_wall_b, m_wall_top), DRESS.get('wall_plain', ())):  # 沒有字樣的護牆（捷徑兩旁）的配色
    _m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*(_lin(v) for v in hexc(_c)), 1.0)
BANNER_LEN = 16.0  # 字樣一輪大約多長（公尺）；每一段取整數輪，接縫才不會切到字
banner = {'v': [], 'f': [], 'uv': [], 'col': [], 'fm': [], 'key': {}, 'mats': []}


def banner_sections():
    """dressing.walls：[{to, tex, cap}]，從起點線開始一段接一段，最後一段到終點。tex 寫 null 的那一段維持原本的素面護牆。"""
    out, i0 = [], 0
    for w in DRESS.get('walls', []):
        i1 = min(N, round(w['to'] / MAIN.step)) if 'to' in w else N
        s0, s1 = i0 * MAIN.step, i1 * MAIN.step
        out.append({'i0': i0, 'i1': i1, 's0': s0, 'len': (s1 - s0) / max(1, round((s1 - s0) / BANNER_LEN)), 'tex': w['tex'],
                    'cap': tuple(int(w.get('cap', '#ffffff')[k:k + 2], 16) / 255 for k in (1, 3, 5)), 'cuts': w.get('cuts'), 'plain': w.get('plain', 0.0), 'coarse': bool(w.get('coarse'))})
        if w.get('arc'):  # 急彎：內圈的牆比路中間短很多，照中心線排字會被擠扁；改成沿牆面實際的長度排
            out[-1]['arc'], out[-1]['real'] = arcs, real = {}, {}
            for side in (-1, 1):
                q = [MAIN.point(i % N, side * MAIN.eo(i % N)) for i in range(i0, i1 + 1)]
                run = [0.0]
                for a, b in zip(q, q[1:]):
                    run.append(run[-1] + math.hypot(b[0] - a[0], b[2] - a[2]))
                real[side] = run[-1] / max(1, round(run[-1] / BANNER_LEN))  # 一輪字在牆面上實際多長
                arcs[side] = [v * max(1, round(run[-1] / BANNER_LEN)) / run[-1] for v in run]  # 每個取樣是第幾輪字
        i0 = i1
    if out and i0 != N:
        raise SystemExit('dressing.walls 沒有排滿一圈')
    return out


BANNERS = banner_sections()


def banner_u(sec, side, s):
    """沿線 s 公尺處是第幾輪字樣（從這一段的開頭算起）。"""
    if 'arc' not in sec:
        return (s - sec['s0']) / sec['len']
    v, f = sec['arc'][side], (s - sec['s0']) / MAIN.step
    k = max(0, min(len(v) - 2, int(f)))
    return v[k] + (v[k + 1] - v[k]) * (f - k)


def banner_s(sec, side, u):
    """banner_u 的反過來：第 u 輪字樣的接縫在沿線幾公尺。"""
    if 'arc' not in sec:
        return sec['s0'] + u * sec['len']
    v = sec['arc'][side]
    k = max(0, min(len(v) - 2, bisect.bisect_right(v, u) - 1))
    return sec['s0'] + (k + (u - v[k]) / (v[k + 1] - v[k])) * MAIN.step




def banner_mat(name):
    if name not in banner['mats']:
        banner['mats'].append(name)
    return banner['mats'].index(name)


def blank_bands(tex):
    """護牆貼圖素面那一行（最左邊，沒有字）由下往上的色帶：[(v0, v1, 顏色)]。"""
    if tex not in _bands:
        im = bpy.data.images.load(os.path.join(ROOT, 'assets_src', 'tex', f'{SKIN}_{tex}.png'), check_existing=True)
        w, h = im.size
        px = im.pixels[:]
        rows = [px[(y * w + 8) * 4:(y * w + 8) * 4 + 3] for y in range(h)]
        out = []
        for y, c in enumerate(rows):
            if out and max(abs(a - b) for a, b in zip(c, out[-1][2])) < 0.03:
                out[-1][1] = y + 1
            else:
                out.append([y, y + 1, c])
        out = [b for b in out if b[1] - b[0] >= 3]  # 色帶之間反鋸齒的一兩行不算
        edge = [0.0] + [(a[1] + b[0]) / 2 / h for a, b in zip(out, out[1:])] + [1.0]
        _bands[tex] = [(edge[k], edge[k + 1], b[2]) for k, b in enumerate(out)]
    return _bands[tex]


_bands = {}
BLANKS = DRESS.get('walls_blank', [])


def banner_run(pa, pb, sa, sb, side, sec, ka, kb, outside=False, plain=False):
    """banner_part，但先在 dressing.walls_blank 的頭尾切開，落在裡面的那一截不印字。"""
    cuts = sorted({e for w in BLANKS if w['side'] == side for e in (w['from'], w['to']) if sa + 0.01 < e < sb - 0.01})
    stops = [(sa, pa, ka)] + [(e, (lambda p, u=(e - sa) / (sb - sa): lerp3(pa(p), pb(p), u)), ('blank', e)) for e in cuts] + [(sb, pb, kb)]
    for (s0, p0, k0), (s1, p1, k1) in zip(stops, stops[1:]):
        blank = next((w for w in BLANKS if w['side'] == side and w['from'] <= (s0 + s1) / 2 <= w['to']), None)
        banner_part(p0, p1, s0, s1, side, sec, k0, k1, outside, plain, blank)


def banner_part(pa, pb, sa, sb, side, sec, ka, kb, outside=False, plain=False, blank=None):
    """沿線兩個斷面（pa、pb：斷面座標 → 位置，沿線距離 sa < sb）之間的一段護牆：下緣暗、字樣面、往內突出的圓頂蓋。
    沿線方向共用頂點（平滑），斷面方向不共用（保留稜線）。outside：外側也看得到（橋），外側面一樣印字。
    plain：不印字，整段用貼圖上素面的那一行（黃邊、底色、海浪照樣連過去）。
    blank：不印字，也不用字樣貼圖，照素面那一行的色帶直接上色（跟頂蓋同一個材質）；那一段有寫 color 就整面塗那個顏色。"""
    ua, ub = (sec['plain'],) * 2 if plain else (banner_u(sec, side, s) * -side for s in (sa, sb))  # 從路上看，字都是由左往右
    m_text = banner_mat('WallBanner' + ('' if sec['tex'] == 'wall' else '_' + sec['tex'].replace('wall_', '')))
    m_cap = banner_mat('WallBannerCap')
    P, S = BANNER_PROF, BANNER_SHADE
    parts = [(P[k], P[k + 1], S[k], S[k + 1], 1 if k == 1 else 0, 2 <= k <= 8) for k in range(len(P) - 1)]
    if outside:
        parts[-1:] = [((0.70, 0.76), (0.70, 0.06), 1.0, 0.62, -1, False), ((0.70, 0.06), P[-1], 0.55, 0.4, 0, False)]
    if blank:  # 字樣面換成幾條色帶；其他面照舊
        stripes = [(0.0, 1.0, hexc(blank['color']))] if blank.get('color') else blank_bands(sec['tex'])
        bands = []
        for k, part in enumerate(parts):
            if not part[4]:
                bands.append((k, *part, None))
                continue
            p, q, up = part[0], part[1], part[4] > 0
            for n, (v0, v1, c) in enumerate(stripes):
                e0, e1 = ((q[0], q[1] + (p[1] - q[1]) * v) if not up else (p[0], p[1] + (q[1] - p[1]) * v) for v in (v0, v1))
                h0, h1 = (0.62 + 0.38 * v for v in (v0, v1))
                bands.append(((k, n), e0, e1, h0, h1, 0, False, c) if up else ((k, n), e1, e0, h1, h0, 0, False, c))
    else:
        bands = [(k, *part, None) for k, part in enumerate(parts)]
    for k, p, q, h0, h1, text, cap, paint in bands:
        if text:
            h0, h1 = sorted((0.62, 1.0), reverse=text < 0)
        v0, v1 = (0.0, 1.0) if text > 0 else (1.0, 0.0)
        base = paint or ((1.0, 1.0, 1.0) if text else sec['cap'] if cap else (0.93, 0.89, 0.84))
        ids = []
        for a, (pt, key, u, pp, v, h) in enumerate(((pa, ka, ua, p, v0, h0), (pa, ka, ua, q, v1, h1), (pb, kb, ub, q, v1, h1), (pb, kb, ub, p, v0, h0))):
            kk = (side, sec['i0'], key, k, a in (1, 2), outside, plain, blank and blank.get('color'))
            if kk not in banner['key']:
                banner['key'][kk] = len(banner['v'])
                banner['v'].append(pt(pp))
                banner['uv'].append((u * text, v) if text else (0.0, 0.0))
                banner['col'].append(tuple(c * h for c in base))
            ids.append(banner['key'][kk])
        banner['f'].append(tuple(ids if side > 0 else ids[::-1]))
        banner['fm'].append(m_text if text else m_cap)


def banner_tail(s_end, dirn, side, sec, L):
    """斜收段（長 L）的字印到哪裡：(公尺, 字的縮放)。walls 的 cuts 是貼圖上字與字之間可以切的位置（0～1），
    只印完整的字，後面留素面收邊；差一點點就印得完的，字縮窄一成以內塞進去。沒寫 cuts 就整段照印。"""
    if not sec['cuts']:
        return L, 1.0
    u0, du = (s_end - sec['s0']) / sec['len'] * -side, dirn * -side / sec['len']
    if 'arc' in sec:
        u0, du = banner_u(sec, side, s_end) * -side, dirn * -side / sec['real'][side]
    ts = sorted((n + c - u0) / du for c in sec['cuts'] for n in range(math.floor(u0) - 2, math.floor(u0) + 3))
    ts = [t for t in ts if 0.05 < t <= L * 1.1]
    if not ts:
        return 0.0, 1.0
    return min(ts[-1], L), max(1.0, ts[-1] / L)


def banner_end(pt, side, sec, rev):
    """護牆斷頭的封口。"""
    b0 = len(banner['v'])
    for p, h in zip(BANNER_PROF, BANNER_SHADE):
        banner['v'].append(pt(p))
        banner['uv'].append((0.0, 0.0))
        banner['col'].append(tuple(c * h for c in sec['cap']))
    ids = list(range(b0, len(banner['v'])))
    banner['f'].append(tuple(ids[::-1] if (side < 0) != rev else ids))
    banner['fm'].append(banner_mat('WallBannerCap'))


WALLS_LIFT = DRESS.get('walls_lift', [])


def wall_lift(side, s):
    """dressing.walls_lift：沿牆面 s 公尺處，看得到的牆往上抬幾公尺（地面比牆腳高、會蓋住字的地方）。碰撞的頂端跟著抬（col_wall_lifted）。"""
    for w in WALLS_LIFT:
        q = w['at']
        if w['side'] == side and q[0][0] - 1 <= s <= q[-1][0]:
            k = max(0, min(len(q) - 2, bisect.bisect_right([p[0] for p in q], s) - 1))
            u = max(0.0, min(1.0, (s - q[k][0]) / (q[k + 1][0] - q[k][0])))
            return q[k][1] + (q[k + 1][1] - q[k][1]) * u
    return 0.0


def col_wall_lifted(p, q, bot, ya, yb_, side, s0, s1):
    """有字樣的護牆的一段碰撞（沿牆面 s0～s1 公尺，可以倒著給；ya、yb_＝兩頭的路面高）。有抬高的地方切成半公尺一段，頂端跟看得到的牆頂對齊；
    車底離牆頂 0.3 公尺以內就過得去，所以再高 6 公分，擦著牆頂的才擋得住。沒抬的照原本一整段。"""
    if max(wall_lift(side, s0 + (s1 - s0) * k / 8) for k in range(9)) < 0.005:
        col_wall(p, q, bot, max(ya, yb_) + WALL_H)
        return
    n = max(2, math.ceil(abs(s1 - s0) / 0.5))
    for k in range(n):
        u, v = k / n, (k + 1) / n
        up = wall_lift(side, s0 + (s1 - s0) * (u + v) / 2)
        col_wall(lerp3(p, q, u), lerp3(p, q, v), bot, ya + (yb_ - ya) * (u + v) / 2 + WALL_H + up + (BANNER_TOP + 0.06 - WALL_H) * min(1.0, up / 0.1))


def raised(p, up):
    """斷面座標 p 往上抬 up 公尺；埋在地裡的牆腳不動，底下才不會露出縫。"""
    return p[1] + (up if p[1] > 0 else 0.0)


def banner_at(st, ii, side):
    """主線第 ii 個取樣的護牆斷面：斷面座標 → 位置。"""
    ow = st.eo(ii)
    y, up = st.plane_y(ii, side * ow), wall_lift(side, st.s[ii])
    return lambda p: (st.S[ii][0] + st.R[ii][0] * side * (ow + p[0]), y + raised(p, up), st.S[ii][2] + st.R[ii][2] * side * (ow + p[0]))


def banner_sec(i):
    return next(b for b in BANNERS if b['i0'] <= i < b['i1'])


def banner_seg(st, i, side):
    sec, j = banner_sec(i), st.nxt(i)
    banner_run(banner_at(st, i, side), banner_at(st, j, side), st.s[i], st.s[i] + st.step, side, sec, i, i + 1,
                outside=bool(st.bridge[i] and st.bridge[j]))


def banner_build():
    if not banner['f']:
        return
    import sakura_kit as SK
    me = bpy.data.meshes.new('WallBanner')
    me.from_pydata([B(p) for p in banner['v']], [], banner['f'])
    for name in banner['mats']:
        tex = None if name == 'WallBannerCap' else name.replace('WallBanner', 'wall')
        m = SK._mat(name, tex, 0.55 if tex else 0.45)
        me.materials.append(m)
    me.polygons.foreach_set('material_index', banner['fm'])
    me.polygons.foreach_set('use_smooth', [True] * len(banner['f']))
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', [c for f in banner['f'] for a in f for c in banner['uv'][a]])
    at = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    for k, c in enumerate(banner['col']):
        at.data[k].color_srgb = (*c, 1.0)
    me.color_attributes.active_color = at
    me.update()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('WallBanner', me))
    log(f'banner wall: {len(banner["f"])} faces, {banner["mats"]}')


rails_mb = MB('Rails')
post = Builder('RailPost')
post.add(box(0.14, 1.25, 0.14, base=True), m_railpost)
post_me = post.mesh()
posts = Instances('RailPosts')


def wall_kind(st, i, side):
    if not st.seg_ok(i):
        return None
    w = st.wall(i, side)
    if w not in ('wall', 'rail'):
        return None
    j = st.nxt(i)
    if tight(st, i, side) or tight(st, j, side):
        return None
    if st is not MAIN:  # 捷徑的牆離主線路肩外緣 6m 內不放（進出口留成喇叭口，牆頭再往外斜收）
        for k in (i, j):
            q = st.point(k, side * (st.eo(k) + 0.35))
            pr = MAIN.project(q[0], q[2], 3, False)
            if pr is not None and pr[0] < MAIN.eo(pr[4]) + 6.0:
                return None
    return w


FLARE = ((2.5, 2.5), (5.0, 5.0))  # 護牆末端往外 45 度斜收（跟地圖邊界的漏斗同一條線，不留楔形死角）：(沿線往前, 往外) 公尺
FLARE_ENDS = []  # 斜收段的末端：(x, 路面高, z, 往外的單位方向 x, z, 牆身厚度的方向 x, z, 牆往上抬多少)；收邊的柱子（跟著抬）與圍欄（不抬）的高度接這裡
TEXT_FLARES = []  # 有字樣的斜收段：(起點 x, z, 往外的單位方向 x, z, 長度)；地圖邊界的木圍欄不能畫在這上面（會蓋住字）


nwall = 0
for st in STRIPS:
    for side in (-1, 1):
        for wk, segs, full in runs(st, lambda i: wall_kind(st, i, side)):
            prof = WALL_PROF if wk == 'wall' else RAIL_PROF
            mb = walls_mb if wk == 'wall' else rails_mb
            key = (st.name, side, wk)

            def wp(ii, k):
                px, py = prof[k]
                ow = st.eo(ii)
                y = st.plane_y(ii, side * ow) + py
                s, r = st.S[ii], st.R[ii]
                o = side * (ow + px)
                return mb.V(key + (ii, k), (s[0] + r[0] * o, y, s[2] + r[2] * o))
            nk = len(prof) if wk == 'rail' else len(prof) - 1
            textable = bool(BANNERS) and st is MAIN and wk == 'wall'
            merged = None
            for n_seg, i in enumerate(segs):
                j = st.nxt(i)
                fancy = textable and bool(banner_sec(i)['tex'])
                if textable and n_seg and fancy != bool(banner_sec(segs[n_seg - 1])['tex']):  # 有字樣的一段跟素面護牆接起來的地方：封口
                    banner_end(banner_at(st, i, side), side, banner_sec(i if fancy else segs[n_seg - 1]), not fancy)
                mside = m_wall_a if (i // 2) % 2 == 0 else m_wall_b
                if fancy and i != merged:
                    j2 = st.nxt(j)
                    if banner_sec(i)['coarse'] and n_seg + 1 < len(segs) and segs[n_seg + 1] == j and banner_sec(j) is banner_sec(i) and not st.bridge[i] and not st.bridge[j2] and abs(st.curv[j]) < 0.02 \
                            and abs(st.plane_y(i, side * st.eo(i)) - st.plane_y(j2, side * st.eo(j2))) < 0.35:
                        banner_run(banner_at(st, i, side), banner_at(st, j2, side), st.s[i], st.s[i] + 2 * st.step, side, banner_sec(i), i, i + 2)  # 兩格併一格
                        merged = j
                    else:
                        banner_seg(st, i, side)
                for k in range(0 if fancy else nk):
                    k2 = (k + 1) % len(prof)
                    a, b, c, d = wp(i, k), wp(i, k2), wp(j, k2), wp(j, k)
                    if side < 0:
                        a, b, c, d = b, a, d, c
                    if wk == 'wall':
                        mb.face((a, b, c, d), mside if k in (0, len(prof) - 2) else m_wall_top, smooth=0 < k < len(prof) - 2)
                    else:
                        mb.face((a, b, c, d), m_rail, smooth=False)
                ow_i, ow_j = st.eo(i), st.eo(j)
                yi, yj = st.plane_y(i, side * ow_i), st.plane_y(j, side * ow_j)
                if fancy:
                    col_wall_lifted(st.point(i, side * ow_i), st.point(j, side * ow_j), min(yi, yj) - 0.5, yi, yj, side, st.s[i], st.s[i] + st.step)
                else:
                    col_wall(st.point(i, side * ow_i), st.point(j, side * ow_j), min(yi, yj) - 0.5,
                             max(yi, yj) + (WALL_H if wk == 'wall' else RAIL_H))
                nwall += 1
                if wk == 'rail' and i % 2 == 0:
                    p = st.point(i, side * (st.eo(i) + 0.22))
                    posts.put(post_me, (p[0], p[1] - 0.4, p[2]), yaw=fwd_yaw(st.T[i]))
            if not full:  # 兩端：接開放路肩的那頭往外斜收（導引，不留直角斷頭），然後封口
                for ii, rev, prev_seg in ((segs[0], False, (segs[0] - 1) % st.n if st.closed else segs[0] - 1),
                                          (st.nxt(segs[-1]), True, st.nxt(segs[-1]))):
                    fancy = textable and bool(banner_sec(segs[-1] if rev else segs[0])['tex'])
                    ends = [lambda k, ii=ii: wp(ii, k)]
                    b_last = banner_at(st, ii, side) if fancy else None
                    flare = (prev_seg is not None and 0 <= prev_seg < st.n and st.drawn[prev_seg]
                             and wall_kind(st, prev_seg, side) is None and not st.gap[prev_seg]
                             and not st.bridge[prev_seg] and not st.tunnel[prev_seg])
                    if flare:
                        dirn = 1 if rev else -1
                        ow = st.eo(ii)
                        yb = st.plane_y(ii, side * ow)
                        t, r = st.T[ii], st.R[ii]
                        prev_in = st.point(ii, side * ow)
                        prev_k = None
                        if fancy:
                            fx, fz = (t[k] * dirn * FLARE[-1][0] + r[k] * side * FLARE[-1][1] for k in (0, 2))
                            fl = math.hypot(fx, fz)
                            TEXT_FLARES.append((prev_in[0], prev_in[2], fx / fl, fz / fl, fl))
                            s_end = (st.s[segs[-1]] + st.step) if rev else st.s[segs[0]]
                            FLARE_ENDS.append((prev_in[0] + fx, yb, prev_in[2] + fz, fx / fl, fz / fl, r[0] * side, r[2] * side, wall_lift(side, s_end + dirn * 3.54 * len(FLARE))))
                        for fi, (al, out) in enumerate(FLARE):
                            bx = prev_in0 = st.point(ii, side * (ow + out))
                            bx = (bx[0] + t[0] * dirn * al, yb, bx[2] + t[2] * dirn * al)

                            def fp(k, bx=bx, fi=fi):
                                px, py = prof[k]
                                return mb.V(key + ('flare', ii, fi, k), (bx[0] + r[0] * side * px, bx[1] + py, bx[2] + r[2] * side * px))
                            last = ends[-1]
                            nk2 = len(prof) if wk == 'rail' else len(prof) - 1
                            if fancy:  # 斜收段也印字：沿線距離照實際長度接下去
                                sec = banner_sec(segs[-1] if rev else segs[0])

                                def fpt(p, bx=bx, up=wall_lift(side, s_end + dirn * 3.54 * (fi + 1))):
                                    return (bx[0] + r[0] * side * p[0], bx[1] + raised(p, up), bx[2] + r[2] * side * p[0])
                                ta, tb = 3.54 * fi, 3.54 * (fi + 1)
                                cut, sq = banner_tail(s_end, dirn, side, sec, 3.54 * len(FLARE))

                                def mid(u, f0=b_last, f1=fpt):
                                    return lambda p: lerp3(f0(p), f1(p), u)

                                def along(q):
                                    """斜收段上離牆頭 q 公尺的字，換成沿線公尺數；彎道內側牆比路短，要照牆面實際長度接下去才不會被拉長。"""
                                    if 'arc' not in sec:
                                        return s_end + q * sq * dirn
                                    return banner_s(sec, side, banner_u(sec, side, s_end) + q * sq * dirn / sec['real'][side])  # noqa: B023
                                stops = [ta] + ([cut] if ta < cut < tb else []) + [tb]
                                for t0, t1 in zip(stops, stops[1:]):
                                    A, Z = ((mid((q - ta) / (tb - ta)), along(q), ('end', ii, rev, round(q, 3)) if q else (segs[-1] + 1 if rev else segs[0]))
                                            for q in (t0, t1))
                                    (p0, s0, k0), (p1, s1, k1) = (A, Z) if rev else (Z, A)
                                    banner_run(p0, p1, s0, s1, side, sec, k0, k1, outside=True, plain=t0 >= cut)
                                b_last = fpt
                            for k in range(0 if fancy else nk2):
                                k2 = (k + 1) % len(prof)
                                a, b, c, d = last(k), last(k2), fp(k2), fp(k)
                                if (side < 0) != rev:
                                    a, b, c, d = b, a, d, c
                                mb.face((a, b, c, d), m_wall_top if wk == 'wall' and 0 < k < len(prof) - 2 else (m_wall_a if wk == 'wall' else m_rail))
                            if fancy:
                                col_wall_lifted(prev_in, bx, yb - 0.5, yb, yb, side, s_end + dirn * 3.54 * fi, s_end + dirn * 3.54 * (fi + 1))
                            else:
                                col_wall(prev_in, bx, yb - 0.5, yb + (WALL_H if wk == 'wall' else RAIL_H))
                            prev_in = bx
                            ends.append(fp)
                    if fancy:
                        banner_end(b_last, side, banner_sec(segs[-1] if rev else segs[0]), rev)
                        continue
                    ring = [ends[-1](k) for k in range(len(prof))]
                    if (side < 0) != rev:
                        ring.reverse()
                    mb.face(ring, m_wall_top if wk == 'wall' else m_rail)
if walls_mb.f:
    walls_mb.build()
banner_build()
rails_mb.build()
log(f'walls: {nwall} segments, rail posts {posts.count}')

# ================================================================ 橋：橋面板、橋墩
deck = MB('BridgeDeck')
m_bridge_c = m_bridge
npier = 0
PIERS = []  # (x, z, 半徑)：場景物件要避開
for st in BR_STRIPS:
    def is_deck(i):
        j = st.nxt(i)
        return True if (st.seg_ok(i) and st.bridge[i] and st.bridge[j]) else None
    for _, segs, full in runs(st, is_deck):
        def dv(ii, side, k):
            ow = st.eo(ii) + (DECK_EDGE if k > 0 else 0)
            return deck.V((st.name, 'd', side, ii, k), st.point(ii, side * ow, 0.0 if k < 2 else -DECK_T))
        for i in segs:
            j = st.nxt(i)
            m_bridge = m_wood if (getattr(st, 'viaduct', None) and st.viaduct[i] == 'wood') else m_bridge_c
            for side in (-1, 1):
                for k in range(2):  # 0：護欄底下的邊條，1：外側面
                    a, b, c, d = dv(i, side, k), dv(i, side, k + 1), dv(j, side, k + 1), dv(j, side, k)
                    if side < 0:
                        a, b, c, d = b, a, d, c
                    deck.face((a, b, c, d), m_bridge, smooth=False)
            deck.face((dv(i, 1, 2), dv(i, -1, 2), dv(j, -1, 2), dv(j, 1, 2)), m_bridge, smooth=False)  # 底面
        if not full:
            for ii in (segs[0], st.nxt(segs[-1])):
                deck.face((dv(ii, -1, 1), dv(ii, 1, 1), dv(ii, 1, 2), dv(ii, -1, 2)), m_bridge, smooth=False)
        m_bridge = m_bridge_c
        # 橋墩：每 14 公尺一組，避開其他路面（含路肩）
        samples = segs + ([] if full else [st.nxt(segs[-1])])
        for k in range(3, len(samples) - 3, 7):
            ii = samples[k]
            cols = []
            for lat in (-0.55, 0.55):
                o = lat * st.hw[ii]
                p = st.point(ii, o)
                blocked = False
                for other in STRIPS:  # 附近每一段路（不只最近的那一點：最近的常常是橋自己）
                    for jj in other.near(p[0], p[2], 40):
                        if other is st:
                            dd = abs(jj - ii)
                            if st.closed:
                                dd = min(dd, st.n - dd)
                            if dd < 40:
                                continue
                        if not other.drawn[jj]:
                            continue
                        q = other.S[jj]
                        if math.hypot(p[0] - q[0], p[2] - q[2]) < other.eo_max(jj) + 0.7 + 2.0 + other.step:
                            blocked = True
                            break
                    if blocked:
                        break
                if blocked:
                    continue
                top = st.plane_y(ii, o) - DECK_T
                bot = gh(p[0], p[2]) - 1.0
                if top - bot < 0.5:
                    continue
                cols.append((p, top, bot))
            yaw = fwd_yaw(st.T[ii])
            wood = getattr(st, 'viaduct', None) and st.viaduct[ii] == 'wood'
            for p, top, bot in cols:
                PIERS.append((p[0], p[2], 1.0))
                props.add(box(1.3, top - bot, 1.3, base=True) if not wood else cylinder(0.35, top - bot, 8),
                          m_wood if wood else m_pier, M((p[0], bot, p[2]), rot=(0, yaw, 0)))
                tx, tz = st.T[ii][0], st.T[ii][2]
                rx, rz = st.R[ii][0], st.R[ii][2]
                cs = [(p[0] + (tx * a + rx * b) * 0.65, 0, p[2] + (tz * a + rz * b) * 0.65) for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
                for q in range(4):
                    col_wall(cs[q], cs[(q + 1) % 4], bot, top)
                npier += 1
            if len(cols) == 2:
                (p0, t0, _), (p1, t1, _) = cols
                mid = ((p0[0] + p1[0]) / 2, min(t0, t1), (p0[2] + p1[2]) / 2)
                span = math.hypot(p1[0] - p0[0], p1[2] - p0[2]) + 1.6
                props.add(box(1.4, 0.9, span, base=False), m_pier, M((mid[0], mid[1] - 0.45, mid[2]), rot=(0, yaw, 0)))
deck.build()
log(f'bridge piers {npier}: ' + ' '.join(f'({p[0]:.1f},{p[1]:.1f},{gh(p[0], p[1]):.1f})' for p in PIERS))

# ================================================================ 隧道（只有畫面）
tun = MB('Tunnel')
ntun = 0
for st in STRIPS:
    for _, segs, full in runs(st, lambda i: True if (st.tunnel[i] and st.seg_ok(i)) else None):
        def prof(ii, outer):
            a = st.eo(ii) + 1.3 + (0.8 if outer else 0.0)
            h0 = -a * abs(st.tb[ii]) - 0.8
            crown = 3.2 + (0.8 if outer else 0.0)
            pts = [(-a, h0), (-a, 4.2)]
            for k in range(1, 10):
                t = math.pi - math.pi * k / 10
                pts.append((a * math.cos(t), 4.2 + crown * math.sin(t)))
            pts += [(a, 4.2), (a, h0)]
            return pts

        def tv(ii, outer, k):
            o, h = prof(ii, outer)[k]
            s, r = st.S[ii], st.R[ii]
            return tun.V((st.name, 't', ii, outer, k), (s[0] + r[0] * o, s[1] + h, s[2] + r[2] * o))
        npf = 13
        for i in segs:
            j = st.nxt(i)
            for outer in (False, True):
                for k in range(npf - 1):
                    a, b, c, d = tv(i, outer, k), tv(i, outer, k + 1), tv(j, outer, k + 1), tv(j, outer, k)
                    if not outer:
                        a, b, c, d = b, a, d, c
                    tun.face((a, b, c, d), m_tunnel, smooth=0 < k < npf - 2)
            if i % 4 == 0:
                s = st.S[i]
                props.add(box(0.7, 0.08, 3.2), m_tlight,
                          M((s[0], s[1] + 4.2 + 3.2 - 0.08, s[2]), rot=(0, fwd_yaw(st.T[i]) + math.pi / 2, 0)))
            ntun += 1
        if not full:  # 洞口：內外殼之間封起來
            for ii in (segs[0], st.nxt(segs[-1])):
                for k in range(npf - 1):
                    tun.face((tv(ii, False, k), tv(ii, False, k + 1), tv(ii, True, k + 1), tv(ii, True, k)), m_tunnel)
tun.build()
log(f'tunnel segments {ntun}')

# 隧道洞口：地形網格挖空的地方換成 2m 一格的補片（洞外貼原本的地形、洞內蓋到隧道頂），洞口立一面擋土牆
m_portal = mat('TunnelPortal', '#9a9488', rough=0.9)
tcov = MB('TunnelCover')
portal = MB('TunnelPortal')
for tr in TUN_RUNS:
    for ii, sp, outward in ((tr['i0'], tr['s0'], -1), (tr['i1'], tr['s0'] + tr['len'], 1)):
        a_in = MAIN.eo(ii) + 1.3
        a_out = a_in + 0.8
        wide = a_out + 2.0
        y0 = MAIN.S[ii][1]
        for zone in (outward, -outward):  # 洞外、洞內
            rows = []
            for k in range(0, int(PORTAL * 1.5 / 2) + 2):
                ss = sp + zone * k * 2.0
                row = []
                for m in range(-int(wide), int(wide) + 1, 2):
                    p = MAIN.pos_at_s(ss, float(m))
                    if zone == outward:
                        h, lower, emin = tinfo(p[0], p[2])
                        y = h - lower
                    else:
                        y = max(tinfo(p[0], p[2])[0], y0 + TUN_ROOF - max(0.0, abs(m) - a_out) * 0.6)
                    row.append(tcov.add((p[0], y, p[2])))
                rows.append(row)
            for k in range(len(rows) - 1):
                for m in range(len(rows[k]) - 1):
                    q = (rows[k][m], rows[k][m + 1], rows[k + 1][m + 1], rows[k + 1][m])
                    if (zone > 0) == (outward > 0):
                        q = (q[1], q[0], q[3], q[2])
                    # 跟路面（含路緣石）重疊的格子不進碰撞：路面自己有碰撞，2 m 格的補片在傾斜彎上會凸出路面幾十公分，
                    # 車壓過去會被彈飛（3.0 雪峰速降的螺旋隧道踩到）
                    lo = -int(wide) + 2 * m
                    on_road = lo < a_in and lo + 2 > -a_in
                    tcov.quad(*q, m_ground, surf=TERRAIN_SURF if (zone == outward and not on_road) else None)
        # 擋土牆：洞口外殼外緣到隧道頂，兩側延伸到補片外
        pro = []
        for k in range(1, 10):
            t = math.pi - math.pi * k / 10
            pro.append((a_out * math.cos(t), 4.2 + 4.0 * math.sin(t)))
        pro = [(-a_out, 4.2)] + pro + [(a_out, 4.2)]
        top = y0 + TUN_ROOF + 0.4
        r = MAIN.R[ii]
        c0 = MAIN.S[ii]

        def P(o, y):
            return (c0[0] + r[0] * o, y, c0[2] + r[2] * o)
        bot = y0 - 2.5
        for sd in (-1, 1):  # 兩側
            q = [portal.add(P(sd * a_out, bot)), portal.add(P(sd * (wide + 1.0), bot)), portal.add(P(sd * (wide + 1.0), top)), portal.add(P(sd * a_out, top))]
            portal.face(q, m_portal, smooth=False)
            col_wall(P(sd * a_out, 0), P(sd * (wide + 1.0), 0), bot, top)
        for k in range(len(pro) - 1):
            (o0, h0), (o1, h1) = pro[k], pro[k + 1]
            q = [portal.add(P(o0, y0 + h0)), portal.add(P(o1, y0 + h1)), portal.add(P(o1, top)), portal.add(P(o0, top))]
            portal.face(q, m_portal, smooth=False)
tcov.build(color_fn=cg_at)
portal.build()
if TUN_RUNS:
    log(f'tunnel cover: runs={len(TUN_RUNS)} terrain holes={nhole}')

# ================================================================ 跳台：缺口兩端的斷面、深谷的水
cliff = MB('Cliff')
pitw = MB('PitWater')
m_water = HZ_MAT['water']()
for g in GAPS:
    _pi = int(math.floor(MAIN.U[g['g0']])) % len(MD['pts'])
    # 缺口底下：火山填熔岩、夜晚城市是黑漆漆的深處（高架上的跳台底下不該有水）、其他填水
    g['fill'] = MD['pts'][_pi].get('gapFill') or ('lava' if THEME == 'volcano' else 'void' if NIGHT else 'water')
for g in GAPS:
    m_fill = mat('PitVoid', '#0a0c12', rough=1.0) if g['fill'] == 'void' else HZ_MAT.get(g['fill'], HZ_MAT['water'])()
    for ii in (g['lip'], g['land']):
        ow = MAIN.eo(ii) + 0.8
        lat = (-ow, -MAIN.hw[ii], 0.0, MAIN.hw[ii], ow)
        top = [cliff.add(MAIN.point(ii, o, -0.03)) for o in lat]
        bot = [cliff.add((MAIN.point(ii, o)[0], g['pit'] - 1.0, MAIN.point(ii, o)[2])) for o in lat]
        for k in range(len(lat) - 1):
            cliff.face((top[k], top[k + 1], bot[k + 1], bot[k]), m_cliff, smooth=False)
        col_wall(MAIN.point(ii, -ow), MAIN.point(ii, ow), g['pit'] - 1.0, MAIN.S[ii][1] - 0.3)
    # 起跳段、落地段懸在深谷上的那幾公尺：兩側也封成崖壁
    nb = int(math.ceil(PIT_BACK / MAIN.step)) + 1
    for k0, k1 in ((g['lip'] - nb, g['lip']), (g['land'], g['land'] + nb)):
        for k in range(k0, k1):
            i, j = k % N, (k + 1) % N
            for side in (-1, 1):
                pi_, pj = MAIN.point(i, side * (MAIN.eo(i) + 0.8)), MAIN.point(j, side * (MAIN.eo(j) + 0.8))
                q = [cliff.add(pi_), cliff.add(pj), cliff.add((pj[0], g['pit'] - 1.0, pj[2])), cliff.add((pi_[0], g['pit'] - 1.0, pi_[2]))]
                cliff.face(q, m_cliff, smooth=False)
    wy = g['pit'] + 2.0
    lo, hi = g['g0'] - 3, g['g0'] + g['count'] + 3
    for k in range(lo, hi):
        i, j = k % N, (k + 1) % N
        ow_i, ow_j = MAIN.eo_max(i) + 34, MAIN.eo_max(j) + 34

        def wv(ii, o):
            p = MAIN.point(ii, o)
            return pitw.V(('w', ii, o > 0), (p[0], wy, p[2]))
        pitw.quad(wv(i, -ow_i), wv(i, ow_i), wv(j, ow_j), wv(j, -ow_j), m_fill, smooth=False, surf=SURF['hazard'])
    # 看不見的重生面：缺口正下方、比兩端路面低 3 公尺（掉下去碰到谷壁斜坡之前就先重生）
    ky = min(MAIN.S[g['lip']][1], MAIN.S[g['land']][1]) - 3.0
    for k in range(g['g0'] - 1, g['g0'] + g['count']):  # 起跳點 → 落地點
        i, j = k % N, (k + 1) % N
        oi, oj = MAIN.eo_max(i) + 3, MAIN.eo_max(j) + 3  # 只蓋缺口自己的路寬（兩側有邊界牆），免得蓋到旁邊別段較低的路
        a, b = MAIN.point(i, -oi), MAIN.point(i, oi)
        c, d = MAIN.point(j, oj), MAIN.point(j, -oj)
        a, b, c, d = [(p[0], ky, p[2]) for p in (a, b, c, d)]
        col_tri(a, b, c, SURF['hazard'])
        col_tri(a, c, d, SURF['hazard'])
cliff.build()
pitw.build()

# ================================================================ hazard（熔岩、水）
for k, hz in enumerate(HAZ):
    tris = hz_tris(hz['vis'])
    if TH['terrain'] in ('sea', 'quay') and hz['type'] == 'water' and abs(hz['y'] - WATER_Y) < 0.05:
        for pa, pb, pc in tris:  # 跟海面同高的 water：只留碰撞（畫面上就是海，免得兩層水面閃爍）
            col_tri((pa[0], hz['y'], pa[1]), (pc[0], hz['y'], pc[1]), (pb[0], hz['y'], pb[1]), SURF['hazard'])
        continue
    hb = MB(f'Hazard_{k}')
    m = HZ_MAT.get(hz['type'], HZ_MAT['water'])()
    for pa, pb, pc in tris:
        ia, ib, ic = (hb.add((q[0], hz['y'], q[1])) for q in (pa, pb, pc))
        if (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) > 0:
            ib, ic = ic, ib
        hb.tri(ia, ib, ic, m, smooth=False, surf=SURF['hazard'])
    hb.build()
DRY = [tuple(float(v) for v in r) for r in LAYOUT.get('dry', [])]  # 陸地上比海面低的窪地 [x0, z0, x1, z1]：海面（畫面與碰撞）挖掉這幾塊


def sea_cells(x0, z0, x1, z1):
    """海面切成方格、丟掉 DRY。整排整列對齊著切，相鄰的格子共用頂點，不會有細縫。"""
    xs = sorted({x0, x1} | {v for r in DRY for v in (r[0], r[2])})
    zs = sorted({z0, z1} | {v for r in DRY for v in (r[1], r[3])})
    for xa, xb in zip(xs, xs[1:]):
        for za, zb in zip(zs, zs[1:]):
            mx, mz = (xa + xb) / 2, (za + zb) / 2
            if not any(r[0] < mx < r[2] and r[1] < mz < r[3] for r in DRY):
                yield xa, za, xb, zb


if TH['terrain'] in ('sea', 'quay'):
    for r in DRY:  # 四邊都要在高過海面的地上，不然海面會看到破口
        edge = [(r[0] + (r[2] - r[0]) * t / 100, z) for t in range(101) for z in (r[1], r[3])] + [(x, r[1] + (r[3] - r[1]) * t / 100) for t in range(101) for x in (r[0], r[2])]
        low = [(round(x), round(z)) for x, z in edge if tinfo(x, z)[0] < WATER_Y]
        if low:
            raise SystemExit(f'dry {r} 的邊有 {len(low)} 點低於海面：{low[:5]}')
    sea = MB('Sea')
    E = 3000
    sv = {}
    for xa, za, xb, zb in sea_cells(cx - E, cz - E, cx + E, cz + E):
        q = []
        for p in ((xa, za), (xb, za), (xb, zb), (xa, zb)):
            if p not in sv:
                sv[p] = sea.add((p[0], WATER_Y, p[1]))
            q.append(sv[p])
        sea.face((q[0], q[3], q[2], q[1]), HZ_MAT['water']())
    sea.build()
    x0, x1 = minx + MARGIN - 80, maxx - MARGIN + 80
    z0, z1 = minz + MARGIN - 80, maxz - MARGIN + 80
    for xa, za, xb, zb in sea_cells(x0, z0, x1, z1):
        a, b, c, d = (xa, WATER_Y, za), (xa, WATER_Y, zb), (xb, WATER_Y, zb), (xb, WATER_Y, za)
        col_tri(a, b, c, SURF['hazard'])
        col_tri(a, c, d, SURF['hazard'])

# ================================================================ 加速帶
boost = MB('Boost', uv=True)
for bk, b in enumerate(MD['boosts']):
    BS = b['strip']  # 主線或捷徑
    cnt = max(2, int(round(b['s1'] - b['s0'])) + 1)
    prev = None
    for k in range(cnt):
        s = b['s0'] + (b['s1'] - b['s0']) * k / (cnt - 1)
        a, u = BS.locate(s)
        bb = BS.nxt(a)
        if bb is None:
            bb, u = a, 0.0
        hw = BS.lerp(BS.hw, a, u)
        o0, o1 = max(-hw + 0.2, b['d'] - b['w']), min(hw - 0.2, b['d'] + b['w'])
        row = []
        for o in (o0, o1):
            p = lerp3(BS.point(a, o, 0.02 + (0.03 if BS is not MAIN else 0.0)), BS.point(bb, o, 0.02 + (0.03 if BS is not MAIN else 0.0)), u)
            row.append(boost.add(p))
        v = (s - b['s0']) / (2 * b['w'])
        if prev is not None:
            (p0, p1, pv) = prev
            boost.quad(p0, p1, row[1], row[0], m_boost, uv=[(0, pv), (1, pv), (1, v), (0, v)], smooth=False, surf=SURF['boost'])
        prev = (row[0], row[1], v)
boost.build()

# ================================================================ 起終點：方格線＋門
line = MB('StartLine')
hw0 = MAIN.hw[0]
cols, rows = 12, 3
cw = 2 * hw0 / cols
for c in range(cols):
    for r in range(rows):
        m = m_chk_b if (c + r) % 2 == 0 else m_chk_w
        o0, o1 = -hw0 + c * cw, -hw0 + (c + 1) * cw
        a0, a1 = (r - rows / 2) * cw, (r + 1 - rows / 2) * cw
        q = []
        for o, al in ((o0, a0), (o1, a0), (o1, a1), (o0, a1)):
            p = MAIN.point(0, o, 0.03)
            q.append(line.add((p[0] + MAIN.T[0][0] * al, p[1], p[2] + MAIN.T[0][2] * al)))
        line.face(q, m)
line.build()
UPV = Vector((0, 1, 0))
T0v, R0v = Vector(MAIN.T[0]), Vector(MAIN.R[0])
if not os.path.exists(os.path.join(ROOT, 'assets_src', 'props', 'common.glb')):  # 沒有物件庫才用程序化的門
    gate_h = 7.5
    gw = 2 * (MAIN.eo(0) + 1.2)
    for side in (-1, 1):
        p = Vector(MAIN.point(0, side * (MAIN.eo(0) + 1.2))) + T0v * 3
        props.add(cylinder(0.6, gate_h + 1.5, 12), m_metal, M((p.x, p.y - 0.2, p.z)))
    gc = Vector(MAIN.S[0]) + T0v * 3 + Vector((0, gate_h, 0))
    gm = basis(R0v, UPV, -T0v, gc)
    props.add(box(gw, 2.6, 0.8), m_banner, gm)
    for k in range(28):
        xx = -gw / 2 + (k + 0.5) * gw / 28
        props.add(box(gw / 28, 0.45, 0.85), m_chk_b if k % 2 == 0 else m_chk_w, gm @ M((xx, 1.5, 0)))
        props.add(box(gw / 28, 0.45, 0.85), m_chk_w if k % 2 == 0 else m_chk_b, gm @ M((xx, -1.5, 0)))

# ================================================================ 地圖邊界牆（車開得到的範圍外緣）
RS = 4.0
rx0 = min(p[0] for p in allp) - OPEN_REACH - 30
rz0 = min(p[2] for p in allp) - OPEN_REACH - 30
rnx = int((max(p[0] for p in allp) + OPEN_REACH + 30 - rx0) / RS) + 2
rnz = int((max(p[2] for p in allp) + OPEN_REACH + 30 - rz0) / RS) + 2
RV = []
for iz in range(rnz):
    RV.append([region(rx0 + ix * RS, rz0 + iz * RS)[0] for ix in range(rnx)])


def rv_at(x, z):
    ix, iz = int(round((x - rx0) / RS)), int(round((z - rz0) / RS))
    if 0 <= ix < rnx and 0 <= iz < rnz:
        return RV[iz][ix]
    return 1e9


def ms_segments():
    segs = []
    for iz in range(rnz - 1):
        for ix in range(rnx - 1):
            v = (RV[iz][ix], RV[iz][ix + 1], RV[iz + 1][ix + 1], RV[iz + 1][ix])
            c = sum(1 << k for k in range(4) if v[k] <= 0)
            if c == 0 or c == 15:
                continue
            P = ((rx0 + ix * RS, rz0 + iz * RS), (rx0 + (ix + 1) * RS, rz0 + iz * RS),
                 (rx0 + (ix + 1) * RS, rz0 + (iz + 1) * RS), (rx0 + ix * RS, rz0 + (iz + 1) * RS))
            pts = {}
            for e, (a, b) in enumerate(((0, 1), (1, 2), (2, 3), (3, 0))):
                if (v[a] <= 0) != (v[b] <= 0):
                    t = v[a] / (v[a] - v[b])
                    pts[e] = (P[a][0] + (P[b][0] - P[a][0]) * t, P[a][1] + (P[b][1] - P[a][1]) * t)
            if len(pts) == 2:
                e0, e1 = sorted(pts)
                segs.append((pts[e0], pts[e1]))
            elif c == 5:
                segs += [(pts[0], pts[1]), (pts[2], pts[3])]
            elif c == 10:
                segs += [(pts[3], pts[0]), (pts[1], pts[2])]
    return segs


def fence_clip(p, q):
    """木圍欄的一段 p→q 扣掉跟護牆斜收段重疊的部分，回傳要畫的 (起, 訖) 比例；整段重疊回 None。
    邊界線跟斜收段是同一條線（格子化後左右差不到 3 公尺），兩個都畫，圍欄會貼在字樣面上。碰撞不受影響。"""
    lo, hi = 0.0, 1.0
    for x, z, dx, dz, ln in TEXT_FLARES:
        (ta, oa), (tb, ob) = (((e[0] - x) * dx + (e[1] - z) * dz, abs((e[0] - x) * dz - (e[1] - z) * dx)) for e in (p, q))
        if max(oa, ob) > 3.0 or min(ta, tb) >= ln or max(ta, tb) < -4.0:
            continue
        if max(ta, tb) <= ln:
            return None
        u = (ln - ta) / (tb - ta)  # 只留斜收段末端以外的那一截，圍欄從牆頭接出去
        lo, hi = (max(lo, u), hi) if tb > ta else (lo, min(hi, u))
    return (lo, hi) if hi - lo > 1e-3 else None


def fence_lift(x, z):
    """圍欄在護牆末端跟牆頭一樣高，離開 12 公尺後慢慢降回原本的高度。"""
    if not FENCE_LOOK:
        return 0.0
    d, yb = min(((math.hypot(x - e[0], z - e[2]), e[1]) for e in FLARE_ENDS), default=(99.0, 0.0))
    t = min(1.0, d / 12.0)
    return max(0.0, yb - gh(x, z)) * (1 - t * t * (3 - 2 * t))


FENCE_SPOTS = DRESS.get('fence_spots', [])


def fence_top(f):
    """top（頂端離地幾公尺，平常 1.05）換成高度倍率。只准降低、不准不畫：車撞得到的地方一定要看得到東西。"""
    top = f.get('top', 1.05)
    if not 0 < top <= 1.05:
        raise SystemExit(f'dressing 的圍欄高度 top 要大於 0、不超過 1.05：{f}')
    return top / 1.05


for _f in FENCE_SPOTS + DRESS.get('fence_extra', []):
    fence_top(_f)  # 填錯的一開始就停，不要等畫到那裡


def fence_k(x, z):
    """dressing.fence_spots：這一點的木圍欄高度倍率。"""
    return min((fence_top(f) for f in FENCE_SPOTS if math.hypot(x - f['x'], z - f['z']) <= f['r']), default=1.0)


def seen_y(x, z):
    """看得到的地面高度：地形網格與蓋在上面的過渡帶（Verge）取高的。陡坡上 gh() 的雙線性內插跟實際三角形會差半公尺，直接對網格量。"""
    hits = [ob.ray_cast(B((x, 500.0, z)), (0, 0, -1)) for ob in map(bpy.data.objects.get, ('Terrain', 'Verge')) if ob]
    return max((h[1].z for h in hits if h[0]), default=gh(x, z))


def vertex_colors(me, cols):
    at = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    for k, c in enumerate(cols):
        at.data[k].color_srgb = (*(int(c[q:q + 2], 16) / 255 for q in (1, 3, 5)), 1.0)
    me.color_attributes.active_color = at


FENCE_BANDS = ((0.74, 1.05, 'rail'), (0.30, 0.62, 'plank')) if FENCE_LOOK else ((0.35, 1.05, None),)
fence, fence_cols = MB('Fence'), []
fpost = Builder('FencePost')
fpost.add(box(0.18, 1.5, 0.18, base=True), m_fence)
fpost_me = fpost.mesh()
if FENCE_LOOK:
    vertex_colors(fpost_me, [FENCE_LOOK['post']] * len(fpost_me.vertices))
fposts = Instances('FencePosts')
bsegs = ms_segments()
nfence = 0
for k, (p, q) in enumerate(bsegs):
    y0, y1 = gh(*p), gh(*q)
    mx, mz = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    r, open_, ny = region(mx, mz)
    col_wall((p[0], 0, p[1]), (q[0], 0, q[1]), min(y0, y1) - 3.0, max(y0, y1, ny) + 5.0)
    clip = fence_clip(p, q) if open_ else None
    if clip:  # 開放路肩外面那一圈畫成木圍欄；護牆後面、護牆斜收段的邊界只留碰撞
        if clip != (0.0, 1.0):
            p, q = (tuple(p[c] + (q[c] - p[c]) * u for c in (0, 1)) for u in clip)
            y0, y1 = gh(*p), gh(*q)
        y0, y1 = y0 + fence_lift(*p), y1 + fence_lift(*q)
        k0, k1 = fence_k(*p), fence_k(*q)
        for lo, hi, part in FENCE_BANDS:
            a = fence.add((p[0], y0 + lo * k0, p[1]))
            b = fence.add((q[0], y1 + lo * k1, q[1]))
            c = fence.add((q[0], y1 + hi * k1, q[1]))
            d = fence.add((p[0], y0 + hi * k0, p[1]))
            fence.face((a, b, c, d), m_fence)
            fence_cols += [FENCE_LOOK[part]] * 4 if part else []
        nfence += 1
        if k % 2 == 0:
            fposts.put(fpost_me, (p[0], y0 - 0.2, p[1]), scale=(1.0, k0, 1.0) if k0 < 1.0 else 1.0)
for f in DRESS.get('fence_extra', []):
    # dressing.fence_extra：沿碰撞線補畫圍欄（橋下的陡坡、護牆頭後面這種自動畫不到、車卻撞得到的邊界）
    pts = [(x, seen_y(x, z), z) for x, z in f['pts']]
    k0 = fence_top(f)
    for p, q in zip(pts, pts[1:]):
        for lo, hi, part in FENCE_BANDS:
            fence.face([fence.add((v[0], v[1] + h * k0, v[2])) for v, h in ((p, lo), (q, lo), (q, hi), (p, hi))], m_fence)
            fence_cols += [FENCE_LOOK[part]] * 4 if part else []
    for p in pts:
        fposts.put(fpost_me, (p[0], p[1] - 0.2, p[2]), scale=(1.0, k0, 1.0))
_ob = fence.build()
if _ob and FENCE_LOOK:
    vertex_colors(_ob.data, fence_cols)
log(f'boundary segments {len(bsegs)} (fence {nfence})')

# ================================================================ 場景物件（assets_src/props 物件庫：<主題>.glb＋common.glb）
# 每件物件匯入一次，之後全部用共用 mesh 的實例（同一個父物件底下 → glTF EXT_mesh_gpu_instancing，mesh 只存一份）。
# 撒的區域：far＝地圖邊界外（遠景、天際線）、road＝護牆或路肩外（車到不了）、inside＝車開得到的範圍（開放路肩、過渡帶）。
# inside 只放低矮小物；樹、石頭、雪人這類放了就在 _col.json 的 walls 加一圈圍住底部的線段，車不會穿過去。


def free_spot(x, z, clear=3.0):
    """（無物件庫主題的佔位撒法用）"""
    if rv_at(x, z) < clear:
        return False
    if minx + 20 > x or x > maxx - 20 or minz + 20 > z or z > maxz - 20:
        return False
    for hz in HAZ:
        if sdist(x, z, hz['poly']) < 6:
            return False
    y = gh(x, z)
    if GAPS:
        pr = MAIN.project(x, z, 3, False)
        if pr and pr[4] in GAP_OF and pr[0] < MAIN.eo_max(pr[4]) + 32:
            return False  # 跳台深谷裡面、旁邊
    if TH['terrain'] in ('sea', 'quay') and y < WATER_Y + 0.25:
        return False
    for st in STRIPS:
        pr = st.project(x, z, 1, False)
        if pr and pr[0] < st.eo_max(pr[4]) + 5:
            return False
    return True


def variant(name, parts):
    b = Builder(name)
    for prim, m, mtx in parts:
        b.add(prim, m, mtx)
    return b.mesh()


SEA = TH['terrain'] in ('sea', 'quay')
INST = {}
PSTAT = {}
PLACED = []  # (物件, x, y, z, 轉向, 倍率)：貼地陰影用
PLACED_OB = []  # 跟 PLACED 一一對應的 Blender 物件
NCOLP = [0]
OCC = {}
OCC_C = 8.0
PROP_SUBST = []
C_ = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # 遊戲座標 → Blender 座標


def L(name):
    """找物件：這條賽道自己的（SKIN）優先，再主題庫，再 common。"""
    return LIB.get(f'{SKIN}:{name}') or LIB.get(f'{THEME}:{name}') or LIB.get(f'common:{name}') or LIB.get(name)


def inst(e):
    k = e['key']
    if k not in INST:
        INST[k] = Instances('S_' + k.replace(':', '_'))
    return INST[k]


def put(e, x, y, z, yaw=0.0, scale=1.0):
    ob = inst(e).put(e['me'], (x, y, z), yaw=yaw, scale=scale)
    PLACED.append((e, x, y, z, yaw, scale))
    PLACED_OB.append(ob)
    PSTAT[e['key']] = PSTAT.get(e['key'], 0) + 1
    return ob


def put_basis(e, origin, xa, ya, za, scale=(1.0, 1.0, 1.0)):
    ob = inst(e).put(e['me'], origin)
    mg = basis(Vector(xa), Vector(ya), Vector(za), Vector(origin)) @ Matrix.Diagonal((scale[0], scale[1], scale[2], 1.0))
    ob.matrix_basis = C_ @ mg @ C_.inverted()
    PSTAT[e['key']] = PSTAT.get(e['key'], 0) + 1
    return ob


def yaw_face(dx, dz):
    """讓物件的 +Z（正面）朝向 (dx, dz)。"""
    return math.atan2(dx, dz)


def loc2w(x, z, yaw, lx, lz):
    c, s = math.cos(yaw), math.sin(yaw)
    return x + lx * c + lz * s, z - lx * s + lz * c


def col_circle(x, z, r, y0, y1, n=8):
    pts = [(x + r * math.cos(2 * math.pi * k / n), 0.0, z + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    for k in range(n):
        col_wall(pts[k], pts[(k + 1) % n], y0, y1)
    NCOLP[0] += 1


def col_rect(x, z, hw_, hd, yaw, y0, y1):
    cs = [loc2w(x, z, yaw, a * hw_, b * hd) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k in range(4):
        col_wall((cs[k][0], 0, cs[k][1]), (cs[(k + 1) % 4][0], 0, cs[(k + 1) % 4][1]), y0, y1)
    NCOLP[0] += 1


def hull2(pts):
    """平面點的凸包，逆時針（x 右、z 上看）。"""
    pts = sorted(set(pts))
    out = []
    for seq in (pts, pts[::-1]):
        h = []
        for p in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 1e-9:
                h.pop()
            h.append(p)
        out += h[:-1]
    return out


def col_solid(e, x, y, z, yaw, s, cfg):
    """照模型的外形圍碰撞（dressing.late 的 solid）。bands：[[底, 頂, 從, 到]…]（世界高度）：底～頂這一段的牆，照模型在 從～到 這段高度的外輪廓圍一圈（第五個數字＝這一段自己的 grow；
    第六個 [x, z, 半徑]＝只看這個範圍裡的，平台上分開的柱座一座寫一段）；
    grow：往外多留幾公尺（車頭比碰撞圓長，不留會插進去）；ease：外輪廓上突出不到這麼多的小角省掉。
    露在外面的頂端也補一面踩得到的平面：從上面飛過來的車落在平台上，不會掉進模型裡。link：[[x0, z0, x1, z1, 底, 頂]…]，跟旁邊的東西之間車擠得進去的窄縫，封起來。"""
    V = [(*loc2w(x, z, yaw, v.co.x * s, -v.co.y * s), y + v.co.z * s) for v in e['me'].vertices]
    rings = []
    for y0, y1, lo, hi, *own in cfg['bands']:
        ax, az, r = own[1] if len(own) > 1 else (x, z, math.inf)
        pts = [(a, b) for a, b, h in V if lo <= h <= hi]
        for ed in e['me'].edges:
            p, q = (V[k] for k in ed.vertices)
            for h in (lo, hi):
                if (p[2] - h) * (q[2] - h) < 0:
                    u = (h - p[2]) / (q[2] - p[2])
                    pts.append((p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u))
        H = hull2([(round(a, 3), round(b, 3)) for a, b in pts if math.hypot(a - ax, b - az) < r])
        if len(H) < 3:
            raise SystemExit(f'dressing.late：{e["name"]} 在 {lo}～{hi} 公尺高沒有東西，solid 圍不起來')
        while len(H) > 4:  # 從最不明顯的角開始省
            d = [abs((H[k][0] - H[k - 1][0]) * (H[(k + 1) % len(H)][1] - H[k - 1][1]) - (H[k][1] - H[k - 1][1]) * (H[(k + 1) % len(H)][0] - H[k - 1][0]))
                 / math.dist(H[k - 1], H[(k + 1) % len(H)]) for k in range(len(H))]
            k = d.index(min(d))
            if d[k] > cfg.get('ease', 0.06):
                break
            H.pop(k)
        g, ring = own[0] if own else cfg.get('grow', 0.0), []
        nrm = [((q[1] - p[1]) / math.dist(p, q), (p[0] - q[0]) / math.dist(p, q)) for p, q in zip(H, H[1:] + H[:1])]
        for k, p in enumerate(H):
            a, b = nrm[k - 1], nrm[k]
            c = a[0] * b[0] + a[1] * b[1]
            if c < 0.6:  # 直角：切一小刀，角落才不會多伸出去
                ring += [(p[0] + a[0] * g, p[1] + a[1] * g), (p[0] + b[0] * g, p[1] + b[1] * g)]
            else:
                ring.append((p[0] + (a[0] + b[0]) * g / (1 + c), p[1] + (a[1] + b[1]) * g / (1 + c)))
        rings.append((ring, y0, y1))
    for k, (ring, y0, y1) in enumerate(rings):
        for p, q in zip(ring, ring[1:] + ring[:1]):
            col_wall((p[0], 0, p[1]), (q[0], 0, q[1]), y0, y1)
        if k + 1 < len(rings) and rings[k + 1][1] <= y1 < rings[k + 1][2] and abs(poly_area(rings[k + 1][0])) >= abs(poly_area(ring)):
            continue  # 上面那一圈蓋住整個頂端，不是看得到的平台
        for p, q in zip(ring[1:], ring[2:]):
            col_tri((ring[0][0], y1, ring[0][1]), (p[0], y1, p[1]), (q[0], y1, q[1]), 4)
    for x0, z0, x1, z1, y0, y1 in cfg.get('link', []):
        col_wall((x0, 0, z0), (x1, 0, z1), y0, y1)
    NCOLP[0] += 1


def occ_free(x, z, r):
    gx0, gz0 = int(math.floor(x / OCC_C)), int(math.floor(z / OCC_C))
    rr = int(math.ceil((r + 14) / OCC_C))
    for gx in range(gx0 - rr, gx0 + rr + 1):
        for gz in range(gz0 - rr, gz0 + rr + 1):
            for ox, oz, orad in OCC.get((gx, gz), ()):
                if (ox - x) ** 2 + (oz - z) ** 2 < (r + orad) ** 2:
                    return False
    return True


def occ_add(x, z, r):
    OCC.setdefault((int(math.floor(x / OCC_C)), int(math.floor(z / OCC_C))), []).append((x, z, min(r, 14.0)))


def track_margin(x, z, reach=40.0):
    """離最近的路肩外緣（含護牆厚度）、橋墩多遠；負的就是壓到了。"""
    m = 1e9
    for st in STRIPS:
        for j in st.near(x, z, reach):
            k = st.nxt(j)
            if k is None or not st.drawn[j]:
                continue
            a, b = st.S[j], st.S[k]
            ex, ez = b[0] - a[0], b[2] - a[2]
            l2 = ex * ex + ez * ez or 1e-9
            u = max(0.0, min(1.0, ((x - a[0]) * ex + (z - a[2]) * ez) / l2))
            d = math.hypot(x - a[0] - ex * u, z - a[2] - ez * u) - max(st.eo_max(j), st.eo_max(k)) - 0.8
            if d < m:
                m = d
    for px, pz, pr in PIERS:
        d = math.hypot(x - px, z - pz) - pr - 1.0
        if d < m:
            m = d
    return m


def behind_wall(x, z):
    """最近的那條路在這一側有護牆（或是橋），而且這個點在護牆外：車過不來。"""
    best = None
    for st in STRIPS:
        pr = st.project(x, z, 3, False)
        if pr and (best is None or pr[0] - st.eo_max(pr[4]) < best[0]):
            best = (pr[0] - st.eo_max(pr[4]), st, pr)
    if best is None:
        return False
    e, st, (d, o, a, u, bi) = best
    side = 1 if o >= 0 else -1
    return e >= 0.7 and (st.wall(bi, side) in ('wall', 'rail') or st.bridge[bi]) and not st.gap[bi]


def in_pit(x, z, r=0.0):
    if not GAPS:
        return False
    pr = MAIN.project(x, z, 3, False)
    return bool(pr and pr[4] in GAP_OF and pr[0] < MAIN.eo_max(pr[4]) + 32 + r)


def hz_margin(x, z):
    return min((sdist(x, z, hz['poly']) for hz in HAZ), default=1e9)


def spot_ok(x, z, r, zone, water=False, near_road=0.5):
    if not (minx + 8 < x < maxx - 8 and minz + 8 < z < maxz - 8):
        return False
    rv = rv_at(x, z)
    if zone == 'inside':
        if rv > -(r + 1.5):
            return False
    elif rv < r + 1.0 and not (rv > -2.0 and behind_wall(x, z)):
        return False
    tm = track_margin(x, z, r + 30)
    if tm < r + (5.0 if zone == 'inside' else near_road):
        return False
    if zone == 'road' and tm > 70:
        return False
    if not water and hz_margin(x, z) < r + 2:
        return False
    if in_pit(x, z, r):
        return False
    if SEA:
        y = gh(x, z)
        if (y > WATER_Y - 0.4) if water else (y < WATER_Y + 0.3):
            return False
    return occ_free(x, z, r)


def ground_y(x, z, w, d):
    if max(w, d) < 3.5:
        return gh(x, z)
    hs = [gh(x, z)] + [gh(x + a * w / 2, z + b * d / 2) for a in (-1, 1) for b in (-1, 1)]
    return min(hs) - 0.15


def fp_r(e, s):
    w, d, h = e['size']
    if e['cat'] == 'tree':
        return max(0.8, 0.28 * max(w, d) * s)
    if e['cat'] in ('building', 'landmark'):
        return 0.55 * max(w, d) * s
    if e['cat'] == 'trackside':
        return max(0.4, 0.5 * min(w, d) * s + 0.3)
    return max(0.4, 0.45 * max(w, d) * s)


def add_inside_col(e, x, y, z, s, yaw=0.0):
    """車開得到的地方放了物件：圍一圈碰撞。回傳是否需要（低矮小物不用）。"""
    w, d, h = (v * s for v in e['size'])
    if h <= 0.9 and e['cat'] not in ('building', 'landmark'):
        return
    if e['cat'] == 'tree':
        col_circle(x, z, min(0.8, max(0.35, 0.08 * max(w, d))), y - 1.0, y + h)
    elif e['cat'] in ('building', 'landmark'):
        col_rect(x, z, w / 2, d / 2, yaw, y - 1.0, y + h)
    else:
        col_circle(x, z, max(0.3, 0.38 * min(w, d)), y - 1.0, y + h)


def pick(pool, rng):
    tot = sum(w for _, w in pool)
    t = rng.uniform(0, tot)
    for e, w in pool:
        t -= w
        if t <= 0:
            return e
    return pool[-1][0]


def roadside_xy(rng, r, lo, hi, strip=None, zone='road'):
    """沿路邊挑一點。road：護牆外，開放路肩那側就從車開得到的範圍外面算起；inside：開放路肩外（範圍內）。"""
    st = strip or (MAIN if (not SCS or rng.random() < 0.85) else rng.choice(SCS))
    i = rng.randrange(st.n)
    side = rng.choice((-1, 1))
    o = st.eo(i) + 0.7 + r + rng.uniform(lo, hi)
    if zone == 'road' and st.wall(i, side) == 'none' and not st.bridge[i]:
        o += OPEN_REACH + 1.0
    p = st.point(i, side * o)
    return p[0], p[2], (-side * st.R[i][0], -side * st.R[i][2])


def scatter_pool(pool, count, zone, rng, lo=2.0, hi=40.0, scl=(0.85, 1.2), face=False, cluster=None, water=False,
                 sink=0.0, tries=30, y_fn=None, rmul=1.0):
    """pool：[(物件, 權重)]。回傳實際放了幾個。"""
    if not pool or count <= 0:
        return 0
    placed = t = 0
    while placed < count and t < count * tries:
        t += 1
        e = pick(pool, rng)
        s = rng.uniform(*scl)
        r = fp_r(e, s) * rmul
        if zone == 'far':
            x, z = rng.uniform(minx + 10, maxx - 10), rng.uniform(minz + 10, maxz - 10)
            fd = None
        else:
            x, z, fd = roadside_xy(rng, r, lo, hi, zone=zone)
        if cluster is not None and noise.noise(Vector((x * 0.02, z * 0.02, 5.0))) < cluster and rng.random() < 0.75:
            continue
        if not spot_ok(x, z, r, zone, water):
            continue
        w, d, h = (v * s for v in e['size'])
        y = y_fn(x, z) if y_fn else ground_y(x, z, w, d) - sink * h
        yaw = (yaw_face(*fd) + rng.uniform(-0.3, 0.3)) if (face and fd) else rng.uniform(0, 2 * math.pi)
        put(e, x, y, z, yaw, s)
        occ_add(x, z, r)
        if zone == 'inside':
            add_inside_col(e, x, y, z, s, yaw)
        placed += 1
    return placed


def place_auto(e, x, z, yaw, s=1.0, y=None, need_clear=True):
    """指定位置放一個；自動判斷在不在車開得到的範圍（在的話加碰撞）。"""
    r = fp_r(e, s)
    rv = rv_at(x, z)
    zone = 'inside' if rv < 0 else 'road'
    if need_clear == 'lite':  # 刻意貼著護牆外放的東西（燈籠、火盆）：只確認沒壓到路、hazard、別的物件
        if track_margin(x, z, 30) < 0.1 or hz_margin(x, z) < r or in_pit(x, z) or not occ_free(x, z, r * 0.5):
            return False
    elif need_clear and not spot_ok(x, z, r, 'inside' if zone == 'inside' else 'any'):
        return False
    w, d, h = (v * s for v in e['size'])
    if y is None:
        y = ground_y(x, z, w, d)
    put(e, x, y, z, yaw, s)
    occ_add(x, z, r)
    if zone == 'inside':
        add_inside_col(e, x, y, z, s, yaw)
    return True


def at_s(st, s, extra, side):
    """沿線距離 s、路肩外緣再往外 extra 公尺的位置，以及該處的切線、右手方向。"""
    a, u = st.locate(s)
    b = st.nxt(a)
    if b is None:
        b = a
    eo = st.eo(a) + (st.eo(b) - st.eo(a)) * u
    p = lerp3(st.point(a, side * (eo + extra)), st.point(b, side * (eo + extra)), u)
    return p, st.T[a], st.R[a], a, eo


def rect_clear(x, z, w, d, yaw, need_out=True):
    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1), (0, 1), (0, -1), (0, 0)):
        px, pz = loc2w(x, z, yaw, a * w / 2, b * d / 2)
        if track_margin(px, pz, 30) < 0.3:
            return False
        if need_out and rv_at(px, pz) < 0.5 and not behind_wall(px, pz):
            return False
        if hz_margin(px, pz) < 1.0 or in_pit(px, pz):
            return False
    return occ_free(x, z, 0.45 * min(w, d))


def walled(i, side):
    return MAIN.wall(i, side) in ('wall', 'rail') and not (MAIN.gap[i] or MAIN.bridge[i] or MAIN.tunnel[i])


def straight_spots(count, sep=300.0, avoid=()):
    cand = []
    for i in range(0, N, 3):
        s = MAIN.s[i]
        if s < 120 or s > MAIN.length - 60:
            continue
        if any(MAIN.gap[(i + k) % N] or MAIN.bridge[(i + k) % N] or MAIN.tunnel[(i + k) % N] for k in range(-10, 11)):
            continue
        cand.append((max(abs(MAIN.curv[(i + k) % N]) for k in range(-15, 16, 3)), i))
    cand.sort()
    out = []
    for c, i in cand:
        if c > 1 / 150 or len(out) >= count:
            break
        if all(min(abs(MAIN.s[i] - MAIN.s[j]), MAIN.length - abs(MAIN.s[i] - MAIN.s[j])) > sep for j in list(out) + list(avoid)):
            out.append(i)
    return out


def pillar_span(e):
    """跨路物件（拱門、大鳥居、門架）的柱子：(內緣, 外緣) 離中心的距離。"""
    if 'span' not in e:
        xs = [abs(v.co.x) for v in e['me'].vertices if v.co.z < 0.6]
        outer = max(xs) if xs else e['size'][0] / 2
        inner = min([x for x in xs if x > outer * 0.5] or [outer * 0.9])
        e['span'] = (inner, outer)
    return e['span']


def span_road(e, s, extra=0.8, max_sy=1.3):
    """在沿線距離 s 放一個跨過路面的物件，柱子放到路肩（護牆）外面。"""
    a, u = MAIN.locate(s)
    inner, outer = pillar_span(e)
    eo = max(MAIN.eo(a), MAIN.eo(MAIN.nxt(a)))
    sx = max(1.0, (eo + 0.7 + extra) / max(inner, 0.5))
    sy = min(sx, max_sy)
    p = MAIN.pos_at_s(s)
    t, r = MAIN.T[a], MAIN.R[a]
    pl = [(p[0] + r[0] * sd * (inner + outer) / 2 * sx, p[2] + r[2] * sd * (inner + outer) / 2 * sx) for sd in (-1, 1)]
    y = min([p[1]] + [gh(*q) for q in pl]) - 0.2
    put(e, p[0], y, p[2], yaw_face(-t[0], -t[2]), (sx, sy, 1.0))
    for q in pl:
        col_circle(q[0], q[1], (outer - inner) / 2 * sx + 0.25, y - 1.0, y + e['size'][2] * sy)
        occ_add(q[0], q[1], (outer - inner) / 2 * sx + 0.5)
    return sx


# ---------------------------------------------------------------- 物件庫載入
PROPDIR = os.path.join(ROOT, 'assets_src', 'props')
LIB = {}


def short_colors(m):
    """材質不接頂點色節點：匯出器會改用 16 位元存頂點色（接著的話是 32 位元），檔案小一截；遊戲裡看起來一樣。"""
    if not m or not m.use_nodes or 'Card' in m.name:  # 透明鏤空的花瓣卡不動：重接會改到透明度
        return
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    vc = [n for n in nt.nodes if n.type == 'VERTEX_COLOR']
    if not p or not vc:
        return
    img = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None)
    for lk in list(p.inputs['Base Color'].links):
        nt.links.remove(lk)
    p.inputs['Base Color'].default_value = (1, 1, 1, 1)
    if img:
        nt.links.new(img.outputs['Color'], p.inputs['Base Color'])
    for n in vc:
        nt.nodes.remove(n)


def load_lib(key):
    gp, jp = os.path.join(PROPDIR, key + '.glb'), os.path.join(PROPDIR, key + '.json')
    if not (os.path.exists(gp) and os.path.exists(jp)):
        return 0
    with open(jp, encoding='utf-8') as f:
        info = json.load(f)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=gp)
    new = [o for o in bpy.data.objects if o not in before]
    byname = {re.sub(r'\.\d{3}$', '', o.name): o for o in new}
    n = 0
    for it in info['objects']:
        o = byname.get(it['name'])
        if o is None or o.type != 'MESH':
            continue
        me = o.data
        me.transform(o.matrix_world)
        me.name = f'{key}_{it["name"]}'
        for m in me.materials:
            short_colors(m)
        e = {'me': me, 'info': it, 'key': f'{key}:{it["name"]}', 'name': it['name'], 'size': it['size'],
             'tris': it.get('tris', 500), 'cat': it.get('category', 'deco'), 'use': it.get('use', 'roadside'),
             'dens': it.get('density') or {}}
        LIB[e['key']] = e
        LIB.setdefault(it['name'], e)
        n += 1
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    return n


HAS_THEME_LIB = load_lib(THEME) > 0
HAS_COMMON = load_lib('common') > 0
if SKIN != THEME:
    load_lib(SKIN)
for _e in list(LIB.values()):  # 主題自己的起點門：柱子位置、尺寸（碰撞）照 common 的那一個
    if _e['info'].get('like') and 'span' not in _e:
        _c = LIB['common:' + _e['info']['like']]
        _e['size'], _e['span'] = _c['size'], pillar_span(_c)
log(f'prop library: theme {THEME} {"yes" if HAS_THEME_LIB else "no"}, common {"yes" if HAS_COMMON else "no"} ({len(LIB)} keys)')


def mirrored(e):
    """左右鏡像版（轉彎箭頭牌往左指）：複製 mesh、x 取負、翻面。"""
    k = e['key'] + '_L'
    if k not in LIB:
        me = e['me'].copy()
        me.name = e['me'].name + '_L'
        me.transform(Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)))
        me.flip_normals()
        LIB[k] = dict(e, me=me, key=k)
    return LIB[k]


# ---------------------------------------------------------------- 賽道設施（common）
def facilities(rng):
    if not HAS_COMMON:
        return
    # 起終點拱門（跨路）＋方格旗
    e = LIB.get(f'{THEME}:gate_start_a') or LIB['common:arch_start_a']
    sx = span_road(e, 1.0)
    inner, outer = pillar_span(e)
    for sd in (-1, 1):
        p, t, r, a, eo = at_s(MAIN, 6.0, (outer * sx) - eo_of(0) + 1.8, sd)
        place_auto(LIB['common:flag_checker_a'], p[0], p[2], yaw_face(-t[0], -t[2]), need_clear=False)
    # 看台（起跑直線一側）、維修區（另一側）
    side_st = 1 if sum(1 for k in range(-20, 10) if walled(k % N, 1)) >= sum(1 for k in range(-20, 10) if walled(k % N, -1)) else -1
    for side, key, n_, back in ((side_st, 'common:grandstand_a', 4, 1.5), (-side_st, 'common:pits_garage_a', 4, 2.0)):
        e = LIB[key]
        w, d, h = e['size']
        for push in range(0, 40, 4):
            ok = []
            for k in range(n_):
                s = -55.0 + k * (w + 0.05)
                p, t, r, a, eo = at_s(MAIN, s, back + push + d / 2, side)
                yaw = yaw_face(-side * r[0], -side * r[2])
                if not rect_clear(p[0], p[2], w, d, yaw):
                    break
                ok.append((p, yaw))
            if len(ok) == n_:
                for p, yaw in ok:
                    y = ground_y(p[0], p[2], w, d)
                    put(e, p[0], y, p[2], yaw)
                    occ_add(p[0], p[2], 0.55 * max(w, d))
                break
    # 加速帶：發光箭頭貼在加速帶上
    ba = LIB['common:boost_arrow_a']
    for b in MD['boosts']:
        put_basis(ba, *L2.boost_pose(b, ba['size']))
    # 彎道：外側護牆前加輪胎牆（有碰撞）、護牆外放轉彎箭頭牌、少數彎道外放看台
    peaks = []
    for i in range(N):
        c = abs(MAIN.curv[i])
        if c > 1 / 55 and c >= abs(MAIN.curv[i - 1]) and c >= abs(MAIN.curv[(i + 1) % N]):
            if all(min(abs(i - j), N - abs(i - j)) > 30 for j in peaks):
                peaks.append(i)
    tw = LIB['common:tire_wall_a']
    sign = LIB['common:arrow_sign_a']
    ntw = nsign = nstand = 0
    for ci in peaks:
        side = -1 if MAIN.curv[ci] > 0 else 1  # 外側
        right_turn = MAIN.curv[ci] > 0
        if MAIN.wall(ci, side) == 'wall' and MAIN.run[ci] >= 1.6 and not MAIN.bridge[ci] and not MAIN.tunnel[ci]:
            for k in range(-2, 3):
                s = MAIN.s[ci] + k * 5.3
                a, u = MAIN.locate(s)
                if MAIN.wall(a, side) != 'wall' or MAIN.gap[a]:
                    continue
                p, t, r, a, eo = at_s(MAIN, s, -0.45, side)
                put(tw, p[0], MAIN.plane_y(a, side * (eo - 0.45)) - 0.05, p[2], fwd_yaw(t))
                q0 = at_s(MAIN, s - 2.6, -0.85, side)[0]
                q1 = at_s(MAIN, s + 2.6, -0.85, side)[0]
                yb = MAIN.plane_y(a, side * eo)
                col_wall(q0, q1, yb - 0.5, yb + 0.85)
                ntw += 1
        # 轉彎箭頭牌：彎頂前 30m、15m、彎頂，外側
        for back in (30.0, 15.0, 0.0):
            a0, _ = MAIN.locate(MAIN.s[ci] - back)
            p, t, r, a, eo = at_s(MAIN, MAIN.s[ci] - back, 2.6 if MAIN.wall(a0, side) != 'none' else 8.0, side)
            if MAIN.gap[a] or MAIN.bridge[a] or MAIN.tunnel[a]:
                continue
            e = sign if right_turn else mirrored(sign)
            # 牌面朝來車、箭頭指向彎的方向
            tt = MAIN.T[a]
            if place_auto(e, p[0], p[2], yaw_face(-tt[0], -tt[2]), need_clear=True):
                nsign += 1
        if nstand < 2 and walled(ci, side) and rng.random() < 0.6:
            e = LIB['common:grandstand_b']
            w, d, h = e['size']
            p, t, r, a, eo = at_s(MAIN, MAIN.s[ci], 2.5 + d / 2, side)
            yaw = yaw_face(-side * r[0], -side * r[2])
            if rect_clear(p[0], p[2], w, d, yaw):
                put(e, p[0], ground_y(p[0], p[2], w, d), p[2], yaw)
                occ_add(p[0], p[2], 0.55 * max(w, d))
                nstand += 1
    # 跨路拱門（直線上）：city 用高速公路門架、sakura 用大鳥居，其他用一般拱門
    spk = {'city': 'city:sign_highway_a', 'sakura': 'sakura:torii_large_a'}.get(THEME)
    spe = LIB.get(spk) if spk else None
    spe = spe or LIB.get(f'{THEME}:arch_a') or LIB['common:arch_a']  # 主題自己的拱門：柱子與碰撞照 common 的（like）
    for i in straight_spots(2, avoid=[0]):
        span_road(spe, MAIN.s[i])
    # 看板、旗塔、帳篷（護牆外）
    for key, n_ in (('common:billboard_a', 4), ('common:banner_tower_a', 4), ('common:tent_a', 3)):
        scatter_pool([(LIB[key], 1)], n_, 'road', rng, lo=0.8, hi=6, scl=(1, 1), face=True)
    if NIGHT and THEME != 'city':
        e = LIB['common:light_post_a']
        for side in (-1, 1):
            s = 10.0
            while s < MAIN.length - 10:
                p, t, r, a, eo = at_s(MAIN, s, 1.2, side)
                if walled(a, side):
                    place_auto(e, p[0], p[2], yaw_face(-side * r[0], -side * r[2]), need_clear='lite')
                s += 55.0
    log(f'facilities: corners={len(peaks)} tire walls={ntw} signs={nsign} corner stands={nstand}')


def eo_of(i):
    return MAIN.eo(i % N)


# ---------------------------------------------------------------- layout 的 props
KIND_MAP = {'torii': 'torii_a', 'torii_small': 'torii_small_a', 'torii_large': 'torii_large_a', 'lighthouse': 'lighthouse_a',
            'pagoda': 'pagoda_a', 'shrine': 'shrine_a', 'volcano': 'volcano_a', 'castle': 'castle_a' if THEME == 'sakura' else 'pagoda_a', 'house': 'house_a',
            'cabin': 'cabin_a', 'bungalow': 'bungalow_a', 'dock': 'dock_a', 'grandstand': 'grandstand_a', 'arch': 'arch_a',
            'billboard': 'billboard_a', 'ice': 'ice_spikes_a', 'skyscraper': 'skyscraper_a', 'mountain': 'mountain_a',
            'sando_gate': 'torii_a', 'gate': 'torii_a', 'temple': 'shrine_a', 'lantern': 'lantern_stone_a', 'tower': 'pagoda_a'}
USED_LANDMARKS = set()


def resolve_kind(kind):
    for c in (KIND_MAP.get(kind), kind, kind + '_a'):
        if c and L(c):
            if not c.startswith(kind):
                PROP_SUBST.append(f'{kind}→{c}')
            return L(c)
    cands = sorted(k for k in LIB if k.split(':')[-1].startswith(kind))
    if cands:
        PROP_SUBST.append(f'{kind}→{LIB[cands[0]]["name"]}（前綴）')
        return LIB[cands[0]]
    return None


def layout_props():
    m_marker = mat('Marker', '#ffca28')
    for pp in LAYOUT.get('props', []):
        kind = pp.get('kind', '')
        s = MAIN.at_to_s(pp['at'])
        a, u = MAIN.locate(s)
        d = float(pp.get('d', 0))
        p = MAIN.pos_at_s(s, d)
        t = MAIN.T[a]
        rot = math.radians(float(pp.get('rot', 0)))
        if kind == 'torii' and abs(d) < 1.0 and L('torii_large_a'):
            span_road(L('torii_large_a'), s)  # d＝0 的鳥居跨過路面（一列就是千本鳥居隧道）
            USED_LANDMARKS.add('torii_large_a')
            continue
        # 落在捷徑路面上的鳥居（或任何 kind 加 "span": true）：跨過那條小路
        on_sc = None
        for sc in SCS:
            pr = sc.project(p[0], p[2], 2, False)
            if pr and sc.drawn[pr[4]] and pr[0] < sc.eo(pr[4]) + 2.0:  # 落在捷徑路面或路肩上：吸到捷徑中心線、跨過去
                on_sc = (sc, pr)
        if kind in ('torii', 'sando_gate', 'gate') and on_sc and L('torii_a'):
            sc, pr = on_sc
            e = L('torii_a')
            inner, outer = pillar_span(e)
            bi = pr[4]
            sx = max(1.0, (sc.eo(bi) + (WALL_T if sc.wall(bi, 1) != 'none' else 0.0) + 0.6) / max(inner, 0.5))
            tt = sc.T[bi]
            q = sc.S[bi]
            yaw = yaw_face(-tt[0], -tt[2])  # 跨捷徑：方向一律跟捷徑走（rot 不用）
            pl = [loc2w(q[0], q[2], yaw, sd * (inner + outer) / 2 * sx, 0.0) for sd in (-1, 1)]
            y = min([q[1]] + [gh(*c) for c in pl]) - 0.2
            put(e, q[0], y, q[2], yaw, (sx, min(sx, 1.3), 1.0))
            for c in pl:
                col_circle(c[0], c[1], (outer - inner) / 2 * sx + 0.25, y - 1.0, y + e['size'][2] * 1.3)
            USED_LANDMARKS.add('torii_a')
            continue
        if kind == 'castle' and not L('castle_a') and L('house_b') and L('shrine_a'):
            # 物件庫沒有城：石垣（程序化）＋和風平房＋神社屋頂疊成天守的樣子
            yaw = yaw_face(-t[0], -t[2]) + rot
            gy = ground_y(p[0], p[2], 22, 22)
            props.add(cylinder(15.5, 7.0, 4, r2=12.5, smooth=False), mat('CastleStone', '#8c8a84', rough=1.0),
                      M((p[0], gy, p[2]), rot=(0, yaw + math.pi / 4, 0)))
            put(L('house_b'), p[0], gy + 7.0, p[2], yaw, 1.45)
            put(L('shrine_a'), p[0], gy + 7.0 + 6.7 * 1.45 - 1.0, p[2], yaw, 0.95)
            occ_add(p[0], p[2], 16)
            if rv_at(p[0], p[2]) < 18:
                col_circle(p[0], p[2], 15.5, gy - 1, gy + 7, n=8)
            PROP_SUBST.append('castle→石垣＋house_b＋shrine_a 組合')
            continue
        e = resolve_kind(kind)
        if e is None and kind == 'torii':  # 沒有物件庫：程序化鳥居
            m_torii = mat('ToriiRed', '#d32f2f')
            half = (MAIN.eo_max(a) + 1.2) if abs(d) < 1 else 3.5
            ym = basis(Vector(MAIN.R[a]), Vector((0, 1, 0)), Vector((-t[0], 0, -t[2])), Vector((p[0], p[1], p[2]))) @ M(rot=(0, rot, 0))
            for sd in (-1, 1):
                props.add(cylinder(0.45, 7.6, 12), m_torii, ym @ M((sd * half, -0.5, 0)))
            props.add(box(2 * half + 3.0, 0.6, 0.9), m_torii, ym @ M((0, 7.2, 0)))
            props.add(box(2 * half + 0.6, 0.4, 0.5), m_torii, ym @ M((0, 6.0, 0)))
            continue
        if e is None:
            PROP_SUBST.append(f'{kind}→（找不到，放標記柱）')
            props.add(box(1.0, 4.0, 1.0, base=True), m_marker, M((p[0], p[1], p[2]), rot=(0, fwd_yaw(t), 0)))
            continue
        USED_LANDMARKS.add(e['name'])
        w, dd, h = e['size']
        yaw = yaw_face(-t[0], -t[2]) + rot  # rot＝相對主線方向（度）；0＝正面朝來車
        if e['name'] == 'volcano_a':
            put(e, p[0], -10.0, p[2], yaw, 1.6)
            continue
        if track_margin(p[0], p[2], 40) < 0.5 * min(w, dd):
            log(f'  !! layout prop {kind} at={pp["at"]} 壓到路面（離路肩 {track_margin(p[0], p[2], 40):.1f}m）')
        y = ground_y(p[0], p[2], w, dd)
        put(e, p[0], y, p[2], yaw)
        occ_add(p[0], p[2], 0.55 * max(w, dd))
        if rv_at(p[0], p[2]) < 0.55 * max(w, dd):
            col_rect(p[0], p[2], w / 2, dd / 2, yaw, y - 1, y + h)


# ---------------------------------------------------------------- 主題：一般撒法（依 json 的 category／use／density）
SPECIAL = {
    'sakura': {'torii_small_a', 'torii_large_a', 'torii_a', 'shrine_a', 'pagoda_a', 'lantern_stone_a', 'house_a', 'house_b',
               'bamboo_a', 'bamboo_b', 'bridge_a', 'house_c', 'house_d', 'house_e', 'castle_a', 'shiba_a', 'islet_a', 'sakura_d'},
    'beach': {'lighthouse_a', 'dock_a', 'boat_a', 'buoy_a', 'cliff_a', 'parasol_a', 'parasol_b', 'lounger_a', 'lounger_b',
              'bungalow_a', 'lifeguard_a', 'tent_a'},
    'snow': {'cabin_a', 'lantern_a', 'snowman_a', 'snowman_b', 'sled_a', 'ice_spikes_a'},
    'volcano': {'volcano_a', 'mountain_a', 'mountain_b', 'cliff_a', 'rock_pillar_a', 'lava_rock_a', 'lava_rock_b', 'brazier_a'},
    'autumn': {'bridge_a'},
    'hills': set(),
}
RATE = {'tree_road': 0.16, 'tree_far': 12.0, 'rock_road': 0.35, 'rock_far': 0.3, 'deco_ha': 0.12, 'deco_100': 0.5, 'inside': 1.0}


def theme_items():
    return [e for k, e in LIB.items() if k.startswith(THEME + ':') and not k.endswith('_L')]


def areas():
    a_road = MAIN.length * 2 * 40 / 1e4
    n_in = sum(1 for row in RV for v in row if v < 0)
    a_in = max(0.0, n_in * RS * RS / 1e4 - MAIN.length * 2 * (sum(MAIN.hw) / N + 4.5) / 1e4)
    a_far = max(1.0, (maxx - minx) * (maxz - minz) / 1e4 - a_road - n_in * RS * RS / 1e4)
    return a_road, a_far, a_in


def generic_nature(rng, skip=(), far_mul=1.0, road_mul=1.0):
    items = [e for e in theme_items() if e['name'] not in skip]
    a_road, a_far, a_in = areas()
    ph = lambda e: float(e['dens'].get('per_ha', 0))  # noqa: E731
    trees = [(e, ph(e)) for e in items if e['cat'] == 'tree' and e['use'] == 'roadside' and ph(e) > 0]
    ftrees = [(e, ph(e)) for e in items if e['cat'] == 'tree' and e['use'] == 'far' and ph(e) > 0]
    if not ftrees and trees:  # 沒有遠景專用樹：拿面數最少的三種
        ftrees = [(e, 1.0) for e, _ in sorted(trees, key=lambda t: t[0]['tris'])[:3]]
    rocks = [(e, ph(e)) for e in items if e['cat'] == 'rock' and e['use'] == 'roadside' and ph(e) > 0]
    frocks = [(e, ph(e)) for e in items if e['cat'] == 'rock' and e['use'] == 'far' and ph(e) > 0]
    deco = [(e, ph(e)) for e in items if e['cat'] == 'deco' and ph(e) > 0]
    deco100 = [(e, float(e['dens'].get('per_100m', 0))) for e in items if e['cat'] in ('deco', 'trackside') and e['use'] == 'roadside'
               and e['dens'].get('per_100m')]
    low = [(e, max(ph(e), 5.0)) for e in items if e['cat'] in ('deco', 'rock') and e['size'][2] <= 0.9 and max(e['size'][:2]) <= 3.5]
    # 數量：密度 × 面積 × 係數，再壓到面數預算內
    plan = [
        (trees, sum(w for _, w in trees) * a_road * RATE['tree_road'] * road_mul, 'road', dict(cluster=-0.35, lo=1.0, hi=38)),
        (ftrees, a_far * RATE['tree_far'] * far_mul, 'far', dict(cluster=0.0, scl=(1.0, 1.8))),
        (rocks, sum(w for _, w in rocks) * a_road * RATE['rock_road'], 'road', dict(lo=0.5, hi=30, sink=0.12)),
        (frocks, sum(w for _, w in frocks) * a_far * RATE['rock_far'], 'far', dict(sink=0.1, scl=(1.0, 2.0))),
        (deco, sum(w for _, w in deco) * a_road * RATE['deco_ha'], 'road', dict(lo=0.5, hi=25)),
        (deco100, sum(w for _, w in deco100) * MAIN.length / 100 * RATE['deco_100'], 'road', dict(lo=0.3, hi=10, face=True)),
        # 車開得到的範圍：稀疏的樹與石頭（有碰撞）、低矮小物（沒碰撞）
        (trees, a_in * 4, 'inside', dict(scl=(0.8, 1.1))),
        (rocks, a_in * 4, 'inside', dict(sink=0.12)),
        (low, a_in * 12, 'inside', {}),
    ]
    tris = sum(cnt * sum(e['tris'] * w for e, w in pool) / max(1e-6, sum(w for _, w in pool)) for pool, cnt, _, _ in plan if pool)
    k = min(1.0, NATURE_TRIS / max(tris, 1.0))
    out = []
    for pool, cnt, zone, kw in plan:
        out.append(scatter_pool(pool, int(round(cnt * k)), zone, rng, **kw))
    log(f'nature: planned tris {tris / 1e3:.0f}k x{k:.2f}; placed trees road/far/in={out[0]}/{out[1]}/{out[6]} '
        f'rocks={out[2]}+{out[3]}+{out[7]} deco={out[4]}+{out[5]} low-in={out[8]}')


def landmarks_roadside(rng, names, lo=12, hi=45):
    for nm in names:
        e = L(nm)
        if e is None or nm in USED_LANDMARKS:
            continue
        n_ = int(e['dens'].get('per_track', 1))
        scatter_pool([(e, 1)], n_, 'road', rng, lo=lo, hi=hi, scl=(1, 1), face=True, tries=200)


def buildings_generic(rng, skip=()):
    for e in theme_items():
        if e['cat'] != 'building' or e['name'] in skip or e['use'] == 'far':
            continue
        n_ = int(e['dens'].get('per_track', 0)) or int(round(float(e['dens'].get('per_100m', 0)) * MAIN.length / 100 * 0.5))
        scatter_pool([(e, 1)], min(n_, 12), 'road', rng, lo=3, hi=25, scl=(1, 1), face=True, tries=80)


def along_walls(e, spacing, extra, rng, sides=(-1, 1), yaw_mode='face', s0=8.0, jitter=0.0, scl=1.0):
    n_ = 0
    for side in sides:
        s = s0 + rng.uniform(0, spacing)
        while s < MAIN.length - 5:
            p, t, r, a, eo = at_s(MAIN, s, extra, side)
            if walled(a, side) and walled(MAIN.nxt(a), side):
                yaw = yaw_face(-side * r[0], -side * r[2]) if yaw_mode == 'face' else rng.uniform(0, 6.28)
                if place_auto(e, p[0], p[2], yaw, s=scl, need_clear='lite'):
                    n_ += 1
            s += spacing + rng.uniform(-jitter, jitter)
    return n_


def ring_far(names_scales, count, rng, r0=40, r1=260, y0=-10.0):
    """地圖外圈的大型遠景（山、火山群、海崖）。"""
    for k in range(count):
        nm, s0, s1 = names_scales[k % len(names_scales)]
        e = L(nm)
        if e is None:
            continue
        a = 2 * math.pi * k / count + rng.uniform(-0.15, 0.15)
        rr = FAR + rng.uniform(r0, r1)
        put(e, cx + math.cos(a) * rr, y0, cz + math.sin(a) * rr, rng.uniform(0, 6.28), rng.uniform(s0, s1))


def street_row(rng, pool, side, s0, s1, setback, gap=(0.4, 2.5), hs=(0.9, 1.5), deco=None):
    """沿護牆外排一列建築（正面朝路）。deco(e, x, y, z, yaw, w, d, h) 可加招牌、屋頂小物。"""
    s = s0
    n_ = 0
    while s < s1:
        e = pick(pool, rng)
        w, d, h = e['size']
        sy = rng.uniform(*hs)
        sc = s + w / 2
        p, t, r, a, eo = at_s(MAIN, sc, setback + d / 2, side)
        if walled(a, side):
            yaw = yaw_face(-side * r[0], -side * r[2])
            if rect_clear(p[0], p[2], w, d, yaw):
                y = ground_y(p[0], p[2], w, d) - 0.1
                put(e, p[0], y, p[2], yaw, (1.0, sy, 1.0))
                occ_add(p[0], p[2], 0.45 * min(w, d))
                if deco:
                    deco(e, p[0], y, p[2], yaw, w, d, h * sy)
                n_ += 1
        s += w + rng.uniform(*gap)
    return n_


def wall_runs(side, minlen=60.0):
    """這一側連續有護牆（不是橋、隧道、缺口）的路段：[(s0, s1)]。"""
    out = []
    cur = None
    for i in range(N):
        if walled(i, side):
            cur = [MAIN.s[i], MAIN.s[i]] if cur is None else [cur[0], MAIN.s[i]]
        elif cur is not None:
            out.append(cur)
            cur = None
    if cur is not None:
        out.append(cur)
    return [(a, b) for a, b in out if b - a >= minlen]


def water_edges(spacing, off_lo, off_hi, rng):
    """水邊（water hazard 外圍）每隔 spacing 公尺一個點。"""
    pts = []
    for hz in HAZ:
        if hz['type'] != 'water':
            continue
        poly = hz['poly']
        ccw = poly_area(poly) > 0
        for k in range(len(poly)):
            a, b = poly[k], poly[(k + 1) % len(poly)]
            ln = math.hypot(b[0] - a[0], b[1] - a[1])
            nx, nz = ((b[1] - a[1]) / ln, -(b[0] - a[0]) / ln) if ccw else (-(b[1] - a[1]) / ln, (b[0] - a[0]) / ln)
            t = rng.uniform(0, spacing)
            while t < ln:
                o = rng.uniform(off_lo, off_hi)
                pts.append((a[0] + (b[0] - a[0]) * t / ln + nx * o, a[1] + (b[1] - a[1]) * t / ln + nz * o, nx, nz))
                t += spacing
    return pts


# ---------------------------------------------------------------- 主題專屬
def theme_sakura(rng):
    generic_nature(rng, SPECIAL['sakura'])
    # 竹林：一叢一叢
    bam = [(L('bamboo_a'), 1), (L('bamboo_b'), 1.5)]
    for k in range(10):
        x, z, fd = roadside_xy(rng, 4, 4, 35)
        if not spot_ok(x, z, 6, 'road'):
            continue
        for j in range(rng.randint(6, 11)):
            e = pick(bam, rng)
            px, pz = x + rng.uniform(-7, 7), z + rng.uniform(-7, 7)
            if spot_ok(px, pz, 1.2, 'road'):
                put(e, px, gh(px, pz), pz, rng.uniform(0, 6.28), rng.uniform(0.85, 1.2))
                occ_add(px, pz, 1.2)
    # 神社（前面一座鳥居、一對石燈籠）、五重塔
    if 'shrine_a' not in USED_LANDMARKS:
        e = L('shrine_a')
        for _ in range(300):
            x, z, fd = roadside_xy(rng, 8, 14, 40)
            yaw = yaw_face(*fd)
            w, d, h = e['size']
            fx, fz = loc2w(x, z, yaw, 0, d / 2 + 9)
            if spot_ok(x, z, 8, 'road') and rect_clear(fx, fz, 8, 1.5, yaw):
                put(e, x, ground_y(x, z, w, d), z, yaw)
                occ_add(x, z, 8)
                put(L('torii_a'), fx, gh(fx, fz), fz, yaw)
                occ_add(fx, fz, 4)
                for sd in (-1, 1):
                    lx, lz = loc2w(x, z, yaw, sd * 3.2, d / 2 + 4)
                    put(L('lantern_stone_a'), lx, gh(lx, lz), lz, yaw)
                break
    landmarks_roadside(rng, ['pagoda_a'], lo=20, hi=55)
    # 石燈籠：護牆外排成列
    for side in (-1, 1):
        for s0, s1 in wall_runs(side)[:2]:
            s = s0 + 5
            while s < min(s1, s0 + 160):
                p, t, r, a, eo = at_s(MAIN, s, 1.1, side)
                place_auto(L('lantern_stone_a'), p[0], p[2], yaw_face(-side * r[0], -side * r[2]), need_clear='lite')
                s += 16
    # 町家一排（各一段直線、正面朝路）
    houses = [(L('house_a'), 1), (L('house_c'), 1), (L('house_d'), 1), (L('house_e'), 0.6), (L('house_b'), 0.4)]
    nh = 0
    for side in (1, -1):
        runs_ = wall_runs(side, 120)
        if runs_:
            s0, s1 = max(runs_, key=lambda t: t[1] - t[0])
            nh += street_row(rng, houses, side, s0 + 10, min(s1, s0 + 200), 3.0, gap=(1.5, 5.0), hs=(1, 1))
    # 千本鳥居（小）：護牆外一條參道
    tr = L('torii_small_a')
    for side in (-1, 1):
        runs_ = wall_runs(side, 80)
        if not runs_:
            continue
        s0, s1 = runs_[len(runs_) // 2]
        s = s0 + 10
        cnt = 0
        while s < s1 - 10 and cnt < 40:
            p, t, r, a, eo = at_s(MAIN, s, 6.0, side)
            yaw = yaw_face(t[0], t[2])
            if rect_clear(p[0], p[2], 3.7, 0.6, yaw):
                put(tr, p[0], gh(p[0], p[2]), p[2], yaw)
                occ_add(p[0], p[2], 0.8)
                cnt += 1
            s += 1.6
        if cnt:
            break
    # 河邊櫻花
    nriver = 0
    for x, z, nx, nz in water_edges(11, 3, 8, rng):
        e = pick([(L('sakura_a'), 2), (L('sakura_c'), 2), (L('sakura_b'), 1)], rng)
        if spot_ok(x, z, 2.5, 'road', water=True) or spot_ok(x, z, 2.5, 'inside', water=True):
            place_auto(e, x, z, rng.uniform(0, 6.28), need_clear=False)
            nriver += 1
    log(f'sakura: houses={nh} river sakura={nriver}')


def theme_beach(rng):
    generic_nature(rng, SPECIAL['beach'])
    # 碼頭：岸邊往海裡接 4 段
    def shore_points():
        pts = []
        for _ in range(4000):
            x, z = rng.uniform(minx + 30, maxx - 30), rng.uniform(minz + 30, maxz - 30)
            y = gh(x, z)
            if abs(y - WATER_Y) < 0.3 and track_margin(x, z, 40) > 14:
                gx = gh(x + 2, z) - gh(x - 2, z)
                gz = gh(x, z + 2) - gh(x, z - 2)
                ll = math.hypot(gx, gz)
                if ll > 0.05:
                    pts.append((x, z, -gx / ll, -gz / ll))
        return pts
    shore = shore_points() if SEA else [(x, z, -nx, -nz) for x, z, nx, nz in water_edges(20, 0, 0.5, rng)]
    rng.shuffle(shore)
    dk = L('dock_a')
    ndock = 0
    for x, z, dx, dz in shore:
        if ndock >= 2:
            break
        if not occ_free(x, z, 12):
            continue
        yaw = yaw_face(dx, dz)
        for k in range(5):
            px, pz = x + dx * (k * dk['size'][1] - 1.0), z + dz * (k * dk['size'][1] - 1.0)
            put(dk, px, WATER_Y + 1.0 - dk['size'][2], pz, yaw)
            if rv_at(px, pz) < 0:  # 碼頭在車開得到的海灘上：加碰撞
                col_rect(px, pz, dk['size'][0] / 2, dk['size'][1] / 2, yaw, WATER_Y - 2, WATER_Y + 1.5)
        occ_add(x + dx * 8, z + dz * 8, 10)
        ndock += 1
    # 船、浮標、海崖（水上）
    wy = lambda x, z: WATER_Y - 0.25  # noqa: E731
    scatter_pool([(L('boat_a'), 1)], 6, 'far', rng, water=True, y_fn=wy, scl=(1, 1))
    scatter_pool([(L('buoy_a'), 1)], 8, 'far', rng, water=True, y_fn=lambda x, z: WATER_Y - 1.0, scl=(1, 1))
    scatter_pool([(L('cliff_a'), 1)], 4, 'far', rng, water=True, y_fn=lambda x, z: gh(x, z) - 1.0, scl=(1.0, 1.6))
    # 高腳屋、救生員台、遮陽傘＋躺椅（沙灘上）
    # 開放的海灘多半都在車開得到的範圍裡：護牆外放不下的就放進範圍內（加碰撞）
    for nm, n_, lo, hi in (('bungalow_a', 6, 4, 30), ('lifeguard_a', 3, 6, 30), ('tent_a', 3, 2, 15)):
        got = scatter_pool([(L(nm), 1)], n_, 'road', rng, lo=lo, hi=hi, scl=(1, 1), face=True, tries=100)
        scatter_pool([(L(nm), 1)], n_ - got, 'inside', rng, lo=8, hi=30, scl=(1, 1), face=True, tries=100)
    # 沙灘上（車開得到的範圍）多撒椰子樹（樹幹有碰撞）
    a_road, a_far, a_in = areas()
    palms = [(L(n), 1) for n in ('palm_a', 'palm_b', 'palm_c', 'palm_d', 'palm_e') if L(n)]
    npalm = scatter_pool(palms, int(a_in * 7), 'inside', rng, scl=(0.85, 1.2), cluster=-0.3)
    scatter_pool([(L('plant_a'), 1), (L('plant_b'), 1), (L('rock_b'), 0.5)], int(a_in * 5), 'inside', rng)
    npar = 0
    for _ in range(2500):
        if npar >= 26:
            break
        x, z, fd = roadside_xy(rng, 3, 6, 30, zone='inside')
        inside = rv_at(x, z) < 0
        if not spot_ok(x, z, 3.0, 'inside' if inside else 'road'):
            continue
        yaw = rng.uniform(0, 6.28)
        put(pick([(L('parasol_a'), 1), (L('parasol_b'), 1)], rng), x, gh(x, z), z, yaw)
        if inside:
            col_circle(x, z, 0.3, gh(x, z) - 1, gh(x, z) + 2.6, n=6)
        for sd in (-1, 1):
            lx, lz = loc2w(x, z, yaw, sd * 1.0, 0.6)
            put(pick([(L('lounger_a'), 1), (L('lounger_b'), 1)], rng), lx, gh(lx, lz), lz, yaw)
        occ_add(x, z, 3.0)
        npar += 1
    scatter_pool([(L('lounger_a'), 1), (L('lounger_b'), 1)], 18, 'inside', rng)
    # 燈塔：layout 沒指定就放在岸邊
    if 'lighthouse_a' not in USED_LANDMARKS:
        e = L('lighthouse_a')
        for x, z, dx, dz in shore:
            if occ_free(x, z, 8) and track_margin(x, z, 40) > 20:
                yy = gh(x, z) - 0.3
                put(e, x, yy, z, rng.uniform(0, 6.28))
                occ_add(x, z, 8)
                if rv_at(x, z) < 6:
                    col_circle(x, z, 4.2, yy - 1, yy + 22)
                break
    log(f'beach: docks={ndock} parasol sets={npar} beach palms={npalm}')


def theme_snow(rng):
    generic_nature(rng, SPECIAL['snow'], far_mul=1.5)
    cab = L('cabin_a')
    n_ = 0
    for _ in range(400):
        if n_ >= 6:
            break
        x, z, fd = roadside_xy(rng, 5, 5, 28)
        yaw = yaw_face(*fd)
        if not spot_ok(x, z, 5.5, 'road'):
            continue
        w, d, h = cab['size']
        put(cab, x, ground_y(x, z, w, d), z, yaw)
        occ_add(x, z, 5.5)
        lx, lz = loc2w(x, z, yaw, w / 2 + 1.2, d / 2 + 0.8)
        put(L('lantern_a'), lx, gh(lx, lz), lz, yaw)
        if rng.random() < 0.6:
            sx_, sz_ = loc2w(x, z, yaw, -w / 2 - 1.5, d / 2 + 1.5)
            put(L('sled_a'), sx_, gh(sx_, sz_), sz_, rng.uniform(0, 6.28))
        n_ += 1
    snowmen = [(L('snowman_a'), 1), (L('snowman_b'), 1)]
    scatter_pool(snowmen, 6, 'inside', rng, scl=(1, 1.2))
    scatter_pool(snowmen, 5, 'road', rng, lo=1, hi=12, scl=(1, 1.2), face=True)
    scatter_pool([(L('sled_a'), 1)], 4, 'inside', rng, scl=(1, 1))
    scatter_pool([(L('ice_spikes_a'), 1)], 6, 'road', rng, lo=1, hi=20, scl=(0.8, 1.4))
    scatter_pool([(L('ice_spikes_a'), 1)], 2, 'inside', rng, scl=(0.7, 1.0))
    log(f'snow: cabins={n_}')


def theme_volcano(rng):
    generic_nature(rng, SPECIAL['volcano'])
    if 'volcano_a' not in USED_LANDMARKS:
        # 背景大火山：賽道範圍外、離中心最遠的那一側
        best = max(((math.cos(a), math.sin(a)) for a in [k * math.pi / 4 for k in range(8)]),
                   key=lambda d: min(math.hypot(p[0] - (cx + d[0] * (FAR + 150)), p[2] - (cz + d[1] * (FAR + 150))) for p in MAIN.S[::10]))
        put(L('volcano_a'), cx + best[0] * (FAR + 150), -12.0, cz + best[1] * (FAR + 150), rng.uniform(0, 6.28), 1.7)
    ring_far([('mountain_a', 2.0, 3.2), ('mountain_b', 2.0, 3.0)], 10, rng)
    scatter_pool([(L('rock_pillar_a'), 1)], int(areas()[1] * 0.6), 'far', rng, scl=(1.0, 2.2), sink=0.05)
    scatter_pool([(L('cliff_a'), 1)], 10, 'far', rng, scl=(1.2, 2.2), sink=0.1)
    # 熔岩池邊的熔岩石
    nl = 0
    for hz in HAZ:
        if hz['type'] != 'lava':
            continue
        poly = hz['poly']
        ccw = poly_area(poly) > 0
        for k in range(len(poly)):
            a, b = poly[k], poly[(k + 1) % len(poly)]
            ln = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            nx, nz = ((b[1] - a[1]) / ln, -(b[0] - a[0]) / ln) if ccw else (-(b[1] - a[1]) / ln, (b[0] - a[0]) / ln)
            t = rng.uniform(0, 8)
            while t < ln:
                o = rng.uniform(1.5, 6)
                x, z = a[0] + (b[0] - a[0]) * t / ln + nx * o, a[1] + (b[1] - a[1]) * t / ln + nz * o
                e = L('lava_rock_a') if rng.random() < 0.5 else L('lava_rock_b')
                if track_margin(x, z, 30) > 3 and occ_free(x, z, 2):
                    put(e, x, gh(x, z) - 0.2, z, rng.uniform(0, 6.28), rng.uniform(0.8, 1.3))
                    occ_add(x, z, 2)
                    if rv_at(x, z) < 0:
                        add_inside_col(e, x, gh(x, z), z, 1.0)
                    nl += 1
                t += rng.uniform(6, 11)
    scatter_pool([(L('lava_rock_a'), 1), (L('lava_rock_b'), 1)], 30, 'road', rng, lo=1, hi=30, sink=0.15)
    nb = along_walls(L('brazier_a'), 45, 1.4, rng)
    log(f'volcano: lava rocks={nl} braziers={nb}')


def theme_city(rng):
    signs_h = [(L(n), 1) for n in ('sign_a', 'sign_b', 'sign_c', 'sign_small_a', 'sign_small_b')]
    roof = [(L('ac_a'), 3), (L('antenna_a'), 2), (L('tv_a'), 1)]
    nsg = [0]

    def deco(e, x, y, z, yaw, w, d, h):
        # 正面（朝路那面）掛霓虹招牌、側邊直式招牌、屋頂冷氣機／天線／電視牆
        for k in range(rng.randint(1, 3)):
            sg = pick(signs_h, rng)
            sw = sg['size'][0]
            if w < sw + 1:
                continue
            lx = rng.uniform(-w / 2 + sw / 2 + 0.4, w / 2 - sw / 2 - 0.4)
            px, pz = loc2w(x, z, yaw, lx, d / 2 + 0.12)
            put(sg, px, y + rng.uniform(3.0, max(3.5, min(h - 2.5, 12.0))), pz, yaw)
            nsg[0] += 1
        if rng.random() < 0.5:
            sd = rng.choice((-1, 1))
            px, pz = loc2w(x, z, yaw, sd * (w / 2 - 0.9), d / 2 + 0.6)
            put(L('sign_d'), px, y + rng.uniform(3.5, max(4.0, min(h - 5.0, 9.0))), pz, yaw + sd * math.pi / 2)
            nsg[0] += 1
        for k in range(rng.randint(1, 3)):
            ro = pick(roof, rng)
            px, pz = loc2w(x, z, yaw, rng.uniform(-w / 3, w / 3), rng.uniform(-d / 3, d / 3))
            put(ro, px, y + h, pz, yaw + rng.choice((0, math.pi / 2, math.pi)))
    pool = [(L(n), 1) for n in ('building_a', 'building_b', 'building_c', 'building_d', 'building_e')]
    lights = [L('light_street_a'), L('light_street_b')]
    nb = 0
    nl = 0
    for side in (-1, 1):
        for s0, s1 in wall_runs(side, 30):
            # 路燈（燈臂伸到路面上）
            s = s0 + 6
            while s < s1 - 3:
                p, t, r, a, eo = at_s(MAIN, s, 0.7, side)
                e = lights[(nl // 2) % 2]
                put(e, p[0], MAIN.plane_y(a, side * eo) - 0.3, p[2], yaw_face(-side * r[0], -side * r[2]))
                occ_add(p[0], p[2], 0.6)
                nl += 1
                s += 26
            nb += street_row(rng, pool, side, s0, s1, 2.2, gap=(0.3, 1.8), hs=(0.9, 1.7), deco=deco)
    # 遠景天際線：摩天樓＋低模樓群
    a_road, a_far, a_in = areas()
    sky = [(L(n), 1) for n in ('skyscraper_a', 'skyscraper_b', 'skyscraper_c', 'skyscraper_d')]
    bg = [(L(n), 1) for n in ('bg_a', 'bg_b', 'bg_c', 'bg_d')]
    n1 = scatter_pool(sky, int(a_far * 2.2), 'far', rng, scl=(0.9, 1.5), tries=20)
    n2 = scatter_pool(bg, int(a_far * 6), 'far', rng, scl=(1.0, 2.0), tries=20)
    # 護牆外的大樓之間偶爾一棟摩天樓（第二排）
    n3 = scatter_pool(sky, 25, 'road', rng, lo=14, hi=40, scl=(0.8, 1.3), face=True, tries=60)
    scatter_pool([(L('traffic_light_a'), 1)], 8, 'road', rng, lo=0.3, hi=2, scl=(1, 1), face=True)
    scatter_pool([(L('barrier_a'), 1), (L('cone_city_a'), 2)], 20, 'road', rng, lo=0.3, hi=4, scl=(1, 1))
    log(f'city: street buildings={nb} signs={nsg[0]} lights={nl} skyline={n1}+{n2} second row={n3}')


def theme_autumn(rng):
    generic_nature(rng, SPECIAL['autumn'])


def theme_hills(rng):
    generic_nature(rng, SPECIAL['hills'], far_mul=1.4)


NATURE_TRIS = 900_000  # 自然物件（樹、石、點綴）的面數上限


def scatter_placeholder():
    """沒有物件庫的主題：沿用 v1 的程序化樹、石頭。"""
    rnd = random.Random(42)

    def scatter(count, put_, tries=20000, near=None, clear=3.0):
        placed = t = 0
        while placed < count and t < tries:
            t += 1
            if near:
                i = rnd.randrange(MAIN.n)
                p = MAIN.point(i, rnd.choice((-1, 1)) * (MAIN.eo(i) + rnd.uniform(*near)))
                x, z = p[0], p[2]
            else:
                x, z = rnd.uniform(minx + 40, maxx - 40), rnd.uniform(minz + 40, maxz - 40)
                if noise.noise(Vector((x * 0.02, z * 0.02, 5.0))) < -0.15 and rnd.random() < 0.7:
                    continue
            if not free_spot(x, z, clear):
                continue
            if put_(x, z):
                placed += 1
        return placed
    tc = TH['trees']
    m_trunk = mat('Trunk', '#8d5a3b')
    m_leaf = [mat(f'Leaf{k + 1}', c) for k, c in enumerate(tc[:3])]
    m_pine = mat('Pine', tc[3])
    m_rock = mat('Rock', '#a3a7ad')
    rounds = [variant(f'TreeRound{k}', [(cylinder(0.35, 2.6, 7), m_trunk, M((0, -0.1, 0))),
                                        (sphere(2.0, 9, 6), lm, M((0, 3.6, 0), scale=(1, 0.95, 1))),
                                        (sphere(1.4, 8, 5), lm, M((0.9, 4.6, -0.4)))]) for k, lm in enumerate(m_leaf)]
    pine = variant('TreePine', [(cylinder(0.3, 1.6, 6), m_trunk, M((0, -0.1, 0)))] +
                   [(cone(r, h, 9), m_pine, M((0, yy, 0), rot=(0, k * 0.7, 0))) for k, (r, h, yy) in enumerate(((2.4, 3.2, 1.2), (1.9, 2.8, 2.6), (1.3, 2.4, 3.9)))])
    trees = Instances('Trees')

    def tree(x, z):
        trees.put(rnd.choice(rounds) if rnd.random() < 0.6 else pine, (x, gh(x, z), z), yaw=rnd.uniform(0, 6.28), scale=rnd.uniform(0.8, 1.35))
        return True
    log('placeholder trees', scatter(380, tree), '+ near', scatter(120, tree, near=(6, 30), tries=4000))
    rock = variant('Rock', [(sphere(1.0, 7, 5, smooth=False), m_rock, None)])
    ri = Instances('Rocks')

    def rk(x, z):
        s = rnd.uniform(0.6, 2.2)
        ri.put(rock, (x, gh(x, z) + 0.2 * s, z), yaw=rnd.uniform(0, 6.28), scale=(1.3 * s, 0.8 * s, s))
        return True
    scatter(60, rk)


# 遠山的兩層配色（山腳、山腰、山頂、櫻花色塊）：近層偏綠、遠層偏藍紫
RIDGE_NEAR = ((0.08, 0.38, 0.24), (0.16, 0.52, 0.27), (0.36, 0.67, 0.32), (0.93, 0.50, 0.68))
RIDGE_BACK = ((0.34, 0.35, 0.63), (0.39, 0.40, 0.69), (0.48, 0.49, 0.77), (0.60, 0.45, 0.73))
# 主題 → 前後兩層：(名稱, 配色, 山腳的沙灘色, 幾座, 離外圍多遠, 三種山形的寬深高)。
# 櫻花是連綿的山；海灘是一座座海島，前層留空隙看得到海平線，後層淡藍綠
RIDGES = {
    # 楓紅峽谷：前層紅橘的楓山，後層帶藍紫
    'autumn': (('near', ((0.40, 0.17, 0.12), (0.66, 0.27, 0.13), (0.86, 0.45, 0.17), (0.93, 0.63, 0.20)), None, 10, 230,
                ((1020, 700, 205), (1040, 740, 190), (1080, 700, 175))),
               ('back', ((0.40, 0.33, 0.55), (0.49, 0.39, 0.61), (0.63, 0.49, 0.67), (0.70, 0.45, 0.55)), None, 11, 730,
                ((1620, 1180, 335), (1560, 1200, 360), (1700, 1160, 305)))),
    'sakura': (('near', RIDGE_NEAR, None, 10, 230, ((1020, 700, 205), (1020, 740, 205), (1080, 700, 185))),
               ('back', RIDGE_BACK, None, 11, 730, ((1620, 1180, 335), (1560, 1200, 360), (1700, 1160, 305)))),
    'beach': (('near', ((0.05, 0.36, 0.25), (0.09, 0.48, 0.25), (0.30, 0.65, 0.24), (0.46, 0.72, 0.26)), (0.93, 0.82, 0.57), 7, 200,
               ((760, 520, 150), (680, 500, 128), (820, 520, 138))),
              ('back', ((0.30, 0.62, 0.72), (0.36, 0.68, 0.76), (0.50, 0.78, 0.80), (0.44, 0.75, 0.72)), None, 9, 700,
               ((1420, 960, 300), (1280, 960, 262), (1500, 940, 325)))),
}


def split_foot(vs, cs, fs, us, g, sand):
    """沿 g(u, w)＝0 這條平滑的線把山腳切成沙灘（g<0）與草地兩塊，交界兩側各用各的顏色，不會漸層糊掉。
    切點都落在原本的三角形面上，山的形狀不變；線在一格裡再細分，看起來才圓。回傳 (頂點, 面, 每個面角的顏色)。"""
    vs, out, cols, cut, SUB = list(vs), [], [], {}, 3
    mix = lambda A, wt: tuple(sum(a[k] * w for a, w in zip(A, wt)) for k in range(len(A[0])))  # noqa: E731
    gv = [g(*p) for p in us]

    def add(idx, col):
        out.append(tuple(idx))
        cols.append(col)

    def crossing(a, b):
        """交界線跟格線 a-b 的交點（相鄰兩格共用同一點）：(頂點編號, u, w)"""
        k = (min(a, b), max(a, b))
        if k not in cut:
            a, b = k
            lo, hi = 0.0, 1.0
            for _ in range(20):
                t = (lo + hi) / 2
                q = mix((us[a], us[b]), (1 - t, t))
                lo, hi = (t, hi) if (g(*q) < 0) == (gv[a] < 0) else (lo, t)
            t = max(0.03, min(0.97, lo))
            vs.append(mix((vs[a], vs[b]), (1 - t, t)))
            cut[k] = (len(vs) - 1, *mix((us[a], us[b]), (1 - t, t)))
        return cut[k]
    for f in fs:
        if len({gv[i] < 0 for i in f}) == 1:
            add(f, [sand[i] if gv[i] < 0 else cs[i] for i in f])
            continue
        for tri in ((f[0], f[1], f[2]), (f[0], f[2], f[3])):
            low = [i for i in tri if gv[i] < 0]
            if len(low) in (0, 3):
                add(tri, [sand[i] if low else cs[i] for i in tri])
                continue
            one = low[0] if len(low) == 1 else next(i for i in tri if gv[i] >= 0)  # 自己在一側的那個角
            j = tri.index(one)
            b, c = tri[(j + 1) % 3], tri[(j + 2) % 3]
            P, Q = crossing(one, b), crossing(one, c)
            (x0, z0), (x1, z1), (x2, z2) = us[one], us[b], us[c]
            det = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)

            def bary(u, w):
                r = ((z1 - z2) * (u - x2) + (x2 - x1) * (w - z2)) / det
                q = ((z2 - z0) * (u - x2) + (x0 - x2) * (w - z2)) / det
                return r, q, 1 - r - q
            line = [(P[0], bary(*P[1:]))]
            for k in range(1, SUB):  # 弦上的點沿梯度推回真正的線上，不推出三角形
                u, w = mix((P[1:], Q[1:]), (1 - k / SUB, k / SUB))
                for _ in range(4):
                    e = 1e-3
                    gu, gw = (g(u + e, w) - g(u - e, w)) / (2 * e), (g(u, w + e) - g(u, w - e)) / (2 * e)
                    d = g(u, w) / max(1e-6, gu * gu + gw * gw)
                    u2, w2 = u - d * gu, w - d * gw
                    if min(bary(u2, w2)) < 0.03:
                        break
                    u, w = u2, w2
                wt = bary(u, w)
                vs.append(mix((vs[one], vs[b], vs[c]), wt))
                line.append((len(vs) - 1, wt))
            line.append((Q[0], bary(*Q[1:])))
            T = (one, b, c)
            grass_c = [mix([cs[i] for i in T], wt) for _, wt in line]
            sand_c = [mix([sand[i] for i in T], wt) for _, wt in line]
            solo, rest = (sand, grass_c) if gv[one] < 0 else (cs, sand_c)
            mine, far = (sand_c, cs) if gv[one] < 0 else (grass_c, sand)
            n = len(line) - 1
            for k in range(n):
                add((one, line[k][0], line[k + 1][0]), [solo[one], mine[k], mine[k + 1]])
            h = n // 2 + 1
            for k in range(n):  # 另一側的四邊形：前半接 b、後半接 c
                e = b if k < h else c
                add((line[k][0], e, line[k + 1][0]), [rest[k], far[e], rest[k + 1]])
            add((line[h][0], b, c), [rest[h], far[b], far[c]])
    return vs, out, cols


def ridge_mesh(name, seed, W, D, H_, cols, nx=44, nz=22, foot=None):
    """一座寬厚圓潤的山：主峰加幾個矮的圓丘，用平滑的最大值融成一體；cols＝(山腳, 山腰, 山頂, 色塊)，
    foot＝海面上一圈沙灘的顏色。
    主峰在半高處的寬度，長邊與短邊都要有山高的 1.5 倍以上（測試會照 GLB 量）。"""
    rnd = random.Random(seed)
    off = rnd.uniform(0, 900)
    fl = rnd.choice((-1, 1))
    jit = lambda v, r: v + rnd.uniform(-r, r)  # noqa: E731
    domes = [(fl * jit(c, 0.03), jit(w0, 0.05), jit(a, 0.04) if a < 1 else 1.0, su, sw) for c, w0, a, su, sw in (  # 圓丘：位置、高度、半徑
        (-0.12, 0.0, 1.0, 0.56, 0.98), (-0.64, 0.10, 0.68, 0.35, 0.84), (0.44, -0.08, 0.80, 0.40, 0.90), (0.76, 0.12, 0.54, 0.23, 0.74))]

    def dome(u, w):  # u、w：-1～1；只有圓丘、沒有細碎起伏
        s = 0.0
        for c, w0, a, su, sw in domes:
            q = 1 - ((u - c) / su) ** 2 - ((w - w0) / sw) ** 2
            if q > 0:
                s += (a * q ** 1.6) ** 6
        return s ** (1 / 6)

    def h(u, w):
        y = dome(u, w)
        fold = noise.noise(Vector((u * 5.5, w * 3.2, off)))            # 緩的山坳
        lump = noise.noise(Vector((u * 13, w * 8, off + 7)))           # 樹林一團一團的起伏
        return max(0.0, y * (1 + 0.10 * fold + 0.05 * lump))
    lo, mid, top, pink = cols
    vs, cs, us, sand = [], [], [], []
    for a in range(nx + 1):
        for b in range(nz + 1):
            u, w = -1 + 2 * a / nx, -1 + 2 * b / nz
            y = h(u, w)
            e = 0.05
            lap = (h(u + e, w) + h(u - e, w) + h(u, w + e) + h(u, w - e)) / 4 - y  # 谷（正）暗、稜（負）亮
            vs.append((u * W / 2, y * H_, w * D / 2))
            t = max(0.0, min(1.0, y))
            c = lerp3(lo, mid, t / 0.45) if t < 0.45 else lerp3(mid, top, (t - 0.45) / 0.55)
            k = noise.noise(Vector((u * 7, w * 5, off + 31)))
            if k > 0.17 and 0.04 < t < 0.85:
                c = lerp3(c, pink, min(0.8, (k - 0.17) * 6))
            f = max(0.78, min(1.12, 1.0 - lap * 6))
            us.append((u, w))
            sand.append(tuple(min(1.0, q * f) for q in foot or c))
            cs.append(tuple(min(1.0, q * f) for q in c))
    fs = []
    for a in range(nx):
        for b in range(nz):
            p = a * (nz + 1) + b
            q = (p, p + 1, p + nz + 2, p + nz + 1)
            if any(vs[i][1] > 0 for i in q):  # 平貼在底面的格子看不到，不留
                fs.append(q)
    keep = sorted({i for q in fs for i in q})
    at_ = {i: k for k, i in enumerate(keep)}
    vs, cs, fs = [vs[i] for i in keep], [cs[i] for i in keep], [tuple(at_[i] for i in q) for q in fs]
    if foot:  # 沙灘頂端高 15～31 公尺，沿著山腳緩緩起伏成圓弧（山腳在 y -12，海面在 -0.6）
        def shore(u, w):
            return dome(u, w) - (23 + max(-8, min(8, 18 * noise.noise(Vector((u * 6, w * 4, off + 53)))))) / H_
        vs, fs, corner = split_foot(vs, cs, fs, [us[i] for i in keep], shore, [sand[i] for i in keep])
    me = bpy.data.meshes.new(name)
    me.from_pydata([B(p) for p in vs], [], fs)
    m = bpy.data.materials.get('MountainForest') or mat('MountainForest', '#ffffff', rough=1.0)
    me.materials.append(m)
    me.polygons.foreach_set('use_smooth', [True] * len(fs))
    at = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER' if foot else 'POINT')
    for k, c in enumerate([c for f in corner for c in f] if foot else cs):
        at.data[k].color_srgb = (*c, 1.0)
    me.color_attributes.active_color = at
    me.update()
    return me


def mountains_ridge():
    """遠山：前後兩層各三種山形，前層矮、偏綠，後層高、偏藍，從前層的鞍部露出來（RIDGES 照主題調）。
    吃多少霧由 js/themes.js 的 mountainFog 決定。"""
    rnd = random.Random(77)
    for tag, cols, foot, count, r0, dims in RIDGES[THEME]:
        kinds = [ridge_mesh(f'Mountain_{tag}_{c}', 40 + k + (10 if tag == 'back' else 0), *dim, cols, foot=foot) for k, (c, dim) in enumerate(zip('abc', dims))]
        ins = [Instances(f'Mountains_{tag}_{c}') for c in 'abc']
        for k in range(count):
            a = 2 * math.pi * (k + (0.5 if tag == 'back' else 0.0)) / count + rnd.uniform(-0.06, 0.06)
            rr = FAR + r0 + rnd.uniform(-30, 30)
            s = rnd.uniform(0.92, 1.1)
            yaw = math.pi / 2 - a + rnd.uniform(-0.15, 0.15) + (math.pi if rnd.random() < 0.5 else 0)
            ins[k % 3].put(kinds[k % 3], (cx + math.cos(a) * rr, -12, cz + math.sin(a) * rr), yaw=yaw, scale=(s, s * rnd.uniform(0.9, 1.05), s))


# ---------------------------------------------------------------- 路邊的精細佈置（layout 的 dressing）
def dressing():
    """dressing.items：{kind, s, side, off, yaw, scale}。s＝沿線公尺（負的在起點線前），side＝-1 左／1 右，
    off＝離護牆外緣幾公尺（到物件中心），yaw＝正面朝路再轉幾度；或直接給 x、z、y（河中島這類不靠路邊的）。
    dressing.clear：[[x, z, 半徑]]，這些圓裡不撒樹（留出看地標的視線）。"""
    n_ = 0
    for x, z, r in DRESS.get('clear', []):  # 看地標的視線：不要長樹
        occ_add(x, z, r)
    for it in DRESS.get('items', []):
        e = L(it['kind'])
        if e is None:
            log(f'  !! dressing 找不到物件 {it["kind"]}')
            continue
        sc = it.get('scale', 1.0)
        w, d, h = (v * sc for v in e['size'])
        if 'x' in it:
            x, z, yaw = it['x'], it['z'], math.radians(it.get('yaw', 0))
            y = it.get('y')
            r = 0.5 * max(w, d)
        else:
            side = it['side']
            p, t, rr, a, eo = at_s(MAIN, it['s'] % MAIN.length, 0.7 + it['off'], side)
            x, z = p[0], p[2]
            yaw = yaw_face(-side * rr[0], -side * rr[2]) + math.radians(it.get('yaw', 0))
            y = None
            r = max(0.5, 0.5 * min(w, d)) if e['cat'] != 'tree' else fp_r(e, sc)
            if track_margin(x, z, 30) < -0.15 or hz_margin(x, z) < 0.3:
                log(f'  !! dressing {it["kind"]} s={it["s"]} 壓到路或水（{track_margin(x, z, 30):.1f}, {hz_margin(x, z):.1f}）')
                continue
        if y is None:
            y = ground_y(x, z, w, d) if e['cat'] in ('building', 'landmark') or it['kind'] == 'stand_a' else gh(x, z) - 0.03
        put(e, x, y, z, yaw, sc)
        if 'x' not in it and e['cat'] != 'tree' and w > 2 * d:  # 長條的東西沿長邊登記，樹才不會長在上面
            for q in (-0.4, -0.2, 0.0, 0.2, 0.4):
                ox, oz = loc2w(x, z, yaw, q * w, 0)
                occ_add(ox, oz, r)
        else:
            occ_add(x, z, r)
        if rv_at(x, z) < 0 and 'x' not in it and not behind_wall(x, z):
            add_inside_col(e, x, y, z, sc, yaw)
        n_ += 1
    for sec in [q for q in BANNERS if q['tex']] if L('wallpost_a') else []:  # 護牆柱：每一輪字樣一根，跟接縫對齊
        num = {side: round(sec['arc'][side][-1] if 'arc' in sec else (sec['i1'] - sec['i0']) * MAIN.step / sec['len']) for side in (-1, 1)}
        for k in range(max(num.values())):
            for side in (-1, 1):
                if k >= num[side]:
                    continue
                p, t, rr, a, eo = at_s(MAIN, banner_s(sec, side, k), 0.36, side)
                if walled(a, side) and ('arc' not in sec or MAIN.wall(a, side) == 'wall'):  # 低護欄上不立柱子
                    put(L('wallpost_a'), p[0], MAIN.plane_y(a, side * eo) + wall_lift(side, MAIN.s[a]), p[2], yaw_face(-side * rr[0], -side * rr[2]))
    for x, y, z, dx, dz, rx, rz, up in FLARE_ENDS if FENCE_LOOK else []:  # 護牆末端的收邊柱：蓋住牆頭跟木圍欄的接縫
        put(L('wallpost_a'), x + dx * 0.25 + rx * 0.35, y + up, z + dz * 0.25 + rz * 0.35, yaw_face(dx, dz))
    log(f'dressing: {n_} items')


# 只是點綴、又沒有碰撞的東西可以讓位給 dressing.rows；這些賽道設施不讓
CUT_KEEP = ('grandstand_a', 'grandstand_b', 'pits_garage_a', 'gate_start_a', 'arch_start_a', 'arch_a', 'flag_checker_a', 'arrow_sign_a', 'boost_arrow_a',
            'tire_wall_a', 'wallpost_a')


def dressing_cut():
    """dressing.cut：[{side, from, to, off}]，這段路護牆外 off 公尺內、主題自動撒的東西清掉，讓位給 rows。
    只清車開不到（沒有碰撞）的，_col.json 不會變。"""
    cuts, n_ = DRESS.get('cut', []), 0
    for k in range(len(PLACED) - 1, -1, -1) if cuts else []:
        e, x, y, z, yaw, sc = PLACED[k]
        if e['name'] in CUT_KEEP or rv_at(x, z) < 0:
            continue
        pr = MAIN.project(x, z, 3, False)
        if not pr:
            continue
        d, o, a, u, bi = pr
        s, side, off = MAIN.s[a] + u * MAIN.step, 1 if o >= 0 else -1, d - MAIN.eo(bi) - 0.7
        if any(c['side'] == side and off < c['off'] and (s - c['from']) % MAIN.length <= c['to'] - c['from'] for c in cuts):
            bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
            PSTAT[e['key']] -= 1
            del PLACED[k], PLACED_OB[k]
            n_ += 1
    if cuts:
        log(f'dressing cut: {n_} items')


def dressing_late():
    """dressing.late：[{kind, x, z, y, yaw, scale, clear}]，最後才擺、不登記占位也沒有碰撞（車到不了的大地標；車開得到的加 solid 照外形圍碰撞），沒寫 y 就貼地（lift＝再墊高幾公尺，木屋的石台會露出來），yaw＝正面朝 +Z 起轉幾度。
    clear：這個半徑裡主題自動撒的、沒有碰撞的東西先清掉。房屋照底面裡最高的地面放（底下的石台、柱子往下伸進坡裡）。"""
    n_, bad = 0, []
    for it in DRESS.get('late', []):
        x, z, e = it['x'], it['z'], L(it['kind'])
        if rv_at(x, z) < 0 and gh(x, z) > WATER_Y - 0.4 and not over_creek(x, z):  # 水面上可以：車一碰水就被送回路上
            bad.append(f'{it["kind"]}（{x:.0f}, {z:.0f}）在車開得到的地方')
            continue
        for k in range(len(PLACED) - 1, -1, -1) if 'clear' in it else []:
            o = PLACED[k]
            if math.hypot(o[1] - x, o[3] - z) < it['clear'] and o[0]['key'].startswith((THEME + ':', 'common:')) and o[0]['name'] not in CUT_KEEP and rv_at(o[1], o[3]) >= 0:
                bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
                PSTAT[o[0]['key']] -= 1
                del PLACED[k], PLACED_OB[k]
                n_ += 1
        y = it.get('y')
        if y is None and e['cat'] == 'building':
            yaw = math.radians(it.get('yaw', 0))
            k = it.get('scale', 1.0)
            ys = [gh(*loc2w(x, z, yaw, a * 0.45 * k * e['size'][0], b * 0.4 * k * e['size'][1])) for a in (-1, 0, 1) for b in (-1, 0, 1)]
            y = max(ys) - 0.35 if e['name'].startswith('cabin') else sum(ys) / 9
            if y - min(ys) > 2.3 * k:  # 石台、柱子往下伸 2.5 公尺以上（跟著放大）
                bad.append(f'{it["kind"]}（{x}, {z}）坡太陡：高低差 {max(ys) - min(ys):.1f}')
        elif y is None:
            y = gh(x, z) if 'clear' not in it else min(gh(x + a, z + b) for a, b in ((0, 0), (0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4))) - 0.2
        put(e, x, y + it.get('lift', 0.0), z, math.radians(it.get('yaw', 0)), it.get('scale', 1.0))
        if 'solid' in it:
            col_solid(e, x, y + it.get('lift', 0.0), z, math.radians(it.get('yaw', 0)), it.get('scale', 1.0), it['solid'])
    if bad:  # 一次列完，不要改一個跑一次
        raise SystemExit('dressing.late：' + '；'.join(bad))
    if n_:
        log(f'dressing late: cleared {n_} items')


LOW_GREEN = ('azalea_a', 'azalea_b', 'hedge_a', 'planter_a', 'bloom_a', 'bloom_b')
THIN = ('nobori_a', 'nobori_b', 'nobori_c', 'nobori_d', 'chochin_a', 'lantern_stone_a', 'bunting_a')


def row_spot(e, x, z, yaw, w, d, open_=False):
    """排列佈置的這個位置能不能放：整個底面都在車開不到的地方（open_ 的矮東西除外）、不壓到路和水、不跟已經擺好的東西重疊。"""
    for a, b in ((0, 0), (-1, -1), (1, -1), (1, 1), (-1, 1)):
        px, pz = loc2w(x, z, yaw, a * w / 2, b * d / 2)
        if track_margin(px, pz, 30) < -0.15 or hz_margin(px, pz) < 0.3 or in_pit(px, pz):
            return False
        if not open_ and rv_at(px, pz) < 0.5 and not behind_wall(px, pz):
            return False
    hs = [gh(x + a, z + b) for a, b in ((-2, 0), (2, 0), (0, -2), (0, 2))]
    if max(hs) - min(hs) > 2.4:  # 陡坡（橋頭的土堤）上會半埋半浮
        return False
    for e2, x2, y2, z2, yaw2, s2 in PLACED:
        s2 = s2 if not hasattr(s2, '__len__') else s2[0]
        if (x2 - x) ** 2 + (z2 - z) ** 2 > 24 ** 2 or e2['name'] == 'wallpost_a':
            continue
        if (e['name'] in LOW_GREEN and e2['name'] in THIN) or (e2['name'] in LOW_GREEN and e['name'] in THIN):
            continue  # 旗桿、燈柱從花叢裡伸出來
        w2, d2 = (0.9, 0.9) if e2['cat'] == 'tree' else (e2['size'][0] * s2, e2['size'][1] * s2)  # 樹只算樹幹，樹冠可以蓋過去
        w1, d1 = (0.9, 0.9) if e['cat'] == 'tree' else (w, d)
        if e['cat'] == 'tree' and e2['cat'] == 'tree' and (x2 - x) ** 2 + (z2 - z) ** 2 < 25:
            return False
        for (ax, az, ay, aw, ad), (bx, bz, by, bw, bd) in (((x, z, yaw, w1, d1), (x2, z2, yaw2, w2, d2)), ((x2, z2, yaw2, w2, d2), (x, z, yaw, w1, d1))):
            for q in (-1, -0.5, 0, 0.5, 1):
                for v in (-1, 0, 1):
                    px, pz = loc2w(bx, bz, by, q * bw / 2, v * bd / 2)
                    c, s = math.cos(ay), math.sin(ay)
                    lx, lz = (px - ax) * c - (pz - az) * s, (px - ax) * s + (pz - az) * c
                    if abs(lx) < aw / 2 and abs(lz) < ad / 2:
                        return False
    return True


def drive_y(x, z):
    """車開得到的地面實際多高：開放路肩的沙面蓋在地形網格上面，比 gh() 高半公尺左右。"""
    import numpy as np
    if 'np' not in _drive:
        _drive['np'] = np.array(COL_T, float).reshape(-1, 3, 3)
    t = _drive.get('near', _drive['np'])
    t = t[(t[:, :, 0].min(1) <= x) & (t[:, :, 0].max(1) >= x) & (t[:, :, 2].min(1) <= z) & (t[:, :, 2].max(1) >= z)]
    a, b, c = t[:, 0], t[:, 1], t[:, 2]
    d = (b[:, 2] - c[:, 2]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 2] - c[:, 2])
    ok = np.abs(d) > 1e-9
    a, b, c, d = a[ok], b[ok], c[ok], d[ok]
    u = ((b[:, 2] - c[:, 2]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (z - c[:, 2])) / d
    v = ((c[:, 2] - a[:, 2]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (z - c[:, 2])) / d
    hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
    return float((u * a[:, 1] + v * b[:, 1] + (1 - u - v) * c[:, 1])[hit].max()) if hit.any() else gh(x, z)


_drive = {}


def over_pit(x, z):
    """照 drive_y() 擺會不會浮在缺口的深谷上面。深谷比缺口前後各多挖 PIT_BACK，in_pit() 只認缺口那幾格；
    海邊的賽道在這裡又有海平面那層碰撞，drive_y() 會拿到海平面、不是谷底。"""
    y = drive_y(x, z)
    return pit(x, z, y) < y - 1.0


def slope_fit(x, z, yaw, w, d):
    """開放草坡上這個底面貼地的平面：(中心高度, 平面的 x 斜率, z 斜率, 底面九個點離平面最多差多少)。"""
    P = [loc2w(x, z, yaw, a * w * 0.45, b * d * 0.45) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    Y = [drive_y(*p) for p in P]
    import numpy as np
    A = np.array([[p[0] - x, p[1] - z, 1.0] for p in P])
    (gx, gz, y), *_ = np.linalg.lstsq(A, np.array(Y), rcond=None)
    return float(y), float(gx), float(gz), float(np.abs(A @ (gx, gz, y) - Y).max())


def put_slope(e, x, y, z, yaw, sc, gx, gz):
    """順著坡面擺（底面整個貼地，不會一頭懸空、一頭埋進去）。"""
    up = Vector((-gx, 1.0, -gz)).normalized()
    fwd = Vector((math.sin(yaw), 0, math.cos(yaw)))
    za = (fwd - up * fwd.dot(up)).normalized()
    ob = put_basis(e, (x, y, z), up.cross(za), up, za, sc)
    PLACED.append((e, x, y, z, yaw, sc))
    PLACED_OB.append(ob)


def dressing_ground():
    """dressing.ground：[[x, z]]，把最靠近這一點的樹抬到樹根那裡的地面上。
    撒樹時的 ground_y() 取整個樹冠範圍裡最低的地面，長在陡坡上的會整棵沉進坡裡、只露出樹冠。
    只改看得到的高度：位置、大小、轉向與碰撞都不動。"""
    for x, z in DRESS.get('ground', []):
        k = min(range(len(PLACED)), key=lambda q: (PLACED[q][0]['cat'] != 'tree', math.hypot(PLACED[q][1] - x, PLACED[q][3] - z)))
        e, px, y, pz, yaw, sc = PLACED[k]
        if e['cat'] != 'tree' or math.hypot(px - x, pz - z) > 1.0:
            raise SystemExit(f'dressing.ground：({x}, {z}) 這裡沒有樹')
        y1 = min(seen_y(px + 0.35 * qx, pz + 0.35 * qz) for qx, qz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))) - 0.05  # 樹根下坡那一側也要貼地
        PLACED_OB[k].matrix_basis = C_ @ M((0, y1 - y, 0)) @ C_.inverted() @ PLACED_OB[k].matrix_basis
        PLACED[k] = (e, px, y1, pz, yaw, sc)
        log(f'  dressing ground: {e["name"]} ({px:.1f}, {pz:.1f}) {y:.2f} -> {y1:.2f}')


def dressing_rows():
    """dressing.rows：一整排的佈置，等其他東西都擺好才排，所以不會動到原本的樹與碰撞。
    {side, from, to, step, off, kind: [輪流放], yaw, scale, on}。on＝"wall" 站在護牆頂（橋上用）、
    "open" 擺在開放路肩上（車開得到、沒有碰撞，只准 0.9 公尺以下的矮東西）、
    "fence" 放到開放路肩外面、車開不到的地方、"sea" 浮在離路 off～off＋14 公尺的水面上（lift＝物件底部離水面多高）。
    "edge" 擺在路肩最外緣（外面是陡坡、"open" 放不下的路段；off 給負的，車開得到、沒有碰撞，一樣只准矮東西）。
    slope: true（只給 "open"）＝整個底面順著坡擺，坡面起伏超過 8 公分的位置跳過；wide：只放大長寬不變高。
    "span"（串旗）橫跨在路上，桿子立在兩側護牆外 1.6 公尺，照那裡的路寬拉寬；沒有碰撞，繩子要高過車子。
    "wall" 的 lift＝底部離路面多高（預設 1.0，欄杆上用小一點）。位置被占了就前後挪，挪不出來就空著。
    "open" 排到缺口深谷上面的（會浮在半空）直接空著、不挪，別的佈置才不會跟著變。"""
    n_, miss, rough, hollow = 0, [], [], []
    for row in DRESS.get('rows', []):
        side, k = row['side'], 0
        s = row['from']
        while s <= row['to']:
            e = L(row['kind'][k % len(row['kind'])])
            sc = row.get('scale', 1.0)
            w, d, h = (v * sc for v in e['size'])
            wide = row.get('wide', 1.0)  # 只放大長寬、不變高（矮花叢連成帶狀、石頭放大）
            w, d = w * wide, d * wide
            if row.get('on') == 'open' and h > 0.9:
                raise SystemExit(f'dressing.rows：{e["name"]} 高 {h:.2f}，放在車開得到的地方要 0.9 公尺以下')
            done = False
            for ds in (0, 1.5, -1.5, 3, -3, 4.5, -4.5):
                offs = [6 + 2 * q for q in range(26)] if row.get('on') == 'fence' else [row['off'] + 2 * q for q in range(8)] if row.get('on') == 'sea' else [row['off']]
                if row.get('on') == 'span':
                    p, t, rr, a, eo = at_s(MAIN, s % MAIN.length, 0.0, 1)
                    q = MAIN.pos_at_s(s % MAIN.length)
                    put(e, q[0], min(gh(*(q[k] + v * rr[k] * (eo + 1.6) for k in (0, 2))) for v in (-1, 1)) - 0.05, q[2], yaw_face(-t[0], -t[2]), (2 * (eo + 1.6) / 20.0, 1.0, 1.0))
                    done = True
                    break
                for off in offs:
                    p, t, rr, a, eo = at_s(MAIN, (s + ds) % MAIN.length, 0.7 + off, side)
                    yaw = yaw_face(-side * rr[0], -side * rr[2]) + math.radians(row.get('yaw', 0))
                    if row.get('on') == 'wall':
                        put(e, p[0], MAIN.plane_y(a, side * eo) + row.get('lift', 1.0), p[2], yaw, sc)
                    elif row.get('on') == 'edge':
                        if h > 0.9:
                            raise SystemExit(f'dressing.rows：{e["name"]} 高 {h:.2f}，放在車開得到的地方要 0.9 公尺以下')
                        r = 0.5 * max(w, d)
                        if any((o[1] - p[0]) ** 2 + (o[3] - p[2]) ** 2 < (r + 0.5 * (0.9 if o[0]['cat'] == 'tree' else max(o[0]['size'][:2]))) ** 2 for o in PLACED):
                            continue
                        put(e, p[0], drive_y(p[0], p[2]) - 0.03, p[2], yaw, sc)
                    elif row.get('on') == 'sea':
                        r = 0.5 * math.hypot(w, d)
                        if any(gh(p[0] + r * qx, p[2] + r * qz) > WATER_Y - 0.4 for qx, qz in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))) \
                                or track_margin(p[0], p[2], 30) < r + 1.0 or any((o[1] - p[0]) ** 2 + (o[3] - p[2]) ** 2 < (r + 0.5 * max(o[0]['size'][:2])) ** 2 for o in PLACED):
                            continue
                        put(e, p[0], WATER_Y + row.get('lift', -0.25), p[2], yaw, sc)
                    elif row_spot(e, p[0], p[2], yaw, w, d, row.get('on') == 'open'):
                        if row.get('on') == 'open' and over_pit(p[0], p[2]):
                            hollow.append(f'{e["name"]}@{s:.0f}{"L" if side < 0 else "R"}')
                            done = True
                            break
                        if row.get('slope'):
                            y, gx, gz, gap = slope_fit(p[0], p[2], yaw, w, d)
                            if gap > 0.08:  # 坡面起伏太大，貼不平
                                rough.append(f'{s:.0f}+{off:.0f}')
                                continue
                            put_slope(e, p[0], y - 0.03, p[2], yaw, (sc * wide, sc, sc * wide), gx, gz)
                            done = True
                            break
                        big = e['cat'] in ('building', 'landmark') or e['name'].startswith(('stand_a', 'cottage_'))
                        gy = drive_y(p[0], p[2]) if row.get('on') == 'open' else gh(p[0], p[2])
                        put(e, p[0], ground_y(p[0], p[2], w, d) if big else gy - 0.03, p[2], yaw, sc)
                    else:
                        continue
                    done = True
                    break
                if done:
                    break
            if done:
                n_ += 1
            else:
                miss.append(f'{e["name"]}@{s:.0f}{"L" if side < 0 else "R"}')
            k += 1
            s += row['step']
    if hollow:
        log(f'dressing rows: over the pit, left empty {len(hollow)}: {" ".join(hollow)}')
    if DRESS.get('rows'):
        log(f'dressing rows: {n_ - len(hollow)} items, no room for {len(miss)}: {" ".join(miss)}; slope too rough: {len(rough)} {" ".join(rough[:40])}')


def dressing_bands():
    """dressing.bands：沿路連成帶狀的花草、落葉、石頭，一件 5 公尺長，照那一側實際的弧長一件接一件排，沒有碰撞。
    {side, from, to, at, off, gap, kind: [輪流放，''＝留空檔], small: [讓位時改放的], skip: [沿線幾公尺的那一件不放], full: [[起, 迄]…不留空檔的路段], loose, water}。at＝
    "shoulder" 護牆、護欄內側的路肩上（off＝離牆面幾公尺；車開得到，只准 0.9 公尺以下的矮東西，順著坡擺）、
    "open" 開放路肩上（off＝離路肩外緣幾公尺，其他同 shoulder）、
    "behind" 護牆、護欄外側（off＝離牆幾公尺；牆外的地比路面低時墊高，從車上看得到牆頂以上那一截；轉彎箭頭牌前面改放 small）、
    "fence" 低護欄外側的木柵（off＝離護欄幾公尺，順著路的坡度，木樁插不到地的地方空著）、
    cut：第幾條捷徑，from、to、off 改從那條捷徑算。vary：behind 的高低與間距打散多少（0～1）。
    "shore" 溪邊的水線上（找水面邊緣，沒有水的路段跳過；water＝往水面外退幾公尺）、"stream" 水面上的水花（只放在水面範圍裡）。"""
    import numpy as np
    n_, miss, boxes = {}, [], []
    for b in DRESS.get('bands', []):
        side, k, s, low = b['side'], 0, b['from'], b['at'] not in ('behind', 'stream', 'fence')
        st = SCS[b['cut']] if 'cut' in b else MAIN                          # cut：第幾條捷徑（from、to 從捷徑起點算）
        rnd = random.Random(int(b['from']) * 31 + side)
        before = sum(n_.values())
        if b['to'] > st.length:
            raise SystemExit(f'dressing.bands：{b["from"]}～{b["to"]} 超過這條路的長度 {st.length:.0f} 公尺')
        while s < b['to']:
            def spot(lat):
                p, t, rr, a, eo = at_s(st, s % st.length, lat, side)
                return p, t, rr, a, eo
            lat = {'shoulder': -b.get('off', 0.0), 'fence': 0.7 + b.get('off', 0.0), 'behind': 0.7 + b.get('off', 0.0)}.get(b['at'], b.get('off', 0.0))
            if b['at'] in ('shore', 'stream'):
                lat = next((v for v in np.arange(1.0, 34.0, 0.25) if wet(*spot(v)[0][::2])), None)
                if lat is None:
                    s += 5
                    continue
                lat += -b['water'] if low else b['water']
            lat += rnd.uniform(-0.3, 0.3) * b.get('loose', 0)
            p, t, rr, a, eo = spot(lat)
            q = at_s(st, min(s + 1, st.length) if st is not MAIN else (s + 1) % st.length, lat, side)[0]
            stretch = max(0.35, math.hypot(q[0] - p[0], q[2] - p[2]))      # 沿線 1 公尺在這個距離實際多長
            kind = b['kind'][k % len(b['kind'])]
            if not kind and any(u <= s <= v for u, v in b.get('full', [])):
                kind = b['kind'][(k + 1) % len(b['kind'])]
            e = L(kind or max(b['kind']))                                  # ''＝這一段空著
            loose = b.get('loose', 0)
            wide = b.get('wide', 1.0) * (rnd.uniform(1 - 0.22 * loose, 1 + 0.12 * loose) if loose else rnd.uniform(0.94, 1.06) if low else 1.0)
            half, deep = 2.5 * wide, 0.5 * e['size'][1]
            yaw = yaw_face(-side * rr[0], -side * rr[2]) + (math.pi if rnd.random() < 0.5 and low else 0) + rnd.uniform(-0.2, 0.2) * loose
            s0, s = s, s + (5.0 * wide + b.get('gap', 1.0)) / stretch
            k += 1
            if not kind or any(abs(s0 - v) < 3 for v in b.get('skip', [])):
                continue
            if b['at'] == 'stream':
                if all(wet(*loc2w(p[0], p[2], yaw, u * wide, v * wide)) for u in (-3.6, 3.6) for v in (-1.7, 0, 1.7)):
                    put(e, p[0], HAZ[0]['y'] + 0.04, p[2], yaw, (wide, 1.0, wide))
                    n_[b['at']] = n_.get(b['at'], 0) + 1
                continue
            near = [o for o in PLACED if (o[1] - p[0]) ** 2 + (o[3] - p[2]) ** 2 < 14 ** 2 and abs(o[2] - p[1]) < 6]
            if b['at'] == 'fence':
                ys = [gh(*loc2w(p[0], p[2], yaw, u, 0)) for u in (-2.0, 0.5)]    # 木樁插得到地才放；木樁往下只多 1.6 公尺
                base = max(MAIN.plane_y(a, side * eo) - 0.2, max(ys) - 0.1)
                if base - min(ys) > 1.5 or any(band_hits(p[0], p[2], yaw, half, deep, o) for o in near) or track_margin(p[0], p[2], 30) < 0:
                    miss.append(f'{e["name"]}@{s0:.0f}{"L" if side < 0 else "R"}')
                    continue
                q1 = at_s(MAIN, (s0 + 2.5) % MAIN.length, lat, side)[0]
                q0 = at_s(MAIN, (s0 - 2.5) % MAIN.length, lat, side)[0]
                rise = (q1[1] - q0[1]) / 5.0                                     # 順著路的坡度傾斜，一段接一段才不會變階梯
                xa = Vector((math.cos(yaw), 0, -math.sin(yaw)))
                xa.y = rise * (1 if xa.x * (q1[0] - q0[0]) + xa.z * (q1[2] - q0[2]) > 0 else -1)
                za = xa.cross(Vector((0, 1, 0))).normalized()
                ob = put_basis(e, (p[0], base, p[2]), xa.normalized(), Vector((0, 1, 0)), za, (wide, 1.0, 1.0))
                PLACED.append((e, p[0], base, p[2], yaw, (wide, 1.0, 1.0)))
                PLACED_OB.append(ob)
                n_[b['at']] = n_.get(b['at'], 0) + 1
                continue
            if b['at'] == 'behind' and any(o[0]['name'].startswith('arrow_sign') and math.hypot(o[1] - p[0], o[3] - p[2]) < 4.6 for o in near):
                e = L(b['small'][k % len(b['small'])])
            if low and any(math.hypot(q[0] - c[0], q[1] - c[2]) < 5.6 + deep for sc in SCS for q in (loc2w(p[0], p[2], yaw, u * half, 0) for u in (-1, -0.5, 0, 0.5, 1)) for c in sc.S):
                miss.append(f'{e["name"]}@{s0:.0f}{"L" if side < 0 else "R"}c')     # 捷徑的車道上不放
                continue
            if st is not MAIN:                                         # 捷徑兩頭：主線的路面與路肩上不放
                pr = MAIN.project(p[0], p[2], 4, False)
                if pr is not None and pr[0] < MAIN.eo(pr[4]) + half:
                    continue
            if any(band_hits(p[0], p[2], yaw, half, deep, o) for o in near) or any(math.hypot(px - p[0], pz - p[2]) < 4 for px, pz, _ in PIERS) \
                    or (b['at'] == 'behind' and (track_margin(p[0], p[2], 30) < -0.3 or any(track_margin(*loc2w(p[0], p[2], yaw, u, 0), 30) < -0.5 for u in (-half, half)))) \
                    or (low and any(wet(*loc2w(p[0], p[2], yaw, u, 0)) for u in (-half, 0, half))):
                miss.append(f'{e["name"]}@{s0:.0f}{"L" if side < 0 else "R"}')
                continue
            if low:
                if top_of(e) > 0.9:
                    raise SystemExit(f'dressing.bands：{e["name"]} 高 {top_of(e):.2f}，放在車開得到的地方要 0.9 公尺以下')
                T = _drive['np'] if 'np' in _drive else np.array(COL_T, float).reshape(-1, 3, 3)
                _drive['np'] = T
                if 'box' not in _drive:
                    _drive['box'] = (T[:, :, 0].min(1), T[:, :, 0].max(1), T[:, :, 2].min(1), T[:, :, 2].max(1), T[:, :, 1].min(1))
                x0, x1, z0, z1, y0 = _drive['box']
                _drive['near'] = T[(x1 > p[0] - 4) & (x0 < p[0] + 4) & (z1 > p[2] - 4) & (z0 < p[2] + 4) & (y0 < st.S[a][1] + 5)]  # 頭上的吊橋不算
                y, gx, gz, gap = slope_fit(p[0], p[2], yaw, 2 * half, 1.2)
                mid = drive_y(p[0], p[2])
                y = min(max(y, mid - 0.08), mid + 0.1)                         # 地面中間凸或凹的地方：以正中央貼地為準
                ends = [drive_y(*loc2w(p[0], p[2], yaw, u * wide, 0)) for u in (-1.8, 1.8)]
                xa = Vector((math.cos(yaw), -math.sin(yaw)))                    # 長邊的方向
                off_ = max(abs(y + 1.8 * wide * v * (gx * xa.x + gz * xa.y) - h) for v, h in zip((-1, 1), ends))
                if off_ > 0.12:                                                 # 兩端離地太多：長邊的斜度改成照兩端的地面
                    more = (ends[1] - ends[0]) / (3.6 * wide) - (gx * xa.x + gz * xa.y)
                    gx, gz, y = gx + more * xa.x, gz + more * xa.y, (sum(ends) / 2 + mid) / 2
                    if abs(sum(ends) / 2 - mid) > 0.24:                         # 中間凸或凹太多，怎麼擺都不貼地
                        gap = 9
                del _drive['near']
                if gap > b.get('rough', 0.12):
                    miss.append(f'{e["name"]}@{s0:.0f}{"L" if side < 0 else "R"}~')
                    continue
                put_slope(e, p[0], y - 0.02, p[2], yaw, (wide, 1.0, 1.0), gx, gz)
            else:
                base = MAIN.plane_y(a, side * eo)                          # 牆底的高度
                v = b.get('vary', 0)                                       # 高低差：高的更高、矮的更矮，不要排成一樣高
                tall = 1.0 + v * ((0.55, -0.35, 0.1, -0.5, 0.3)[k % 5] + rnd.uniform(-0.12, 0.12)) if v else 1.0
                s += v * (0.0, 1.0, 0.2, 1.5, 0.6)[k % 5] / stretch
                put(e, p[0], max(gh(p[0], p[2]) - 0.03, base + (0.12 if top_of(e) > 1.2 else -0.35)), p[2], yaw, (wide, tall, 1.0))
            n_[b['at']] = n_.get(b['at'], 0) + 1
        log(f'  band {b["at"]} {side} {b["from"]}-{b["to"]} off {b.get("off")}: {sum(n_.values()) - before}')
    if DRESS.get('bands'):
        log(f'dressing bands: {n_}, skipped {len(miss)}: {" ".join(miss)}')


def top_of(e):
    """物件最高點離擺放高度多少（size 的高度含埋進地裡的部分）。"""
    return max(v.co.z for v in e['me'].vertices)


def wet(x, z):
    """這裡是不是看得到水面：在 hazard 實際畫出來的三角形裡、地面又低於水面。"""
    if 'wet' not in _drive:
        _drive['wet'] = [(hz['y'], q) for hz in HAZ if hz['type'] == 'water' for q in hz_tris(hz['vis'])]
    for y, (a, b, c) in _drive['wet']:
        k = [(q[0] - p[0]) * (z - p[1]) - (q[1] - p[1]) * (x - p[0]) for p, q in ((a, b), (b, c), (c, a))]
        if (min(k) >= 0 or max(k) <= 0) and gh(x, z) < y - 0.03:
            return True
    return False


def over_creek(x, z):
    """在溪對岸：從最近幾段路直直走過來都要先碰到水，車到不了。"""
    ps = sorted((math.hypot(p[0] - x, p[2] - z), p[0], p[2]) for p in MAIN.S if abs(p[1] - gh(x, z)) < 20)[:12]
    return bool(ps) and all(any(wet(px + (x - px) * k / 60, pz + (z - pz) * k / 60) for k in range(60)) for _, px, pz in ps)


def band_hits(x, z, yaw, half, deep, o):
    """這一段會不會壓到已經擺好的東西 o。別的花草帶、旗桿、樹冠可以重疊（樹只算樹幹）。"""
    e, x2, y2, z2, yaw2, s2 = o
    if e['name'].startswith(('drift_', 'mums_', 'reeds_', 'stones_low', 'ripple_', 'nobori_', 'wallpost', 'arrow_sign', 'boost_arrow')):
        return False
    s2 = s2 if not hasattr(s2, '__len__') else s2[0]
    hw2, hd2 = (0.4, 0.4) if e['cat'] == 'tree' else (e['size'][0] * s2 / 2, e['size'][1] * s2 / 2)
    if e['name'].startswith('arch'):  # 跨路拱門只有兩根柱子占地，中間是空的
        return any(math.hypot(px - x, pz - z) < half + 1.0 and abs((px - x) * math.sin(yaw) + (pz - z) * math.cos(yaw)) < deep + 1.0
                   and abs((px - x) * math.cos(yaw) - (pz - z) * math.sin(yaw)) < 0.6 * half for px, pz in (loc2w(x2, z2, yaw2, u * (hw2 - 1.6 * s2), 0) for u in (-1, 1)))
    for (ax, az, ay, aw, ad), (bx, bz, by, bw, bd) in (((x, z, yaw, half, deep), (x2, z2, yaw2, hw2, hd2)), ((x2, z2, yaw2, hw2, hd2), (x, z, yaw, half, deep))):
        c, s = math.cos(ay), math.sin(ay)
        for u in (-1, -0.5, 0, 0.5, 1):
            for v in (-1, 0, 1):
                px, pz = loc2w(bx, bz, by, u * bw, v * bd)
                if abs((px - ax) * c - (pz - az) * s) < aw and abs((px - ax) * s + (pz - az) * c) < ad:
                    return True
    return False


def tree_clump():
    """dressing.trees 的 clump：[[x, z, 半徑, 幾叢]]。範圍裡車到不了、沒有碰撞的樹往幾個中心靠攏，空山坡變成一叢一叢。"""
    for x0, z0, R, m in (DRESS.get('trees') or {}).get('clump', []):
        rnd = random.Random(int(x0) * 7 + int(z0))
        ks = [k for k, o in enumerate(PLACED) if o[0]['cat'] == 'tree' and math.hypot(o[1] - x0, o[3] - z0) < R and rv_at(o[1], o[3]) > 1]
        mid = []
        for k in rnd.sample(ks, len(ks)):                               # 中心彼此離遠一點
            if len(mid) < m and all(math.hypot(PLACED[k][1] - a, PLACED[k][3] - b) > 1.3 * R / math.sqrt(m) for a, b in mid):
                mid.append((PLACED[k][1], PLACED[k][3]))
        used, n_ = [], 0
        for k in ks:
            e, x, y, z, yaw, sc = PLACED[k]
            a, b = min(mid, key=lambda c: math.hypot(c[0] - x, c[1] - z))
            for q in range(40):
                ang, r = rnd.uniform(0, 6.28), 3.0 + 0.32 * q + rnd.uniform(0, 3)
                x1, z1 = a + r * math.cos(ang), b + r * math.sin(ang)
                if rv_at(x1, z1) > 1 and track_margin(x1, z1, 30) > 6 and hz_margin(x1, z1) > 2 and all(math.hypot(x1 - u, z1 - v) > 4.2 for u, v in used):
                    used.append((x1, z1))
                    y1 = min(gh(x1 + u, z1 + v) for u, v in ((0, 0), (0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))) - 0.05
                    PLACED_OB[k].matrix_basis = C_ @ M((x1 - x, y1 - y, z1 - z)) @ C_.inverted() @ PLACED_OB[k].matrix_basis
                    PLACED[k] = (e, x1, y1, z1, yaw, sc)
                    n_ += 1
                    break
        log(f'tree clump: {n_}/{len(ks)} trees into {len(mid)} groups')


def grass_tint():
    """dressing.grass：看得到的草地加大範圍的顏色變化（金黃、赭紅、草綠一片一片的），離路 6 公尺以內不變，才接得上路肩。數字是強度 0～1。"""
    k = DRESS.get('grass')
    if not k:
        return
    for iz in range(gnz):
        for ix in range(gnx):
            x, z = minx + ix * GS, minz + iz * GS
            f = k * smooth(6.0, 24.0, RG[iz][ix])
            if f <= 0:
                continue
            a = noise.noise(Vector((x * 0.013, z * 0.013, 31.0))) + 0.35 * noise.noise(Vector((x * 0.045, z * 0.045, 33.0)))
            b = noise.noise(Vector((x * 0.017, z * 0.017, 41.0))) + 0.35 * noise.noise(Vector((x * 0.05, z * 0.05, 43.0)))
            c = CG[iz][ix]
            c = L2.lerp3(c, (1.0, 0.86, 0.42), f * smooth(-0.05, 0.5, a))
            c = L2.lerp3(c, (0.62, 0.80, 0.42), f * smooth(-0.05, 0.5, -a))
            CG[iz][ix] = L2.lerp3(c, (1.0, 0.56, 0.32), 0.9 * f * smooth(0.0, 0.55, b))


def island():
    """dressing.cliff：整條賽道外圍切成一座島（island_kit.py）。
    {"lip": 平常離車到不了的地方幾公尺開始是海, "near": [{side, from, to, lip}] 靠海的路段貼近一點,
    "heads": [{side, s, off, r, up, ease}] 崖頭：護欄外 off 公尺處、半徑 r 的崖邊往外凸並墊高 up 公尺（從車上看得到岩壁）,
    "stacks": [{x, z, r, h, seed, small: [dx, dz]}] 海上的岩柱，small＝旁邊再一根矮的}。
    放在所有東西都擺好之後：樹與碰撞早就定了，這裡只改看得到的地形，懸在海上的東西清掉、變低的地面上的東西跟著放低。"""
    cfg = DRESS.get('cliff')
    if not cfg:
        return
    import island_kit as IK
    import numpy as np
    P = np.array([p for p in MAIN.S])
    tunnel_s = [MAIN.s[i] for i in range(N) if MAIN.tunnel[i]]
    heads = []
    for hd in cfg.get('heads', []):
        p = at_s(MAIN, hd['s'], 0.7 + hd['off'], hd['side'])[0]
        heads.append((p[0], p[2], hd))
    marks = [(x, z, 0.62 * max(e['size'][:2]) + 8) for e, x, y, z, yaw, sc in PLACED if e['cat'] == 'landmark' and y > WATER_Y + 1 and e['name'] == 'lighthouse_a']
    lap = MAIN.length

    def lip(x, z):
        i = int(np.argmin((P[:, 0] - x) ** 2 + (P[:, 2] - z) ** 2))
        s, side = MAIN.s[i], 1 if (x - P[i, 0]) * MAIN.R[i][0] + (z - P[i, 2]) * MAIN.R[i][2] >= 0 else -1
        v, low = cfg['lip'], 1 - smooth(3.0, 9.0, P[i, 1])
        for c in cfg['near']:
            if c['side'] == side:
                v += (c['lip'] - v) * smooth(c['from'] - 40, c['from'], s) * (1 - smooth(c['to'], c['to'] + 40, s))
        v += (34 - v) * low
        d = min((min(abs(s - t), lap - abs(s - t)) for t in tunnel_s), default=999)
        v += (max(v, 24) - v) * (1 - smooth(6, 34, d))                      # 隧道上面的山留著
        v += min(1.0, v / 14) * (3.0 * noise.noise(Vector((x * 0.028, z * 0.028, 21.0))) + 1.4 * noise.noise(Vector((x * 0.09, z * 0.09, 4.0))))
        for mx, mz, r in marks:                                            # 燈塔站的地方往海裡突出去
            v = max(v, RG_at(x, z) + (r - math.hypot(x - mx, z - mz)))
        for hx, hz_, hd in heads:                                          # 崖頭：崖邊往外凸，邊緣不規則
            v = max(v, RG_at(x, z) + hd['r'] - math.hypot(x - hx, z - hz_) + 2.4 * noise.noise(Vector((x * 0.07, z * 0.07, 31.0))))
        return v, low
    RG_at = lambda x, z: region(x, z)[0]  # noqa: E731
    F = [[60.0] * gnx for _ in range(gnz)]
    LOW = [[0.0] * gnx for _ in range(gnz)]
    for iz in range(gnz):
        for ix in range(gnx):
            if RG[iz][ix] < 60:
                v, LOW[iz][ix] = lip(minx + ix * GS, minz + iz * GS)
                F[iz][ix] = max(-60.0, min(60.0, RG[iz][ix] - v))
    F = IK.outer(F, gnx, gnz)
    H2 = [[H[iz][ix] + (min(H[iz][ix], -1.6) - H[iz][ix]) * smooth(-16.0, -1.0, F[iz][ix]) * LOW[iz][ix] if RG[iz][ix] > 1 else H[iz][ix]
           for ix in range(gnx)] for iz in range(gnz)]
    for iz in range(gnz):  # 被路圍在裡面、護牆外的低窪地：墊到剛好露出水面，攤位才不會泡在水裡（車到不了的地方）
        for ix in range(gnx):
            if F[iz][ix] < -8 and 2 < RG[iz][ix] < 40 and LOW[iz][ix] > 0:
                H2[iz][ix] = max(H2[iz][ix], WATER_Y + 0.45 * smooth(2, 5, RG[iz][ix]))

    for hx, hz_, hd in heads:  # 崖頭墊高：靠路那一側跟路肩一樣高，往海的方向隆起，岩壁才會高過護欄、從車上看得到
        for iz in range(gnz):
            for ix in range(gnx):
                q = math.hypot(minx + ix * GS - hx, minz + iz * GS - hz_)
                if q < hd['r'] + 14 and 1 < RG[iz][ix] < 60:
                    H2[iz][ix] += hd['up'] * smooth(4, 4 + hd.get('ease', 14), RG[iz][ix]) * (1 - smooth(hd['r'] + 4, hd['r'] + 14, q))

    def grid(G, x, z):
        fx, fz = (x - minx) / GS, (z - minz) / GS
        ix, iz = max(0, min(gnx - 2, int(fx))), max(0, min(gnz - 2, int(fz)))
        tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
        return (G[iz][ix] * (1 - tx) + G[iz][ix + 1] * tx) * (1 - tz) + (G[iz + 1][ix] * (1 - tx) + G[iz + 1][ix + 1] * tx) * tz

    def grad(x, z):
        gx, gz = (grid(F, x + 5, z) - grid(F, x - 5, z)), (grid(F, x, z + 5) - grid(F, x, z - 5))
        q = math.hypot(gx, gz) or 1.0
        return gx / q, gz / q
    # 草地從這個高度開始（跟著雜訊起伏，不是一條水平線）
    line = lambda p: p[1] - 3.4 - 1.5 * noise.noise(Vector((p[0] * 0.022, p[2] * 0.022, 13.0)))  # noqa: E731

    def shade(p, pal):
        n = noise.noise(Vector((p[0] * 0.018, p[2] * 0.018, 9.0))) + 0.8 * noise.noise(Vector((p[0] * 0.06, p[2] * 0.06, 3.0)))
        return L2.lerp3(pal[0], pal[1], smooth(-0.35, 0.45, n))
    land, edges = IK.Mesh(), []
    for f in terrain.f:
        tri = [(terrain.v[i][0], H2[i // gnx][i % gnx], terrain.v[i][2], F[i // gnx][i % gnx]) for i in f]
        keep, _, on = IK.cut(tri, lambda p: p[3]) if max(p[3] for p in tri) >= 0 else (tri, None, None)
        if len(keep) >= 3:
            IK.paint(land, keep, line, shade)
        if on:
            edges.append(on)
    land.write(t_ob.data)
    vob = bpy.data.objects['Verge']  # 路肩與過渡帶：沒有塗色的材質（木棧道、沙灘路肩）原樣留著
    vm, side_ = vob.data, IK.Mesh()
    gi = [m.name for m in vm.materials].index('Ground')
    keep = [(tuple((vm.vertices[i].co.x, vm.vertices[i].co.z, -vm.vertices[i].co.y) for i in p.vertices), p.material_index) for p in vm.polygons]
    for pts, mi in keep:
        if mi == gi:
            IK.paint(side_, list(pts), line, shade)
    split = len(side_.f)
    mats = []
    for pts, mi in keep:
        if mi != gi:
            k = len(side_.f)
            side_.add(pts, [(1.0, 1.0, 1.0)] * len(pts), 'm%d' % mi)
            mats += [mi] * (len(side_.f) - k)
    side_.write(vm)
    vm.polygons.foreach_set('material_index', [gi] * split + mats)
    rock, foam = IK.wall(edges, grad, lambda *q: noise.noise(Vector(q)), WATER_Y)
    stacks, spray = IK.Mesh(), IK.Mesh()
    for q in cfg.get('stacks', []):
        for k, (dx, dz, r, h) in enumerate(((0, 0, q['r'], q['h']), (*q.get('small', (0, 0)), q['r'] * 0.42, q['h'] * 0.40))[:2 if 'small' in q else 1]):
            if gh(q['x'] + dx, q['z'] + dz) > WATER_Y - 0.4 and F[int((q['z'] + dz - minz) / GS)][int((q['x'] + dx - minx) / GS)] < 0:
                raise SystemExit(f'dressing.cliff.stacks ({q["x"]}, {q["z"]}) 不在海上')
            IK.stack(stacks, spray, q['x'] + dx, q['z'] + dz, r, h, q['seed'] * 10 + k, lambda *v: noise.noise(Vector(v)), WATER_Y, small=k > 0)
    white_cliff()
    m_foam = mat('CoastFoam', '#ffffff', rough=0.7)
    for nm, m_, ms in (('CoastCliff', m_cliff, rock), ('CoastFoam', m_foam, foam), ('SeaStack', m_cliff, stacks), ('SeaStackFoam', m_foam, spray)):
        if not ms.f:
            continue
        me = bpy.data.meshes.new(nm)
        me.materials.append(m_)
        ms.write(me, box=m_ is m_cliff)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(nm, me))
    # 東西：懸在海上的清掉（車到不了、沒有碰撞的才會在這裡），地面變低的跟著放低
    gone = {}
    from mathutils.bvhtree import BVHTree
    ground = [BVHTree.FromPolygons(m.v, m.f) for m in (land, side_)]

    def top_y(x, z):
        return max((h[0].y for h in (t.ray_cast(Vector((x, 500.0, z)), Vector((0, -1, 0))) for t in ground) if h[0]), default=-99.0)
    for k in range(len(PLACED) - 1, -1, -1):
        e, x, y, z, yaw, sc = PLACED[k]
        if rv_at(x, z) < 1 or e['name'] in LATE_KEEP or e['name'] in ('boat_a', 'buoy_a', 'cliff_a', 'dock_a'):  # 本來就在水上的
            continue
        f, dy = grid(F, x, z), grid(H2, x, z) - gh(x, z)
        if f > -0.35 * min(8, max(e['size'][:2])) - 0.5 or y + dy < WATER_Y - 0.15 \
                or (e['cat'] in ('deco', 'tree', 'rock') and top_y(x, z) < -90):  # 洞口補片那裡底下是空的
            bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
            PSTAT[e['key']] -= 1
            del PLACED[k], PLACED_OB[k]
            gone[e['name']] = gone.get(e['name'], 0) + 1
        else:
            if e['cat'] in ('deco', 'tree', 'rock'):  # 陡坡上直接對三角形量，gh() 會差到半公尺以上
                g = top_y(x, z)
                dy = g - y if g < y + dy - 0.3 else dy
            if abs(dy) < 0.02:
                continue
            PLACED_OB[k].matrix_basis = C_ @ M((0, dy, 0)) @ C_.inverted() @ PLACED_OB[k].matrix_basis
            PLACED[k] = (e, x, y + dy, z, yaw, sc)
    for iz in range(gnz):  # 之後查高度（貼地陰影）用新的地面
        H[iz][:] = H2[iz]
    log(f'island: land tris={len(land.f)} cliff={len(rock.f)} stacks={len(stacks.f)} foam={len(foam.f)} verge={len(side_.f)}; removed {sum(gone.values())}: {gone}')


LATE_KEEP = {it['kind'] for it in DRESS.get('late', [])}


def reskin():
    """這條賽道自己的物件庫（SKIN）裡跟主題同名（或名字加 _skin）的：擺放與碰撞照主題那一個，這裡只換造型。
    形狀跟原本差很多的用 _skin：同名的會被 L() 先拿去用，擺放就變了。
    dressing.far_palm：{"kind", "off"}，離路 off 公尺以外的椰子樹換成省面版（高度照原本的）。
    dressing.skin_ground：[物件名]，換造型時把高度改成那裡看得到的地面（開放路肩的草地蓋在地形上面，照原本的高度底座會埋掉）；碰撞不動。"""
    cfg, n_, on_ground = DRESS.get('far_palm'), 0, DRESS.get('skin_ground', ())
    if on_ground:
        bpy.context.view_layer.update()  # 地形剛改過，seen_y() 才會量到新的
    for k, (e, x, y, z, yaw, sc) in enumerate(PLACED):
        nm = e['name'] + ('_L' if e['key'].endswith('_L') else '')  # 左右鏡射的（往左的箭頭牌）自己一款
        new = (LIB.get(f'{SKIN}:{nm}') or LIB.get(f'{SKIN}:{nm}_skin')) if SKIN != THEME else None
        if cfg and re.match(r'palm_[a-z]$', e['name']) and track_margin(x, z, cfg['off'] + 10) > cfg['off']:
            new = L(cfg['kind'])
            sc = sc * e['size'][2] / new['size'][2]
        if not new or new is e:
            continue
        if e['name'] in on_ground:
            y = seen_y(x, z)
        bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
        PLACED_OB[k] = inst(new).put(new['me'], (x, y, z), yaw=yaw, scale=sc)
        PLACED[k] = (new if cfg and new['name'] == cfg['kind'] else e, x, y, z, yaw, sc)
        PSTAT[e['key']] -= 1
        PSTAT[new['key']] = PSTAT.get(new['key'], 0) + 1
        n_ += 1
    if n_:
        log(f'reskin: {n_} items')


def white_cliff():
    """崖壁跟洞口的岩石共用 Cliff 材質（遊戲會疊岩石紋理）：底色改成白的，原本那塊的顏色改存進頂點色。"""
    bs = m_cliff.node_tree.nodes['Principled BSDF'].inputs['Base Color']
    old = tuple(bs.default_value)
    bs.default_value = (1.0, 1.0, 1.0, 1.0)
    for o in [q for q in bpy.data.objects if q.type == 'MESH' and any(m is m_cliff for m in q.data.materials)]:
        at = o.data.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        for d in at.data:
            d.color = old
        o.data.color_attributes.active_color = at


def rock_faces(faces):
    """dressing.rock：{"from": 度, "full": 度}。坡度在 from 以上的陡坡換成砂岩（canyon_rock.py），full 以上完全是岩壁。
    車開得到的範圍附近只換材質、不往外站。回傳 (草地的頂點, 三角形, 顏色)，岩石另外做成 CanyonCliff。"""
    import bmesh
    import canyon_rock as CR
    import numpy as np
    cfg = DRESS['rock']
    Q = np.array([(*st.S[j], st.eo_max(j), 1.0 if st.bridge[j] else 0.0, st.R[j][0], st.R[j][2], *(1.0 if st.wall(j, sd) == 'none' and not st.bridge[j] else 0.0 for sd in (-1, 1)))
                  for st in STRIPS for j in range(st.n) if st.drawn[j]])
    S = [[0.0] * gnx for _ in range(gnz)]
    for f in terrain.f:  # 每個格點取周圍最陡的那個面：陡的三角形三個角都算陡，整片都會是岩石
        a, b, c = (Vector(terrain.v[i]) for i in f)
        n = (b - a).cross(c - a)
        deg = math.degrees(math.acos(min(1.0, abs(n.y) / (n.length or 1.0))))
        for i in f:
            S[i // gnx][i % gnx] = max(S[i // gnx][i % gnx], deg)

    def room(ix, iz):
        """離車開得到的地方還有多少餘地。隔著溪水的對岸車到不了（一碰水就送回路上），從水邊就可以是岩壁；
        從頭上跨過去的橋不算（橋上的車下不來），只看高度差不多的路。"""
        x, z = minx + ix * GS, minz + iz * GS
        r = RG[iz][ix]
        if r >= 12:
            return r
        d = np.hypot(Q[:, 0] - x, Q[:, 2] - z)
        if hz_margin(x, z) < 22:
            q = Q[int(np.argmin(d ** 2 + 4 * (Q[:, 1] - WATER_Y) ** 2))]
            if any(hz_margin(q[0] + (x - q[0]) * t / 12, q[2] + (z - q[2]) * t / 12) < 0 for t in range(1, 12)):
                return 4.0
        if BR_STRIPS and (Q[d < 24][:, 4] > 0).any():  # 橋附近：高出這裡 4 公尺以上、兩側有護欄的路不算
            side = (x - Q[:, 0]) * Q[:, 5] + (z - Q[:, 2]) * Q[:, 6] >= 0
            open_ = np.where(side, Q[:, 8], Q[:, 7]) > 0
            m = (Q[:, 1] < H[iz][ix] + 4) | open_
            r = float(np.min(d[m] - Q[m][:, 3] - np.where(open_[m], OPEN_REACH, WALL_T)))
        return r
    F = [[max(-1.0, min(1.0, (S[iz][ix] - cfg['from']) / (cfg['full'] - cfg['from']))) for ix in range(gnx)] for iz in range(gnz)]
    free = [[max(0.0, min(1.0, (room(ix, iz) - 0.4) / 3.0)) if F[iz][ix] > -1.0 else 1.0 for ix in range(gnx)] for iz in range(gnz)]
    G = [[(H[iz][max(0, ix - 1)] - H[iz][min(gnx - 1, ix + 1)], H[max(0, iz - 1)][ix] - H[min(gnz - 1, iz + 1)][ix]) for ix in range(gnx)] for iz in range(gnz)]

    def down(x, z):
        fx, fz = (x - minx) / GS, (z - minz) / GS
        ix, iz = max(0, min(gnx - 2, int(fx))), max(0, min(gnz - 2, int(fz)))
        tx, tz = max(0.0, min(1.0, fx - ix)), max(0.0, min(1.0, fz - iz))
        a, b = ((G[iz][ix][k] * (1 - tx) + G[iz][ix + 1][k] * tx) * (1 - tz) + (G[iz + 1][ix][k] * (1 - tx) + G[iz + 1][ix + 1][k] * tx) * tz for k in (0, 1))
        q = math.hypot(a, b)
        return (a / q, b / q) if q > 1.0 else (a, b)
    nt, bank = len(terrain.v), []

    def point(i):
        return (*terrain.v[i], F[i // gnx][i % gnx], free[i // gnx][i % gnx], *CG[i // gnx][i % gnx]) if i < nt else (*bank[i - nt], 1.0, 0.0, 0.0, 0.0, 0.0)
    vob = bpy.data.objects['Verge']  # 路肩網格往上翹成陡坡的那幾塊也換，不往外站
    bm = bmesh.new()
    bm.from_mesh(vob.data)
    steep = [q for q in bm.faces if vob.data.materials[q.material_index].name == 'Ground' and abs(q.normal.z) < math.cos(math.radians(cfg['full']))]
    for q in steep:
        k = nt + len(bank)
        bank += [(p.co.x, p.co.z, -p.co.y) for p in q.verts]
        faces = [*faces, *((k, k + a, k + a + 1) for a in range(1, len(q.verts) - 1))]
    log(f'rock: {len(steep)} verge faces, {sum(q.calc_area() for q in steep):.0f} m2')
    bmesh.ops.delete(bm, geom=steep, context='FACES')
    bm.to_mesh(vob.data)
    bm.free()
    v, f, c, rock = CR.carve(faces, point, down, lambda *q: noise.noise(Vector(q)))
    clear_cliff(F)
    cliff_foot(F, down)
    white_cliff()
    me = bpy.data.meshes.new('CanyonCliff')
    me.materials.append(m_cliff)
    rock.write(me, box=True)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('CanyonCliff', me))
    tors = CR.IK.Mesh()
    for q in cfg.get('tors', []):  # 獨立的大岩石：放在車到不了的地方，腳埋進地裡
        rim = [(q['x'] + 1.25 * q['r'] * math.sin(a), q['z'] + 1.25 * q['r'] * math.cos(a)) for a in (math.pi * k / 8 for k in range(16))]
        if min(rv_at(*p) for p in rim) < 0.5 or min(track_margin(*p, 40) for p in rim) < 3:
            raise SystemExit(f'dressing.rock.tors：({q["x"]}, {q["z"]}) 在車開得到的地方')
        CR.tor(tors, q['x'], min(gh(*p) for p in rim), gh(q['x'], q['z']), q['z'], q['r'], q['h'], q.get('seed', 1), lambda *p: noise.noise(Vector(p)))
    if tors.f:
        me = bpy.data.meshes.new('CanyonTor')
        me.materials.append(m_cliff)
        tors.write(me, box=True)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new('CanyonTor', me))
        log(f'tors: {len(cfg["tors"])}, {len(tors.f)} tris')
    log(f'rock: {len(rock.f)} tris, {len(rock.v)} verts')
    return v, f, c


def clear_cliff(F):
    """長在岩壁面上的樹、石頭與小東西會有半截埋在石頭裡：拿掉。只拿車到不了、沒有碰撞的主題自動撒的東西，_col.json 不變。"""
    n_ = 0
    for k in range(len(PLACED) - 1, -1, -1):
        e, x, y, z, yaw, sc = PLACED[k]
        if e['name'] in CUT_KEEP or not e['key'].startswith(THEME + ':') or rv_at(x, z) < 1 or grid_at(F, x, z) < 0.35:
            continue
        bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
        PSTAT[e['key']] -= 1
        del PLACED[k], PLACED_OB[k]
        n_ += 1
    log(f'cliff cleared: {n_} items')


def cliff_foot(F, down):
    """dressing.rock 的 foot：[{side, from, to}]，沿岩壁跟草坡的交界擺碎石堆與落葉堆，把生硬的邊收掉。只擺車到不了的地方，沒有碰撞。"""
    n_ = 0
    for q in DRESS['rock'].get('foot', []):
        rnd, s = random.Random(int(q['from'])), q['from']
        while s < q['to']:
            j = int(round(s / MAIN.step)) % N
            c, r = MAIN.S[j], MAIN.R[j]
            for k in range(200):  # 從路邊往外找第一個變成岩壁的地方
                lat = q['side'] * (MAIN.hw[j] + 2 + 0.25 * k)
                x, z = c[0] + r[0] * lat, c[2] + r[2] * lat
                if grid_at(F, x, z) > 0:
                    break
            else:
                s += 2
                continue
            kind, sc = ('scree_a', 'scree_b', 'leaves_a', 'scree_b', 'scree_a', 'leaves_b')[n_ % 6], rnd.uniform(1.3, 2.2)
            x, z = x + r[0] * q['side'] * 0.35 * sc, z + r[2] * q['side'] * 0.35 * sc  # 往岩壁那邊靠，蓋住交界
            dx, dz = down(x, z)
            if rv_at(x, z) > 1 and track_margin(x, z, 60) > 2.5 * sc:
                put(L(kind), x, gh(x + 0.7 * sc * dx, z + 0.7 * sc * dz) - 0.05, z, yaw_face(dx, dz) + rnd.uniform(-0.3, 0.3), sc)
                n_ += 1
            s += rnd.uniform(1.0, 1.6) * sc
    log(f'cliff foot: {n_} items')


def ground_shape():
    """dressing.ground_far：離路這麼遠以外、車到不了的地形切粗（四格併一格，兩倍遠再併一次），檔案小一截。
    放在碰撞寫好、東西都擺好之後：只改看得到的地形。粗細交界的邊上兩邊用同樣的點，不會有縫。"""
    far = DRESS.get('ground_far')
    if not far:
        return
    tris, steep, gap = {}, set(), far_grid()
    for f in terrain.f:
        tris.setdefault(min(f), []).append(f)
    whole = {a for a, t in tris.items() if len(t) == 2}  # 洞口挖空的格子不完整，不能併
    for iz in range(gnz - 1):  # 陡的地方不併：併了山形會變
        for ix in range(gnx - 1):
            q = [H[iz][ix], H[iz][ix + 1], H[iz + 1][ix], H[iz + 1][ix + 1]]
            if max(q) - min(q) > 0.9 * GS:
                steep.add(iz * gnx + ix)

    def size_of(ix, iz, n):
        """(ix, iz) 起 n×n 格能不能併成一格。"""
        return ix + n < gnx and iz + n < gnz and all(gap[b][a] > far * n / 2 for b in range(iz, iz + n + 1) for a in range(ix, ix + n + 1)) \
            and all(b * gnx + a in whole and b * gnx + a not in steep for b in range(iz, iz + n) for a in range(ix, ix + n))
    cells, done = [], set()
    for n in (4, 2):
        for iz in range(0, gnz - 1, n):
            for ix in range(0, gnx - 1, n):
                if iz * gnx + ix not in done and size_of(ix, iz, n):
                    cells.append((ix, iz, n))
                    done.update(b * gnx + a for b in range(iz, iz + n) for a in range(ix, ix + n))
    faces = [t for a, q in tris.items() if a not in done for t in q]
    used = {i for t in faces for i in t} | {b * gnx + a for ix, iz, n in cells for a, b in ((ix, iz), (ix + n, iz), (ix, iz + n), (ix + n, iz + n))}
    for ix, iz, n in cells:
        ring = [(ix, iz + k) for k in range(n)] + [(ix + k, iz + n) for k in range(n)] + [(ix + n, iz + n - k) for k in range(n)] + [(ix + n - k, iz) for k in range(n)]
        ring = [b * gnx + a for a, b in ring if b * gnx + a in used]
        if len(ring) == 4:
            faces += [(ring[0], ring[1], ring[2]), (ring[0], ring[2], ring[3])]
        else:  # 邊上有鄰居的點：從正中間往外接
            mid = (iz + n // 2) * gnx + ix + n // 2
            faces += [(mid, a, b) for a, b in zip(ring, ring[1:] + ring[:1])]
    settle([(terrain.v, faces)], lambda x, z: grid_at(gap, x, z) > far - 2 * GS)
    up = DRESS.get('trees', {}).get('settle')                      # 這一段沿線附近的樹重新貼地：陡坡上照最低的角種，樹幹會整根埋掉
    if up:
        mine = lambda x, z: (MAIN.s[min(range(MAIN.n), key=lambda j: (MAIN.S[j][0] - x) ** 2 + (MAIN.S[j][2] - z) ** 2)] - up[0]) % MAIN.length <= (up[1] - up[0]) % MAIN.length  # noqa: E731
        settle([(terrain.v, faces)], mine, 'tree')
    if DRESS.get('rock'):
        vs, faces, cs = rock_faces(faces)
    else:
        order = sorted({i for t in faces for i in t})
        at_ = {i: k for k, i in enumerate(order)}
        vs, cs = [terrain.v[i] for i in order], [CG[i // gnx][i % gnx] for i in order]
        faces = [tuple(at_[i] for i in t) for t in faces]
    me = t_ob.data
    me.clear_geometry()
    me.from_pydata([B(p) for p in vs], [], faces)
    me.polygons.foreach_set('use_smooth', [True] * len(faces))
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    at = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
    for k, c in enumerate(cs):
        at.data[k].color_srgb = (*c, 1.0)
    me.color_attributes.active_color = at
    if DRESS.get('ground_plain'):
        plain_ground(me, vs, faces)
    me.update()
    log(f'ground: {len(terrain.f)} -> {len(faces)} tris, merged cells {len(cells)}')


def plain_ground(me, vs, faces):
    """dressing.ground_plain：[公尺, 顏色]。離路這麼遠以外的草坡不疊草葉紋路：紋路 3 公尺重複一次，遠看會擠成一排排細條紋。
    改用自己的材質（名稱 Island 開頭：遊戲不疊細節圖、也不投影子，跟 Ground 一樣），顏色＝js/themes.js 的草地底色 × 頂點色。"""
    far, color = DRESS['ground_plain']
    me.materials.append(mat('IslandGround', color, rough=1.0))
    gap, out = far_grid(), []
    for f in faces:
        x, z = ((math.floor(sum(vs[i][k] for i in f) / 3 / (2 * GS)) + 0.5) * 2 * GS for k in (0, 2))    # 整格一起換，交界才不會是鋸齒
        d = grid_at(gap, x, z) + 14 * noise.noise(Vector((x * 0.05, z * 0.05, 55.0)))   # 邊界彎彎曲曲的，不是一圈等距線
        out.append(1 if d > far else 0)
    me.polygons.foreach_set('material_index', out)
    log(f'plain ground: {sum(out)}/{len(out)} tris')


def canyon_scene():
    """dressing.scene：{"bridge", "cave", "fall"}，楓紅峽谷的大型造景（造型在 canyon_scene.py），都沒有碰撞。
    bridge：{"towers": [沿線公尺, 沿線公尺], "low"}：兩座橋塔站在護牆外，吊索順著兩側護牆外緣走，最低點離橋面 low 公尺。
    cave：true＝每個隧道洞口加岩框與兩盞燈籠。fall：瀑布（見 canyon_scene.fall）。"""
    cfg = DRESS.get('scene')
    if not cfg:
        return
    import canyon_scene as CS
    import sakura_kit as SK
    nz = lambda *p: noise.noise(Vector(p))  # noqa: E731
    rock = {}

    def clear(test):  # 讓位：只清主題自動撒的、車到不了、沒有碰撞的
        n_ = 0
        for k in range(len(PLACED) - 1, -1, -1):
            e, x, y, z, yaw, sc = PLACED[k]
            if e['key'].startswith((THEME + ':', 'common:')) and e['name'] not in CUT_KEEP and rv_at(x, z) >= 0 and test(x, y, z):
                bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
                PSTAT[e['key']] -= 1
                del PLACED[k], PLACED_OB[k]
                n_ += 1
        return n_
    if 'bridge' in cfg:
        q = cfg['bridge']
        s0, s1 = q['towers']
        sp, OUT, TOP = SK.Soup('CanyonRope'), 1.3, 10.2

        def edge(s, side, out):  # 護牆外緣往外 out 公尺、那裡的路面高度
            p, t, rr, a, eo = at_s(MAIN, s % MAIN.length, 0.7 + out, side)
            return p[0], MAIN.plane_y(a, side * eo), p[2]
        for s in (s0, s1):
            c, t, rr, a, eo = at_s(MAIN, s, 0.0, 1)
            m = MAIN.pos_at_s(s)
            yaw = yaw_face(-t[0], -t[2])
            for side in (-1, 1):
                x, y, z = edge(s, side, 1.5)
                put(L('bridge_leg_a'), x, m[1], z, yaw)
                if m[1] - 4.0 > min(gh(x + u, z + v) for u in (-1, 1) for v in (-2.5, 2.5)):
                    raise SystemExit(f'dressing.scene.bridge：{s} 公尺{"左" if side < 0 else "右"}側的塔腳插不到地')
            put(L('bridge_beam_a'), m[0], m[1], m[2], yaw, (2 * (eo + 0.7 + 1.5) / 20.0, 1.0, 1.0))
            put(L('bridge_sign_a'), m[0], m[1], m[2], yaw)
        n = max(8, round((s1 - s0) / 3))
        mid = (s0 + s1) / 2
        for side in (-1, 1):
            pts = []
            for k in range(n + 1):
                s = s0 + (s1 - s0) * k / n
                u = (s - mid) / (s1 - mid)
                x, y, z = edge(s, side, OUT + (1.5 - OUT) * u ** 6)
                h = q['low'] + (TOP - q['low']) * u * u
                pts.append((x, y + h, z))
                if 0 < k < n:                                          # 吊桿：從吊索直直拉到橋面外緣
                    CS.tube(sp, [(x, y - 0.5, z), (x, y + h, z)], 0.07, '#7a4a2c', 3)
            CS.tube(sp, pts, 0.17, '#e8c98a', 6)
            for k in range(n):                                         # 吊索上的三角旗
                a, b = pts[k], pts[k + 1]
                CS.pennant(sp, lerp3(a, b, 0.25), lerp3(a, b, 0.72), 0.75, ('#9c1c20', '#fbf1d9', '#f0ae30')[k % 3])
            for s, d in ((s0, -1), (s1, 1)):                           # 塔的另一邊：錨索拉回地上
                x, y, z = edge(s, side, 1.5)
                ax, _, az = edge(s + d * 15, side, 1.9)
                CS.tube(sp, [(x, MAIN.pos_at_s(s)[1] + TOP, z), (ax, gh(ax, az) + 0.3, az)], 0.17, '#e8c98a', 6)
                put(L('boulder_a'), ax, gh(ax, az) - 0.5, az, side + d, 0.55)
        CS.build(sp)
    if cfg.get('cave'):
        rock['CanyonCave'] = m = CS.IK.Mesh()
        for tr in TUN_RUNS:
            for ii, outward, seed in ((tr['i0'], -1, 3), (tr['i1'], 1, 6)):
                c0, r, t = MAIN.S[ii], MAIN.R[ii], MAIN.T[ii]
                a_in = MAIN.eo(ii) + 1.3
                at = lambda o, d, y: (c0[0] + r[0] * o + t[0] * d * outward, y, c0[2] + r[2] * o + t[2] * d * outward)  # noqa: E731, B023
                hide = (a_in + 0.8 + 3.0, TUN_ROOF + 0.4)
                clear(lambda x, y, z: abs((x - c0[0]) * t[0] + (z - c0[2]) * t[2]) < 5 and math.hypot(x - c0[0], z - c0[2]) < hide[0] + 5)  # noqa: B023
                CS.cave(m, at, c0[1], a_in + 0.15, hide, seed, nz)
                for side in (-1, 1):
                    x, y, z = at(side * (a_in + 1.7), 1.9, c0[1] + 6.4)
                    put(L('lantern_arm_a'), x, y, z, yaw_face(t[0] * outward, t[2] * outward))
    if 'fall' in cfg:
        q = cfg['fall']
        rock['CanyonFall'], sp = CS.fall(q, gh, nz)
        px, pz, prx, prz, yw = q['pool']
        hid = [f'({x:.0f},{z:.0f}) {gh(x, z) - yw:+.1f}' for x, z in ((px + prx * k * math.sin(a), pz + prz * k * math.cos(a)) for a in (math.pi * j / 8 for j in range(16)) for k in (0.4, 0.75, 0.95)) if gh(x, z) > yw - 0.05]
        log(f'fall: pool under ground at {hid}')
        ex, ez = q.get('eye', (q['x'], pz + 100))
        n_ = clear(lambda x, y, z: (abs(x - q['x']) < q['rx'] + 3 and abs(z - q['z']) < q['rz'] + 3) or math.hypot((x - px) / (prx + 5), (z - pz) / (prz + 5)) < 1
                   or (ez > z > pz - 4 and abs(x - (q['x'] + (ex - q['x']) * (z - pz) / (ez - pz))) < q['w'] / 2 + 4 and y > yw - 4))
        log(f'fall: cleared {n_} items')
        CS.build(sp)
    for nm, m in rock.items():
        me = bpy.data.meshes.new(nm)
        me.materials.append(m_cliff)
        m.write(me, box=True)
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(nm, me))
        log(f'{nm}: {len(m.f)} tris')


def far_grid():
    """每個地形格點離最近的路面邊緣多遠（EM 只有路附近才準，遠的地方會是無限大）。"""
    import numpy as np
    S = np.array([(p[0], p[2], w) for st in STRIPS for p, w in zip(st.S, st.hw)])
    X = minx + GS * np.arange(gnx)
    return [np.min(np.hypot(X[:, None] - S[None, :, 0], minz + iz * GS - S[None, :, 1]) - S[None, :, 2], axis=1).tolist() for iz in range(gnz)]


def grid_at(G, x, z):
    ix, iz = int(round((x - minx) / GS)), int(round((z - minz) / GS))
    return G[max(0, min(gnz - 1, iz))][max(0, min(gnx - 1, ix))]


def settle(meshes, where, cat=None):
    """地形改過以後，where(x, z) 的東西重新貼地（車到不了、沒有碰撞的才會在這裡）。"""
    from mathutils.bvhtree import BVHTree
    ground = [BVHTree.FromPolygons(v, f) for v, f in meshes]
    n_ = 0
    for k, (e, x, y, z, yaw, sc) in enumerate(PLACED):
        if rv_at(x, z) < 1 or cat and e['cat'] != cat or not where(x, z):
            continue
        s = sc if not hasattr(sc, '__len__') else sc[0]
        r = 0.45 if e['cat'] == 'tree' else 0.35 * min(e['size'][:2]) * s
        ys = [max((h[0].y for h in (t.ray_cast(Vector((x + a * r, 500.0, z + b * r)), Vector((0, -1, 0))) for t in ground) if h[0]), default=None) for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))]
        if None in ys:
            continue
        y1 = min(ys) - (0.22 if cat else 0.05)
        if cat and y1 - y < 0.1:                                        # 指定種類時只抬埋太深的
            continue
        PLACED_OB[k].matrix_basis = C_ @ M((0, y1 - y, 0)) @ C_.inverted() @ PLACED_OB[k].matrix_basis
        PLACED[k] = (e, x, y1, z, yaw, sc)
        n_ += 1
    log(f'settle: {n_} items')


def tree_skins():
    """dressing.trees：{"near": 40, "pine": 0.12, "mix": [[x, z, 半徑]]}。mix 範圍裡三種顏色打散、只用露得出樹幹的寬樹冠。主題原本的樹全部換成這條賽道自己的楓樹與松樹（canyon_kit.py）：
    位置、碰撞不動，高度照原本的。離路 near 公尺以外用省面版；車撞得到的用樹幹粗的那一款，樹幹一定不比碰撞細。"""
    cfg, n_, mixed = DRESS.get('trees'), {}, 0
    if not cfg:
        return

    def road_gap(x, z):  # 離最近的路面邊緣多遠
        return min((math.hypot(x - st.S[j][0], z - st.S[j][2]) - st.hw[j] for st in STRIPS for j in st.near(x, z, cfg['near'] + 20)), default=1e9)
    for k, (e, x, y, z, yaw, sc) in enumerate(PLACED):
        if e['cat'] != 'tree' or not e['key'].startswith(THEME + ':'):
            continue
        q = random.Random(round(x * 100) * 7919 + round(z * 100))  # 照位置決定，增減別的東西不會讓整片換色
        w, d, h = (v * sc for v in e['size'])
        near = road_gap(x, z) < cfg['near'] - 1
        if rv_at(x, z) < 0:
            nm = 'maple_trunk_a' if near else 'maple_trunk_far'
        elif e['name'].startswith('pine') or q.random() < cfg['pine']:
            nm = 'pine_a' if near else 'pine_far'
        else:
            v = 1.3 * noise.noise(Vector((x * 0.011, z * 0.011, 17.0))) + q.uniform(-0.42, 0.42)
            nm = f'maple_{"red" if v < -0.14 else "gold" if v > 0.16 else "orange"}_' + (q.choice('ab') if near else 'far')
            if near and any(math.hypot(x - a, z - b) < r for a, b, r in cfg.get('mix', [])):
                nm = f'maple_{("gold", "red", "orange")[mixed % 3]}_t'
                mixed += 1
        new = LIB[f'{SKIN}:{nm}']
        s = max(0.72, min(1.7, h / new['size'][2]))
        wide = s
        if nm.startswith('maple_trunk'):  # 碰撞的半徑照 add_inside_col()；樹幹 0.72 公尺，多邊形最窄處與往上收細共留兩成半
            wide = max(s, min(0.8, max(0.35, 0.08 * max(w, d))) / (0.72 * 0.74))
        bpy.data.objects.remove(PLACED_OB[k], do_unlink=True)
        PLACED_OB[k] = inst(new).put(new['me'], (x, y, z), yaw=yaw, scale=(wide, s, wide))
        PLACED[k] = (new, x, y, z, yaw, (wide, s, wide))
        PSTAT[e['key']] -= 1
        PSTAT[new['key']] = PSTAT.get(new['key'], 0) + 1
        n_[nm] = n_.get(nm, 0) + 1
    log(f'tree skins: {sum(n_.values())} {dict(sorted(n_.items()))}')


def contact_shade():
    """物件貼地處與牆腳的柔邊陰影（透明貼片，合成一個 mesh），只做路邊看得清楚的那些。"""
    if not BANNERS:
        return
    import sakura_kit as SK
    vs, fs, uvs = [], [], []
    # dressing.shade_near：{名稱開頭: 公尺}，離路這麼遠以外的這種東西不畫貼地陰影（省檔案；0＝都不畫）
    fine = 2 if DRESS.get('cliff') or DRESS.get('lib') else 3  # 斷崖海岸、楓紅峽谷的檔案大小很緊：小東西的陰影切粗一點，柔邊在貼圖上，看不出差別

    def patch(x, z, yaw, hw_, hd, n=4):
        b0 = len(vs)
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = i / n, j / n
                px, pz = loc2w(x, z, yaw, (u * 2 - 1) * hw_, (v * 2 - 1) * hd)
                vs.append((px, gh(px, pz) + 0.05, pz))
                uvs.append((u, v))
        for i in range(n):
            for j in range(n):
                a = b0 + i * (n + 1) + j
                fs.append((a, a + 1, a + n + 2, a + n + 1))
    for e, x, y, z, yaw, sc in PLACED:
        if track_margin(x, z, 45) > 28 or e['cat'] == 'rock' or (e['name'].endswith(('_low_a', '_low_b')) and gh(x, z) < y - 0.02 and DRESS.get('cliff')) or abs(y - gh(x, z)) > 1.2:
            continue
        if e['name'].startswith(('arch_flags', 'nobori_rail', 'drift_', 'mums_', 'reeds_', 'stones_low', 'ripple_', 'pier_base')):
            continue
        if any(e['name'].startswith(k) and track_margin(x, z, 45) > v for k, v in DRESS.get('shade_near', {}).items()):
            continue
        s = sc if not hasattr(sc, '__len__') else sc[0]
        w, d, h = (v * s for v in e['size'])
        if e['name'] in ('torii_a', 'torii_large_a', 'gate_start_a', 'arch_start_a', 'arch_a', 'chochin_a', 'wallpost_a', 'torii_small_a', 'boost_arrow_a'):
            if e['name'] in ('gate_start_a', 'torii_large_a', 'boost_arrow_a', 'wallpost_a'):
                continue
            for q in (-1, 1):
                px, pz = loc2w(x, z, yaw, q * w * 0.46, 0)
                patch(px, pz, 0, 0.8, 0.8, 2)
        elif e['cat'] == 'tree':
            patch(x, z, 0, 0.42 * w, 0.42 * d, fine)
        elif track_margin(x, z, 30) > 0.62 * min(w, d) or min(w, d) < 3:
            patch(x, z, yaw, w * 0.5 + 0.9, d * 0.5 + 0.9, 6 if max(w, d) > 6 else fine)
    if not fs:
        return
    me = bpy.data.meshes.new('ContactShade')
    me.from_pydata([B(p) for p in vs], [], fs)
    me.materials.append(SK._mat('ContactShade', 'shade', 1.0, alpha='blend', vcol=False))
    uvl = me.uv_layers.new(name='UVMap')
    for lp in me.loops:
        uvl.data[lp.index].uv = uvs[lp.vertex_index]
    for p in me.polygons:
        p.use_smooth = True
    me.update()
    bpy.context.scene.collection.objects.link(bpy.data.objects.new('ContactShade', me))
    log(f'contact shade: {len(fs)} quads')


# 只給某一套天空（layout 的 look，沒寫就是 theme）用的遠山顏色：雪國的天空灰白，山要藍灰才分得開；
# 雪峰速降（look＝alpine）是藍天，沿用 THEMES 的淺色山
MOUNTAIN_LOOK = {'snow': ('#6e849f', '#7b90aa', '#637a96')}


def snow_cap(r, h, jitter, seed, lift=0.012):
    """貼在 cone(r, h, jitter=…) 山面上的雪：雪線沿山稜垂得低、山面中間高。回傳的座標以山腳為原點，跟山用同一個矩陣擺。"""
    rnd, n = random.Random(seed), len(jitter)
    rim = [(r * j * math.cos(2 * math.pi * i / n), r * j * math.sin(2 * math.pi * i / n)) for i, j in enumerate(jitter)]
    v = []
    for i in range(n):
        q = rim[(i + 1) % n]
        for x, z, f in ((*rim[i], rnd.uniform(0.27, 0.345)), ((rim[i][0] + q[0]) / 2, (rim[i][1] + q[1]) / 2, rnd.uniform(0.15, 0.21))):
            v.append((x * f, h * (1 - f + lift), z * f))
    v.append((0, h * (1 + lift), 0))
    return v, [(i, 2 * n, (i + 1) % (2 * n)) for i in range(2 * n)], False


def mountains(colors, count=16, hmin=140, hmax=300, y0=-10):
    look = LAYOUT.get('look', THEME)
    ms = [mat(f'Mountain{k}', c) for k, c in enumerate(MOUNTAIN_LOOK.get(look, colors))]
    # 山頂的雪跟山一起少吃霧（遊戲裡看材質名 Mountain 開頭），不然雪會化進天空、山像被削掉頂
    m_snow = mat('MountainSnow', '#eaf1fb') if look in MOUNTAIN_LOOK else mat('Snow', '#ffffff')
    for k in range(count):
        a = 2 * math.pi * k / count + random.uniform(-0.12, 0.12)
        rr = FAR + random.uniform(40, 260)
        x, z = cx + math.cos(a) * rr, cz + math.sin(a) * rr
        h = random.uniform(hmin, hmax)
        r = h * random.uniform(0.9, 1.4)
        jit = [random.uniform(0.8, 1.15) for _ in range(9)]
        m, at = random.choice(ms), M((x, y0, z), rot=(0, random.random() * 6, 0))
        props.add(cone(r, h, 9, jitter=jit), m, at)
        if look in MOUNTAIN_LOOK:
            props.add(snow_cap(r, h, jit, k), m_snow, at)
        elif THEME in ('hills', 'snow'):
            props.add(cone(r * 0.33, h * 0.33, 9, jitter=jit), m_snow, M((x, y0 + h * 0.67 + 0.5, z)))


RNG = random.Random(9173 + sum(map(ord, TRACK)))  # 固定種子：同一份 layout 重產結果一樣
dressing()
layout_props()
facilities(RNG)
{'sakura': theme_sakura, 'beach': theme_beach, 'snow': theme_snow, 'volcano': theme_volcano,
 'city': theme_city, 'autumn': theme_autumn, 'hills': theme_hills}.get(THEME if HAS_THEME_LIB else None, lambda rng: scatter_placeholder())(RNG)
if THEME != 'volcano' or not HAS_THEME_LIB:
    if THEME in RIDGES and HAS_THEME_LIB:
        mountains_ridge()
    else:
        mountains(TH['mountains'])
dressing_cut()
dressing_rows()
dressing_bands()
tree_clump()
dressing_late()
canyon_scene()
grass_tint()
dressing_ground()
island()
ground_shape()
tree_skins()
reskin()
contact_shade()
props.build()
ptris = sum(PSTAT[k] * LIB[k]['tris'] for k in PSTAT)
log(f'props: {sum(PSTAT.values())} instances of {len(PSTAT)} kinds, ~{ptris / 1e3:.0f}k tris, prop collisions={NCOLP[0]}'
    + (f', layout subst: {PROP_SUBST}' if PROP_SUBST else ''))

if not NIGHT and not DRESS.get('lib') and not (THEME in RIDGES and HAS_THEME_LIB):  # 有天空圖時遊戲會把這些雲藏起來；精細場景的主題把檔案大小留給場景
    clouds = Builder('Clouds')
    m_c = mat('Cloud', '#ffe3f3' if THEME == 'candy' else '#ffffff', emit=0.25) if THEME != 'volcano' else mat('AshCloud', '#6d6266')
    for k in range(26):
        a = random.uniform(0, 2 * math.pi)
        rr = random.uniform(80, FAR + 200)
        x, z, y = cx + math.cos(a) * rr, cz + math.sin(a) * rr, random.uniform(95, 170)
        s = random.uniform(6, 14)
        for b in range(5):
            clouds.add(sphere(s * random.uniform(0.6, 1.0), 10, 6), m_c,
                       M((x + random.uniform(-1.6, 1.6) * s, y + random.uniform(0, 0.4) * s, z + random.uniform(-0.7, 0.7) * s), scale=(1, 0.65, 1)))
    clouds.build()

# ================================================================ 匯出
os.makedirs(OUTDIR, exist_ok=True)
glb = os.path.join(OUTDIR, TRACK + '.glb')
export_glb(glb)
if DRESS:  # 有精細佈置的賽道東西多，存成小一點的格式（KHR_mesh_quantization）
    from glb_slim import slim
    log('slim: %d -> %d bytes' % slim(glb, tight=bool(DRESS.get('cliff') or DRESS.get('lib')), byte_colors=('CoastCliff', 'SeaStack', 'CanyonCliff', 'CanyonTor', 'CanyonCave', 'CanyonFall', 'CanyonRope', 'CanyonWaterfall', *(m.name for m in bpy.data.meshes if DRESS.get('lib') and m.name.startswith(f'{SKIN}_')))))


def r3(v):
    return round(v, 3)


path = {
    'id': TRACK,
    'name': LAYOUT.get('name', TRACK),
    'theme': THEME,
    **({'look': LAYOUT['look']} if LAYOUT.get('look') else {}),
    'difficulty': LAYOUT.get('difficulty', 1),
    'laps': LAYOUT.get('laps', 3),
    'step': round(MAIN.step, 5),
    'length': round(MAIN.length, 3),
    'pts': [r3(c) for p in MAIN.S for c in p],
    'hw': [r3(v) for v in MAIN.hw],
    'bank': [round(v, 2) for v in MAIN.bank],
    'gap': [1 if g else 0 for g in MAIN.gap],
    'start': 0,
    'bounds': [round(minx, 1), round(minz, 1), round(maxx, 1), round(maxz, 1)],
    'shortcuts': [{'from': round(sc.from_s, 2), 'to': round(sc.to_s, 2), 'hw': sc.hw[0], 'surf': sc.surf,
                   'pts': [r3(c) for p in sc.S for c in p]} for sc in SCS],
}
with open(os.path.join(OUTDIR, TRACK + '_path.json'), 'w', encoding='utf-8') as f:
    json.dump(path, f, ensure_ascii=False, separators=(',', ':'))


def b64(fmt, arr):
    return base64.b64encode(struct.pack('<%d%s' % (len(arr), fmt), *arr)).decode('ascii')


miny = min(COL_T[1::3]) if COL_T else -10
col = {
    'tris': b64('f', COL_T),
    'surf': base64.b64encode(bytes(COL_S)).decode('ascii'),
    'walls': b64('f', COL_W),
    'killY': math.floor(min(miny, min(p[1] for p in MAIN.S) - 20) - 5),
}
colp = os.path.join(OUTDIR, TRACK + '_col.json')
with open(colp, 'w', encoding='utf-8') as f:
    json.dump(col, f, separators=(',', ':'))
cnt = {}
for s in COL_S:
    cnt[s] = cnt.get(s, 0) + 1
log(f'col: tris={len(COL_S)} {dict(sorted(cnt.items()))} walls={len(COL_W) // 6} killY={col["killY"]}')
log(f'wrote {glb} ({os.path.getsize(glb) // 1024} KB), col {os.path.getsize(colp) // 1024} KB')
