"""楓紅峽谷自己的物件：楓樹與松樹（近看版、遠處省面版）。build_props.py 的 canyon 用。

樹只換造型：擺在哪裡、碰撞多大，都照主題 autumn 原本那幾種樹；build_track2.py 的 dressing.trees 最後才換上來，
所以不要拿這裡的尺寸去撒樹。共用的做法（頂點色烘明暗、樹冠融成一體）在 sakura_kit.py。
座標一律是遊戲座標（Y 朝上、正面朝 +Z）。
"""
import contextlib
import math
import random

import numpy as np

import beach_kit as BK
import sakura_kit as SK
import sculpt as SC
from coast_kit import soft_up
from common import Builder, M, box, cone, cylinder, sphere, torus
from sakura_kit import Soup, finish, lin, tag

RED, CREAM, GOLD = '#9c1c20', '#fbf1d9', '#f0ae30'
WOOD, LOG, DARK = '#b57a45', '#7a4a2c', '#4a2a1c'
# 楓葉的三種顏色（由暗到亮）；松樹是少量的深綠
LEAVES = {'red': ('#861420', '#c42a26', '#ee4f30', '#ff9552'), 'orange': ('#a63a12', '#e56a1c', '#ff9a2c', '#ffd062'),
          'gold': ('#ab6a10', '#e2a01e', '#ffc93a', '#fff08c')}
PINE = ('#143f30', '#1f6440', '#3d8f4a', '#8cc25c')
BARK = '#6b4538'


def use():
    SK.use('canyon', VERM=RED, GOLD=GOLD, DARK=DARK)


def trees():
    """名稱 → 物件。maple_<色>_a 寬樹冠、_b 高樹冠、_far 遠處；maple_trunk_a（遠處 _far）樹幹特別粗，給車撞得到的那幾棵。"""
    S = {}
    for i, (c, cols) in enumerate(LEAVES.items()):
        q = 40 + 10 * i
        S[f'maple_{c}_a'] = SK.tree(f'maple_{c}_a', q + 1, [((-1.9, 4.2, 0.5), (2.0, 1.25, 1.9)), ((1.9, 4.5, -0.4), (2.1, 1.3, 1.9)), ((0, 5.9, 0), (2.0, 1.4, 1.9)), ((0.2, 4.2, 2.0), (1.7, 1.0, 1.5))],
                                    [(0, 0, 0), (0.1, 1.2, 0), (0, 2.5, 0)], cols, BARK, 480, 22, 1.05, r=0.32, bumps=7, br=0.42)
        S[f'maple_{c}_b'] = SK.tree(f'maple_{c}_b', q + 2, [((0, 7.2, 0), (1.7, 1.6, 1.7)), ((-1.3, 5.4, 0.4), (1.8, 1.4, 1.7)), ((1.3, 5.3, -0.3), (1.9, 1.4, 1.7)), ((0, 4.0, 0.3), (2.1, 1.15, 2.0))],
                                    [(0, 0, 0), (0, 1.5, 0), (0.1, 3.2, 0)], cols, BARK, 480, 22, 1.05, r=0.32, bumps=7, br=0.42)
        S[f'maple_{c}_far'] = SK.tree(f'maple_{c}_far', q + 3, [((-1.0, 4.0, 0), (2.0, 1.5, 1.9)), ((1.1, 4.8, 0.1), (2.0, 1.6, 1.9))], [(0, 0, 0), (0, 3, 0)], cols, BARK, 165, bumps=5, br=0.5, sides=5)
        # _t：樹冠抬高、看得到一大截樹幹，樹冠上不插零碎的葉片；給 dressing.trees 的 mix 範圍（樹擠成一團的地方）用
        S[f'maple_{c}_t'] = SK.tree(f'maple_{c}_t', q + 4, [((-1.3, 6.3, 0.3), (1.5, 1.15, 1.5)), ((1.3, 6.6, -0.3), (1.5, 1.2, 1.5)), ((0, 7.8, 0), (1.5, 1.2, 1.5))],
                                    [(0, 0, 0), (0.08, 2.2, 0), (0, 4.6, 0)], cols, BARK, 380, 0, r=0.32, bumps=6, br=0.42)
    S['maple_trunk_a'] = SK.tree('maple_trunk_a', 75, [((-2.0, 7.0, 0.5), (2.0, 1.4, 1.9)), ((2.0, 7.3, -0.4), (2.1, 1.4, 2.0)), ((0, 8.8, 0), (2.2, 1.5, 2.1)), ((0.3, 7.0, 1.9), (1.7, 1.15, 1.6))],
                                 [(0, 0, 0), (0.05, 2.4, 0), (0, 5.0, 0)], LEAVES['orange'], BARK, 620, 0, r=0.72, bumps=9, br=0.38, sides=11)
    S['maple_trunk_far'] = SK.tree('maple_trunk_far', 76, [((-1.7, 4.8, 0.2), (2.6, 1.8, 2.5)), ((1.8, 5.8, 0), (2.7, 1.9, 2.5))], [(0, 0, 0), (0, 3.2, 0)], LEAVES['orange'], BARK, 165, bumps=5, br=0.5, r=0.72, sides=9)

    def pads(L):
        return [((x, y, z), (r, r * 0.62, r * 0.95)) for x, y, z, r in L]
    S['pine_a'] = SK.tree('pine_a', 81, pads([(0, 9.4, 0, 1.0), (0.1, 7.9, 0.1, 1.6), (-0.15, 6.1, -0.1, 2.1), (0.1, 4.1, 0.1, 2.6)]),
                          [(0, 0, 0), (0.05, 2.5, 0), (-0.05, 5.5, 0), (0, 8.8, 0)], PINE, BARK, 420, 0, r=0.34, bumps=8, br=0.34, k=0.22)
    S['pine_far'] = SK.tree('pine_far', 82, pads([(0, 6.9, 0, 1.6), (0.1, 4.6, 0.1, 2.4)]), [(0, 0, 0), (0, 5, 0)], PINE, BARK, 150, 0, bumps=5, br=0.42, sides=5)
    return S


# ================================================================ 共用小零件

# 楓葉的右半邊（跟 tools/art/make_canyon_tex.py 同一個形狀）
LEAF = [(0, 1.0), (.17, .62), (.36, .72), (.30, .30), (.52, .52), (.60, .38), (.92, .42), (.80, .18), (.92, .06), (.50, -.28), (.56, -.46), (.07, -.40), (.07, -.95)]


