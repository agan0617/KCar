"""楓紅峽谷場景物件的貼圖（全部程式畫，字樣與圖案都是原創的）。秋收市集：深紅、米白、金黃。

用法（repo 根目錄，系統的 Python，要 numpy、Pillow）：python -X utf8 tools/art/make_canyon_tex.py
輸出 assets_src/tex/：
  canyon_wall.png   護牆內側的賽事字樣（16 公尺一輪、左右可拼接）：KOMUGI GP｜楓紅峽谷｜MAPLE CANYON
  canyon_signs.png  旗幟、小攤布簾、招牌、橫幅的圖集（格子跟櫻花古都相同，見 tools/blender/sakura_kit.py 的 SIGN）
  canyon_litter.png 落葉與矮灌木的圖集：上面三條是滿地楓葉（邊緣透明，沿著葉片的輪廓），接著一排單片的楓葉，最下面四格是開花的矮灌木
"""
import math
import os
import random

from PIL import Image, ImageDraw

from make_sakura_tex import OUT, font, text, vtext

RED, CREAM, GOLD, DARK, ORANGE, GREEN = '#9c1c20', '#fbf1d9', '#f0ae30', '#4a2a1c', '#d9581f', '#3f6b45'
# 楓葉的右半邊（中心在原點、半高 1），左半邊鏡射；立體的那一片（canyon_kit.py 的 leaf）也是這個形狀
LEAF = [(0, 1.0), (.17, .62), (.36, .72), (.30, .30), (.52, .52), (.60, .38), (.92, .42), (.80, .18), (.92, .06), (.50, -.28), (.56, -.46), (.07, -.40), (.07, -.95)]


def leaf(d, x, y, r, fill):
    d.polygon([(x + px * r, y - py * r) for px, py in LEAF + [(-px, py) for px, py in LEAF[:0:-1]]], fill=fill)


def acorn(d, x, y, r, fill, gap):
    """橡果：上面的帽子跟下面的果實中間留一條底色。"""
    d.line((x, y - r, x + r * .1, y - r * .6), fill=fill, width=max(2, int(r * .2)))
    d.pieslice((x - r * .72, y - r * .78, x + r * .72, y + r * .5), 180, 360, fill=fill)
    d.pieslice((x - r * .6, y - r * 1.02, x + r * .6, y + r * .98), 0, 180, fill=fill)
    d.polygon([(x - r * .3, y + r * .78), (x + r * .3, y + r * .78), (x, y + r * 1.08)], fill=fill)
    d.rectangle((x - r, y - r * .13, x + r, y + r * .03), fill=gap)


def scallop(d, x0, x1, y, step, bottom, fill):
    """一排圓弧邊（布邊、落葉邊）。"""
    n = max(1, round((x1 - x0) / step))
    w = (x1 - x0) / n
    for i in range(n):
        d.ellipse((x0 + w * i, y, x0 + w * (i + 1), y + w), fill=fill)
    d.rectangle((x0, y + w / 2, x1, bottom), fill=fill)


def wall():
    S, w, h = 2, 2048, 128
    im = Image.new('RGB', (w * S, h * S), RED)
    d = ImageDraw.Draw(im)
    k = lambda v: int(v * S)  # noqa: E731
    BLOCK = ((0, 730, RED, CREAM, GOLD, 'KOMUGI GP', 82, leaf), (730, 1330, CREAM, RED, GOLD, '楓紅峽谷', 92, acorn), (1330, 2048, GOLD, RED, CREAM, 'MAPLE CANYON', 60, leaf))
    for x0, x1, bg, fg, mark, tx, size, draw in BLOCK:
        d.rectangle((k(x0), 0, k(x1), h * S), fill=bg)
        c, half = (x0 + x1) / 2 + 14, (font(k(size)).getbbox(tx)[2] - font(k(size)).getbbox(tx)[0]) / S / 2
        text(d, (k(c), k(57)), tx, k(size), fg)
        for s in (-1, 1):                          # 字的兩旁各一個圖案，跟字、跟分隔條至少隔 12 像素
            x, r = c + s * (half + 14 + 36), 38 if draw is leaf else 34
            draw(d, k(x), k(58), k(r), mark, *(() if draw is leaf else (bg,)))
            assert x0 + 30 + 12 <= x - 36 and x + 36 <= x1 - 12, (tx, x0, x - 36, x + 36, x1)
    for x0, cs in ((0, (GOLD, CREAM)), (730, (GOLD, RED)), (1330, (RED, CREAM))):   # 分隔的直條
        for i, c in enumerate(cs):
            d.rectangle((k(x0 + i * 13), 0, k(x0 + i * 13 + 13) - 1, h * S), fill=c)
    d.rectangle((0, k(110), w * S, h * S), fill=DARK)
    scallop(d, 0, w * S, k(109), k(16), k(118), ORANGE)
    d.rectangle((0, k(119), w * S, h * S), fill=DARK)
    d.rectangle((0, 0, w * S, k(6)), fill=GOLD)
    im.resize((w, h), Image.LANCZOS).quantize(48, dither=Image.Dither.NONE).save(f'{OUT}/canyon_wall.png', optimize=True)


