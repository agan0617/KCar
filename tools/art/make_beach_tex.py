"""椰林海灘場景物件的貼圖（全部程式畫，字樣與圖案都是原創的）。

用法（repo 根目錄，系統的 Python，要 numpy、Pillow）：python -X utf8 tools/art/make_beach_tex.py
輸出 assets_src/tex/：
  beach_wall.png   護牆內側的賽事字樣（16 公尺一輪、左右可拼接）
  beach_signs.png  旗幟、小攤布簾、招牌、橫幅的圖集（格子跟櫻花古都相同，見 tools/blender/sakura_kit.py 的 SIGN）
葉紋、花瓣、貼地陰影沿用 sakura_foliage／card／shade.png（灰階，顏色由頂點色決定）。
"""
import math
import os

from PIL import Image, ImageDraw

from make_sakura_tex import OUT, text, vtext

TEAL, WHITE, CORAL, SUN, NAVY, PINK, AQUA = '#0fa3b1', '#f1ead8', '#ff6b4a', '#ffc933', '#17486b', '#ff7fa5', '#7fe0e0'


def hibiscus(d, x, y, r, fill, core=SUN):
    """扶桑花：五片圓花瓣，中間一根花蕊。"""
    for i in range(5):
        a = math.radians(i * 72 - 90)
        cx, cy = x + r * .52 * math.cos(a), y + r * .52 * math.sin(a)
        d.ellipse((cx - r * .42, cy - r * .42, cx + r * .42, cy + r * .42), fill=fill)
    d.ellipse((x - r * .2, y - r * .2, x + r * .2, y + r * .2), fill=core)
    d.line((x, y, x + r * .42, y - r * .42), fill=core, width=max(1, int(r * .12)))


def sun(d, x, y, r, fill, core):
    for i in range(12):
        a = math.radians(i * 30)
        p = [(x + r * q * math.cos(a + w), y + r * q * math.sin(a + w)) for q, w in ((.62, -.2), (1.0, 0), (.62, .2))]
        d.polygon(p, fill=fill)
    d.ellipse((x - r * .56, y - r * .56, x + r * .56, y + r * .56), fill=core)


def waves(d, x0, x1, y, amp, period, bottom, fill):
    """一排浪：波浪線以下塗滿。"""
    pts = [(x, y + amp * math.sin(2 * math.pi * (x - x0) / period)) for x in range(int(x0), int(x1) + 1, 2)]
    d.polygon(pts + [(x1, bottom), (x0, bottom)], fill=fill)


def wall():
    S, w, h = 2, 2048, 128
    im = Image.new('RGB', (w * S, h * S), TEAL)
    d = ImageDraw.Draw(im)
    k = lambda v: int(v * S)  # noqa: E731
    for x0, x1, bg in ((0, 760, TEAL), (760, 1450, WHITE), (1450, 2048, CORAL)):
        d.rectangle((k(x0), 0, k(x1), h * S), fill=bg)
    sun(d, k(96), k(62), k(50), SUN, WHITE)
    text(d, (k(420), k(58)), 'KOMUGI GP', k(92), WHITE)
    for x in (869, 1351):  # 花的左右寬是半徑的 0.92 倍；斜紋下緣到 790、上緣到 818，字從 920 到 1290，右邊斜紋從 1410 開始
        hibiscus(d, k(x), k(60), k(40), PINK)
    text(d, (k(1106), k(56)), '椰林海灘', k(94), NAVY)
    sun(d, k(1557), k(60), k(30), SUN, WHITE)  # 太陽到 1587、字從 1601 開始；兩側斜紋之間只有約 440 像素，字再大就會疊到
    text(d, (k(1773), k(58)), 'SPLASH!', k(78), WHITE)
    for x0, cs in ((700, (SUN, WHITE, CORAL)), (1410, (TEAL, SUN, CORAL)), (1950, (SUN, WHITE, TEAL))):  # 分隔的斜紋
        for i, c in enumerate(cs):
            x = x0 + i * 30
            d.polygon([(k(x), h * S), (k(x + 30), h * S), (k(x + 58), 0), (k(x + 28), 0)], fill=c)
    waves(d, 0, w * S, k(112), k(5), w * S / 32, h * S, AQUA)
    waves(d, 0, w * S, k(119), k(4), w * S / 32, h * S, NAVY)
    d.rectangle((0, 0, w * S, k(6)), fill=SUN)
    im.resize((w, h), Image.LANCZOS).quantize(48, dither=Image.Dither.NONE).save(f'{OUT}/beach_wall.png', optimize=True)