def leaf(b, m, r, color, puff=0.16, stem=0.95):
    """立體楓葉：中間鼓起、兩面都有，中心在 m 的原點、半高 r，正面朝 +Z。stem＝葉柄伸到中心下面幾倍半高。"""
    L = [*LEAF[:-1], (LEAF[-1][0], -stem)]
    P = [(x * r, y * r) for x, y in L] + [(-x * r, y * r) for x, y in L[:0:-1]]
    n = len(P)
    for s in (1, -1):
        V = [(0, -0.05 * r, s * puff * r)] + [(x, y, 0) for x, y in P]
        T = [(0, 1 + (i + 1) % n, 1 + i) if s > 0 else (0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
        b.add((V, T, False), tag(color), m)


def pumpkin(b, x, y, z, r, color='#ee7a1f'):
    """南瓜：一圈鼓鼓的瓣。"""
    for k in range(7):
        a = 2 * math.pi * k / 7
        b.add(sphere(1.0, 6, 5), tag(color if k % 2 else '#f5902e'), M((x + 0.46 * r * math.sin(a), y + 0.68 * r, z + 0.46 * r * math.cos(a)), rot=(0, a, 0), scale=(0.5 * r, 0.7 * r, 0.56 * r)))
    b.add(cylinder(0.13 * r, 0.42 * r, 6, r2=0.08 * r), tag('#5d7a34'), M((x, y + 1.2 * r, z), rot=(0.25, 0, 0.2)))


def log_x(b, x, y, z, L, r, color=LOG, yaw=0.0):
    """橫放的原木，兩頭是淺色的切面。"""
    m = M((x, y, z), rot=(0, yaw, 0)) @ M((-L / 2, 0, 0), rot=(0, 0, -math.pi / 2))
    b.add(cylinder(r, L, 9), tag(color), m)
    for q in (-0.012, L - 0.01):
        b.add(cylinder(r * 0.82, 0.022, 9), tag('#e3b77a'), m @ M((0, q, 0)))


@contextlib.contextmanager
def harvest():
    """借用海灘的造型時，把它的配色換成秋收市集的，用完還原。"""
    old = {k: getattr(BK, k) for k in ('TEAL', 'WHITE', 'CORAL', 'SUN', 'NAVY', 'PINK', 'WOOD', 'LOG')}
    vars(BK).update(TEAL='#3f6b45', WHITE=CREAM, CORAL=RED, SUN=GOLD, NAVY=DARK, PINK='#e0702a', WOOD=WOOD, LOG=LOG)
    try:
        yield
    finally:
        vars(BK).update(old)


# ================================================================ 起點門、護牆柱、轉彎箭頭牌

def start_gate(kit, name='arch_start_a', inner=8.0, outer=10.08):
    """起點門：兩根粗原木柱、木瓦屋頂、賽事橫幅、屋頂中間一片大楓葉。
    柱子的位置照原本的拱門（inner～outer）。擺到路上左右會拉寬約 1.8 倍、上下約 1.3 倍，圓的東西先壓窄（Q）。
    橫幅放得高：車從起點線後面看過去，下面要露出山坡上的大松鼠。"""
    b, Q = Builder(name), 0.62
    cx = (inner + outer) / 2
    for sx in (-1, 1):
        at = lambda y, x=sx * cx: M((x, y, 0), scale=(Q, 1, 1.15))  # noqa: E731
        b.add(cylinder(1.62, 0.7, 14, r2=1.45), tag('#8d7a68'), at(0))
        b.add(cylinder(1.42, 0.35, 14, r2=1.3), tag('#a8937c'), at(0.7))
        b.add(cylinder(1.12, 8.7, 14, r2=0.98), tag(LOG), at(1.0))
        for a in range(7):                                              # 樹皮的直溝
            th = 2 * math.pi * a / 7 + 0.3
            b.add(box(0.13, 8.4, 0.13, base=True), tag('#5b3520'), at(1.05) @ M((1.08 * math.sin(th), 0, 1.08 * math.cos(th)), rot=(-0.016 * math.cos(th), 0, 0.016 * math.sin(th))))
        for y in (1.75, 5.6):                                           # 紅布條、金繩
            b.add(cylinder(1.2, 0.62, 14), tag(RED), at(y))
            for dy in (-0.06, 0.6):
                b.add(torus(1.2, 0.09, 14, 5), tag(GOLD), at(y + dy) @ M(rot=(math.pi / 2, 0, 0)))
        for sz in (-1, 1):                                              # 柱子上的楓葉牌
            leaf(b, M((sx * cx, 4.15, sz * 1.42), rot=(0, 0 if sz > 0 else math.pi, 0), scale=(Q, 0.86, 1)), 0.95, GOLD, 0.1)
        b.add(box(0.28, 2.6, 0.34), tag(LOG), M((sx * (cx - 1.4), 6.4, 0), rot=(0, 0, sx * 0.62)))   # 斜撐
    for y, r in ((7.3, 0.22), (9.25, 0.3)):                            # 上下兩根橫木
        b.add(cylinder(r, 2 * cx + 2.4, 10), tag(LOG), M((-cx - 1.2, y, 0), rot=(0, 0, -math.pi / 2)))
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(6.6, 2.04, 0.16), tag(DARK), m @ M((0, 8.2, 0.24)))
        SK.board(b, 'gate', (0, 8.2, 0.34), 6.3, 1.85, m)
        for sx in (-1, 1):
            for k in range(6):                                          # 橫幅兩旁的三角旗
                x = sx * (3.8 + k * 0.64)
                b.add(([(x - 0.29, 9.05, 0.2), (x, 8.0, 0.3), (x + 0.29, 9.05, 0.2)], [(0, 1, 2)], False), tag((RED, CREAM, GOLD)[k % 3]), m)
            b.add(box(1.5, 0.56, 0.24), tag('#22303c'), m @ M((sx * 1.95, 9.42, 0.3)))
            for i in range(2 if sx < 0 else 3):                         # 起跑燈（左二右三）
                x = -1.95 + (i - 0.5) * 0.62 if sx < 0 else 1.95 + (i - 1) * 0.46
                b.add(cylinder(0.19, 0.14, 12), tag('#ff4334'), m @ M((x, 9.42, 0.42), rot=(math.pi / 2, 0, 0), scale=(Q, 1, 1)))
    top, under = kit.gable_roof(cx + 1.75, 1.75, 1.75, 1.25, 0.2, cols=10, rows=3, expo=1.15, sori=0.25)
    b.add(top, tag('#c25a30'), M((0, 9.62, 0)))
    b.add(under, tag(LOG), M((0, 9.62, 0)))
    for sz in (-1, 1):                                                  # 屋頂一排排的木瓦線
        for y, z in ((10.0, 1.32), (10.42, 0.78)):
            b.add(box(2 * cx + 3.3, 0.09, 0.12), tag('#8f3d22'), M((0, y, sz * z), rot=(sz * 0.6, 0, 0)))
    b.add(cylinder(0.2, 2 * cx + 3.7, 8), tag(DARK), M((-cx - 1.85, 10.95, 0), rot=(0, 0, -math.pi / 2)))
    for sz in (1, -1):                                                  # 葉柄剪短、藏在屋頂裡：照原長會穿過屋頂，從屋簷下露出來
        leaf(b, M((0, 11.45, sz * 0.5), rot=(0, 0 if sz > 0 else math.pi, 0), scale=(Q * 1.05, 1, 1)), 1.75, RED, 0.12, 0.5)
        leaf(b, M((0, 11.45, sz * 0.38), rot=(0, 0 if sz > 0 else math.pi, 0), scale=(Q * 1.05, 1, 1)), 2.0, GOLD, 0.06, 0.48)
    return finish(b, cell=3.6, strict=True)


def wallpost(name='wallpost_a'):
    """護牆的柱子：短原木、紅布圈，頂上一顆橡果。"""
    b = Builder(name)
    b.add(cylinder(0.35, 1.5, 8), tag(LOG), M((0, -0.4, 0)))
    b.add(cylinder(0.375, 0.2, 8), tag(RED), M((0, 0.8, 0)))
    b.add(cylinder(0.42, 0.1, 8), tag('#e3b77a'), M((0, 1.06, 0)))
    b.add(sphere(0.29, 8, 3), tag(GOLD), M((0, 1.36, 0), scale=(1, 1.05, 1)))
    b.add(sphere(0.33, 8, 3), tag(DARK), M((0, 1.52, 0), scale=(1, 0.6, 1)))
    b.add(cylinder(0.05, 0.2, 5), tag(DARK), M((0, 1.68, 0)))
    return finish(b, reach=0.4, rays=12, ground=False)


def tyre_ring(top):
    """跟共用輪胎同一個圈，只留看得到的面：外側兩圈，最上層再加頂面與洞口。"""
    v, f, sm = torus(0.30, 0.13, 10, 5)
    return v, [q for i, q in enumerate(f) if i % 5 in ((0, 4, 3, 2) if top else (0, 4))], sm


def tyre_wall(name='tire_wall_a_skin', n=8, rows=3):
    """輪胎牆的省面版：位置、大小、顏色跟共用的一樣（build_props.py 的 tire_wall），看不到的洞裡與疊住的面不做。"""
    b = Builder(name)
    for i in range(n):
        for k in range(rows):
            x, y = (i - (n - 1) / 2) * 0.62, 0.255 * k
            c = ('#e53935' if i % 2 else '#f5f5f5') if k == rows - 1 else '#1f1f22'
            b.add(tyre_ring(k == rows - 1), tag(c), M((x, 0.13 + y, 0), rot=(math.pi / 2, 0, 0)))
    return finish(b, reach=0.4, rays=10, ground=False)


def arrow_sign(name='arrow_sign_a_skin', left=False):
    """轉彎箭頭牌（正面看過去箭頭往右；left 往左）：兩根木柱、底座石頭、深紅底金箭頭。"""
    b, s = Builder(name), -1 if left else 1
    for sx in (-1, 1):
        b.add(cylinder(0.11, 2.2, 8), tag(LOG), M((sx * 0.82, 0, -0.06)))
        b.add(sphere(1.0, 9, 5), tag('#a8937c'), M((sx * 0.82, 0.02, -0.06), scale=(0.34, 0.24, 0.32)))
    b.add(box(2.3, 1.36, 0.1), tag(CREAM), M((0, 1.55, 0.02)))
    b.add(box(2.1, 1.18, 0.12), tag(RED), M((0, 1.55, 0.03)))
    for k in (-1, 0, 1):
        x = s * 0.6 * k
        for sy in (-1, 1):
            b.add(box(0.2, 0.62, 0.06), tag(GOLD), M((x, 1.55 + sy * 0.21, 0.11), rot=(0, 0, s * sy * 0.72)))
    return finish(b, reach=0.5, rays=10)


# ================================================================ 路邊：秋收市集

def bale(b, x, y, z, yaw=0.0, w=1.7, h=0.85, d=0.95):
    """方形乾草捆：兩條紅繩、表面一道道草紋。"""
    m = M((x, y, z), rot=(0, yaw, 0))
    b.add(box(w, h, d, base=True), tag('#e6b84c'), m)
    for k in range(3):
        b.add(box(w * 1.015, 0.05, d * 1.015), tag('#c9962f'), m @ M((0, h * (0.25 + 0.25 * k), 0)))
    for sx in (-1, 1):
        b.add(box(0.08, h * 1.03, d * 1.04, base=True), tag(RED), m @ M((sx * w * 0.25, 0, 0)))


def hay(name, big=False):
    """乾草堆與南瓜；big：後面再立一個稻草人。"""
    b = Builder(name)
    bale(b, -0.95, 0, 0, 0.06)
    bale(b, 0.92, 0, 0.05, -0.08)
    bale(b, -0.05, 0.85, -0.02, 0.1)
    pumpkin(b, 1.55, 0, 0.95, 0.42)
    pumpkin(b, -0.55, 0, 0.95, 0.5)
    pumpkin(b, 0.05, 1.7, 0.02, 0.36, '#f0a42e')
    if big:
        b.add(cylinder(0.09, 3.6, 7), tag(LOG), M((-1.0, 0, -0.75)))
        b.add(cylinder(0.08, 2.5, 7), tag(LOG), M((-2.25, 2.75, -0.75), rot=(0, 0, -math.pi / 2)))
        b.add(box(1.0, 1.25, 0.5), tag('#3f6b45'), M((-1.0, 2.5, -0.72)))
        for sx in (-1, 1):
            b.add(cylinder(0.23, 0.95, 8, r2=0.3), tag('#3f6b45'), M((-1.0 + sx * 0.42, 2.78, -0.72), rot=(0, 0, -sx * math.pi / 2)))
            b.add(cone(0.2, 0.42, 6), tag('#e6b84c'), M((-1.0 + sx * 1.35, 2.78, -0.72), rot=(0, 0, -sx * math.pi / 2)))
        b.add(sphere(0.44, 11, 8), tag('#f3d9a4'), M((-1.0, 3.58, -0.68)))
        for sx in (-1, 1):
            b.add(sphere(0.06, 6, 4), tag('#241a18'), M((-1.0 + sx * 0.17, 3.64, -0.27)))
        b.add(cone(0.09, 0.3, 6), tag('#ee7a1f'), M((-1.0, 3.54, -0.27), rot=(math.pi / 2, 0, 0)))
        b.add(cylinder(0.78, 0.08, 12), tag('#c9962f'), M((-1.0, 3.85, -0.7), rot=(0.1, 0, 0.08)))
        b.add(cone(0.46, 0.62, 10), tag('#e6b84c'), M((-1.0, 3.9, -0.7), rot=(0.1, 0, 0.08)))
        b.add(cylinder(0.47, 0.13, 10), tag(RED), M((-1.0, 3.92, -0.7), rot=(0.1, 0, 0.08)))
        b.add(box(0.95, 0.2, 0.6), tag(RED), M((-1.0, 3.14, -0.7)))
    return finish(b, cell=1.4, rays=14)


def pumpkins(name='pumpkins_a'):
    """一車南瓜：木板推車、兩個大輪子，地上滾出幾顆。"""
    b = Builder(name)
    W, L = tag(WOOD), tag(LOG)
    b.add(box(2.9, 0.14, 1.5), W, M((0, 0.8, 0)))
    for sz in (-1, 1):
        b.add(box(2.9, 0.42, 0.1, base=True), L, M((0, 0.86, sz * 0.72)))
        b.add(torus(0.62, 0.09, 16, 6), tag(DARK), M((-0.35, 0.68, sz * 0.92)))
        b.add(cylinder(0.14, 0.2, 8), tag(GOLD), M((-0.35, 0.68, sz * 0.92 - 0.1), rot=(math.pi / 2, 0, 0)))
        for k in range(3):
            b.add(box(0.07, 1.16, 0.06), W, M((-0.35, 0.68, sz * 0.92), rot=(0, 0, k * math.pi / 3)))
        b.add(box(1.5, 0.1, 0.1), L, M((2.05, 0.98, sz * 0.5), rot=(0, 0, 0.12)))
        b.add(box(0.12, 0.8, 0.12, base=True), L, M((1.25, 0, sz * 0.6)))
    for sx in (-1, 1):
        b.add(box(0.1, 0.42, 1.44, base=True), L, M((sx * 1.42, 0.86, 0)))
    for x, z, r, y in ((-0.95, -0.25, 0.46, 0.88), (0.0, 0.2, 0.52, 0.88), (0.92, -0.15, 0.46, 0.88), (-0.45, 0.32, 0.36, 1.3), (0.45, -0.3, 0.38, 1.4), (-0.35, -0.25, 0.4, 1.5)):
        pumpkin(b, x, y, z, r, '#ee7a1f' if x < 0.5 else '#e35d1c')
    pumpkin(b, -1.7, 0, 1.35, 0.44)
    pumpkin(b, -0.95, 0, 1.55, 0.3, '#f0a42e')
    pumpkin(b, 0.9, 0, 1.4, 0.4, '#e35d1c')
    return finish(b, cell=1.4, rays=14)


def fruit_crates(name='crates_a'):
    """木箱：裝滿柿子、蘋果與栗子。"""
    b = Builder(name)
    rnd = random.Random(6)

    def crate(x, y, z, yaw, fruit, r):
        m = M((x, y, z), rot=(0, yaw, 0))
        b.add(box(1.3, 0.62, 0.95, base=True), tag(DARK), m @ M((0, 0.03, 0), scale=(0.94, 0.94, 0.94)))
        for sz in (-1, 1):
            for k in range(3):
                b.add(box(1.36, 0.17, 0.07), tag(WOOD), m @ M((0, 0.12 + 0.22 * k, sz * 0.47)))
        for sx in (-1, 1):
            for k in range(3):
                b.add(box(0.07, 0.17, 0.95), tag(WOOD), m @ M((sx * 0.66, 0.12 + 0.22 * k, 0)))
            for sz in (-1, 1):
                b.add(box(0.12, 0.72, 0.12, base=True), tag(LOG), m @ M((sx * 0.64, 0, sz * 0.46)))
        for i in range(5):
            for j in range(3):
                b.add(sphere(r, 6, 4), tag(fruit[(i + j) % len(fruit)]), m @ M((-0.48 + 0.24 * i, 0.64 + rnd.uniform(0, 0.1), -0.27 + 0.27 * j), scale=(1, 0.86, 1)))
    KAKI, APPLE, NUT = ('#f07a1c', '#e8651a'), ('#c4232a', '#d9413a', '#8fae3c'), ('#6b3a1e', '#84492a')
    crate(-0.85, 0, 0, 0.05, KAKI, 0.17)
    crate(0.7, 0, -0.05, -0.1, APPLE, 0.17)
    crate(-0.05, 0.78, -0.12, 0.14, NUT, 0.15)
    b.add(cylinder(0.5, 0.95, 12, r2=0.46), tag(WOOD), M((1.95, 0, 0.1)))   # 木桶
    for y in (0.16, 0.72):
        b.add(cylinder(0.52, 0.1, 12), tag(DARK), M((1.95, y, 0.1)))
    for k in range(6):
        a = 2 * math.pi * k / 6
        b.add(sphere(0.18, 7, 5), tag(APPLE[k % 3]), M((1.95 + 0.26 * math.sin(a), 0.97, 0.1 + 0.26 * math.cos(a))))
    b.add(sphere(0.18, 7, 5), tag(APPLE[0]), M((1.95, 1.12, 0.1)))
    return finish(b, cell=1.4, rays=14)


def firewood(name='firewood_a'):
    """柴堆：兩根木樁夾住一疊圓木，前面一個砍柴墩。"""
    b = Builder(name)
    rnd = random.Random(3)
    for row in range(4):
        for k in range(8 - row % 2):
            x = -1.55 + 0.44 * k + (0.22 if row % 2 else 0)
            m = M((x, 0.22 + row * 0.38, -0.65), rot=(math.pi / 2, 0, 0))
            r = 0.22 * rnd.uniform(0.92, 1.04)
            b.add(cylinder(r, 1.3, 8), tag(rnd.choice((LOG, '#8a5633', '#6a3f26'))), m)
            b.add(cylinder(r * 0.8, 0.03, 8), tag('#e3b77a'), m @ M((0, 1.29, 0)))
    for sx in (-1, 1):
        for z in (-0.4, 0.4):
            b.add(cylinder(0.09, 2.0, 7), tag(DARK), M((sx * 1.92, 0, z)))
    b.add(box(4.5, 0.1, 1.9), tag('#c25a30'), M((0, 2.05, 0), rot=(0.12, 0, 0)))
    b.add(cylinder(0.42, 0.5, 11, r2=0.38), tag(LOG), M((1.0, 0, 1.35)))
    b.add(cylinder(0.34, 0.03, 11), tag('#e3b77a'), M((1.0, 0.49, 1.35)))
    b.add(box(0.08, 0.9, 0.08), tag(WOOD), M((1.12, 0.92, 1.35), rot=(0, 0, -0.5)))
    b.add(box(0.34, 0.24, 0.07), tag('#7d8790'), M((0.98, 0.58, 1.35), rot=(0, 0, -0.5)))
    return finish(b, cell=1.4, rays=14)


def scree(name, seed):
    """岩腳的碎石堆：三四顆跟岩壁同色的矮石頭，擋住岩壁與草坡的交界。"""
    rnd = np.random.default_rng(seed)
    sp = Soup(name)
    R = [((0, 0), (1.15, 0.85, 0.85))] + [((1.3 * math.cos(a), 0.7 * math.sin(a)), (0.45 + 0.3 * rnd.random(), 0.35 + 0.25 * rnd.random(), 0.42 + 0.2 * rnd.random())) for a in (0.2 + seed, 2.6 + seed, 4.3 + seed)]
    for i, ((x, z), (w, h, d)) in enumerate(R):
        f = lambda p, c=(x, 0.0, z), r=(w, h, d), i=i: np.maximum(SC.ellipsoid(p, c, r) + 0.06 * np.sin(p[:, 0] * 4 + i) * np.sin(p[:, 2] * 5 + p[:, 1] * 3), -0.5 - p[:, 1])  # noqa: E731
        v, n, t, _ = SC.sculpt(f, (x - w - 0.2, -0.6, z - d - 0.2), (x + w + 0.2, h + 0.2, z + d + 0.2), max(w, h) / 6, 150 if i == 0 else 70, None, 0.5, sym=False)
        c = np.where((np.floor(v[:, 1:2] / 0.3 + 0.4 * np.sin(v[:, :1] * 2 + i)).astype(int) % 2) == 0, lin(('#b9502f', '#cf6a3c')[i % 2]), lin('#e2a06a'))
        sp.add(v, t, n[t], (c * (0.6 + 0.4 * np.clip(v[:, 1:2] / 0.4, 0, 1)))[t], SK.paint())
    return sp.build()


def leaf_pile(name, seed):
    """落葉堆：矮矮一片，紅、橘、金黃混在一起，邊緣散開成一片片的葉子。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    for (x, z, r), c in zip(((-0.62, 0.1, 0.62), (0.6, -0.06, 0.66), (0.02, 0.0, 0.7)), (('#7a1a16', '#b8301e', '#e2502c', '#ff8a4a'), ('#a34a12', '#e07420', '#f59a2c', '#ffc45e'), ('#94301a', '#d8501f', '#f0862c', '#ffc04e'))):
        SK.puff(sp, SK.dome((x, 0.04, z), (r, r * 0.34, r * 0.85), 5, r * 0.24, rnd), c, 80, rnd, k=0.14, tex=1.5, h=0.12)
    V, T, K = [], [], []
    for i in range(22):
        a, q = rnd.uniform(0, 6.28), rnd.uniform(0.35, 1.0) ** 0.7
        x, y, z, r, a0 = 1.75 * q * math.cos(a), max(0.05, 0.3 * (1 - q * q)), 1.05 * q * math.sin(a), rnd.uniform(0.16, 0.26), rnd.uniform(0, 6.28)
        k, c = len(V), lin(('#c42a26', '#f07a1c', GOLD, '#8f2416')[i % 4])
        V.append((x, y + 0.05, z))
        V += [(x + r * (1.0 if j % 2 == 0 else 0.45) * math.cos(a0 + j * math.pi / 5), y, z + r * (1.0 if j % 2 == 0 else 0.45) * math.sin(a0 + j * math.pi / 5)) for j in range(10)]
        T += [(k, k + 1 + (j + 1) % 10, k + 1 + j) for j in range(10)]
        K += [[c * 1.12, c * 0.9, c * 0.9]] * 10
    sp.add(V, T, [[(0, 1, 0)] * 3] * len(T), K, SK.paint())
    return sp.build()


def blooms(name, seed):
    """菊花叢：矮綠葉上開滿紅、橘、金黃的花。"""
    c = [('#f0ae30', '#d8432a', '#fbf1d9'), ('#d8432a', '#f07a1c', '#f0ae30')][seed % 2]
    return BK.blooms(name, 60 + seed, [(-0.95, 0.0, 0.62), (0.05, 0.12, 0.72), (1.0, -0.05, 0.6)], c, ('#2f5a34', '#4d8240', '#7fae4a', '#b9d46a'), 230, 22, 0.27)


def stall(kit, i):
    """糖炒栗子攤（0）、柿子攤（1）、茶屋（2）。"""
    wall_, roof, stripe = (('#9c1c20', '#c25a30', RED), ('#d9581f', '#8f3d22', '#d9581f'), ('#3f6b45', '#c25a30', '#3f6b45'))[i]
    return BK.shack(kit, f'stall_{"abc"[i]}', i, wall_, roof, stripe)


def fans(b, y, z, n, w, rnd):
    """看台上的一排動物觀眾（簡化）。"""
    for i in range(n):
        x, hop = -w / 2 + w * (i + 0.5) / n + rnd.uniform(-0.15, 0.15), rnd.choice((0, 0, 0.15))
        if rnd.random() < 0.15:
            continue
        fur = rnd.choice(('#e58a3a', '#fff2dc', '#8a5b42', '#f2c46a', '#c9c4d4'))
        b.add(cylinder(0.34, 0.7, 6, r2=0.24), tag(rnd.choice(('#2f7fd8', RED, GOLD, '#3f6b45', CREAM))), M((x, y + hop, z)))
        b.add(sphere(0.35, 7, 5), tag(fur), M((x, y + 0.98 + hop, z)))
        for sx in (-1, 1):
            b.add(cone(0.13, 0.28, 4), tag(fur), M((x + sx * 0.2, y + 1.2 + hop, z)))
            b.add(box(0.06, 0.09, 0.03), tag('#241a18'), M((x + sx * 0.12, y + 1.02 + hop, z + 0.34)))


def grandstand(name='grandstand_a_skin'):
    """大看台（寬 10、深 10.2，擺放照 common 的 grandstand_a，可以並排）：木架、紅白座位、木瓦斜屋頂、楓葉旗。"""
    b, rnd = Builder(name), random.Random(21)
    W, L = tag(WOOD), tag(LOG)
    b.add(box(9.9, 1.5, 0.2, base=True), W, M((0, 0, 4.9)))
    SK.cloth(b, 'curtain', -4.95, 4.95, 0.2, 1.4, lambda u, v: 5.04 + 0.04 * math.sin(u * 60), 10, 1, two=False)
    b.add(box(9.9, 0.14, 0.3), L, M((0, 1.55, 4.9)))
    for r in range(6):
        y, z = 1.0 + 0.85 * r, 4.1 - 1.3 * r
        b.add(box(9.9, 0.18, 1.35), W, M((0, y, z)))
        b.add(box(9.9, 0.85, 0.1), L, M((0, y - 0.42, z + 0.66)))
        for k in range(5):
            b.add(box(1.96, 0.42, 0.5), tag(RED if (k + r) % 2 else CREAM), M((-3.92 + 1.96 * k, y + 0.3, z - 0.3)))
        fans(b, y + 0.4, z + 0.05, 5, 9.4, rnd)
    for sx in (-1, 1):
        for z in (4.6, -4.7):
            b.add(cylinder(0.24, 9.2 if z < 0 else 8.2, 9), L, M((sx * 4.72, 0, z)))
        for r in range(6):
            b.add(box(0.12, 1.0 + 0.85 * r, 1.34, base=True), W, M((sx * 4.9, 0, 4.1 - 1.3 * r)))
    b.add(box(9.9, 8.9, 0.16, base=True), W, M((0, 0, -4.9)))
    b.add(box(9.98, 0.24, 11.0), tag('#c25a30'), M((0, 8.85, 0.05), rot=(0.1, 0, 0)))
    for k in range(4):
        b.add(box(10.0, 0.1, 0.16), tag('#8f3d22'), M((0, 9.33 - 0.27 * k, -4.0 + 2.7 * k), rot=(0.1, 0, 0)))
    b.add(box(9.98, 0.75, 0.16), tag(RED), M((0, 8.0, 5.45)))
    for k in range(3):
        leaf(b, M((-3.3 + 3.3 * k, 8.0, 5.56)), 0.42, GOLD, 0.1)
    return finish(b, cell=5.2, rays=12)


def barn(name='pits_garage_a_skin'):
    """維修站（寬 10、深 10.9，擺放照 common 的 pits_garage_a，可以並排）：深紅穀倉、白框大門、門楣掛招牌，裡面堆乾草與輪胎。"""
    b = Builder(name)
    R, C = tag(RED), tag(CREAM)
    for sx in (-1, 1):
        b.add(box(0.2, 5.0, 10.4, base=True), R, M((sx * 4.88, 0, -0.1)))
        b.add(box(0.7, 5.0, 0.24, base=True), R, M((sx * 4.62, 0, 5.1)))
        b.add(box(0.24, 4.3, 0.34, base=True), C, M((sx * 4.2, 0, 5.12)))
    b.add(box(9.8, 5.0, 0.2, base=True), tag('#7a1518'), M((0, 0, -5.2)))
    b.add(box(9.8, 0.12, 10.4, base=True), tag('#8d7a68'))
    b.add(box(0.34, 4.3, 0.34, base=True), C, M((0, 0, 5.12)))
    b.add(box(9.96, 1.5, 0.26), R, M((0, 5.05, 5.12)))
    b.add(box(9.8, 1.0, 0.2), tag('#7a1518'), M((0, 5.4, -5.2)))
    for sx in (-1, 1):
        b.add(box(0.2, 1.0, 10.4), R, M((sx * 4.88, 5.4, -0.1)))
        b.add(box(0.2, 0.8, 7.0), R, M((sx * 4.88, 6.2, -0.1)))
    for y in (4.32, 5.72):
        b.add(box(9.98, 0.2, 0.36), C, M((0, y, 5.12)))
    b.add(box(3.9, 1.2, 0.1), tag(DARK), M((0, 5.06, 5.3)))
    SK.board(b, 'board3', (0, 5.06, 5.37), 3.7, 1.05)
    for sx in (-1, 1):
        leaf(b, M((sx * 3.3, 5.1, 5.3)), 0.55, GOLD, 0.1)
        # 屋頂：上緩下陡的兩段斜面
        for (y0, w0), (y1, w1) in (((5.85, 5.6), (6.55, 3.6)), ((6.55, 3.6), (7.05, 0.0))):
            L_ = math.hypot(y1 - y0, w0 - w1)
            b.add(box(9.98, 0.2, L_ + 0.1), tag('#8f3d22' if y0 < 6 else '#c25a30'), M((0, (y0 + y1) / 2 + 0.1, sx * (w0 + w1) / 2), rot=(sx * math.atan2(y1 - y0, w0 - w1), 0, 0)))
        for k in range(4):                                              # 上半截的木板門：往上掀開
            b.add(box(0.96, 0.08, 1.3), R if k % 2 else C, M((sx * 2.15 - 1.44 + 0.96 * k, 4.05, 5.75), rot=(0.35, 0, 0)))
    bale(b, -3.0, 0.12, -2.4, 0.1, 2.2, 1.1, 1.3)
    bale(b, -2.8, 1.22, -2.5, -0.1, 2.0, 1.0, 1.2)
    bale(b, 3.0, 0.12, -2.8, -0.1, 2.2, 1.1, 1.3)
    for k in range(3):
        b.add(torus(0.5, 0.2, 10, 5), tag('#2b2a2e'), M((2.4, 0.32 + 0.4 * k, 1.6), rot=(math.pi / 2, 0, 0)))
    pumpkin(b, -2.2, 0.12, 1.8, 0.6)
    return finish(b, cell=3.4, rays=12)


def billboard(name='billboard_a_skin'):
    """路邊看板（尺寸照 common 的 billboard_a）：兩根原木腳架、賽事橫幅。"""
    b = Builder(name)
    for sx in (-1, 1):
        b.add(cylinder(0.2, 8.0, 8), tag(LOG), M((sx * 3.3, 0, 0)))
        b.add(cylinder(0.14, 4.6, 7), tag(LOG), M((sx * 3.3, 0, -1.8), rot=(0.42, 0, 0)))
    b.add(box(8.0, 3.4, 0.2), tag(WOOD), M((0, 6.0, 0.2)))
    b.add(box(7.7, 3.1, 0.1), tag(RED), M((0, 6.0, 0.3)))
    SK.board(b, 'gate', (0, 6.0, 0.37), 7.3, 1.9)
    b.add(box(8.4, 0.2, 1.0), tag('#c25a30'), M((0, 7.8, 0.25), rot=(0.25, 0, 0)))
    return finish(b, cell=3.0, rays=12)


# ================================================================ 地標：抱橡果的大松鼠

SQ = 2.0        # 模型 1 單位＝擺到賽道上 2 公尺
SQ_CUT = 9.4    # 尾巴、臉、橡果都要在這個高度以上（離地 18 公尺以上，從起跑到旁邊經過都不會被地形擋）


def squirrel():
    """坐在山坡上抱著大橡果的松鼠（原創造型）：蓬鬆的大尾巴往右翹、圓臉、大門牙、綠圍巾、頭上一片楓葉。臉朝 +Z。
    分成五個物件（body、face、acorn、tail、base），共用同一個原點：腳底 y＝0。"""
    E, C, S = SC.ellipsoid, SC.capsule, SC.smin
    AC = (0.0, 12.5, 6.4)                                               # 橡果的中心

    def torso(p):
        d = S(E(p, (0, 7.2, 0), (6.7, 8.2, 5.9)), E(p, (0, 13.0, 0.3), (5.0, 5.0, 4.4)), 2.5)
        for s in (-1, 1):
            d = S(d, E(p, (s * 4.9, 3.7, 1.8), (3.3, 4.0, 4.6)), 1.0)   # 大腿
            d = S(d, E(p, (s * 4.7, 1.0, 6.0), (2.0, 1.25, 3.0)), 0.7)  # 腳掌
            d = S(d, C(p, (s * 5.0, 14.2, 1.4), (s * 5.9, 11.0, 4.0), 1.55, 1.4), 0.9)  # 手
            d = S(d, C(p, (s * 5.9, 11.0, 4.0), (s * 3.3, 11.6, 7.4), 1.4, 1.15), 0.6)
        return d

    def head(p):
        d = E(p, (0, 21.0, 0.6), (6.9, 5.9, 6.0))
        for s in (-1, 1):
            d = S(d, E(p, (s * 3.7, 18.9, 2.6), (3.4, 2.8, 3.2)), 1.2)  # 鼓鼓的腮幫子
            d = S(d, C(p, (s * 4.3, 25.0, -0.2), (s * 5.4, 28.6, -0.6), 1.75, 0.55), 0.8)  # 尖耳朵
        d = S(d, E(p, (0, 19.1, 5.4), (2.5, 1.9, 2.2)), 0.8)            # 口鼻
        return d
    T0 = [((2.5, 2.6, -4.6), 1.9), ((7.0, 3.6, -6.2), 2.9), ((10.6, 7.6, -6.4), 4.0), ((12.0, 13.2, -6.0), 5.0), ((11.8, 19.0, -5.4), 5.3), ((13.4, 24.0, -5.0), 4.6), ((17.6, 25.4, -4.8), 3.5), ((20.2, 22.4, -4.6), 2.7), ((19.0, 19.6, -4.5), 1.7)]

    def tail(p):
        d = np.full(len(p), 1e3)
        for (a, ra), (b_, rb) in zip(T0, T0[1:]):
            d = S(d, C(p, a, b_, ra, rb), 1.2)
        return d + 0.13 * np.sin(np.arctan2(p[:, 2] + 5.6, p[:, 0] - 12.2) * 7 + 0.35 * p[:, 1])                # 順著尾巴長的毛流

    def body(p):
        return S(torso(p), head(p), 0.9)

    def put(s, v, t, cn, col):                                          # 只留用到的點
        used, inv = np.unique(t, return_inverse=True)
        s.add(v[used], inv.reshape(-1, 3), cn, col, SK.paint())

    def paint_(sp, f, lo, hi, h, n_tri, field, base_c, mark, keep, lift=0.35, limit=0.6):
        """雕一塊、照 field 分兩色（<0 用 mark）、烘明暗，只留 keep(三角形中心) 為真的。"""
        v, n, t, _ = SC.sculpt(f, lo, hi, h, n_tri, field, limit, sym=False)
        cen = v[t].mean(1)
        in_mark = field[next(iter(field))](cen) < 0 if field else np.zeros(len(t), bool)
        ao = np.zeros(len(v))
        for d, w in ((0.7, 0.45), (2.0, 0.55)):
            ao += w * np.clip(whole(v + n * d) / d, 0, 1)
        sh = (0.55 + 0.45 * ao ** 1.2) * (0.88 + 0.12 * np.clip(v[:, 1] / 16, 0, 1))
        cb, cm = lin(base_c), lin(mark)
        col = np.where(in_mark[:, None, None], cm[None, None], cb[None, None]) * sh[t][:, :, None]
        nn = soft_up(n, lift)
        for part, sel in keep.items():
            q = sel(cen, in_mark)
            put(sp[part], v, t[q], nn[t[q]], col[q])

    def whole(p):
        return np.minimum(body(p), tail(p))
    sp = {k: Soup(f'squirrel_{k}') for k in ('body', 'face', 'acorn', 'tail', 'base')}
    FUR, FUR2, MILK = '#b4511d', '#c9632a', '#fff0d2'

    def belly(p):                                                       # 奶油色：肚子、腮幫子與口鼻
        x, y, z = p.T
        low = np.maximum(np.maximum((x / 4.3) ** 2 + ((y - 7.5) / 7.2) ** 2 - 1, 2.2 - z), y - 15.2)
        f = np.minimum(np.minimum(((x - 2.9) / 3.0) ** 2 + ((y - 18.6) / 2.7) ** 2, ((x + 2.9) / 3.0) ** 2 + ((y - 18.6) / 2.7) ** 2), (x / 1.5) ** 2 + ((y - 21) / 3.4) ** 2) - 1
        return np.minimum(low, np.maximum(f, 2.4 - z))
    paint_(sp, body, (-8.6, -0.6, -7.2), (8.6, 30.0, 10.0), 0.52, 5600, {'milk': belly}, FUR, MILK,
           {'face': lambda c, m: m & (c[:, 1] > 15.6), 'body': lambda c, m: ~(m & (c[:, 1] > 15.6))})

    def tip(p):                                                         # 尾巴尖與外緣是奶油色
        x, y, z = p.T
        return np.maximum(17.0 + 0.5 * np.sin(y * 1.9) - x, 18.6 - y)

    def cut(p):
        return p[:, 1] - SQ_CUT
    v, n, t, _ = SC.sculpt(tail, (-0.5, -0.8, -12.5), (24.0, 30.6, 1.0), 0.6, 3600, {'cut': cut, 'tip': tip}, 0.6, sym=False)
    cen = v[t].mean(1)
    ao = sum(w * np.clip(whole(v + n * d) / d, 0, 1) for d, w in ((0.7, 0.45), (2.0, 0.55)))
    stripe = 0.90 - 0.10 * np.sin(np.arctan2(v[:, 2] + 5.6, v[:, 0] - 12.2) * 7 + 0.35 * v[:, 1])
    sh = (0.55 + 0.45 * ao ** 1.2) * stripe
    col = np.where((tip(cen) < 0)[:, None, None], lin(MILK)[None, None], lin(FUR2)[None, None]) * sh[t][:, :, None]
    for part, q in (('tail', cut(cen) > 0), ('body', cut(cen) <= 0)):
        put(sp[part], v, t[q], soft_up(n, 0.35)[t[q]], col[q])

    def skin(x, y):                                                     # 正面那一點的皮膚在 z 多少
        z = np.linspace(0, 10, 401)
        d = body(np.column_stack([np.full_like(z, x), np.full_like(z, y), z]))
        return float(z[d < 0].max())
    K, WH = tag('#2a1712'), tag('#ffffff')
    b = Builder('f')
    for s in (-1, 1):
        g = M((s * 3.0, 22.1, skin(3.0, 22.1) - 0.25), rot=(-0.12, s * 0.42, 0))      # 大眼睛
        b.add(sphere(1.0, 18, 12), WH, g @ M(scale=(1.42, 1.78, 0.6)))
        b.add(sphere(1.0, 16, 10), K, g @ M((-s * 0.14, -0.1, 0.32), scale=(1.06, 1.4, 0.46)))
        b.add(sphere(1.0, 8, 6), WH, g @ M((-s * 0.14 + 0.36, 0.55, 0.72), scale=(0.36, 0.44, 0.14)))
        b.add(sphere(1.0, 8, 6), WH, g @ M((-s * 0.14 - 0.3, -0.62, 0.72), scale=(0.2, 0.24, 0.12)))
        b.add(sphere(1.0, 12, 8), tag('#f08a6a'), M((s * 5.3, 19.3, skin(5.3, 19.3) - 0.1), rot=(0, s * 0.8, 0), scale=(1.0, 0.68, 0.4)))
        b.add(sphere(1.0, 10, 6), tag(DARK), M((s * 3.1, 25.0, skin(3.1, 25.0) + 0.05), rot=(-0.5, s * 0.35, s * 0.12), scale=(1.0, 0.26, 0.24)))   # 眉毛
        for k in range(15):                                                           # 嘴
            a = math.pi * (1.02 + 0.96 * k / 14)
            x, y = s * 0.85 + 0.85 * math.cos(a), 18.75 + 0.62 * math.sin(a)
            b.add(sphere(0.17, 6, 4), K, M((x, y, skin(x, y) + 0.02)))
        b.add(box(0.5, 0.95, 0.24), WH, M((s * 0.27, 17.75, skin(0.3, 18.1) + 0.05)))  # 大門牙
    b.add(sphere(1.0, 14, 9), K, M((0, 20.1, skin(0, 20.1) + 0.05), scale=(0.95, 0.66, 0.55)))
    finish(b, sp['face'], reach=0.7, rays=10, cell=3, ground=False, floor=0.6)

    b = Builder('b')
    for s in (-1, 1):
        for k in range(3):                                              # 腳趾、耳朵裡面
            b.add(sphere(1.0, 8, 6), tag('#8a3c14'), M((s * 4.7 + (k - 1) * 1.15, 0.75, 8.6 - 0.3 * abs(k - 1)), scale=(0.6, 0.62, 0.7)))
        b.add(sphere(1.0, 10, 7), tag('#f3b48c'), M((s * 4.75, 26.2, 0.98), rot=(-0.05, s * 0.2, -s * 0.28), scale=(0.72, 1.55, 0.5)))
    for k in range(22):                                                 # 綠圍巾：脖子一圈
        a = 2 * math.pi * k / 22
        b.add(sphere(1.0, 7, 5), tag('#2f7a55' if k % 2 else '#3f9467'), M((5.0 * math.sin(a), 15.6 - 0.35 * math.cos(a), 0.6 + 4.6 * math.cos(a)), rot=(0, a, 0), scale=(0.95, 0.95, 0.75)))
    for k in range(6):                                                  # 垂下來的一截
        b.add(sphere(1.0, 10, 6), tag('#3f9467' if k % 2 else '#2f7a55'), M((-4.9 - 0.42 * k, 15.0 - 0.8 * k, 3.0 + 0.24 * k), rot=(-0.12, -0.75, 0.42), scale=(1.12 + 0.05 * k, 0.62, 0.5)))
    leaf(b, M((1.2, 27.1, 2.2), rot=(-0.55, 0.15, -0.35)), 2.3, '#e8391f', 0.2)       # 頭上的楓葉
    finish(b, sp['body'], reach=1.0, rays=10, cell=3, ground=False, floor=0.55)

    b, x, y, z = Builder('a'), *AC                                      # 橡果：金黃的果實、格紋帽子、短柄
    lift = SQ_CUT - 9.15 + 0.0
    b.add(sphere(1.0, 24, 16), tag('#e9a52c'), M((x, y - 0.1 + lift, z), scale=(3.1, 3.2, 3.0)))
    for a in range(8):                                                  # 果實上直直的亮紋
        th = 2 * math.pi * a / 8 + 0.2
        b.add(sphere(1.0, 6, 8), tag('#f7c659'), M((x + 1.95 * math.sin(th), y - 0.3 + lift, z + 1.9 * math.cos(th)), rot=(0, th, 0), scale=(0.3, 1.8, 1.08)))
    V, T, sm = sphere(1.0, 24, 10)
    b.add(([(p[0], max(p[1], -0.12), p[2]) for p in V], T, sm), tag('#6b3a1e'), M((x, y + 1.5 + lift, z), scale=(3.35, 1.9, 3.25)))
    for ring in range(3):
        n_ = (16, 12, 7)[ring]
        for k in range(n_):
            a, e = 2 * math.pi * (k + 0.5 * (ring % 2)) / n_, (0.10, 0.52, 0.95)[ring]
            b.add(sphere(0.55, 7, 5), tag('#8a5230' if (k + ring) % 2 else '#7a4526'), M((x + 3.2 * math.cos(e) * math.sin(a), y + 1.5 + lift + 1.85 * math.sin(e), z + 3.1 * math.cos(e) * math.cos(a)), scale=(0.95, 0.72, 0.95)))
    b.add(cylinder(0.32, 1.3, 8, r2=0.42), tag(DARK), M((x, y + 3.2 + lift, z), rot=(0, 0, -0.25)))
    finish(b, sp['acorn'], reach=0.9, rays=12, cell=3, ground=False, floor=0.6)
    b = Builder('h')                                                    # 抱住橡果的手指
    for s in (-1, 1):
        for k in range(3):
            b.add(sphere(1.0, 8, 6), tag('#8a3c14'), M((s * (2.55 - 0.1 * k), 10.75 + 0.78 * k, 8.5 + 0.1 * k), rot=(0, s * 0.5, s * 0.15), scale=(0.95, 0.42, 0.5)))
    finish(b, sp['body'], reach=0.6, rays=8, cell=3, ground=False, floor=0.6)

    def rock(p):                                                        # 岩石台座：一圈往外突的石頭，下半截埋進坡裡
        d = np.maximum(E(p, (1.5, -4.6, 0.5), (12.0, 8.4, 10.2)), p[:, 1] - 0.4)
        for k in range(9):
            a = 2 * math.pi * k / 9 + 0.3
            d = S(d, E(p, (1.5 + 9.8 * math.sin(a), -3.4 + 0.5 * math.sin(k * 2.1), 0.5 + 8.2 * math.cos(a)), (4.2, 4.0 + 0.6 * math.sin(k * 1.7), 3.8)), 0.8)
        return np.maximum(d, -8.0 - p[:, 1])
    v, n, t, _ = SC.sculpt(rock, (-16, -8.6, -16), (19.5, 2.4, 17), 0.7, 1500, None, 0.7, sym=False)
    band = np.floor(v[:, 1] * 0.62 + 0.4 * np.sin(v[:, 0] * 0.35) + 20).astype(int) % 3
    c = np.array([lin('#a63f26'), lin('#c96a3c'), lin('#dd9a63')])[band] * (0.72 + 0.28 * np.clip((n[:, 1:2] + 0.6) / 1.4, 0, 1))
    sp['base'].add(v, t, n[t], c[t], SK.paint())
    return {k: q.build() for k, q in sp.items()}


# ================================================================ 溪谷、髮夾、崖頂（US-046）：成排的花草落葉帶、溪邊的蘆葦與石頭、木屋、觀景台
# 帶狀的一件長 5 公尺，一件接一件排成帶子，所以面數壓得很低；*_low_*、drift_* 都在 0.9 公尺以下（車開得到的地方用）

def _litter():
    """落葉的貼圖（tools/art/make_canyon_tex.py 的 litter）。"""
    return SK._mat('P_CanyonLitter', 'litter', 0.9, alpha='mask')


def leaf_strip(sp, k, rnd, w=5.2, d=1.3, x0=0.0, z0=0.0, a=0.0, h=0.14, y0=0.035, loose=9):
    """一片矮矮隆起的落葉，邊緣就是貼圖上葉片的輪廓。k：用圖集的第幾條；兩頭與兩側貼地。"""
    nx, nz = 7, 3
    ph, c, s = rnd.uniform(0, 6.28), math.cos(a), math.sin(a)
    V, U = [], []
    for i in range(nx + 1):
        for j in range(nz + 1):
            u, v = i / nx, j / nz
            x, z = (u - 0.5) * w, (0.5 - v) * d
            y = y0 + h * math.sin(math.pi * v) * min(1.0, 3.2 * min(u, 1 - u)) * (0.8 + 0.35 * math.sin(u * 9 + ph))
            V.append((x0 + x * c + z * s, y, z0 - x * s + z * c))
            U.append((u, 1 - (k + 1 - v) * 112 / 384))
    T = []
    for i in range(nx):
        for j in range(nz):
            p = i * (nz + 1) + j
            T += [(p, p + nz + 1, p + nz + 2), (p, p + nz + 2, p + 1)]
    V = np.array(V)
    N = np.zeros_like(V)
    for t in T:
        N[list(t)] += np.cross(V[t[1]] - V[t[0]], V[t[2]] - V[t[0]])
    N = N / np.linalg.norm(N, axis=1)[:, None] + (0, 0.6, 0)
    T = np.array(T)
    sp.add(V, T, N[T], np.ones((len(T), 3, 3)), _litter(), np.array(U)[T])
    for i in range(loose):                                              # 翹起來的單片葉子：近看有厚度，輪廓不會一刀平
        u, v, r, t, b = rnd.uniform(0.08, 0.92), rnd.uniform(0.15, 0.85), rnd.uniform(0.2, 0.27), rnd.uniform(0, 6.28), rnd.uniform(0.1, 0.32)
        x, z, g = (u - 0.5) * w, (0.5 - v) * d, rnd.randrange(10)
        n = np.array([math.sin(b) * math.sin(t), math.cos(b), math.sin(b) * math.cos(t)])
        e = np.cross((0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0), n)
        e /= np.linalg.norm(e)
        f = np.cross(n, e)
        o = np.array([x0 + x * c + z * s, y0 + 0.04 + h * math.sin(math.pi * v) * 0.9 + r * math.sin(b) * 0.6, z0 - x * s + z * c])
        P = [o - r * e - r * f, o + r * e - r * f, o + r * e + r * f, o - r * e + r * f]
        ub = [((48 * g + p) / 512, 1 - (360 + q) / 384) for p, q in ((2, 22), (46, 22), (46, -22), (2, -22))]
        up = n + (0, 0.8, 0)
        for tri in ((0, 1, 2), (0, 2, 3)):
            tri = tri if np.cross(P[tri[1]] - P[tri[0]], P[tri[2]] - P[tri[0]]) @ n > 0 else tri[::-1]
            sp.add([P[j] for j in tri], [(0, 1, 2)], [[up] * 3], np.full((1, 3, 3), 1.05), _litter(), [[ub[j] for j in tri]])


# 灌木的配色（由暗到亮），跟楓樹樹冠同一種大色塊
SHRUB = {'green': ('#28361a', '#526628', '#838f36', '#bdb955'), 'gold': ('#8a4a0c', '#cf8416', '#f4b42c', '#ffdf6e'),
         'orange': LEAVES['orange'], 'red': LEAVES['red']}


def bush(sp, lobes, col, rnd, target, flowers=0, tint=('#fff0d0', '#ffd45a'), r=0.17):
    """不規則的葉團，做法跟楓樹樹冠一樣（SK.puff）；上面點幾朵立體小花。lobes：[(x, z, 寬, 頂, 底)]，頂、底＝離地幾公尺。"""
    L, balls = [], []
    for x, z, w, t, b in lobes:
        h = 0.6 * (t - b)                                               # 上圓下寬的圓頂，底部埋進地裡
        c, q = np.array((x, t - h, z)), np.array((w, h, w * 0.92))
        L.append((c, q))
        balls.append((c, q))
        a0 = rnd.uniform(0, 6.28)
        for k, e in enumerate((0.05, 0.9, 0.3, 0.6)):      # 繞著圓頂再冒幾個小葉團，輪廓才不會是一顆蛋
            a, r_ = a0 + k * 1.75 + rnd.uniform(-0.3, 0.3), w * rnd.uniform(0.46, 0.6)
            d = np.array((math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)))
            y = min(r_ * 0.85, h * 0.5)
            p = c + d * q * 0.78
            balls.append((np.array((p[0], min(p[1], t - y), p[2])), np.array((r_, y, r_))))
    SK.puff(sp, balls, SHRUB[col], target, rnd, k=0.05, tex=1.6, h=0.08, floor=-0.06)
    C, R = np.array([c for c, _ in balls]), np.array([q for _, q in balls])
    v, t = sp.v[-1], sp.t[-1] - (sp.n - len(sp.v[-1]))
    d = np.linalg.norm((v[:, None] - C) / R, axis=2)                    # 每個點屬於哪一個小葉團：團與團的交界壓暗、法線順著那一團，不加面數也分得出一團一團
    near, gap = d.argmin(1), np.partition(d, 1, axis=1)
    shade = (0.6 + 0.4 * np.clip((gap[:, 1] - gap[:, 0]) / 0.3, 0, 1)) * np.array([rnd.uniform(0.92, 1.16) for _ in balls])[near]
    sp.col[-1] = sp.col[-1] * shade[t][:, :, None]
    n = (v - C[near]) / R[near] ** 2
    n = n / np.linalg.norm(n, axis=1)[:, None] + (0, 0.45, 0)
    sp.cn[-1] = 0.45 * sp.cn[-1] + 0.55 * (n / np.linalg.norm(n, axis=1)[:, None])[t]
    for i in range(flowers):
        c, q = L[i % len(L)]
        a, e = rnd.uniform(0, 6.28), rnd.uniform(0.4, 1.25)
        d = np.array([math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)])
        far = 0.0                                                       # 從葉團中心往外，最遠碰到哪一團的表面
        for m, v in balls:
            o, g = (np.array(c) - m) / v, d / v
            A, B, C = g @ g, o @ g, o @ o - 1
            if B * B > A * C:
                far = max(far, (-B + math.sqrt(B * B - A * C)) / A)
        p = np.array(c) + d * far * 0.99
        u = np.cross(d, (0.2, 0.1, 1.0))
        u /= np.linalg.norm(u)
        w, z = np.cross(d, u), r * rnd.uniform(0.85, 1.2)
        V = np.array([p + d * 0.03] + [p + (u * math.cos(k * 1.257) + w * math.sin(k * 1.257)) * z + d * z * 0.35 for k in range(5)])
        T = np.array([(0, 1 + k, 1 + (k + 1) % 5) for k in range(5)])
        C = np.array([lin('#f2a81e')] + [lin(tint[i % len(tint)])] * 5)
        sp.add(V, T if np.cross(V[1] - V[0], V[2] - V[0]) @ d > 0 else T[:, ::-1], np.broadcast_to(d + [0, 0.4, 0], (5, 3, 3)), C[T], SK.paint())


def drift(name, seed, k):
    """被風掃成一片的落葉：扁扁的、邊緣不規則，看得出一片片楓葉。三款。"""
    sp = Soup(name)
    leaf_strip(sp, k, random.Random(seed))
    return sp.build()


def flower_band(name, seed, cols, tall=False):
    """一叢叢相連、高高低低的葉團，兩種顏色，零星幾朵菊花。tall：種在護牆外面的那一款，往下多伸一截（牆外的地常比路面低）。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    top, low = (1.5, -0.9) if tall else (0.66, -0.12)
    x = -2.3
    for i, (col, n) in enumerate(zip(cols, ((2, 1), (1, 2), (2, 1))[seed % 3])):
        lobes = []
        for _ in range(n):
            w = rnd.uniform(0.6, 0.9)
            x += w * 0.95
            lobes.append((x, rnd.uniform(-0.2, 0.2), w, top * rnd.uniform(0.62, 0.78) + (w - 0.6) * 0.75 * top, low))
            x += w * 0.9
        if lobes:
            bush(sp, lobes, col, rnd, (84 if tall else 70) * n, (5 if tall else 4) * n, (('#fff0d0', '#ffd45a'), ('#ffe9a8', '#e8482c'))[(seed + i) % 2])
    return sp.build()


def flower_bed(name, seed, cols, big=True):
    """草地上的花壇：big 是主花叢，中間高到 0.8 公尺、外圈矮的圍著；另一款是矮矮的小叢。外圍都散著落葉。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    a0 = rnd.uniform(0, 6.28)
    for k in range(3 if big else 2):
        a = a0 + k * 2.1
        leaf_strip(sp, (k + seed) % 3, rnd, 3.6, 1.5, 0.95 * math.sin(a), 0.95 * math.cos(a), a, 0.07, 0.03 + 0.012 * k, 3)
    at = lambda a, q: (q * math.sin(a0 + a), q * math.cos(a0 + a))  # noqa: E731
    if big:
        bush(sp, [(*at(0, 0.15), 1.2, 0.72, -0.1), (*at(2.6, 0.85), 0.8, 0.58, -0.1)], cols[0], rnd, 170, 9, ('#fff0d0', '#ffd45a'), 0.17)
        bush(sp, [(*at(0.7, 1.45), 0.55, 0.42, -0.1), (*at(1.7, 1.5), 0.42, 0.32, -0.1), (*at(4.3, 1.4), 0.6, 0.45, -0.1), (*at(5.4, 1.5), 0.4, 0.3, -0.1)], cols[1], rnd, 150, 6, ('#fff0d0', '#e8482c'), 0.14)
    else:
        bush(sp, [(*at(0, 0.3), 0.6, 0.45, -0.1), (*at(2.8, 0.55), 0.42, 0.3, -0.1)], cols[0], rnd, 80, 4, ('#fff0d0', '#e8482c'), 0.14)
    return sp.build()


def reeds(name, seed, n=20, w=2.1):
    """溪邊的蘆葦：一根根細長的葉子，幾支蓬鬆的穗。0.9 公尺以下。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    V, T, K, N = [], [], [], []
    for i in range(n):
        x, z = rnd.uniform(-w, w), rnd.gauss(0, 0.22)
        h, a, lean = rnd.uniform(0.45, 0.74), rnd.uniform(0, 6.28), rnd.uniform(0.08, 0.26)
        dx, dz = math.cos(a), math.sin(a)
        c = [lin(q) for q in rnd.choice((('#5f6a26', '#a7a03e', '#e6d27a'), ('#6b6a24', '#c2a642', '#f3dc8c')))]
        k, hw = len(V), 0.055
        V += [(x - dz * hw, -0.05, z + dx * hw), (x + dz * hw, -0.05, z - dx * hw), (x + dz * hw * 0.8 + dx * lean * 0.4, h * 0.6, z - dx * hw * 0.8 + dz * lean * 0.4),
              (x - dz * hw * 0.8 + dx * lean * 0.4, h * 0.6, z + dx * hw * 0.8 + dz * lean * 0.4), (x + dx * lean, h, z + dz * lean)]
        for t, q in (((0, 1, 2), (0, 0, 1)), ((0, 2, 3), (0, 1, 1)), ((3, 2, 4), (1, 1, 2))):
            for s in (1, -1):                                           # 兩面都看得到
                T.append([k + j for j in t[::s]])
                K.append([c[j] for j in q[::s]])
                N.append([(dx * s * 0.5, 0.8, dz * s * 0.5)] * 3)
    sp.add(V, T, N, K, SK.paint())
    b = Builder(name + '_t')
    for i in range(6):
        x, z = -w + 2 * w * (i + 0.5) / 6 + rnd.uniform(-0.15, 0.15), rnd.gauss(0, 0.16)
        t = rnd.uniform(-0.16, 0.16)
        b.add(cylinder(0.022, 0.56, 3, cap=False), tag('#a7a03e'), M((x, 0, z), rot=(0, 0, t)))
        b.add(sphere(0.085, 4, 3), tag(('#8a4a26', '#c98a4a')[i % 2]), M((x - math.sin(t) * 0.68, 0.68 * math.cos(t), z), rot=(0, 0, t), scale=(1, 2.1, 1)))
    finish(b, sp, reach=0.2, rays=4, ground=False, floor=0.8)
    return sp.build()


def stones(name, seed, big=0.62):
    """溪邊的圓石頭，一長排大小不一；底部埋進地裡半公尺，放在斜的河岸上也不會露出縫。"""
    rnd = np.random.default_rng(seed)
    sp = Soup(name)
    for i, x in enumerate((-1.9, -0.75, 0.6, 1.8)):
        x, z = x + 0.25 * (rnd.random() - 0.5), 0.4 * (rnd.random() - 0.5)
        w, h, d = (0.55 + 0.3 * rnd.random(), big * (0.7 + 0.42 * rnd.random()), 0.45 + 0.2 * rnd.random())
        f = lambda p, c=(x, 0.0, z), r=(w, h, d), i=i: np.maximum(SC.ellipsoid(p, c, r) + 0.05 * np.sin(p[:, 0] * 4 + i) * np.sin(p[:, 2] * 5 + p[:, 1] * 3), -0.5 - p[:, 1])  # noqa: E731
        v, n, t, _ = SC.sculpt(f, (x - w - 0.2, -0.6, z - d - 0.2), (x + w + 0.2, h + 0.2, z + d + 0.2), max(w, h) / 5, 46, None, 0.5, sym=False)
        c = lin(('#c9c4ba', '#a8a49c', '#ddd5c4', '#8f8f8c')[(i + seed) % 4]) * (0.55 + 0.45 * np.clip(v[:, 1:2] / 0.4 + 0.2, 0, 1))
        sp.add(v, t, n[t], c[t], SK.paint())
    return sp.build()


def ripple(name, seed):
    """溪水：天空反光讓水面看起來是一條淺色帶子，所以疊上幾片深青色的水流，每一片上緣一道白色水花，順著水流（長邊）。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    E = [(2.75 * math.cos(k * math.pi / 5), -0.02, 1.5 * math.sin(k * math.pi / 5)) for k in range(10)]        # 底下一整片深藍
    sp.add(E, [(0, k + 1, k) for k in range(1, 9)], [[(0, 1, 0)] * 3] * 8, [[lin('#0d5f9e')] * 3] * 8, SK.paint())
    for i in range(4):
        x, z, L = rnd.uniform(-0.9, 0.9), -1.2 + 0.8 * i, rnd.uniform(1.9, 2.7)
        for w, y, dz, c, q in ((0.36, 0.0, 0.0, ('#0a4a80', '#1c86bd')[i % 2], 1.0), (rnd.uniform(0.2, 0.3), 0.02, -0.26, '#f4fdff', 0.8)):
            H = L * q
            P = [(x - H, y, z + dz), (x - H * 0.35, y, z + dz - w), (x + H * 0.4, y, z + dz - w * 0.7), (x + H, y, z + dz + 0.12), (x + H * 0.4, y, z + dz + w * 0.8), (x - H * 0.35, y, z + dz + w)]
            sp.add(P, [(0, j + 1, j) for j in range(1, 5)], [[(0, 1, 0)] * 3] * 4, [[lin(c)] * 3] * 4, SK.paint())
    for x, z, q in ((-1.5, 0.5, 0.62), (-0.6, 0.95, 0.42), (-2.2, 1.15, 0.36), (1.7, -0.7, 0.4)) if seed % 2 == 0 else ():   # 一組露出水面的圓石，腳邊一圈白水花
        a0 = rnd.uniform(0, 6)
        foam = [(x + 1.55 * q * math.sin(a0 + k * 1.047), 0.03, z + 1.25 * q * math.cos(a0 + k * 1.047)) for k in range(6)]
        sp.add(foam, [(0, k, k + 1) for k in range(1, 5)], [[(0, 1, 0)] * 3] * 4, [[lin('#f4fdff')] * 3] * 4, SK.paint())
        V = [(x + q * w * 1.2 * math.sin(a0 + k * 1.047), y, z + q * w * math.cos(a0 + k * 1.047)) for y, w in ((-0.35, 1.05), (q * 0.45, 0.95), (q * 0.85, 0.5)) for k in range(6)] + [(x, q * 0.95, z)]
        N = np.array([(v[0] - x, max(0.0, v[1]) * 1.3 + 0.1, v[2] - z) for v in V])
        T = [t for j in (0, 6) for k in range(6) for t in ((j + k, j + (k + 1) % 6, j + 6 + (k + 1) % 6), (j + k, j + 6 + (k + 1) % 6, j + 6 + k))] + [(12 + k, 12 + (k + 1) % 6, 18) for k in range(6)]
        C = np.array([[c * (0.62 if v[1] < 0 else 1.0) for c in lin(('#ddd5c4', '#b9b4aa')[q < 0.4])] for v in V])
        sp.add(V, T, N[np.array(T)], C[np.array(T)], SK.paint())
    return sp.build()


def pier_base(name='pier_base_a'):
    """吊橋溪對岸兩根橋柱共用的基座（原點在兩根橋柱中間的水面高度，+X 順著溪往前、+Z 朝路）：偏暖的砂岩石塊。
    岩腳在橋柱前後往溪裡鼓出來，底下兩階做得比那塊岩腳更長更寬，把它包進去：從車上看到的是一整條平的底邊，不是被岩腳斜切的柱腳。"""
    b = Builder(name)
    line = '#8f5d3a'
    for x0, x1, y0, y1, z0, z1, rows in ((-14.0, 7.0, -3.4, 3.1, -6.0, 6.3, (1.45,)), (-10.5, 6.0, 3.55, 7.8, -6.0, 4.6, (5.6,)), (-6.8, 5.4, 8.25, 11.3, -4.0, 3.3, (9.75,))):
        b.add(box(x1 - x0, y1 - y0, z1 - z0, base=True), tag('#c98f5e'), M(((x0 + x1) / 2, y0, (z0 + z1) / 2)))
        b.add(box(x1 - x0 + 0.6, 0.45, z1 - z0 + 0.6, base=True), tag('#ecc794'), M(((x0 + x1) / 2, y1, (z0 + z1) / 2)))
        for y in rows:                                                         # 石縫：橫的繞過朝路與朝起點那兩面，直的上下錯開
            b.add(box(x1 - x0, 0.12, 0.04), tag(line), M(((x0 + x1) / 2, y, z1 + 0.01)))
            b.add(box(0.04, 0.12, z1 - z0), tag(line), M((x0 - 0.01, y, (z0 + z1) / 2)))
            n = round((x1 - x0) / 3.2)
            for k in range(n):
                up = k % 2
                h = (y1 - y) if up else (y - max(y0, 0.0))
                b.add(box(0.12, h, 0.04), tag(line), M((x0 + (x1 - x0) * (k + 0.5) / n, y + (h / 2 if up else -h / 2), z1 + 0.01)))
    for s in (-1, 1):                                                          # 柱腳的收頭（兩根橋柱的連線跟溪差 23 度）
        b.add(box(2.4, 0.8, 2.4, base=True), tag('#d6a271'), M((2.76 * s, 11.75, -1.17 * s), rot=(0, math.radians(23), 0)))
    return finish(b, reach=0.5, rays=8, cell=4.5)


def _logs(b, m, w, h, d, color=LOG, r=0.19):
    """原木牆：四面一根根橫的圓木，牆角交錯突出。"""
    b.add(box(w, h, d, base=True), tag('#8a5633'), m)
    n = round(h / (2 * r))
    for k in range(n):
        y = (k + 0.5) * h / n
        for s in (-1, 1):
            b.add(cylinder(r, w + 0.7, 6), tag((color, '#8f5a36')[k % 2]), m @ M((-w / 2 - 0.35, y, s * d / 2), rot=(0, 0, -math.pi / 2)))
            b.add(cylinder(r, d + 0.7, 6), tag((color, '#8f5a36')[k % 2]), m @ M((s * w / 2, y, -d / 2 - 0.35), rot=(math.pi / 2, 0, 0)))


def _glow_window(b, m, w=0.95, h=0.95):
    b.add(box(w + 0.26, h + 0.26, 0.12), tag(CREAM), m)
    b.add(box(w, h, 0.06), tag('#ffd97a'), m @ M((0, 0, 0.06)))
    b.add(box(0.08, h, 0.05), tag(CREAM), m @ M((0, 0, 0.10)))
    b.add(box(w, 0.08, 0.05), tag(CREAM), m @ M((0, 0, 0.10)))


def cabin(name, i):
    """木屋三款：0 紅屋頂、山牆朝前；1 金黃屋頂、屋脊跟路平行；2 深綠屋頂、兩層樓。底下的石台往下 3 公尺，擺在坡上也站得穩。"""
    import coast_kit as CK
    roof, trim = ((RED, CREAM), ('#d98a24', DARK), ('#3f6b45', CREAM))[i]
    W, H, D_ = ((5.0, 2.7, 4.6), (6.0, 2.6, 4.2), (4.6, 4.7, 4.4))[i]
    b = Builder(name)
    b.add(box(W + 1.5, 3.5, D_ + 3.0, base=True), tag('#9a8270'), M((0, -3.0, 0.5)))
    b.add(box(W + 1.7, 0.16, D_ + 3.2), tag('#c9ac8c'), M((0, 0.5, 0.5)))
    m = M((0, 0.55, -0.4))
    _logs(b, m, W, H, D_)
    side = i == 1                                                       # 屋脊跟路平行
    span, run = (D_, W) if side else (W, D_)
    R = m @ M((0, H, 0), rot=(0, math.pi / 2 if side else 0, 0))
    rise = 1.7 if side else 2.0
    CK._gable(b, R, span, rise, run, WOOD)
    CK._roof(b, R @ M((0, -0.1, 0)), span + 1.3, run + 1.3, rise + 0.45, roof, trim, 0.2, 3)
    F = m @ M((0, 0, D_ / 2 + 0.17))
    b.add(box(1.36, 2.2, 0.12, base=True), tag(CREAM), F @ M((-1.15, 0, 0.04)))
    b.add(box(1.08, 2.05, 0.1, base=True), tag((DARK, RED, GOLD)[i]), F @ M((-1.15, 0, 0.1)))
    b.add(sphere(0.08, 6, 4), tag(GOLD), F @ M((-0.76, 1.0, 0.19)))
    _glow_window(b, F @ M((1.1, 1.4, 0.05)))
    if i == 2:
        for sx in (-1, 1):
            _glow_window(b, F @ M((sx * 1.15, 3.6, 0.05)))
    for sx in (-1, 1):
        _glow_window(b, m @ M((sx * (W / 2 + 0.2), 1.4, 0), rot=(0, sx * math.pi / 2, 0)))
    if not side:                                                        # 門廊：頂、兩根柱、楓葉牌
        for sx in (-1, 1):
            b.add(cylinder(0.13, 2.4, 7), tag(LOG), F @ M((sx * (W / 2 - 0.1), 0, 1.55)))
        b.add(box(W + 0.9, 0.16, 2.0), tag(roof), F @ M((0, 2.55, 0.85), rot=(0.16, 0, 0)))
        b.add(box(W + 0.9, 0.2, 0.14), tag(trim), F @ M((0, 2.4, 1.84)))
        leaf(b, F @ M((0, H + 0.75, -0.02)), 0.5, GOLD, 0.14)
    x = W / 2 - 0.9                                                     # 石頭煙囪：從屋頂裡面往上長
    b.add(box(0.85, rise + 2.0, 0.85, base=True), tag('#a08574'), m @ M((x, H - 0.4, -1.1)))
    b.add(box(1.05, 0.2, 1.05), tag('#d9c2a4'), m @ M((x, H + rise + 1.65, -1.1)))
    pumpkin(b, W / 2 - 0.85, 0.58, D_ / 2 + 0.75, 0.36)
    pumpkin(b, W / 2 - 1.55, 0.58, D_ / 2 + 0.95, 0.26, '#f0a42e')
    return finish(b, cell=2.6, rays=12, strict=True)


def lookout(name='lookout_a'):
    """觀景台：四根粗原木柱架高的平台、欄杆、木瓦尖頂、樓梯，前面掛一塊楓葉牌。柱子往下多 2.5 公尺插進坡裡。"""
    b, W = Builder(name), 4.4
    q, top = W / 2 - 0.3, 3.4
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(cylinder(0.27, 2.5 + top + 2.9, 9), tag(LOG), M((sx * q, -2.5, sz * q)))
        for rot, p in ((0, (0, 1.7, sx * q)), (math.pi / 2, (sx * q, 1.7, 0))):
            for t in (-1, 1):
                b.add(box(math.hypot(2 * q, 2.7), 0.16, 0.12), tag('#8f5a36'), M(p, rot=(0, rot, 0)) @ M(rot=(0, 0, t * math.atan2(2.7, 2 * q))))
    b.add(box(W + 0.7, 0.24, W + 0.7), tag(WOOD), M((0, top, 0)))
    b.add(box(W + 0.9, 0.16, W + 0.9), tag(DARK), M((0, top - 0.18, 0)))
    e = W / 2 + 0.2
    for a in range(4):                                                  # 欄杆：後面那一側留給樓梯
        m, back = M(rot=(0, a * math.pi / 2, 0)), a == 2
        for y in (0.55, 1.05):
            b.add(box(e if back else 2 * e, 0.12, 0.12), tag(CREAM if y > 1 else LOG), m @ M((-e / 2 if back else 0, top + y, e)))
        for k in range(3 if back else 7):
            b.add(box(0.1, 1.0, 0.1, base=True), tag(LOG), m @ M((-e * (k + 0.5) / 3 if back else -e + 2 * e * (k + 0.5) / 7, top + 0.1, e)))
    b.add(cone(W * 0.86, 2.1, 4), tag(RED), M((0, top + 2.75, 0), rot=(0, math.pi / 4, 0)))
    b.add(cylinder(W * 0.88, 0.16, 4), tag(CREAM), M((0, top + 2.62, 0), rot=(0, math.pi / 4, 0)))
    b.add(sphere(0.28, 8, 6), tag(GOLD), M((0, top + 4.85, 0)))
    b.add(box(2.6, 1.2, 0.14), tag(DARK), M((0, top + 0.62, e + 0.14)))   # 楓葉牌：貼在前面的欄杆外側
    b.add(box(2.4, 1.0, 0.14), tag(RED), M((0, top + 0.62, e + 0.18)))
    leaf(b, M((0, top + 0.66, e + 0.27)), 0.46, GOLD, 0.12)
    for s in (-1, 1):                                                   # 樓梯
        b.add(box(0.14, 5.3, 0.2), tag(LOG), M((-e / 2 + s * 0.6, top / 2 - 0.12, -e - 1.7), rot=(0.78, 0, 0)))
    for k in range(9):
        b.add(box(1.2, 0.1, 0.34), tag(WOOD), M((-e / 2, top - 0.3 - k * 0.42, -e - 0.12 - k * 0.42)))
    b.add(cylinder(0.07, 1.0, 6), tag(DARK), M((0.9, top + 0.1, 0.9)))   # 望遠鏡
    b.add(cylinder(0.13, 0.75, 8, r2=0.18), tag(GOLD), M((0.9, top + 1.12, 0.65), rot=(math.pi / 2 - 0.1, 0, 0)))
    return finish(b, cell=2.6, rays=12, strict=True)


# ================================================================ 吊橋、岩洞、跳台、楓林小村（US-047）

def _timber(b, m, h, r=0.62, bands=(1.3, 5.2), leaf_y=None, q=1.0):
    """跟起點門同一套的原木柱：石頭柱腳、紅布圈、金繩、頂上一圈亮木。m＝柱腳中心。q：左右壓窄（擺到路上會被拉寬的門用）。"""
    s = m @ M(scale=(q, 1, 1))
    b.add(cylinder(r * 1.55, 0.55, 12, r2=r * 1.4), tag('#8d7a68'), s)
    b.add(cylinder(r * 1.35, 0.25, 12, r2=r * 1.2), tag('#a8937c'), s @ M((0, 0.55, 0)))
    b.add(cylinder(r, h - 0.8, 12, r2=r * 0.9), tag(LOG), s @ M((0, 0.8, 0)))
    for y in bands:
        b.add(cylinder(r * 1.12, 0.5, 12), tag(RED), s @ M((0, y, 0)))
        for d in (-0.05, 0.47):
            b.add(cylinder(r * 1.18, 0.1, 12), tag(GOLD), s @ M((0, y + d, 0)))
    if leaf_y:
        for sz in (1, -1):
            leaf(b, s @ M((0, leaf_y, sz * r * 1.12), rot=(0, 0 if sz > 0 else math.pi, 0)), r * 0.7, GOLD, 0.1)


def arch(kit, name='arch_a_skin', inner=8.0, outer=10.08):
    """跨路的木拱門：起點門的小一號，兩根原木柱、木瓦屋頂、楓葉牌與三角旗。柱子的位置照 common 的 arch_a（inner～outer）。
    擺到路上左右會拉寬 1.2～1.4 倍，圓的東西先壓窄（Q）。"""
    b, Q, cx = Builder(name), 0.8, (inner + outer) / 2
    for sx in (-1, 1):
        _timber(b, M((sx * cx, 0, 0)), 9.0, 0.86, (1.5, 5.6), 3.7, Q)
        b.add(box(0.26, 2.4, 0.3), tag(LOG), M((sx * (cx - 1.25), 6.5, 0), rot=(0, 0, sx * 0.62)))
    for y, r in ((7.4, 0.2), (8.7, 0.27)):
        b.add(cylinder(r, 2 * cx + 2.0, 8), tag(LOG), M((-cx - 1.0, y, 0), rot=(0, 0, -math.pi / 2)))
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(4.5, 1.5, 0.14), tag(DARK), m @ M((0, 8.0, 0.24)))
        b.add(box(4.26, 1.26, 0.1), tag(RED), m @ M((0, 8.0, 0.31)))
        for x, r in ((-1.35, 0.42), (0, 0.56), (1.35, 0.42)):
            leaf(b, m @ M((x, 8.02, 0.38), scale=(Q, 1, 1)), r, GOLD if x == 0 else CREAM, 0.1, 0.8)
        for sx in (-1, 1):
            for k in range(6):
                x = sx * (2.85 + k * 0.72)
                b.add(([(x - 0.32, 8.5, 0.22), (x, 7.55, 0.3), (x + 0.32, 8.5, 0.22)], [(0, 1, 2)], False), tag((RED, CREAM, GOLD)[k % 3]), m)
    top, under = kit.gable_roof(cx + 1.5, 1.5, 1.5, 1.0, 0.18, cols=8, rows=2, expo=1.15, sori=0.2)
    b.add(top, tag('#c25a30'), M((0, 9.0, 0)))
    b.add(under, tag(LOG), M((0, 9.0, 0)))
    b.add(cylinder(0.18, 2 * cx + 3.2, 7), tag(DARK), M((-cx - 1.6, 10.05, 0), rot=(0, 0, -math.pi / 2)))
    return finish(b, cell=4.4, rays=14, strict=True)


def bridge_leg(name='bridge_leg_a'):
    """吊橋橋塔的一腳：前後兩根往上靠攏的原木、橫撐、頂上的橡果，往下多 4 公尺插進坡裡。原點＝橋面高度，屋脊沿路（Z）。吊索從 (0, 10.2, 0) 出去。"""
    b = Builder(name)
    for sz in (-1, 1):
        b.add(box(1.7, 4.6, 1.7, base=True), tag('#a8937c'), M((0, -4.0, sz * 1.75)))
        b.add(box(1.95, 0.22, 1.95), tag('#c9ac8c'), M((0, 0.6, sz * 1.75)))
        lean = M((0, 0.5, sz * 1.75), rot=(-sz * 0.115, 0, 0))
        b.add(cylinder(0.5, 9.9, 10, r2=0.42), tag(LOG), lean)
        for y in (1.6, 6.0):
            b.add(cylinder(0.57, 0.5, 10), tag(RED), lean @ M((0, y, 0)))
            for d in (-0.05, 0.47):
                b.add(cylinder(0.61, 0.09, 10), tag(GOLD), lean @ M((0, y + d, 0)))
    for y, w in ((3.2, 3.7), (7.6, 2.5)):
        b.add(box(0.34, 0.4, w), tag('#8f5a36'), M((0, y, 0)))
    for t in (-1, 1):
        b.add(box(0.2, 0.26, 4.9), tag(WOOD), M((0, 5.4, 0), rot=(t * 1.02, 0, 0)))
    b.add(box(1.5, 0.5, 2.1), tag(DARK), M((0, 10.3, 0)))
    b.add(box(1.75, 0.16, 2.35), tag('#c25a30'), M((0, 10.62, 0)))
    b.add(sphere(0.52, 9, 6), tag(GOLD), M((0, 11.1, 0), scale=(1, 1.1, 1)))
    b.add(sphere(0.6, 9, 5), tag(DARK), M((0, 11.42, 0), scale=(1, 0.6, 1)))
    b.add(cylinder(0.09, 0.32, 5), tag(DARK), M((0, 11.7, 0)))
    return finish(b, cell=3.2, rays=12, strict=True)


def bridge_beam(kit, name='bridge_beam_a'):
    """橋塔兩腳之間的橫樑：長 20 公尺，擺的時候照路寬縮短；兩根原木夾一排木板。"""
    b = Builder(name)
    for y, r in ((7.7, 0.26), (9.5, 0.34)):
        b.add(cylinder(r, 20.0, 8), tag(LOG), M((-10.0, y, 0), rot=(0, 0, -math.pi / 2)))
    for k in range(13):
        b.add(box(0.95, 1.5, 0.16), tag((WOOD, '#a86c3a')[k % 2]), M((-9.0 + 1.5 * k, 8.6, 0)))
    b.add(box(20.6, 0.16, 1.5), tag('#c25a30'), M((0, 9.95, 0)))
    b.add(box(20.4, 0.12, 0.9), tag('#8f3d22'), M((0, 10.08, 0)))
    return finish(b, cell=5.0, rays=10, strict=True)


def bridge_sign(name='bridge_sign_a'):
    """掛在橫樑中間的楓葉牌（兩面）。"""
    b = Builder(name)
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(3.3, 2.2, 0.2), tag(DARK), m @ M((0, 8.6, 0.42)))
        b.add(box(3.0, 1.9, 0.12), tag(RED), m @ M((0, 8.6, 0.5)))
        leaf(b, m @ M((0, 8.68, 0.58)), 0.84, GOLD, 0.12, 0.85)
    return finish(b, cell=3.0, rays=10)


def _lantern(b, m, r=0.5, h=0.86):
    """圓鼓鼓的紅燈籠：亮暗相間的直瓣、上下黑框、金穗。"""
    for k in range(10):
        a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10
        P = [(rr * r * math.sin(a), y * h, rr * r * math.cos(a)) for y, rr in ((-0.5, 0.55), (-0.18, 1.0), (0.18, 1.0), (0.5, 0.55)) for a in (a0, a1)]
        b.add((P, [t for j in (0, 2, 4) for t in ((j, j + 1, j + 3), (j, j + 3, j + 2))], False), tag('#ff7a3a' if k % 2 else '#ffb04a'), m)
    for s in (-1, 1):
        b.add(cylinder(r * 0.62, 0.12, 10), tag(DARK), m @ M((0, s * h * 0.53 - 0.06, 0)))
    b.add(cylinder(0.09, 0.42, 5, r2=0.03), tag(GOLD), m @ M((0, -h * 0.53 - 0.44, 0)))
    b.add(box(0.04, 0.5, 0.04, base=True), tag(DARK), m @ M((0, h * 0.53, 0)))


def lantern_arm(name='lantern_arm_a'):
    """洞口岩壁上的燈籠：一根木臂從岩壁伸出來（往 +Z），掛一盞大燈籠。原點＝木臂的根部。"""
    b = Builder(name)
    b.add(box(0.26, 0.26, 2.5), tag(LOG), M((0, 0, 0.65)))
    b.add(box(0.16, 1.5, 0.16), tag(LOG), M((0, -0.5, 0.35), rot=(-0.8, 0, 0)))
    _lantern(b, M((0, -1.35, 1.55)), 0.72, 1.2)
    return finish(b, reach=0.4, rays=8, ground=False, floor=0.55)


def lantern_post(name='lantern_post_a'):
    """小村路邊的燈籠柱：原木柱、石頭腳、橫木兩頭各掛一盞燈籠。"""
    b = Builder(name)
    b.add(cylinder(0.4, 0.7, 8, r2=0.32), tag('#a8937c'), M((0, -0.3, 0)))
    b.add(cylinder(0.15, 4.4, 8, r2=0.12), tag(LOG), M((0, 0, 0)))
    b.add(box(2.5, 0.16, 0.18), tag(DARK), M((0, 4.0, 0)))
    b.add(box(2.7, 0.08, 0.7), tag('#c25a30'), M((0, 4.42, 0)))
    for s in (-1, 1):
        _lantern(b, M((s * 0.95, 3.0, 0)), 0.42, 0.74)
    return finish(b, reach=0.5, rays=10, floor=0.5)


def wood_fence(name='woodfence_a'):
    """低護欄外面的木柵：兩根粗木樁、兩條橫木，一段 5 公尺；木樁往下多 1.6 公尺，牆外的地比路低也插得到地。"""
    b = Builder(name)
    for x in (-2.0, 0.5):
        b.add(cylinder(0.17, 3.25, 7, r2=0.14), tag(LOG), M((x, -1.6, 0)))
        b.add(cylinder(0.16, 0.06, 7), tag('#e3b77a'), M((x, 1.64, 0)))
    for y, c, t in ((0.72, '#8f5a36', 0.015), (1.28, WOOD, -0.012)):
        b.add(box(5.05, 0.17, 0.12), tag(c), M((0, y, 0.14), rot=(0, 0, t)))
    return finish(b, reach=0.4, rays=8, ground=False, floor=0.5)


def banner_tower(name='banner_tower_a_skin'):
    """彎道外側的指標塔（尺寸照 common 的 banner_tower_a）：四根原木腳、紅布箱、楓葉、木瓦頂。"""
    b = Builder(name)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(cylinder(0.17, 8.4, 7), tag(LOG), M((sx * 1.15, 0, sz * 1.15)))
            b.add(cylinder(0.32, 0.4, 7, r2=0.24), tag('#a8937c'), M((sx * 1.15, 0, sz * 1.15)))
    for a in range(4):
        m = M(rot=(0, a * math.pi / 2, 0))
        for y0 in (0.6, 3.3):
            for t in (-1, 1):
                b.add(box(0.12, 3.35, 0.1), tag('#8f5a36'), m @ M((0, y0 + 1.25, 1.16), rot=(0, 0, t * 0.76)))
        b.add(box(2.6, 0.2, 0.2), tag(LOG), m @ M((0, 5.95, 1.15)))
        leaf(b, m @ M((0, 7.2, 1.2)), 0.72, GOLD, 0.12)
    b.add(box(2.36, 2.3, 2.36), tag(RED), M((0, 7.2, 0)))
    b.add(cone(2.25, 0.95, 4), tag('#c25a30'), M((0, 8.35, 0), rot=(0, math.pi / 4, 0)))
    return finish(b, cell=3.0, rays=10, strict=True)


def flower_isle(name, seed, cols):
    """彎內草地上的主花叢：長 6 公尺多，中間高約 0.8 公尺、往外一圈圈變矮，底下鋪落葉。整件 0.9 公尺以下。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    for k in range(5):
        a = k * 1.257 + 0.4
        leaf_strip(sp, (k + seed) % 3, rnd, 4.2, 1.5, 1.7 * math.sin(a), 1.2 * math.cos(a), 0.22 * math.sin(k * 2.3), 0.07, 0.02 + 0.01 * k, 3)
    bush(sp, [(-0.7, 0.05, 1.05, 0.72, -0.1), (0.75, -0.1, 1.0, 0.68, -0.1)], cols[0], rnd, 240, 13, ('#fff0d0', '#ffd45a'), 0.18)
    bush(sp, [(-2.15, 0.15, 0.8, 0.58, -0.1), (0.1, 1.05, 0.7, 0.5, -0.1)], cols[1], rnd, 130, 8, ('#fff0d0', '#e8482c'), 0.16)
    bush(sp, [(2.2, 0.1, 0.8, 0.6, -0.1), (-0.2, -1.1, 0.65, 0.46, -0.1)], cols[2], rnd, 130, 7, ('#ffe9a8', '#e8482c'), 0.16)
    return sp.build()


def rocks(name, seed, tall=0.6, n=4, target=46):
    """一排紅砂岩的矮石頭（跟岩壁同色、一層深一層淺），底部埋進地裡半公尺。"""
    rnd = np.random.default_rng(seed)
    sp = Soup(name)
    for i in range(n):
        x, z = -1.95 + 3.9 * i / max(1, n - 1) + 0.35 * (rnd.random() - 0.5), 0.4 * (rnd.random() - 0.5)
        w, h, d = 0.5 + 0.35 * rnd.random(), tall * (0.62 + 0.38 * rnd.random()), 0.45 + 0.2 * rnd.random()
        f = lambda p, c=(x, 0.0, z), r=(w, h, d), i=i: np.maximum(SC.ellipsoid(p, c, r) + 0.06 * np.sin(p[:, 0] * 4 + i) * np.sin(p[:, 2] * 5 + p[:, 1] * 3), -0.5 - p[:, 1])  # noqa: E731
        v, n_, t, _ = SC.sculpt(f, (x - w - 0.2, -0.6, z - d - 0.2), (x + w + 0.2, h + 0.2, z + d + 0.2), max(w, h) / 5, target, None, 0.5, sym=False)
        band = (np.floor(v[:, 1:2] / 0.24 + 0.3 * np.sin(v[:, :1] * 2 + i)).astype(int) % 2) == 0
        c = np.where(band, lin(('#b9502f', '#cf6a3c')[(i + seed) % 2]), lin('#e2a06a')) * (0.6 + 0.4 * np.clip(v[:, 1:2] / 0.35 + 0.15, 0, 1))
        sp.add(v, t, soft_up(n_, 0.3)[t], c[t], SK.paint())
    return sp.build()


def boulder(name, seed):
    """圓圓的大砂岩，寬約 3 公尺、露出約 2 公尺，下面多埋 1.5 公尺；蓋住岩腳的交界用。"""
    sp = Soup(name)
    L = [((0, 0.2, 0), (1.55, 1.75, 1.3)), ((1.05, 0.0, 0.45), (0.95, 1.0, 0.9)), ((-0.95, -0.1, 0.5), (0.85, 0.8, 0.8))]

    def f(p):
        d = np.full(len(p), 1e3)
        for c, r in L:
            d = SC.smin(d, SC.ellipsoid(p, c, r), 0.12)
        return np.maximum(d + 0.05 * np.sin(p[:, 0] * 2.7 + seed) * np.sin(p[:, 2] * 3.1 + p[:, 1] * 2), -1.5 - p[:, 1])
    v, n, t, _ = SC.sculpt(f, (-2.2, -1.7, -1.7), (2.4, 2.3, 1.8), 0.24, 320, None, 0.5, sym=False)
    k = np.floor(v[:, 1] / 0.62 + 0.35 * np.sin(v[:, 0] * 1.3 + seed) + 20).astype(int) % 4
    c = np.array([lin(q) for q in ('#b9502f', '#e2a06a', '#cf6a3c', '#a8452c')])[k] * (0.62 + 0.38 * np.clip((v[:, 1:2] + 0.3) / 1.0, 0, 1))
    sp.add(v, t, soft_up(n, 0.25)[t], c[t], SK.paint())
    return sp.build()
