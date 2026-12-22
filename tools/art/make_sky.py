# 產生遊戲的卡通天空：每個主題一張 equirect JPG（4096x2048），全部用程式畫，不讀任何圖檔。
# 用法：python tools/art/make_sky.py [--out 輸出目錄] [主題...]      預設寫到 assets/sky/、全部主題
# 種子固定（主題名稱算出來的），同一份腳本重跑結果相同。要 numpy、Pillow。
#
# 畫法：
#   底色＝依仰角的平滑漸層；太陽＝白色圓盤＋光暈，是整張最亮的地方（方位跟 js/themes.js 的 sunDir 一致）
#   雲＝一堆球疊成的團（大球排底、小球長在上緣），算出每一點的法線與打光，切成亮面／中間色／暗面三階
#   雲先畫在雲中心的切平面上再投到天空圖，所以天頂附近不會拉長、左右邊緣自然接得起來
#   地平線有一圈遠雲，底部淡進地平線色；地平線以下整片是地平線色（跟霧同色）
# 改了漸層最下面那一階（仰角 0）要一起改 js/themes.js 的 horizon；改太陽方位要一起改 sunDir。
import argparse, math, os, zlib
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image

W, H = 4096, 2048
ROWS = 64  # 一次處理幾列：整張一起算會一直配置幾十 MB 的暫存陣列，多工時反而慢
MAX_KB = 300
F = np.float32

