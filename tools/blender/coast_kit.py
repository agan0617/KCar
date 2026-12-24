"""斷崖海岸的港口物件：雙燈塔起點門、戴船長帽的大鯨魚、海鮮攤、木箱、漁網、繫船柱、遠處用的省面椰子樹。build_props.py 的 coast 用。

共用的做法（頂點色烘明暗、Soup、finish、招牌貼圖格子）在 sakura_kit.py，小攤、三角旗、跨路拱門的造型借 beach_kit.py 換配色。
座標一律是遊戲座標（Y 朝上、正面朝 +Z）。
"""
import contextlib
import math

import numpy as np
from mathutils import Vector

import beach_kit as BK
import sakura_kit as SK
import sculpt as SC
from common import Builder, M, box, cone, cylinder, sphere, torus
from sakura_kit import Soup, board, finish, lin, tag

NAVY, WHITE, ORANGE, SKY, DEEP, ROPE = '#1b4f8f', '#f6f1e4', '#f2572b', '#7cc6ea', '#123a6b', '#e8b95a'
WOOD, LOG, STEEL = '#c08a55', '#7d5434', '#5d6b7c'


@contextlib.contextmanager
def harbor():
    """借用海灘的造型時，把它的配色換成港口的，用完還原。"""
    old = {k: getattr(BK, k) for k in ('TEAL', 'WHITE', 'CORAL', 'SUN', 'NAVY', 'PINK', 'WOOD', 'LOG')}
    vars(BK).update(TEAL=NAVY, WHITE=WHITE, CORAL=ORANGE, SUN=ROPE, NAVY=DEEP, PINK=SKY, WOOD=WOOD, LOG=LOG)
    try:
        yield
    finally:
        vars(BK).update(old)


def use():
    SK.use('coast', VERM=ORANGE, GOLD=ROPE, DARK=DEEP)


