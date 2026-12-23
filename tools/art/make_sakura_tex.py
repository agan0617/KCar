"""櫻花古都場景物件的貼圖（全部程式畫，字樣與圖案都是原創的）。

用法（repo 根目錄，系統的 Python，要 numpy、Pillow）：python -X utf8 tools/art/make_sakura_tex.py
輸出 assets_src/tex/：
  sakura_foliage.png  葉／花的紋路（灰階、可拼接）：樹冠、花叢共用，顏色由頂點色決定
  sakura_card.png     一小叢花瓣（透明底）：貼在樹冠外緣，輪廓才蓬鬆
  sakura_roof.png     本瓦葺屋瓦（灰階、可拼接）
  sakura_wall.png     護牆內側的賽事字樣（16 公尺一輪、左右可拼接）；sakura_wall_river／hill／torii 是別的路段用的配色與字樣
  sakura_signs.png    旗幟、暖簾、招牌、橫幅的圖集（格子位置見 tools/blender/sakura_kit.py 的 SIGN）
  sakura_shade.png    物件貼地處的柔邊陰影（透明底）
字型：Noto Sans／Serif TC（SIL OFL），只用來畫成圖，字型檔不進 repo。
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets_src', 'tex'))
FONTS = 'C:/Windows/Fonts/'
RED, WHITE, PINK, NAVY, GOLD, DEEP = '#d8303a', '#fff8ef', '#ff8fb4', '#27406e', '#ffc83d', '#a81d3a'


def font(size, serif=False, wght=900):
    f = ImageFont.truetype(FONTS + ('NotoSerifTC-VF.ttf' if serif else 'NotoSansTC-VF.ttf'), size)
    f.set_variation_by_axes([wght])
    return f


def text(d, xy, s, size, fill, serif=False, **k):
    d.text(xy, s, font=font(size, serif), fill=fill, anchor='mm', **k)


def vtext(d, x, y0, y1, s, size, fill, serif=False, **k):
    """直書：字平均分在 y0～y1。"""
    st = (y1 - y0) / len(s)
    for i, c in enumerate(s):
        text(d, (x, y0 + st * (i + 0.5)), c, size, fill, serif, **k)


def petals(d, x, y, r, fill, core=None, rot=-90):
    """五瓣櫻花，花瓣前端有缺口。"""
    for i in range(5):
        a = math.radians(rot + i * 72)
        pts = []
        for t, w in ((0.12, 0.0), (0.45, 0.30), (0.78, 0.34), (1.0, 0.16), (0.88, 0.0), (1.0, -0.16), (0.78, -0.34), (0.45, -0.30)):
            pts.append((x + r * (t * math.cos(a) - w * math.sin(a)), y + r * (t * math.sin(a) + w * math.cos(a))))
        d.polygon(pts, fill=fill)
    if core:
        d.ellipse((x - r * .16, y - r * .16, x + r * .16, y + r * .16), fill=core)


def paw(d, x, y, r, fill):
    """賽事標誌：柴犬腳印。"""
    d.ellipse((x - r * .55, y - r * .15, x + r * .55, y + r * .75), fill=fill)
    for dx, dy, s in ((-.68, -.12, .22), (-.27, -.5, .25), (.27, -.5, .25), (.68, -.12, .22)):
        d.ellipse((x + r * (dx - s), y + r * (dy - s * 1.25), x + r * (dx + s), y + r * (dy + s * 1.25)), fill=fill)


def emblem(d, x, y, r, a, b):
    petals(d, x, y, r, a)
    paw(d, x, y - r * .04, r * .46, b)


def foliage(n=256):
    rnd = random.Random(5)
    S = 2
    im = Image.new('L', (n * S, n * S), 226)
    d = ImageDraw.Draw(im)
    for k in range(900):
        x, y, r = rnd.uniform(0, n * S), rnd.uniform(0, n * S), rnd.uniform(9, 17) * S / 2
        v = int(min(255, 208 + 47 * k / 900 + rnd.uniform(-9, 9)))
        a = rnd.uniform(0, 360)
        for ox in (-n * S, 0, n * S):
            for oy in (-n * S, 0, n * S):
                if -40 < x + ox < n * S + 40 and -40 < y + oy < n * S + 40:
                    petals(d, x + ox, y + oy, r, v, max(0, v - 24), a)
    im.resize((n, n), Image.LANCZOS).convert('RGB').save(f'{OUT}/sakura_foliage.png', optimize=True)


def card(n=128):
    rnd = random.Random(8)
    S = 4
    im = Image.new('RGBA', (n * S, n * S), (225, 225, 225, 0))
    d = ImageDraw.Draw(im)
    for k in range(46):
        a, q = rnd.uniform(0, 6.28), math.sqrt(rnd.random()) * 0.37
        v = int(214 + 41 * k / 46)
        petals(d, n * S * (.5 + q * math.cos(a)), n * S * (.5 + q * math.sin(a)), n * S * rnd.uniform(.09, .125), (v, v, v, 255), (v - 26, v - 26, v - 26, 255), rnd.uniform(0, 360))
    im.resize((n, n), Image.LANCZOS).save(f'{OUT}/sakura_card.png', optimize=True)


def roof(n=128):
    """u 一格＝一列筒瓦＋一列平瓦，v 一格＝兩片瓦的長度。"""
    u = (np.arange(n) + .5) / n
    v = (np.arange(n) + .5) / n
    U, V = np.meshgrid(u, v)
    x = np.abs(U - .5) / .2                               # 中間是筒瓦（圓），兩旁是平瓦（凹）
    round_ = np.where(x < 1, .72 + .28 * np.sqrt(np.clip(1 - x ** 2, 0, 1)), .74 - .20 * np.sin(np.clip((np.abs(U - .5) - .2) / .3, 0, 1) * math.pi) ** 1)
    gap = np.exp(-((np.abs(U - .5) - .2) / .025) ** 2) * .34
    t = (V * 2) % 1
    lap = np.where(t > .88, .55, 1.0) * (.9 + .12 * t)   # 每片瓦的下緣有一道陰影
    im = np.clip((round_ - gap) * lap, 0, 1)
    Image.fromarray((im * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.6)).convert('RGB').save(f'{OUT}/sakura_roof.png', optimize=True)


# 護牆字樣：檔名 → (字樣一, 字樣二, 字樣三), 三塊底色, 三塊字色, 標誌色, 斜紋色
WALLS = {
    'wall': (('KOMUGI GP', '櫻花古都', 'SAKURA'), (WHITE, RED, NAVY), (RED, WHITE, WHITE), PINK, (RED, GOLD, NAVY, PINK)),
    'wall_river': (('RIVERSIDE', '城下河岸', 'HANAMI'), (NAVY, WHITE, '#3a8fb7'), (WHITE, NAVY, WHITE), PINK, (PINK, WHITE, NAVY, PINK)),
    'wall_hill': (('PAGODA HILL', '五重塔坂', 'KOMUGI'), ('#2f6b4f', '#fff1cf', DEEP), ('#ffe9b8', '#2f6b4f', WHITE), GOLD, (GOLD, WHITE, DEEP, GOLD)),
    'wall_torii': (('TORII ROAD', '千本鳥居', 'DRIFT'), ('#e2582a', '#2b2530', GOLD), (WHITE, GOLD, '#8f2a14'), WHITE, (WHITE, GOLD, '#e2582a', WHITE)),
}


def wall(name):
    (t1, t2, t3), (b1, b2, b3), (c1, c2, c3), mark, sl = WALLS[name]
    S, w, h = 2, 2048, 128
    im = Image.new('RGB', (w * S, h * S), b1 if name != 'wall' else WHITE)
    d = ImageDraw.Draw(im)
    k = lambda v: int(v * S)  # noqa: E731

    def panel(x0, x1, bg):
        d.rectangle((k(x0), 0, k(x1), h * S), fill=bg)

    def slash(x0, n, c0, c1):
        for i in range(n):
            x = x0 + i * 32
            d.polygon([(k(x), h * S), (k(x + 16), h * S), (k(x + 44), 0), (k(x + 28), 0)], fill=c0 if i % 2 == 0 else c1)
    panel(0, 768, b1)
    emblem(d, k(92), k(66), k(50), mark, b1)
    text(d, (k(415), k(62)), t1, k(92 if len(t1) < 11 else 78), c1)
    slash(706, 5, sl[0], sl[1])
    panel(860, 1500, b2)
    text(d, (k(1180), k(60)), t2, k(96), c2)
    for x in (926, 1434):
        petals(d, k(x), k(66), k(40), PINK, GOLD)
    slash(1486, 4, sl[2], sl[3])
    panel(1640, 2048, b3)
    text(d, (k(1882), k(62)), t3, k(72), c3)
    paw(d, k(1692), k(60), k(27), GOLD if b3 != GOLD else c3)
    for y0, y1, c in ((0, 7, GOLD), (h - 9, h, DEEP)):
        d.rectangle((0, k(y0), w * S, k(y1)), fill=c)
    im.resize((w, h), Image.LANCZOS).quantize(48, dither=Image.Dither.NONE).save(f'{OUT}/sakura_{name}.png', optimize=True)


def signs():
    """1024×512；格子（像素）要跟 sakura_kit.py 的 SIGN 一致。"""
    S = 2
    im = Image.new('RGB', (1024 * S, 512 * S), WHITE)
    d = ImageDraw.Draw(im)

    def cell(x, y, w, h, bg):
        d.rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), fill=bg)
        return lambda px, py: ((x + px) * S, (y + py) * S)
    # 直式旗（幟）128×384 ×4
    for i, (bg, fg, tx, mark) in enumerate(((RED, WHITE, '櫻都大賽', PINK), (WHITE, RED, '小麥加油', RED), (NAVY, WHITE, '全速前進', GOLD), (PINK, WHITE, '花見祭典', DEEP))):
        p = cell(i * 128, 0, 128, 384, bg)
        cx, cy = p(64, 54)
        emblem(d, cx, cy, 44 * S, mark, bg)
        vtext(d, cx, p(0, 104)[1], p(0, 350)[1], tx, 62 * S, fg, True)
        a, b = p(0, 360), p(128, 384)
        d.rectangle((*a, *b), fill=mark)
    # 暖簾 128×96 ×4
    for i, (bg, fg, tx) in enumerate(((NAVY, WHITE, '茶'), (DEEP, WHITE, '糰子'), ('#3f7a55', WHITE, '抹茶'), ('#e08a2e', WHITE, '麵'))):
        p = cell(i * 128, 384, 128, 128, bg)
        n = len(tx)
        for j, c in enumerate(tx):
            text(d, p(64 + (j - (n - 1) / 2) * 56, 58), c, (74 if n == 1 else 54) * S, fg, True)
        for x in (43, 85):
            d.rectangle((*p(x - 1, 40), *p(x + 1, 128)), fill=tuple(int(v * .55) for v in Image.new('RGB', (1, 1), bg).getpixel((0, 0))))
        d.rectangle((*p(0, 0), *p(128, 10)), fill=fg)
    # 起點橫幅 512×128
    p = cell(512, 0, 512, 128, DEEP)
    d.rectangle((*p(6, 6), *p(506, 122)), outline=GOLD, width=5 * S)
    text(d, p(256, 60), 'KOMUGI GP', 58 * S, WHITE)
    for x in (52, 460):
        emblem(d, *p(x, 64), 34 * S, PINK, DEEP)
    # 看台布幕（紅白）512×64
    for i in range(16):
        cell(512 + i * 32, 128, 32, 64, RED if i % 2 == 0 else WHITE)
    # 木招牌 256×96 ×4
    for i, (tx, bg, fg) in enumerate((('花見茶屋', '#6b4630', '#ffe9b8'), ('柴犬糰子', '#8a5a36', '#fff3d6'), ('古都湯', '#4d352a', '#ffd98a'), ('風車屋', '#7a4c30', '#fff3d6'))):
        p = cell(512 + (i % 2) * 256, 192 + (i // 2) * 96, 256, 96, bg)
        d.rectangle((*p(5, 5), *p(250, 90)), outline=fg, width=3 * S)
        text(d, p(128, 44), tx, 50 * S, fg, True)
    # 提燈 256×128：上下深、中間亮，一個標誌
    p = cell(512, 384, 256, 128, '#ff5a3c')
    for y in range(8, 128, 15):
        d.rectangle((*p(0, y), *p(256, y + 2)), fill='#d63a24')
    for x in (64, 192):
        petals(d, *p(x, 64), 40 * S, WHITE)
    # 觀眾席的旗海（小旗）256×128
    p = cell(768, 384, 256, 128, WHITE)
    emblem(d, *p(128, 64), 54 * S, RED, WHITE)
    im.resize((1024, 512), Image.LANCZOS).quantize(64, dither=Image.Dither.NONE).save(f'{OUT}/sakura_signs.png', optimize=True)


def shade(n=64):
    y, x = np.mgrid[0:n, 0:n]
    r = np.hypot(x - (n - 1) / 2, y - (n - 1) / 2) / (n / 2)
    a = np.clip(1 - r, 0, 1)
    a = a * a * (3 - 2 * a)
    a = np.clip(a * 1.5, 0, 1) * .62
    im = np.zeros((n, n, 4), np.uint8)
    im[..., :3] = (38, 34, 52)
    im[..., 3] = (a * 255).astype(np.uint8)
    Image.fromarray(im).save(f'{OUT}/sakura_shade.png', optimize=True)


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    for fn in (foliage, card, roof, signs, shade):
        fn()
    for name in WALLS:
        wall(name)
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in sorted(os.listdir(OUT))})
