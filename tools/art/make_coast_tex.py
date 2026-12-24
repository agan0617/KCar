"""斷崖海岸場景物件的貼圖（全部程式畫，字樣與圖案都是原創的）。港口風：深藍、白、橘紅。

用法（repo 根目錄，系統的 Python，要 numpy、Pillow）：python -X utf8 tools/art/make_coast_tex.py
輸出 assets_src/tex/：
  coast_wall.png   護牆內側的賽事字樣（16 公尺一輪、左右可拼接）：KOMUGI GP｜斷崖海岸｜CLIFF COAST
  coast_signs.png  旗幟、小攤布簾、招牌、橫幅的圖集（格子跟櫻花古都相同，見 tools/blender/sakura_kit.py 的 SIGN）
"""
import math
import os

from PIL import Image, ImageDraw

from make_beach_tex import waves
from make_sakura_tex import OUT, font, text, vtext

NAVY, WHITE, ORANGE, SKY, DEEP, ROPE = '#123a6b', '#f6f1e4', '#f2572b', '#7cc6ea', '#0b2747', '#e8b95a'


def anchor(d, x, y, r, fill):
    """船錨：圓環、橫桿、直桿、兩隻往上彎的爪。(x, y)＝中心、r＝半高。"""
    w = max(2, int(r * .24))
    d.ellipse((x - r * .27, y - r, x + r * .27, y - r * .46), outline=fill, width=w)
    d.line((x, y - r * .5, x, y + r * .88), fill=fill, width=w)
    d.line((x - r * .48, y - r * .24, x + r * .48, y - r * .24), fill=fill, width=w)
    d.arc((x - r * .8, y - r * .62, x + r * .8, y + r * .98), 12, 168, fill=fill, width=w)
    for s in (-1, 1):
        d.polygon([(x + s * r * .98, y + r * .36), (x + s * r * .86, y - r * .08), (x + s * r * .5, y + r * .3)], fill=fill)


def buoy(d, x, y, r, a, b):
    """救生圈：兩色相間。"""
    for i in range(8):
        d.pieslice((x - r, y - r, x + r, y + r), i * 45 - 22, i * 45 + 23, fill=a if i % 2 else b)


def wall():
    S, w, h = 2, 2048, 128
    im = Image.new('RGB', (w * S, h * S), NAVY)
    d = ImageDraw.Draw(im)
    k = lambda v: int(v * S)  # noqa: E731
    BLOCK = ((0, 730, NAVY, WHITE, 'KOMUGI GP', 82), (730, 1330, WHITE, NAVY, '斷崖海岸', 92), (1330, 2048, ORANGE, WHITE, 'CLIFF COAST', 72))
    for x0, x1, bg, fg, tx, size in BLOCK:
        d.rectangle((k(x0), 0, k(x1), h * S), fill=bg)
        c, half = (x0 + x1) / 2 + 14, (font(k(size)).getbbox(tx)[2] - font(k(size)).getbbox(tx)[0]) / S / 2
        text(d, (k(c), k(56)), tx, k(size), fg)
        for s in (-1, 1):                          # 字的兩旁各一個船錨，跟字、跟分隔條至少隔 12 像素
            x = c + s * (half + 14 + 34)
            anchor(d, k(x), k(58), k(34), ORANGE if bg == WHITE else ROPE if bg == NAVY else NAVY)
            assert x0 + 30 + 12 <= x - 34 and x + 34 <= x1 - 12, (tx, x0, x - 34, x + 34, x1)
    for x0, cs in ((0, (ORANGE, WHITE)), (730, (ORANGE, NAVY)), (1330, (NAVY, WHITE))):   # 分隔的直條（跟船身的水線漆一樣）
        for i, c in enumerate(cs):
            d.rectangle((k(x0 + i * 13), 0, k(x0 + i * 13 + 13) - 1, h * S), fill=c)
    waves(d, 0, w * S, k(112), k(5), w * S / 32, h * S, SKY)
    waves(d, 0, w * S, k(119), k(4), w * S / 32, h * S, DEEP)
    d.rectangle((0, 0, w * S, k(6)), fill=ORANGE)
    im.resize((w, h), Image.LANCZOS).quantize(48, dither=Image.Dither.NONE).save(f'{OUT}/coast_wall.png', optimize=True)