def anchor(b, m, r, color=ROPE, t=0.13):
    """立體船錨，中心在 m 的原點、半高 r，正面朝 +Z。"""
    c = tag(color)
    b.add(torus(r * 0.2, r * t * 0.7, 12, 6), c, m @ M((0, r * 0.86, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(r * t, r * 1.55, 8), c, m @ M((0, -r * 0.9, 0)))
    b.add(cylinder(r * t * 0.9, r * 1.1, 8), c, m @ M((r * 0.55, r * 0.42, 0), rot=(0, 0, math.pi / 2)))
    pts = [(r * 0.86 * math.sin(a), -r * 0.05 - r * 0.86 * math.cos(a)) for a in (math.radians(-72 + 144 * k / 10) for k in range(11))]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        b.add(cylinder(r * t, math.hypot(x1 - x0, y1 - y0) * 1.1, 7), c, m @ M((x0, y0, 0), rot=(0, 0, -math.atan2(x1 - x0, y1 - y0))))
    for s in (-1, 1):
        b.add(cone(r * 0.27, r * 0.42, 4), c, m @ M((s * r * 0.8, -r * 0.36, 0), rot=(0, 0, s * 0.35), scale=(1, 1, 0.5)))


def start_gate(name='gate_start_a', inner=8.0, outer=10.08):
    """起點門：兩座紅白小燈塔撐起賽事橫幅，橫幅上緣中間掛船錨、兩旁是起跑燈。
    柱子的位置照原本的拱門（inner～outer）。擺到路上左右會拉寬約 1.8 倍、上下約 1.3 倍，圓的東西先壓窄（Q）。
    橫幅放得高：車從起點線後面看過去，下面要露出海上的大鯨魚。"""
    sp, b, Q = Soup(name), Builder('g'), 0.66
    cx = (inner + outer) / 2
    for sx in (-1, 1):
        at = lambda y, x=sx * cx: M((x, y, 0), scale=(Q, 1, 1.25))  # noqa: E731
        b.add(cylinder(1.62, 0.9, 20, r2=1.5), tag('#a9b0b5'), at(0))
        for k in range(6):                                              # 塔身：往上收的紅白條紋
            r0, r1 = 1.40 - 0.085 * k, 1.40 - 0.085 * (k + 1)
            b.add(cylinder(r0, 1.42, 20, r2=r1), tag(ORANGE if k % 2 == 0 else WHITE), at(0.9 + 1.42 * k))
        b.add(cylinder(1.22, 0.24, 20), tag(DEEP), at(9.42))
        for k in range(10):                                             # 燈室外的欄杆
            a = 2 * math.pi * k / 10
            b.add(cylinder(0.05, 0.62, 5), tag(WHITE), at(9.66) @ M((1.12 * math.sin(a), 0, 1.12 * math.cos(a))))
        b.add(torus(1.12, 0.055, 20, 5), tag(WHITE), at(10.28) @ M(rot=(math.pi / 2, 0, 0)))
        b.add(cylinder(0.70, 1.15, 14), tag('#ffe08a'), at(9.66))
        for k in range(7):
            a = 2 * math.pi * k / 7
            b.add(box(0.09, 1.15, 0.09, base=True), tag(DEEP), at(9.66) @ M((0.71 * math.sin(a), 0, 0.71 * math.cos(a))))
        b.add(cylinder(0.98, 0.16, 18), tag(DEEP), at(10.81))
        b.add(sphere(0.88, 18, 8), tag(ORANGE), at(10.95) @ M(scale=(1, 0.85, 1)))
        b.add(sphere(0.2, 8, 6), tag(ROPE), at(11.78))
        b.add(box(0.75, 1.5, 0.14, base=True), tag(DEEP), M((sx * cx, 0.9, 1.72)))        # 塔門與小圓窗
        b.add(cylinder(0.375, 0.14, 12), tag(DEEP), M((sx * cx, 2.4, 1.65), rot=(math.pi / 2, 0, 0)))
        for y in (4.6, 7.3):
            b.add(cylinder(0.34, 0.12, 12), tag(DEEP), M((sx * cx, y, 1.62 - 0.07 * (y - 1)), rot=(math.pi / 2, 0, 0), scale=(Q, 1, 1)))
    for y in (6.75, 9.05):                                              # 上下兩根桅杆
        b.add(cylinder(0.13, 2 * cx, 10), tag(LOG), M((-cx, y, 0), rot=(0, 0, -math.pi / 2)))
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(6.7, 2.3, 0.14), tag(DEEP), m @ M((0, 7.9, 0.14)))
        board(b, 'gate', (0, 7.9, 0.23), 6.45, 2.14, m)
        for sx in (-1, 1):
            for k in range(6):                                          # 橫幅兩旁的三角旗
                x = sx * (3.75 + k * 0.66)
                b.add(([(x - 0.3, 9.0, 0.1), (x, 7.75, 0.2), (x + 0.3, 9.0, 0.1)], [(0, 1, 2)], False), tag((ORANGE, WHITE, SKY)[k % 3]), m)
            b.add(box(1.55, 0.62, 0.24), tag('#22303c'), m @ M((sx * 1.95, 9.5, 0.06)))
            for i in range(2 if sx < 0 else 3):                         # 起跑燈（左二右三）
                x = -1.95 + (i - 0.5) * 0.62 if sx < 0 else 1.95 + (i - 1) * 0.48
                b.add(cylinder(0.2, 0.14, 12), tag('#ff4334'), m @ M((x, 9.5, 0.2), rot=(math.pi / 2, 0, 0), scale=(Q, 1, 1)))
    anchor(b, M((0, 10.15, 0), scale=(Q, 1, 1)), 1.15, ROPE, 0.13)
    finish(b, sp, cell=2.0)
    return sp.build()


def whale(name='whale_a'):
    """海上的大鯨魚（原創造型）：圓滾滾的身體、白肚子、船長帽，頭上噴一柱水（固定造型）。水面在 y＝0。
    水柱要高過起點前的棧橋，所以比身體高很多。擺到賽道上再放大。"""
    E, C = SC.ellipsoid, SC.capsule
    tail = [((0, 3.9, -3.5), 3.9), ((0, 4.0, -8.0), 2.5), ((0, 5.4, -11.6), 1.45), ((0, 7.6, -13.6), 0.95), ((0, 9.0, -14.0), 0.8)]

    def body(p):
        d = E(p, (0, 3.7, 1.2), (5.5, 5.1, 7.3))
        for (a, ra), (b, rb) in zip(tail, tail[1:]):
            d = SC.smin(d, C(p, a, b, ra, rb), 1.1)
        for s in (-1, 1):                                               # 尾鰭兩片、胸鰭一對
            f = SC.smin(C(p, (0, 9.0, -14.0), (s * 2.4, 10.4, -14.6), 0.85, 0.8), C(p, (s * 2.4, 10.4, -14.6), (s * 4.9, 11.3, -15.6), 0.8, 0.28), 0.5)
            d = SC.smin(d, f, 0.6)
            d = SC.smin(d, C(p, (s * 4.6, 2.3, 2.2), (s * 8.3, 0.9, -0.6), 1.0, 0.45), 0.7)
        return d

    def belly(p):                                                       # 白肚子：嘴巴那條線以下
        return p[:, 1] - (2.75 + 0.07 * np.clip(p[:, 2], -9, 9) - 0.028 * p[:, 0] ** 2 * (p[:, 2] > 0))
    sp = Soup(name)
    v, n, t, _ = SC.sculpt(body, (-9.2, -1.4, -16.6), (9.2, 12.2, 9.2), 0.42, 5200, {'belly': belly}, 0.5, sym=False)
    t = t[v[t][:, :, 1].max(1) > -0.6]
    mid = v[t].mean(1)
    white = (belly(mid) < 0) & (mid[:, 2] > -9)
    ao = np.zeros(len(v))
    for d, w in ((0.7, 0.5), (1.8, 0.5)):
        ao += w * np.clip(body(v + n * d) / d, 0, 1)
    sh = (0.5 + 0.5 * ao ** 1.2) * (0.80 + 0.20 * np.clip(v[:, 1] / 8, 0, 1))
    groove = 0.80 + 0.20 * (np.abs(np.sin(v[:, 0] * 2.1)) > 0.28)       # 肚子上的一道道溝
    top = lin('#2f86d6')[None] * (0.75 + 0.45 * np.clip(v[:, 1:2] / 9, 0, 1))
    col = np.where(white[:, None, None], lin('#fdf6e8') * groove[t][:, :, None], top[t]) * sh[t][:, :, None]
    sp.add(v, t, n[t], col, SK.paint())
    b, K = Builder(name), tag('#14213a')
    skin = lambda x, y: 1.2 + 7.3 * math.sqrt(max(0.0, 1 - (x / 5.5) ** 2 - ((y - 3.7) / 5.1) ** 2))  # noqa: E731
    for s in (-1, 1):
        g = M((s * 2.75, 5.0, skin(2.75, 5.0) - 0.15), rot=(-0.2, s * 0.5, 0))   # 大眼睛
        b.add(sphere(1.0, 18, 12), tag('#ffffff'), g @ M(scale=(1.02, 1.3, 0.42)))
        b.add(sphere(1.0, 16, 10), K, g @ M((-s * 0.12, -0.06, 0.22), scale=(0.70, 0.96, 0.34)))
        b.add(sphere(1.0, 8, 6), tag('#ffffff'), g @ M((-s * 0.12 + 0.22, 0.4, 0.5), scale=(0.24, 0.3, 0.1)))
        b.add(sphere(1.0, 12, 8), tag('#ff9f9a'), M((s * 3.9, 3.25, skin(3.9, 3.25) - 0.1), rot=(0, s * 0.8, 0), scale=(0.8, 0.5, 0.3)))
    for i in range(15):                                                 # 笑臉
        a = math.pi * (1.14 + 0.72 * i / 14)
        x, y = 2.1 * math.cos(a), 4.15 + 1.25 * math.sin(a)
        b.add(sphere(0.2, 8, 6), K, M((x, y, skin(x, y) + 0.02)))
    hat = M((0, 8.35, 2.3), rot=(0.22, 0, -0.10))                       # 船長帽：白帽頂、深藍帽圈、金船錨、黑帽簷
    b.add(cylinder(2.7, 1.15, 28, r2=2.85), tag(DEEP), hat)
    b.add(torus(2.8, 0.13, 28, 6), tag(ROPE), hat @ M((0, 1.1, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(2.85, 1.0, 28, r2=3.75), tag('#ffffff'), hat @ M((0, 1.1, 0)))
    b.add(sphere(1.0, 28, 8), tag('#ffffff'), hat @ M((0, 2.1, 0), scale=(3.75, 0.75, 3.75)))
    b.add(sphere(1.0, 24, 8), tag('#1a2233'), hat @ M((0, 0.12, 1.75), rot=(0.25, 0, 0), scale=(2.75, 0.24, 2.3)))
    b.add(cylinder(1.12, 0.2, 18), tag(DEEP), hat @ M((0, 1.75, 3.2), rot=(math.pi / 2 - 0.5, 0, 0)))
    anchor(b, hat @ M((0, 1.72, 3.52), rot=(0.38, 0, 0)), 0.95, ROPE, 0.15)
    finish(b, sp, reach=1.0, rays=14, cell=3, ground=False)
    # 水柱：中間一根往上變寬，頂端往四面彎下來，加幾顆水珠
    BZ, H = -2.4, 20.6
    arcs = [[(0, 8.0, BZ), (0, 12.0, BZ), (0, 16.2, BZ), (0, 18.6, BZ)]]
    rads = [[0.75, 0.8, 1.15, 1.7]]
    for k in range(6):
        a = 2 * math.pi * (k + 0.25) / 6
        s, c = math.sin(a), math.cos(a)
        arcs.append([(0.5 * s, 17.6, BZ + 0.5 * c), (2.1 * s, 19.7, BZ + 2.1 * c), (3.9 * s, 19.0, BZ + 3.9 * c), (4.9 * s, 16.4, BZ + 4.9 * c)])
        rads.append([1.2, 1.05, 0.85, 0.42])

    def water(p):
        d = E(p, (0, 19.4, BZ), (1.9, H - 19.4, 1.9))
        for pts, rr in zip(arcs, rads):
            for k in range(len(pts) - 1):
                d = SC.smin(d, C(p, pts[k], pts[k + 1], rr[k], rr[k + 1]), 0.55)
        for x, y, z, r in ((5.6, 14.6, 0.6, 0.55), (-5.4, 14.9, -1.2, 0.6), (3.1, 13.6, -6.8, 0.5), (-3.4, 14.2, 2.2, 0.45), (0.8, 21.6, -2.0, 0.42)):
            d = np.minimum(d, np.linalg.norm(p - np.array([x, y, z]), axis=1) - r)
        return d
    v, n, t, _ = SC.sculpt(water, (-6.6, 7.4, -9.0), (6.6, 22.4, 4.4), 0.36, 2600, None, 0.5, sym=False)
    k = np.clip((v[:, 1:2] - 8) / 11, 0, 1)
    up = np.clip(n[:, 1:2] * 0.5 + 0.5, 0, 1)
    sp.add(v, t, n[t], ((lin('#5cbcf0') * (1 - k) + lin('#dff5ff') * k) * (0.62 + 0.38 * up) + 0.25 * np.clip(up - 0.7, 0, 1))[t], SK.paint())
    f = Builder(name + '_foam')                                         # 身體周圍的浪花
    for i in range(18):
        a = 2 * math.pi * i / 18
        f.add(sphere(1.0, 9, 5), tag('#ffffff'), M(((5.9 + 0.5 * (i % 3)) * math.sin(a), 0.0, -1.2 + (9.6 + 0.6 * (i % 2)) * math.cos(a)), scale=(1.25 + 0.2 * (i % 3), 0.5, 1.25)))
    finish(f, sp, reach=0.8, rays=8, cell=4, ground=False)
    return sp.build()


# ================================================================ 路邊：港口

def crate(b, x, y, z, s, yaw=0.0, color=WOOD):
    m = M((x, y, z), rot=(0, yaw, 0))
    b.add(box(s, s, s, base=True), tag(color), m)
    e = s * 0.12
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(box(e, s * 1.02, e, base=True), tag(LOG), m @ M((sx * s / 2, 0, sz * s / 2)))
        for yy in (0.06, 0.94):
            b.add(box(s * 1.04, e, e), tag(LOG), m @ M((0, s * yy, sx * s / 2)))
            b.add(box(e, e, s * 1.04), tag(LOG), m @ M((sx * s / 2, s * yy, 0)))
    return m


def float_ball(b, x, y, z, r, c=ORANGE):
    b.add(sphere(r, 11, 8), tag(c), M((x, y, z)))
    b.add(cylinder(r * 1.03, r * 0.34, 11), tag(WHITE), M((x, y - r * 0.17, z)))
    b.add(cylinder(r * 0.2, r * 0.4, 6), tag(DEEP), M((x, y + r * 0.9, z)))


def crates(name, seed):
    """一堆木箱：箱裡露出魚、旁邊靠著救生圈與浮球。"""
    b = Builder(name)
    crate(b, -1.35, 0, 0, 1.45, 0.08)
    crate(b, 0.35, 0, -0.1, 1.35, -0.12, '#d29b62')
    crate(b, -0.55, 1.45, -0.05, 1.2, 0.3 + seed, '#b67c49')
    if seed:
        crate(b, 1.85, 0, 0.1, 1.1, 0.2)
        for k in range(4):
            b.add(sphere(0.3, 8, 6), tag((SKY, '#b9c9d6')[k % 2]), M((1.55 + 0.2 * k, 1.16, 0.05 + 0.18 * (k % 2)), rot=(0, 0.4 * k, 0), scale=(0.5, 0.5, 1.2)))
    BK.swim_ring(b, (1.35 - 0.2 * seed, 0.72, 0.95), 0.52, 0.19, (ORANGE, WHITE), 8, M((1.35 - 0.2 * seed, 0.72, 0.95), rot=(math.pi / 2 - 0.25, 0, 0)) @ M((-1.35 + 0.2 * seed, -0.72, -0.95)))
    float_ball(b, -2.35, 0.42, 0.5, 0.42)
    float_ball(b, -1.9, 0.34, 1.15, 0.34, ROPE)
    return finish(b, cell=1.6, rays=14)


def nets(name='nets_a'):
    """漁網架：兩根木樁拉一張網，掛著一串浮球。"""
    b = Builder(name)
    L, H = 4.6, 2.7
    for sx in (-1, 1):
        b.add(cylinder(0.16, H + 0.35, 8, r2=0.13), tag(LOG), M((sx * L / 2, 0, 0)))
        b.add(cylinder(0.18, 0.3, 8), tag(WHITE), M((sx * L / 2, H - 0.2, 0)))
    sag = lambda u: H - 0.45 * math.sin(math.pi * u)  # noqa: E731
    P = lambda u, v: (-L / 2 + L * u, sag(u) * (1 - v) + 0.35 * v, 0.35 * math.sin(math.pi * u) * v)  # noqa: E731
    def cord(p, q, r=0.03, c='#3f7f86'):
        d = Vector(q) - Vector(p)
        m = d.to_track_quat('Y', 'Z').to_matrix().to_4x4()
        m.translation = Vector(p)
        b.add(cylinder(r, d.length, 4), tag(c), m)
    N, V = 9, 4
    for i in range(N):                                                  # 斜格網目
        for j in range(V):
            cord(P(i / N, j / V), P((i + 1) / N, (j + 1) / V))
            cord(P((i + 1) / N, j / V), P(i / N, (j + 1) / V))
        cord(P(i / N, 0), P((i + 1) / N, 0), 0.055, ROPE)
        float_ball(b, *P((i + 0.5) / N, 0), 0.2, (ORANGE, WHITE, ROPE)[i % 3])
    return finish(b, reach=0.5, rays=8)


def bollards(name='bollards_a'):
    """三根繫船柱，中間垂著粗纜繩。"""
    b = Builder(name)
    for x in (-2.2, 0, 2.2):
        b.add(cylinder(0.42, 0.22, 14), tag('#a9b0b5'), M((x, 0, 0)))
        b.add(cylinder(0.27, 0.8, 12), tag(DEEP), M((x, 0.2, 0)))
        b.add(cylinder(0.275, 0.18, 12), tag(ORANGE), M((x, 0.55, 0)))
        b.add(sphere(0.4, 14, 8), tag(DEEP), M((x, 1.05, 0), scale=(1, 0.6, 1)))
    for s in (-1, 1):
        for k in range(8):
            f = lambda t: (s * 2.2 * t, 0.78 - 0.42 * math.sin(math.pi * t))  # noqa: E731,B023
            (x0, y0), (x1, y1) = f(k / 8), f((k + 1) / 8)
            b.add(cylinder(0.085, math.hypot(x1 - x0, y1 - y0) * 1.08, 6), tag(ROPE), M((x0, y0, 0.24), rot=(0, 0, -math.atan2(x1 - x0, y1 - y0))))
    return finish(b, reach=0.6, rays=10)


def monument(name='anchor_a'):
    """石座上的大船錨。"""
    b = Builder(name)
    b.add(cylinder(1.5, 0.4, 12), tag('#a9b0b5'))
    b.add(cylinder(1.15, 0.4, 12), tag('#c9cdcf'), M((0, 0.4, 0)))
    anchor(b, M((0, 2.45, 0), rot=(0, 0, 0.16)), 1.75, ORANGE, 0.12)
    for k in range(6):
        b.add(torus(0.22, 0.07, 10, 5), tag(STEEL), M((0.55 + 0.27 * k * 0.6, 0.95 - 0.09 * k, 0.45 + 0.1 * k), rot=(math.pi / 2 * (k % 2), 0.4, 0.5)))
    return finish(b, reach=0.8, rays=12)


def rowboat(name='rowboat_a'):
    """架在木座上的小漁船：橘紅船底、白船身、深藍船舷。"""
    sp, b = Soup(name), Builder('b')
    n, L = 12, 5.2
    half = lambda t: 1.05 * (1 - abs(2 * t - 1) ** 2.6) ** 0.6 + 0.02  # noqa: E731
    top = lambda t: 1.55 + 0.35 * (2 * t - 1) ** 2  # noqa: E731
    ring = lambda t: [(-half(t), top(t)), (-half(t) * 0.92, top(t) - 0.42), (-half(t) * 0.55, 0.62), (0, 0.48), (half(t) * 0.55, 0.62), (half(t) * 0.92, top(t) - 0.42), (half(t), top(t))]  # noqa: E731
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        r0, r1 = ring(t0), ring(t1)
        z0, z1 = -L / 2 + L * t0, -L / 2 + L * t1
        for k in range(6):
            c = (NAVY, WHITE, ORANGE, ORANGE, WHITE, NAVY)[k]
            q = [(r0[k][0], r0[k][1], z0), (r0[k + 1][0], r0[k + 1][1], z0), (r1[k + 1][0], r1[k + 1][1], z1), (r1[k][0], r1[k][1], z1)]
            b.quad(*q, tag(c))
            b.quad(*[(x * 0.93, y + 0.03, z) for x, y, z in q[::-1]], tag(WOOD))
    for t in (0.3, 0.52, 0.74):
        b.add(box(2 * half(t) * 0.92, 0.09, 0.42), tag(WOOD), M((0, 1.32, -L / 2 + L * t)))
    for z in (-1.3, 1.3):
        for s in (-1, 1):
            b.add(box(0.16, 1.1, 0.16, base=True), tag(LOG), M((s * 0.75, 0, z), rot=(0, 0, s * 0.25)))
        b.add(box(1.9, 0.14, 0.18), tag(LOG), M((0, 0.4, z)))
    for s in (-1, 1):
        float_ball(b, s * 1.12, 1.12, 0.3 * s, 0.24)
    finish(b, sp, cell=1.5, rays=14)
    return sp.build()


def scope(name='scope_a'):
    """觀景望遠鏡。"""
    b = Builder(name)
    b.add(cylinder(0.42, 0.14, 12), tag('#a9b0b5'))
    b.add(cylinder(0.1, 1.25, 8), tag(NAVY), M((0, 0.1, 0)))
    m = M((0, 1.5, 0), rot=(-0.12, math.pi, 0))
    b.add(cylinder(0.2, 0.75, 12, r2=0.26), tag(NAVY), m @ M((0, 0, -0.35), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(0.28, 0.1, 12), tag(ORANGE), m @ M((0, 0, 0.36), rot=(math.pi / 2, 0, 0)))
    return finish(b, reach=0.4, rays=10)


def wallpost(name='wallpost_a'):
    """護牆的柱子：深藍繫船柱造型，橘紅一圈。"""
    b = Builder(name)
    b.add(cylinder(0.36, 1.5, 12), tag(WHITE), M((0, -0.4, 0)))
    b.add(cylinder(0.375, 0.2, 12), tag(ORANGE), M((0, 0.82, 0)))
    b.add(cylinder(0.44, 0.14, 12), tag(DEEP), M((0, 1.08, 0)))
    b.add(sphere(0.36, 12, 7), tag(DEEP), M((0, 1.26, 0), scale=(1, 0.75, 1)))
    return finish(b, reach=0.4, rays=12, ground=False)


def far_palm(name='palm_far_a'):
    """遠處用的椰子樹：輪廓跟 palm_d、palm_e 一樣，面數約三分之一。"""
    return BK.palm(name, 5, [(0, 0, 0), (0.5, 3.6, 0), (0.7, 8.0, 0)], 0.40, 0.26, (3, 5), 3.9, 1.0, BK.LEAF, 2, 3, 4, 0)