def signs():
    """1024×512；格子（像素）要跟 sakura_kit.py 的 SIGN 一致。"""
    S = 2
    im = Image.new('RGB', (1024 * S, 512 * S), CREAM)
    d = ImageDraw.Draw(im)

    def cell(x, y, w, h, bg):
        d.rectangle((x * S, y * S, (x + w) * S - 1, (y + h) * S - 1), fill=bg)
        return lambda px, py: ((x + px) * S, (y + py) * S)
    for i, (bg, fg, tx, mark) in enumerate(((RED, CREAM, '楓紅大賽', GOLD), (GOLD, DARK, '秋收祭典', RED), (CREAM, RED, '小麥加油', ORANGE), (ORANGE, CREAM, '峽谷衝刺', CREAM))):
        p = cell(i * 128, 0, 128, 384, bg)
        cx, cy = p(64, 58)
        leaf(d, cx, cy, 44 * S, mark) if i % 2 == 0 else acorn(d, cx, cy, 40 * S, mark, bg)
        vtext(d, cx, p(0, 108)[1], p(0, 338)[1], tx, 62 * S, fg)
        x0, y1 = p(0, 384)
        scallop(d, x0, x0 + 128 * S - 1, p(0, 350)[1], 32 * S, y1 - 1, mark)
    for i, (bg, fg, tx) in enumerate(((RED, CREAM, '栗子'), (ORANGE, CREAM, '柿子'), (CREAM, RED, '熱茶'), (GOLD, DARK, '南瓜'))):
        p = cell(i * 128, 384, 128, 128, bg)
        for j, c in enumerate(tx):
            text(d, p(64 + (j - .5) * 56, 58), c, 54 * S, fg)
        d.rectangle((*p(0, 0), *p(128, 10)), fill=fg)
        x0, y1 = p(0, 128)
        scallop(d, x0, x0 + 128 * S - 1, p(0, 110)[1], 16 * S, y1 - 1, fg)
    p = cell(512, 0, 512, 128, RED)
    text(d, p(256, 60), 'KOMUGI GP', 56 * S, CREAM)
    for x in (48, 464):
        leaf(d, *p(x, 64), 38 * S, GOLD)
    d.rectangle((*p(3, 3), *p(508, 124)), outline=GOLD, width=5 * S)
    for i in range(16):
        cell(512 + i * 32, 128, 32, 64, RED if i % 2 == 0 else CREAM)
    for i, (tx, bg, fg) in enumerate((('糖炒栗子', RED, CREAM), ('甜柿子', ORANGE, CREAM), ('峽谷茶屋', GREEN, CREAM), ('楓紅峽谷', DARK, GOLD))):
        p = cell(512 + (i % 2) * 256, 192 + (i // 2) * 96, 256, 96, bg)
        d.rectangle((*p(5, 5), *p(250, 90)), outline=fg, width=4 * S)
        text(d, p(128, 46), tx, 50 * S, fg)
    p = cell(512, 384, 256, 128, '#ffcf6b')                      # 看台的燈：暖黃、紅色楓葉
    for y in range(8, 128, 15):
        d.rectangle((*p(0, y), *p(256, y + 2)), fill='#eda93a')
    for x in (64, 192):
        leaf(d, *p(x, 64), 42 * S, RED)
    p = cell(768, 384, 256, 128, CREAM)
    leaf(d, *p(128, 64), 56 * S, ORANGE)
    im.resize((1024, 512), Image.LANCZOS).quantize(64, dither=Image.Dither.NONE).save(f'{OUT}/canyon_signs.png', optimize=True)



def spun(d, x, y, r, a, fill, rib=None):
    """轉了 a 度的楓葉。"""
    c, s = math.cos(a), math.sin(a)
    d.polygon([(x + (px * c - py * s) * r, y - (px * s + py * c) * r) for px, py in LEAF + [(-px, py) for px, py in LEAF[:0:-1]]], fill=fill)
    if rib:
        d.line((x + .55 * r * s, y + .55 * r * c, x - .7 * r * s, y - .7 * r * c), fill=rib, width=max(1, int(r * .09)))


def litter():
    S, rnd = 3, random.Random(46)
    im = Image.new('RGBA', (512 * S, 512 * S), (0, 0, 0, 0))
    HUES = (('#c2341f', '#e8694a'), ('#e0591f', '#ff9a58'), ('#f0891f', '#ffc070'), ('#f6b832', '#ffe08a'), ('#a01e20', '#d8503f'))
    for k in range(3):                                          # 三條落葉：中間厚、兩頭與兩側散開
        sp = Image.new('RGBA', (512 * S, 112 * S), (0, 0, 0, 0))
        d, ph = ImageDraw.Draw(sp), rnd.uniform(0, 6)
        half = lambda x: (32 + 9 * math.sin(x * .021 + ph) + 5 * math.sin(x * .057 + 2 * ph)) * min(1.0, math.sqrt(max(0.0, 1 - ((x - 256) / 240) ** 2)) * 1.35)  # noqa: E731,B023
        spots = []
        while len(spots) < 190:
            x, q = rnd.uniform(20, 492), rnd.uniform(-1.12, 1.12)
            y = 56 + q * half(x)
            if 20 < y < 92:
                spots.append((abs(q) + rnd.uniform(-.35, .35), x, y))
        d.polygon([(x * S, (56 - half(x) * .75) * S) for x in range(32, 481, 8)] + [(x * S, (56 + half(x) * .75) * S) for x in range(480, 31, -8)], fill='#8a3018')
        for n, (_, x, y) in enumerate(sorted(spots, reverse=True)):  # 外圈先畫，中間的蓋在上面
            r, a, (c, rib) = rnd.uniform(15, 21), rnd.uniform(0, 6.28), HUES[(n * 2 + rnd.randrange(2)) % 5]
            spun(d, (x + 1.5) * S, (y + 2.4) * S, r * S, a, '#7a2814')
            spun(d, x * S, y * S, r * S, a, c, rib)
        im.paste(sp, (0, 112 * S * k))
    d = ImageDraw.Draw(im)
    for i in range(10):                                         # 單片的楓葉：每格 48 像素
        c, rib = HUES[i % 5]
        spun(d, (24 + 48 * i) * S, 360 * S, 21 * S, rnd.uniform(-.3, .3), c, rib)
    for i, (base, leaves, blooms) in enumerate((('#46582a', ('#566e30', '#6b8438', '#829a44'), ('#e2502c', '#f59a2c')), ('#46582a', ('#566e30', '#6b8438', '#829a44'), ('#f5b62c', '#fff0c8')),
                                                ('#8a2a1c', ('#a83420', '#c2442a', '#d85a34'), ('#ffc45a', '#ffe6a8')), ('#94681c', ('#b07e22', '#cc982c', '#e4b440'), ('#e2502c', '#fff0c8')))):
        tile = Image.new('RGBA', (128 * S, 128 * S), base)
        d = ImageDraw.Draw(tile)
        for n in range(230):                                    # 葉子：後畫的比較亮
            x, y, r, a, c = rnd.uniform(0, 128), rnd.uniform(0, 128), rnd.uniform(6, 9), rnd.uniform(0, 6.28), leaves[min(2, int(n / 230 * 3 + rnd.uniform(0, .6)))]
            dx, dy = r * math.cos(a), r * math.sin(a)
            d.polygon([((x + dx) * S, (y + dy) * S), ((x - dy * .55) * S, (y + dx * .55) * S), ((x - dx) * S, (y - dy) * S), ((x + dy * .55) * S, (y - dx * .55) * S)], fill=c)
        put = []
        heart = [(30, 34), (92, 26), (62, 72), (22, 100), (104, 96)]
        while len(put) < 25:                                    # 菊花：一圈花瓣加花心，幾朵擠成一簇、簇跟簇之間露出葉子
            (u, v), a, q = heart[len(put) % 5], rnd.uniform(0, 6.28), rnd.uniform(0, 20)
            x, y = u + q * math.cos(a), v + q * math.sin(a)
            if 7 < x < 121 and 7 < y < 121 and all(math.hypot(x - u, y - v) > 10.5 for u, v in put):
                put.append((x, y))
        for n, (x, y) in enumerate(put):
            r, c = rnd.uniform(6, 8), blooms[n % len(blooms)]
            for j in range(8):
                a = j * 6.283 / 8
                u, v, q = x + .62 * r * math.cos(a), y + .62 * r * math.sin(a), .4 * r
                d.ellipse(((u - q) * S, (v - q) * S, (u + q) * S, (v + q) * S), fill=c)
            d.ellipse(((x - .5 * r) * S, (y - .5 * r) * S, (x + .5 * r) * S, (y + .5 * r) * S), fill=c)
            d.ellipse(((x - .26 * r) * S, (y - .26 * r) * S, (x + .26 * r) * S, (y + .26 * r) * S), fill='#a0561a')
        im.paste(tile, (128 * S * i, 384 * S))
    sm = im.resize((512, 512), Image.LANCZOS)
    solid = Image.new('RGB', (512, 512), '#c0501f')             # 透明的地方也填落葉色，縮小時邊緣才不會發黑
    al = im.getchannel('A').resize((512, 512), Image.LANCZOS)
    solid.paste(sm.convert('RGB'), mask=al)
    q = solid.quantize(22, dither=Image.Dither.NONE).convert('RGB')
    q.putalpha(al.point(lambda v: 255 if v > 110 else 0))
    q.quantize(24, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(f'{OUT}/canyon_litter.png', optimize=True)


if __name__ == '__main__':
    wall()
    signs()
    litter()
    print({f: os.path.getsize(f'{OUT}/{f}') // 1024 for f in ('canyon_wall.png', 'canyon_signs.png', 'canyon_litter.png')})