def signs():
    """1024×512；格子（像素）要跟 sakura_kit.py 的 SIGN 一致。"""
    S = 2
    im = Image.new('RGB', (1024 * S, 512 * S), WHITE)
    d = ImageDraw.Draw(im)

    def cell(x, y, w, h, bg):
        d.rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), fill=bg)
        return lambda px, py: ((x + px) * S, (y + py) * S)
    for i, (bg, fg, tx, mark) in enumerate(((NAVY, WHITE, '一路順風', ORANGE), (ORANGE, WHITE, '斷崖衝刺', NAVY), (WHITE, NAVY, '小麥加油', ORANGE), (SKY, DEEP, '港口大賽', WHITE))):
        p = cell(i * 128, 0, 128, 384, bg)
        cx, cy = p(64, 56)
        anchor(d, cx, cy, 42 * S, mark) if i % 2 == 0 else buoy(d, cx, cy, 40 * S, WHITE, mark)
        if i % 2:
            d.ellipse((cx - 18 * S, cy - 18 * S, cx + 18 * S, cy + 18 * S), fill=bg)
        vtext(d, cx, p(0, 108)[1], p(0, 338)[1], tx, 62 * S, fg)
        x0, y1 = p(0, 384)
        waves(d, x0, x0 + 128 * S - 1, p(0, 356)[1], 6 * S, 64 * S, y1 - 1, mark)
    for i, (bg, fg, tx) in enumerate(((NAVY, WHITE, '魚'), (ORANGE, WHITE, '海鮮'), (WHITE, NAVY, '烤魷'), (SKY, DEEP, '釣具'))):
        p = cell(i * 128, 384, 128, 128, bg)
        n = len(tx)
        for j, c in enumerate(tx):
            text(d, p(64 + (j - (n - 1) / 2) * 56, 58), c, (74 if n == 1 else 54) * S, fg)
        d.rectangle((*p(0, 0), *p(128, 10)), fill=fg)
        x0, y1 = p(0, 128)
        waves(d, x0, x0 + 128 * S - 1, p(0, 116)[1], 5 * S, 32 * S, y1 - 1, fg)
    p = cell(512, 0, 512, 128, NAVY)
    x0, y1 = p(0, 128)
    waves(d, x0, x0 + 512 * S - 1, p(0, 108)[1], 6 * S, 64 * S, y1 - 1, ORANGE)
    text(d, p(256, 56), 'KOMUGI GP', 52 * S, WHITE)
    for x in (46, 466):
        anchor(d, *p(x, 58), 34 * S, ROPE)
    d.rectangle((*p(3, 3), *p(508, 124)), outline=ORANGE, width=5 * S)
    for i in range(16):
        cell(512 + i * 32, 128, 32, 64, NAVY if i % 2 == 0 else WHITE)
    for i, (tx, bg, fg) in enumerate((('鯨魚食堂', NAVY, WHITE), ('港口鮮魚', ORANGE, WHITE), ('船長釣具', '#2e7d8c', WHITE), ('斷崖海岸', NAVY, ROPE))):
        p = cell(512 + (i % 2) * 256, 192 + (i // 2) * 96, 256, 96, bg)
        d.rectangle((*p(5, 5), *p(250, 90)), outline=fg, width=4 * S)
        text(d, p(128, 44), tx, 50 * S, fg)
    p = cell(512, 384, 256, 128, '#ffcf6b')                      # 漁船燈：暖黃、藍色船錨
    for y in range(8, 128, 15):
        d.rectangle((*p(0, y), *p(256, y + 2)), fill='#eda93a')
    for x in (64, 192):
        anchor(d, *p(x, 64), 38 * S, NAVY)
    p = cell(768, 384, 256, 128, WHITE)
    buoy(d, *p(128, 64), 54 * S, ORANGE, WHITE)
    d.ellipse((*p(100, 36), *p(156, 92)), fill=NAVY)
    im.resize((1024, 512), Image.LANCZOS).quantize(64, dither=Image.Dither.NONE).save(f'{OUT}/coast_signs.png', optimize=True)


if __name__ == '__main__':
    wall()
    signs()
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in ('coast_wall.png', 'coast_signs.png')})