# grad：[仰角, 顏色]…（由下往上）
# sun：dir＝方位（x, z，同 sunDir）、el＝仰角、r＝圓盤半徑（度；0＝只有光暈）、glow＝[顏色, 強度, 寬度（度）]
# cloud：[亮面, 中間色, 暗面]；groups：[朵數, 仰角範圍, 寬度範圍（度）, 高寬比, 往地平線色淡掉多少]
# ring：地平線遠雲 [朵數, 寬度範圍, 高寬比, 淡掉多少]；under：由下往上打的光（城市、熔岩）[顏色, 強度]
SKIES = {
    'hills': dict(
        grad=[(0, '#c9ecfb'), (10, '#93d3f8'), (30, '#4ea9f2'), (90, '#3387e3')],
        sun=dict(dir=(-0.56, 0.37), el=47, r=2.4, glow=('#fff3c4', 0.55, 13)),
        cloud=('#f6fafd', '#d3e5f8', '#a3c4ea'),
        groups=[(7, (13, 24), (20, 32), 0.42, 0.10), (5, (32, 48), (15, 24), 0.40, 0.0)],
        ring=(17, (20, 36), 0.26, 0.38)),
    'beach': dict(
        grad=[(0, '#c4f0fb'), (9, '#82d6fa'), (28, '#349ff3'), (90, '#1f7ae1')],
        sun=dict(dir=(0.55, 0.48), el=43, r=2.6, glow=('#fff4c8', 0.6, 14)),
        cloud=('#f7fbfd', '#d2e8fa', '#9cc8ef'),
        groups=[(5, (12, 22), (18, 30), 0.44, 0.06), (3, (32, 46), (12, 18), 0.36, 0.0)],
        ring=(15, (18, 32), 0.30, 0.30)),
    'coast': dict(
        grad=[(0, '#d3edf6'), (10, '#98d2f4'), (30, '#4a9fe9'), (90, '#2f7cd6')],
        sun=dict(dir=(0.62, 0.48), el=38, r=2.6, glow=('#ffeebc', 0.65, 16)),
        cloud=('#f8f9fa', '#d9e4f4', '#a3bce2'),
        groups=[(9, (11, 24), (22, 38), 0.44, 0.08), (7, (28, 50), (15, 26), 0.40, 0.0)],
        ring=(18, (22, 38), 0.30, 0.32)),
    'desert': dict(
        grad=[(0, '#fbe3b8'), (9, '#f3e0c4'), (24, '#8fcbe9'), (50, '#3f97df'), (90, '#2b7ed0')],
        sun=dict(dir=(-0.69, -0.23), el=43, r=2.8, glow=('#ffedb0', 0.65, 16)),
        cloud=('#fbf8f0', '#f3ddc4', '#dcb79c'),
        groups=[(5, (14, 26), (18, 30), 0.30, 0.10), (3, (34, 48), (12, 18), 0.30, 0.0)],
        ring=(14, (22, 38), 0.20, 0.45)),
    'autumn': dict(
        grad=[(0, '#fbf0d8'), (8, '#dcecec'), (24, '#7cc3ee'), (50, '#3b93de'), (90, '#2b79ce')],
        sun=dict(dir=(-0.65, 0.45), el=38, r=2.6, glow=('#ffe6a4', 0.7, 17)),
        cloud=('#faf8f2', '#f0dfd0', '#c9b6c4'),
        groups=[(6, (12, 24), (18, 32), 0.36, 0.08), (4, (32, 48), (12, 20), 0.34, 0.0)],
        ring=(15, (20, 34), 0.24, 0.40)),
    'alpine': dict(
        grad=[(0, '#cdeefd'), (9, '#8ccdf8'), (27, '#3587e6'), (90, '#1e5ebd')],
        sun=dict(dir=(-0.42, 0.38), el=52, r=2.4, glow=('#fffbe4', 0.55, 12)),
        cloud=('#f7fafd', '#cfe0f8', '#94b2e6'),
        groups=[(5, (10, 20), (20, 34), 0.30, 0.08), (3, (30, 46), (12, 18), 0.30, 0.0)],
        ring=(17, (22, 38), 0.24, 0.32)),
    'snow': dict(
        grad=[(0, '#dfeaf6'), (12, '#cfe0f4'), (40, '#b4cff0'), (90, '#a6c4eb')],
        sun=dict(dir=(0.3, -0.5), el=50, r=0, glow=('#ffffff', 0.8, 26)),
        cloud=('#edf3fa', '#d9e5f4', '#bccfe8'),
        groups=[(14, (10, 26), (30, 50), 0.34, 0.12), (12, (28, 48), (28, 44), 0.34, 0.05), (6, (54, 68), (26, 36), 0.40, 0.0)],
        ring=(20, (26, 42), 0.26, 0.35)),
    'sakura': dict(
        grad=[(0, '#ffd9b8'), (8, '#ffc9c0'), (17, '#dcc3ea'), (30, '#8fb8f4'), (90, '#6191e4')],
        sun=dict(dir=(0.73, 0.46), el=20, r=3.4, glow=('#ffe9a0', 0.9, 20)),
        cloud=('#ffefcf', '#ffc4b8', '#cf9ccf'),
        groups=[(8, (12, 24), (20, 36), 0.34, 0.06), (6, (28, 48), (14, 26), 0.32, 0.0)],
        ring=(17, (22, 38), 0.26, 0.30)),
    'summit': dict(
        grad=[(0, '#ffd2a0'), (7, '#ffc0a4'), (18, '#e8b0d0'), (40, '#a49be8'), (90, '#7c80da')],
        sun=dict(dir=(0.72, 0.3), el=11, r=3.6, glow=('#ffe68c', 0.95, 22)),
        cloud=('#fff0d6', '#fbc3c4', '#b99adb'),
        groups=[(9, (9, 20), (26, 44), 0.28, 0.08), (5, (26, 46), (14, 24), 0.28, 0.0)],
        ring=(26, (28, 46), 0.26, 0.18)),
    'candy': dict(
        grad=[(0, '#ffdcee'), (10, '#fbc6ea'), (30, '#c3b2f6'), (90, '#9ca4f5')],
        sun=dict(dir=(0.4, 0.54), el=48, r=2.8, glow=('#fff6d0', 0.6, 15)),
        cloud=('#fbf5f9', '#ffd3ea', '#d9b0ea'),
        groups=[(8, (12, 24), (20, 32), 0.46, 0.06), (6, (30, 50), (14, 24), 0.44, 0.0)],
        ring=(17, (20, 34), 0.32, 0.28)),
    'city': dict(
        grad=[(0, '#a83aa4'), (8, '#7c34ac'), (24, '#45289a'), (50, '#271c78'), (90, '#1e1765')],
        cloud=('#a85cd0', '#7440b4', '#4c2e96'), light=(0.3, 0.6), under=('#ff6fc4', 0.55),
        groups=[(6, (9, 20), (22, 38), 0.24, 0.15), (3, (28, 40), (16, 24), 0.24, 0.1)],
        ring=(16, (22, 38), 0.24, 0.35), stars=900),
    'harbor': dict(
        grad=[(0, '#4f7cb4'), (9, '#3a62ac'), (26, '#24429a'), (52, '#182c78'), (90, '#132365')],
        sun=dict(dir=(-0.46, 0.57), el=43, r=3.2, disc='#fff8dc', glow=('#8fb2ff', 0.5, 13)),
        cloud=('#8fb0e4', '#5f84cc', '#3f60b0'),
        groups=[(6, (10, 22), (20, 36), 0.28, 0.12), (3, (28, 42), (14, 22), 0.28, 0.05)],
        ring=(16, (22, 38), 0.24, 0.38), stars=1100),
    'volcano': dict(
        grad=[(0, '#ff8a3c'), (8, '#f4602f'), (24, '#c8323a'), (50, '#8c2244'), (90, '#701d44')],
        sun=dict(dir=(0.5, 0.2), el=26, r=0, glow=('#ffe08a', 1.0, 15)),
        cloud=('#ff9f58', '#d4503c', '#8f2c40'), under=('#ffc04c', 0.75),
        groups=[(9, (10, 24), (24, 42), 0.32, 0.08), (7, (28, 50), (18, 32), 0.32, 0.0)],
        ring=(18, (22, 40), 0.28, 0.30)),
}


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], F)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def direction(az, el):
    return np.array([math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az)])