def signs():
    """1024×512；格子（像素）要跟 sakura_kit.py 的 SIGN 一致。"""
    S = 2
    im = Image.new('RGB', (1024 * S, 512 * S), WHITE)
    d = ImageDraw.Draw(im)

    def cell(x, y, w, h, bg):
        d.rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), fill=bg)
        return lambda px, py: ((x + px) * S, (y + py) * S)
    # 直式旗 128×384 ×4
    for i, (bg, fg, tx, mark) in enumerate(((TEAL, WHITE, '乘風破浪', SUN), (SUN, NAVY, '椰林大賽', CORAL), (CORAL, WHITE, '小麥加油', SUN), (NAVY, WHITE, '衝浪甩尾', PINK))):
        p = cell(i * 128, 0, 128, 384, bg)
        cx, cy = p(64, 56)
        (hibiscus if i % 2 else sun)(d, cx, cy, 44 * S, mark, WHITE)
        vtext(d, cx, p(0, 108)[1], p(0, 338)[1], tx, 62 * S, fg)
        x0, y1 = p(0, 384)
        waves(d, x0, x0 + 128 * S - 1, p(0, 356)[1], 6 * S, 64 * S, y1 - 1, mark)
    # 小攤布簾 128×128 ×4
    for i, (bg, fg, tx) in enumerate(((TEAL, WHITE, '冰'), (CORAL, WHITE, '椰子'), (SUN, NAVY, '果汁'), (PINK, WHITE, '衝浪'))):
        p = cell(i * 128, 384, 128, 128, bg)
        n = len(tx)
        for j, c in enumerate(tx):
            text(d, p(64 + (j - (n - 1) / 2) * 56, 58), c, (74 if n == 1 else 54) * S, fg)
        d.rectangle((*p(0, 0), *p(128, 10)), fill=fg)
        x0, y1 = p(0, 128)
        waves(d, x0, x0 + 128 * S - 1, p(0, 116)[1], 5 * S, 32 * S, y1 - 1, fg)
    # 起點橫幅 512×128
    p = cell(512, 0, 512, 128, TEAL)
    x0, y1 = p(0, 128)
    waves(d, x0, x0 + 512 * S - 1, p(0, 106)[1], 7 * S, 64 * S, y1 - 1, NAVY)
    text(d, p(256, 58), 'KOMUGI GP', 54 * S, WHITE)
    sun(d, *p(50, 58), 38 * S, SUN, WHITE)
    hibiscus(d, *p(462, 58), 40 * S, PINK)
    d.rectangle((*p(3, 3), *p(508, 124)), outline=SUN, width=5 * S)
    # 看台布幕（藍白）512×64
    for i in range(16):
        cell(512 + i * 32, 128, 32, 64, TEAL if i % 2 == 0 else WHITE)
    # 招牌 256×96 ×4
    for i, (tx, bg, fg) in enumerate((('彩虹冰舖', NAVY, SUN), ('椰子小棧', '#a5623a', WHITE), ('浪花果汁', CORAL, WHITE), ('海風衝浪', TEAL, WHITE))):
        p = cell(512 + (i % 2) * 256, 192 + (i // 2) * 96, 256, 96, bg)
        d.rectangle((*p(5, 5), *p(250, 90)), outline=fg, width=4 * S)
        text(d, p(128, 44), tx, 50 * S, fg)
    # 燈籠 256×128：暖橘，扶桑花
    p = cell(512, 384, 256, 128, '#ffb03a')
    for y in range(8, 128, 15):
        d.rectangle((*p(0, y), *p(256, y + 2)), fill='#ee8a24')
    for x in (64, 192):
        hibiscus(d, *p(x, 64), 42 * S, WHITE, CORAL)
    p = cell(768, 384, 256, 128, WHITE)
    sun(d, *p(128, 64), 56 * S, CORAL, SUN)
    im.resize((1024, 512), Image.LANCZOS).quantize(64, dither=Image.Dither.NONE).save(f'{OUT}/beach_signs.png', optimize=True)


if __name__ == '__main__':
    wall()
    signs()
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in ('beach_wall.png', 'beach_signs.png')})