def blur(a, r):
    """方框模糊三次（接近高斯）；邊緣延伸"""
    r = max(1, int(round(r)))
    for ax in (0, 1, 0, 1, 0, 1):
        b = np.moveaxis(a, ax, 0)
        p = np.concatenate([np.repeat(b[:1], r + 1, 0), b, np.repeat(b[-1:], r, 0)]).astype(np.float64)
        c = np.cumsum(p, 0)
        a = np.moveaxis((c[2 * r + 1:] - c[:-2 * r - 1]) / (2 * r + 1), 0, ax)
    return a.astype(F)


def gradient(stops):
    """每列的底色：單調三次內插，沒有轉折線"""
    el = np.maximum((0.5 - (np.arange(H) + 0.5) / H) * 180, 0)
    x = np.array([s[0] for s in stops], float)
    y = np.array([rgb(s[1]) for s in stops], float)
    d = np.diff(y, axis=0) / np.diff(x)[:, None]
    m = np.zeros_like(y)
    m[0], m[-1] = d[0], 0  # 天頂收平，抬頭才不會看到一個尖點
    for i in range(1, len(x) - 1):
        same = d[i - 1] * d[i] > 0
        m[i] = np.where(same, 2 * d[i - 1] * d[i] / np.where(same, d[i - 1] + d[i], 1), 0)
    k = np.clip(np.searchsorted(x, el, 'right') - 1, 0, len(x) - 2)
    h = np.diff(x)[k][:, None]
    t = (el[:, None] - x[k][:, None]) / h
    return ((2 * t**3 - 3 * t**2 + 1) * y[k] + (t**3 - 2 * t**2 + t) * h * m[k]
            + (-2 * t**3 + 3 * t**2) * y[k + 1] + (t**3 - t**2) * h * m[k + 1]).astype(F)


def puffs(rng, aspect):
    """一朵雲的球（x, y, 深度, 半徑；雲寬＝1、底在 y=0）：主球排成中間高兩邊低，再長兩代小球"""
    out = []
    n = int(rng.integers(3, 6))
    peak = rng.uniform(-0.18, 0.18)
    for i in range(n):
        x = -0.34 + 0.68 * (i + 0.5) / n + rng.uniform(-0.03, 0.03)
        top = aspect * (1 - 0.72 * (abs(x - peak) / 0.52) ** 1.5) * rng.uniform(0.82, 1.08)
        r = max(0.085, min(top * 0.62, 0.24))
        out.append((x, max(r * 0.5, top - r), rng.uniform(-0.04, 0.04), r))
        if top > r * 2.2:  # 高的地方底下補一顆，免得中空
            out.append((x + rng.uniform(-0.05, 0.05), r * 0.6, 0.05, r * 1.1))
    for x, y, z, r in list(out):
        for _ in range(int(rng.integers(2, 5))):
            a = math.radians(rng.uniform(5, 175))
            q = r * rng.uniform(0.45, 0.7)
            out.append((x + math.cos(a) * r * 0.82, max(q * 0.45, y + math.sin(a) * r * 0.74), z + rng.uniform(-0.1, 0.35) * r, q))
    # 兩端拖出去的小球
    for s in (-1, 1):
        x = s * 0.36
        for q in (0.065, 0.045):
            x += s * rng.uniform(0.035, 0.055)
            out.append((x, q * 0.5, 0.0, q))
    return out


def draw_cloud(rng, width, aspect, light, colors, under):
    """回傳（顏色, 不透明度, 每單位像素, 底部所在列, 高）；width＝切平面上的寬度"""
    s = W / (2 * math.pi) * 1.1
    ps = puffs(rng, aspect)
    wpx = s * width
    top = max(y + r for _, y, _, r in ps)
    x0, y1, y0 = -0.58, top + 0.05, -0.07
    nx, ny = int(1.16 * wpx), int((y1 - y0) * wpx)
    X = (x0 + (np.arange(nx) + 0.5) / wpx).astype(F)
    Y = (y1 - (np.arange(ny) + 0.5) / wpx).astype(F)
    hgt = np.full((ny, nx), -0.3, F)
    edge = np.full((ny, nx), -1.0, F)
    SQ = 2.4  # 底線以下壓扁：平底、圓角
    for x, y, z, r in ps:
        i0, i1 = np.searchsorted(X, [x - r - 0.02, x + r + 0.02])
        yy = np.where(Y < 0, Y * SQ, Y) - y
        js = np.nonzero(np.abs(yy) < r + 0.02)[0]
        if not len(js):
            continue
        sl = (slice(js[0], js[-1] + 1), slice(i0, i1))
        d2 = (X[i0:i1] - x)[None] ** 2 + yy[js[0]:js[-1] + 1][:, None] ** 2
        hgt[sl] = np.maximum(hgt[sl], z + np.sqrt(np.maximum(r * r - d2, 0)) - 0.3 * (d2 > r * r))
        edge[sl] = np.maximum(edge[sl], r - np.sqrt(d2))
    alpha = step(-0.6 / wpx, 1.8 / wpx, edge)
    # 球與球的交界磨圓；凹進去的地方（比周圍低）壓暗一點
    hgt = np.maximum(hgt, -0.05)
    sm = blur(hgt, 0.014 * wpx)
    gy, gx = np.gradient(sm, 1 / wpx)
    n = 1 / np.sqrt(gx * gx + gy * gy + 1)
    lam = (-gx * light[0] + gy * light[1] + light[2]) * n
    hollow = np.clip((blur(hgt, 0.04 * wpx) - sm) * 6, -0.1, 0.22)
    up = np.clip(Y / top, 0, 1)[:, None]
    v = lam * 0.66 + up * 0.46 - hollow
    lit, mid, dark = colors
    a = step(0.22, 0.38, v)[..., None]
    b = step(0.52, 0.68, v)[..., None]
    col = dark + (mid - dark) * a + (lit - mid) * b
    col = col * (0.975 + 0.05 * np.clip(v, 0, 1))[..., None]
    if under is not None:
        g = step(0.75, 0.05, up) * step(-0.4, 0.5, -gy * n)
        col = col + (under[0] - col) * (g * under[1])[..., None]
    return col.astype(F), alpha.astype(F), wpx / width, y1 * wpx, nx, ny


def paste(img, cloud, az, el, haze, hcol, fade):
    """切平面上的雲投到天空圖（gnomonic）；fade＝底部往地平線淡掉（仰角度數，0＝不淡）"""
    _, _, s, base, nx, ny = cloud
    c = direction(az, el)
    right = np.array([-math.sin(az), 0, math.cos(az)])
    up = np.cross(right, c)
    up = up if up[1] > 0 else -up
    half = math.atan(nx / 2 / s)
    top = min(el + math.atan(base / s) + 0.02, math.radians(88))
    low = max(el - math.atan((ny - base) / s) - half * half * math.tan(el) - 0.05, 0)
    r0 = max(0, int((0.5 - top / math.pi) * H))
    r1 = min(H // 2, int((0.5 - low / math.pi) * H) + 1)
    span = min(math.pi, half / math.cos(top) + 0.03)
    k = int(span / (2 * math.pi) * W)
    xc = int(round((az / (2 * math.pi) + 0.5) * W))
    cols = np.arange(xc - k, xc + k) % W
    A = (((cols + 0.5) / W - 0.5) * 2 * math.pi).astype(F)
    ca, sa = np.cos(A), np.sin(A)
    c, right, up = c.astype(F), right.astype(F), up.astype(F)
    for y0 in range(r0, r1, ROWS):
        paste_rows(img, cloud, slice(y0, min(r1, y0 + ROWS)), cols, ca, sa, c, right, up, haze, hcol, fade)


def paste_rows(img, cloud, rows, cols, ca, sa, c, right, up, haze, hcol, fade):
    col, alpha, s, base, nx, ny = cloud
    E = ((0.5 - (np.arange(rows.start, rows.stop) + 0.5) / H) * math.pi).astype(F)
    ce, se = np.cos(E)[:, None], np.sin(E)[:, None]
    dx, dz = ce * ca, ce * sa
    w = np.maximum(dx * c[0] + se * c[1] + dz * c[2], 0.05)
    px = (dx * right[0] + dz * right[2]) / w * s + nx / 2 - 0.5
    py = base - (dx * up[0] + se * up[1] + dz * up[2]) / w * s - 0.5
    ok = (px >= 0) & (px < nx - 1) & (py >= 0) & (py < ny - 1)
    if not ok.any():
        return
    ix, iy = np.where(ok, px, 0).astype(int), np.where(ok, py, 0).astype(int)
    fx, fy = (px - ix).astype(F), (py - iy).astype(F)

    def sample(t):
        g = (lambda q: q[..., None]) if t.ndim == 3 else (lambda q: q)
        return ((t[iy, ix] * g(1 - fx) + t[iy, ix + 1] * g(fx)) * g(1 - fy)
                + (t[iy + 1, ix] * g(1 - fx) + t[iy + 1, ix + 1] * g(fx)) * g(fy))
    a = np.where(ok, sample(alpha), 0).astype(F)
    if fade:
        a = a * step(1.0, fade, np.degrees(E))[:, None]
    rgbs = sample(col)
    rgbs = rgbs + (hcol - rgbs) * haze
    sub = img[rows][:, cols]
    img[rows, cols] = (sub + (rgbs - sub) * a[..., None]).astype(F)


def angle_to(az, el, y0, y1):
    """每個像素離某方向的角度（度）"""
    d = direction(az, el)
    E = (0.5 - (np.arange(y0, y1) + 0.5) / H) * math.pi
    A = ((np.arange(W) + 0.5) / W - 0.5) * 2 * math.pi
    c = (np.cos(E)[:, None] * (np.cos(A) * d[0] + np.sin(A) * d[2])[None] + np.sin(E)[:, None] * d[1]).astype(F)
    return np.degrees(np.arccos(np.clip(c, -1, 1))).astype(F)


def draw_stars(img, rng, n):
    """星星：大小不一的圓點，最亮的加十字光芒；在切平面上畫，天頂不會拉長"""
    tint = [rgb('#ffffff'), rgb('#fff0c0'), rgb('#cfe0ff'), rgb('#ffd6f0')]
    for _ in range(n):
        el = math.asin(rng.uniform(math.sin(math.radians(9)), 0.999))
        az = rng.uniform(-math.pi, math.pi)
        b = rng.uniform() ** 3
        c = tint[int(rng.integers(0, 4))]
        r = 0.07 + 0.13 * b          # 度
        cross = b > 0.62
        ext = r * (5 if cross else 2)
        y = (0.5 - math.degrees(el) / 180) * H
        ry = int(ext * H / 180) + 2
        rx = min(W // 2, int(ext * H / 180 / math.cos(el)) + 2)
        ys = np.arange(max(0, int(y) - ry), min(H // 2, int(y) + ry + 1))
        xs = np.arange(int((az / 2 / math.pi + 0.5) * W) - rx, int((az / 2 / math.pi + 0.5) * W) + rx + 1)
        E = (0.5 - (ys + 0.5) / H) * math.pi
        A = ((xs + 0.5) / W - 0.5) * 2 * math.pi - az
        u = np.degrees(np.cos(E)[:, None] * np.sin(A)[None])
        v = np.degrees(np.sin(E)[:, None] * math.cos(el) - np.cos(E)[:, None] * np.cos(A)[None] * math.sin(el))
        a = step(r * 1.25, r * 0.6, np.hypot(u, v))
        if cross:
            a = np.maximum(a, step(1, 0, np.abs(u) / ext + np.abs(v) / (r * 0.7)))
            a = np.maximum(a, step(1, 0, np.abs(v) / ext + np.abs(u) / (r * 0.7)))
        a = a * (0.45 + 0.55 * b ** 0.5) * min(1, (math.degrees(el) - 6) / 14)
        xs = xs % W
        sub = img[ys][:, xs]
        img[np.ix_(ys, xs)] = (sub + (c - sub) * a[..., None]).astype(F)


def render(name):
    p = SKIES[name]
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    grad = gradient(p['grad'])
    hcol = rgb(p['grad'][0][1])
    img = np.repeat(grad[:, None, :], W, 1)
    half = H // 2
    if p.get('stars'):
        draw_stars(img, rng, p['stars'])
    sun = p.get('sun')
    if sun:
        saz, sel = math.atan2(sun['dir'][1], sun['dir'][0]), math.radians(sun['el'])
        gc, gs, gw = rgb(sun['glow'][0]), sun['glow'][1], sun['glow'][2]
        # 光暈：近的亮、遠的寬；靠地平線收掉，地平線那一圈才會維持霧色
        for y in range(0, half, ROWS):
            ang = angle_to(saz, sel, y, y + ROWS)
            E = ((0.5 - (np.arange(y, y + ROWS) + 0.5) / H) * 180).astype(F)
            g = (0.62 * np.exp(-(ang / (gw * 0.45)) ** 2) + 0.38 * np.exp(-(ang / (gw * 1.5)) ** 2)) * gs
            part = img[y:y + ROWS]
            part += (gc - part) * (g * step(0.5, 9, E)[:, None])[..., None]
    laz = saz if sun else math.atan2(p['light'][1], p['light'][0])
    colors = [rgb(c) for c in p['cloud']]
    under = (rgb(p['under'][0]), p['under'][1]) if 'under' in p else None

    def put(az, el, w, aspect, haze, fade):
        # 光從太陽那一側的上方來；背光的雲也留一點正面光，不會整朵黑掉
        L = np.array([math.sin(laz - az) * 0.62, 0.72, 0.42])
        L /= np.linalg.norm(L)
        c = draw_cloud(rng, 2 * math.tan(math.radians(w / 2)), aspect, L, colors, under)
        paste(img, c, az, el, haze, hcol, fade)

    def spread(n, jitter):
        o = rng.uniform(0, 2 * math.pi)
        return [o + (i + rng.uniform(-jitter, jitter)) * 2 * math.pi / n for i in range(n)]
    # 由高往低畫：近的（高、大）最後畫會蓋住遠雲，所以先畫地平線那圈
    n, ws, asp, haze = p['ring']
    for az in spread(n, 0.3):
        put(az, math.radians(rng.uniform(0.8, 2.6)), rng.uniform(*ws), asp * rng.uniform(0.75, 1.2), haze, 4.5)
    for n, els, ws, asp, haze in p['groups']:
        for az in spread(n, 0.32):
            el, w = rng.uniform(*els), rng.uniform(*ws)
            a = asp * rng.uniform(0.85, 1.15)
            if sun and sun['r']:  # 不要蓋住太陽
                mid = math.radians(el + w * a * 0.45)
                d = math.degrees(math.acos(np.clip(direction(az, mid) @ direction(saz, sel), -1, 1)))
                if d < w * 0.5 + sun['r'] + 2:
                    continue
            put(az, math.radians(el), w, a, haze, 0)
    for y in range(0, half, ROWS):
        part = img[y:y + ROWS]
        if sun:
            ang = angle_to(saz, sel, y, y + ROWS)
            r = sun['r']
            if r:
                disc = rgb(sun.get('disc', '#ffffff'))
                a = np.maximum(step(r * 1.04, r * 0.96, ang), 0.5 * np.exp(-np.maximum(ang - r, 0) / (r * 0.7)))
            else:  # 太陽被雲遮住：只有雲後透出來的一大片亮光
                disc, a = gc, 0.9 * np.exp(-(ang / (gw * 0.5)) ** 2)
            part += (disc - part) * a[..., None]
        # 固定種子的微小雜點（正負半階），漸層量化成 8 位元時不會出現色階
        part += rng.uniform(-0.5, 0.5, (ROWS, W, 1)).astype(F) / 255
    out = np.empty((H, W, 3), np.uint8)
    for y in range(0, H, ROWS):
        out[y:y + ROWS] = np.clip(img[y:y + ROWS], 0, 1) * 255 + 0.5
    return Image.fromarray(out)


def make(job):
    name, out = job
    im = render(name)
    fn = os.path.join(out, name + '.jpg')
    for q in range(90, 58, -3):
        im.save(fn, quality=q, optimize=True, progressive=True)
        if os.path.getsize(fn) <= MAX_KB * 1024:
            break
    return f'{name}: q{q} {os.path.getsize(fn) // 1024} KB'


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets', 'sky'))
    ap.add_argument('names', nargs='*')
    o = ap.parse_args()
    bad = [n for n in o.names if n not in SKIES]
    if bad:
        ap.error('沒有這個主題：' + ' '.join(bad))
    os.makedirs(o.out, exist_ok=True)
    with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as ex:
        for line in ex.map(make, [(n, o.out) for n in (o.names or SKIES)]):
            print(line)
