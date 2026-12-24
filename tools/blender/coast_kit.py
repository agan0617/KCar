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
    """海上的大鯨魚（原創造型）：直立探出海面，圓滾滾的身體、白肚子、舉起雙鰭、船長帽，帽子後面噴一柱水（固定造型）。水面在 y＝0。
    起點前的棧橋會橫過牠的肚子（放大後 32～51 公尺），臉、帽子、水柱都要比那裡高；水柱頂要低於起點橫幅（放大後 98 公尺）。
    擺到賽道上再放大 2.85 倍。"""
    E, C = SC.ellipsoid, SC.capsule
    TAIL = (12.5, -7.5)                                                 # 尾巴在身體旁邊露出水面

    def body(p):
        d = SC.smin(E(p, (0, 8.6, 0), (7.6, 16.4, 6.9)), E(p, (0, 17.9, 0.2), (7.9, 8.6, 7.0)), 2.0)
        for s in (-1, 1):                                               # 舉起來的胸鰭
            d = SC.smin(d, C(p, (s * 6.6, 14.3, 0.8), (s * 10.8, 17.3, 1.6), 1.9, 1.6), 1.0)
            d = SC.smin(d, C(p, (s * 10.8, 17.3, 1.6), (s * 12.8, 22.1, 1.4), 1.6, 0.7), 0.6)
        x, z = TAIL
        d = np.minimum(d, SC.smin(C(p, (x - 1.0, -2.0, z), (x, 5.0, z), 1.7, 1.0),
                                  np.minimum(C(p, (x, 5.0, z), (x - 4.2, 8.4, z), 1.1, 0.4), C(p, (x, 5.0, z), (x + 4.2, 8.4, z), 1.1, 0.4)), 0.8))
        return d

    def belly(p):                                                       # 白肚子：正面、嘴巴那條線以下
        return np.maximum(p[:, 1] - (19.0 - 0.05 * p[:, 0] ** 2), 3.4 - p[:, 2])

    def skin(x, y):                                                     # 正面那一點的皮膚在 z 多少
        z = np.linspace(0, 9, 361)
        d = body(np.column_stack([np.full_like(z, x), np.full_like(z, y), z]))
        return float(z[d < 0].max())
    sp = Soup(name)
    v, n, t, _ = SC.sculpt(body, (-14.6, -2.2, -10.2), (17.9, 28.0, 8.4), 0.55, 6400, {'belly': belly}, 0.6, sym=False)
    t = t[v[t][:, :, 1].max(1) > -0.4]
    white = belly(v[t].mean(1)) < 0
    ao = np.zeros(len(v))
    for d, w in ((0.7, 0.5), (1.8, 0.5)):
        ao += w * np.clip(body(v + n * d) / d, 0, 1)
    sh = (0.62 + 0.38 * ao ** 1.2) * (0.86 + 0.14 * np.clip(v[:, 1] / 14, 0, 1))
    top = lin('#3391e4')[None] * (0.85 + 0.35 * np.clip(v[:, 1:2] / 20, 0, 1))
    col = np.where(white[:, None, None], lin('#fff9ec')[None, None], top[t]) * sh[t][:, :, None]
    sp.add(v, t, soft_up(n, 0.35)[t], col, SK.paint())
    b, K = Builder(name), tag('#14213a')
    for x in (-4.4, -2.2, 0.0, 2.2, 4.4):                               # 肚子上一道道直的溝：貼著皮膚的細線
        ys = np.linspace(1.0, 17.4 - 0.05 * x * x, 13)
        q = [Vector((x, y, skin(x, y) - 0.02)) for y in ys]
        for p0, p1 in zip(q, q[1:]):
            m = (p1 - p0).to_track_quat('Y', 'Z').to_matrix().to_4x4()
            m.translation = p0
            b.add(cylinder(0.13, (p1 - p0).length * 1.04, 5), tag('#c9c4b6'), m)
    for s in (-1, 1):
        g = M((s * 3.2, 21.1, skin(3.2, 21.1) - 0.2), rot=(-0.15, s * 0.42, 0))  # 大眼睛
        b.add(sphere(1.0, 20, 12), tag('#ffffff'), g @ M(scale=(1.45, 1.85, 0.6)))
        b.add(sphere(1.0, 16, 10), K, g @ M((-s * 0.18, -0.08, 0.32), scale=(1.0, 1.36, 0.46)))
        b.add(sphere(1.0, 8, 6), tag('#ffffff'), g @ M((-s * 0.18 + 0.3, 0.55, 0.7), scale=(0.34, 0.42, 0.14)))
        b.add(sphere(1.0, 12, 8), tag('#ff9f9a'), M((s * 5.1, 19.0, skin(5.1, 19.0) - 0.1), rot=(0, s * 0.8, 0), scale=(1.1, 0.7, 0.4)))
    for i in range(17):                                                 # 笑臉
        a = math.pi * (1.12 + 0.76 * i / 16)
        x, y = 2.7 * math.cos(a), 20.4 + 1.5 * math.sin(a)
        b.add(sphere(0.27, 8, 6), K, M((x, y, skin(x, y) + 0.02)))
    hat = M((0, 24.7, 0.9), rot=(0.16, 0, -0.10), scale=(1.42, 1.12, 1.42))  # 船長帽：白帽頂、深藍帽圈、金船錨、黑帽簷
    b.add(cylinder(2.7, 1.15, 28, r2=2.85), tag(DEEP), hat)
    b.add(torus(2.8, 0.13, 28, 6), tag(ROPE), hat @ M((0, 1.1, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(2.85, 1.0, 28, r2=3.75), tag('#ffffff'), hat @ M((0, 1.1, 0)))
    b.add(sphere(1.0, 28, 8), tag('#ffffff'), hat @ M((0, 2.1, 0), scale=(3.75, 0.75, 3.75)))
    b.add(sphere(1.0, 24, 8), tag('#1a2233'), hat @ M((0, 0.12, 1.75), rot=(0.25, 0, 0), scale=(2.75, 0.24, 2.3)))
    b.add(cylinder(1.12, 0.2, 18), tag(DEEP), hat @ M((0, 1.75, 3.2), rot=(math.pi / 2 - 0.5, 0, 0)))
    anchor(b, hat @ M((0, 1.72, 3.52), rot=(0.38, 0, 0)), 0.95, ROPE, 0.15)
    finish(b, sp, reach=1.0, rays=14, cell=3, ground=False, floor=0.5)
    # 水柱：從帽子後面往上，帽頂以上先是一段看得到的淺藍水柱，頂端的水花往左右兩邊拱出去再落下。
    # 帽頂在 27.9、總高不能超過 34.3（放大後起點橫幅的下緣），水花最低的地方要比帽頂高 1.75（放大後 5 公尺）以上
    BZ, CY = -2.6, 30.9
    curl = [(0.0, CY), (1.5, 32.0), (3.1, 32.95), (4.9, 33.2), (6.6, 32.8), (8.0, 31.9), (8.9, 30.9)]   # 一股水往旁邊拱、再落下
    jets = [([(s * x * q, y - dy, BZ + z * k / 6) for k, (x, y) in enumerate(curl)], r) for s in (-1, 1) for q, dy, z, r in ((1.0, 0.0, 0.8, 1.05), (0.62, 0.35, -2.2, 0.8), (0.62, 0.35, 2.8, 0.8))]
    drops = [(s * x, y, BZ + z, r) for s in (-1, 1) for x, y, z, r in ((10.3, 31.6, 0.8, 0.52), (9.9, 33.1, 0.2, 0.40), (7.6, 33.85, 0.6, 0.40), (1.1, 33.6, 0.4, 0.45))]

    def water(p):
        d = SC.smin(C(p, (0, 22.7, BZ), (0, 28.0, BZ), 1.75, 1.35), C(p, (0, 28.0, BZ), (0, CY, BZ), 1.35, 1.15), 0.5)
        for q, r in jets:
            for k, (p0, p1) in enumerate(zip(q, q[1:])):
                d = SC.smin(d, C(p, p0, p1, r * (1 - 0.05 * k), r * (0.95 - 0.05 * k)), 0.4)
            d = SC.smin(d, np.linalg.norm(p - np.array(q[4]) - (0, 0.3, 0), axis=1) - r * 1.2, 0.4)  # 圓胖的水花團
        for x, y, z, r in drops:
            d = np.minimum(d, np.linalg.norm(p - np.array([x, y, z]), axis=1) - r)
        return d
    v, n, t, _ = SC.sculpt(water, (-11.4, 20.3, -6.4), (11.4, 35.2, 1.6), 0.36, 3000, None, 0.4, sym=False)
    k = np.clip((v[:, 1:2] - 30.4) / 1.2, 0, 1)
    low = np.clip(-n[:, 1:2], 0, 1) ** 1.5                              # 朝下的面帶一點淺藍，圓胖的形狀才看得出來
    stripe = 0.86 + 0.14 * np.sin(np.arctan2(v[:, 0:1], v[:, 2:3] - BZ) * 7)   # 水柱上直直的深淺條紋
    col = (lin('#5cc0f5') * stripe * (1 - k) + lin('#ffffff') * k) * (1 - low) + lin('#9adcff') * low
    sp.add(v, t, soft_up(n, 0.9)[t], col[t], SK.paint())
    f = Builder(name + '_foam')                                         # 身體與尾巴周圍的浪花
    for i in range(20):
        a = 2 * math.pi * i / 20
        f.add(sphere(1.0, 9, 5), tag('#ffffff'), M(((7.3 + 0.5 * (i % 3)) * math.sin(a), 0.0, (6.9 + 0.5 * (i % 2)) * math.cos(a)), scale=(1.5 + 0.2 * (i % 3), 0.75, 1.5)))
    for i in range(7):
        a = 2 * math.pi * i / 7
        f.add(sphere(1.0, 8, 5), tag('#ffffff'), M((TAIL[0] - 0.6 + 2.2 * math.sin(a), 0.0, TAIL[1] + 2.2 * math.cos(a)), scale=(1.1, 0.55, 1.1)))
    finish(f, sp, reach=0.8, rays=8, cell=4, ground=False, floor=0.7)
    return sp.build()


def soft_up(n, k):
    """法線往上偏：起點看過去是逆光，不偏的話朝車子的那一面會灰掉。"""
    q = n + np.array([0, k, 0])
    return q / np.maximum(np.linalg.norm(q, axis=1), 1e-9)[:, None]


def boulder(name, size, seed, lumps=3):
    """圓潤的砂岩（跟崖壁同色）：幾顆石頭融成一堆，底部最寬、壓在地上。size＝(寬, 高, 深)。"""
    rnd = np.random.default_rng(seed)
    w, h, d = size
    L = [((0, h * 0.28, 0), (w * 0.38, h * 0.72, d * 0.38))]
    for k in range(lumps):
        a = 2 * math.pi * (k + rnd.random() * 0.5) / lumps
        r = 0.20 + 0.06 * rnd.random()
        L.append(((w * 0.27 * math.sin(a), h * 0.14, d * 0.27 * math.cos(a)), (w * r, h * (0.30 + 0.22 * rnd.random()), d * r)))

    def f(p):
        o = None
        for c, r in L:
            e = SC.ellipsoid(p, c, r)
            o = e if o is None else SC.smin(o, e, 0.18)
        return np.maximum(o + 0.05 * h * np.sin(p[:, 0] * 2.1 + seed) * np.sin(p[:, 2] * 2.4), -p[:, 1])
    v, n, t, _ = SC.sculpt(f, (-w * 0.62, -0.3, -d * 0.62), (w * 0.62, h * 1.1, d * 0.62), h / 11, 420, None, 0.5, sym=False)
    t = t[v[t][:, :, 1].max(1) > 0.04]
    band = np.floor(v[:, 1] / h * 5 + 0.35 * np.sin(v[:, 0] * 1.3 + seed)).astype(int) % 2
    c = np.where(band[:, None] == 0, lin('#d9b487'), lin('#bd8d62'))
    sh = 0.55 + 0.45 * np.clip(v[:, 1:2] / (0.45 * h), 0, 1)            # 貼地的地方暗，才看得出坐在地上
    sp = Soup(name)
    sp.add(v, t, n[t], (c * sh * (0.88 + 0.12 * np.clip(n[:, 1:2], 0, 1)))[t], SK.paint())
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


def _hull(b, m):
    """小漁船的船身與座板，船頭船尾沿 m 的 Z 軸。"""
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
            b.quad(*[tuple(m @ Vector(p)) for p in q], tag(c))
            b.quad(*[tuple(m @ Vector((x * 0.93, y + 0.03, z))) for x, y, z in q[::-1]], tag(WOOD))
    for t in (0.3, 0.52, 0.74):
        b.add(box(2 * half(t) * 0.92, 0.09, 0.42), tag(WOOD), m @ M((0, 1.32, -L / 2 + L * t)))


def _boat_on_slip(sp, b, lift):
    _hull(b, M((0, lift, 0), rot=(0, math.pi / 2, 0)))
    top = 0.52 + lift
    for x in (-1.45, 1.45):                                             # 兩組木架：斜撐的腳、橫木、托住船底的木塊
        for s in (-1, 1):
            b.add(box(0.2, top + 0.15, 0.2, base=True), tag(LOG), M((x, 0, s * 0.95), rot=(-s * 0.22, 0, 0)))
            b.add(box(0.24, 0.62, 0.2, base=True), tag(LOG), M((x, top - 0.12, s * 0.62), rot=(s * 0.45, 0, 0)))
        b.add(box(0.2, 0.2, 2.0), tag(LOG), M((x, top - 0.12, 0)))
        b.add(box(0.16, 0.16, 1.9), tag(LOG), M((x, 0.42, 0)))
    for s in (-1, 1):
        b.add(box(3.4, 0.14, 0.16), tag(WOOD), M((0, 0.5, s * 0.86)))
        float_ball(b, 0.5 * s, 1.08 + lift, 1.14 * s, 0.24)
    finish(b, sp, cell=1.5, rays=14)
    return sp.build()


def rowboat(name='rowboat_a', lift=0.0):
    """架在木座上的小漁船：橘紅船底、白船身、深藍船舷。lift＝船再墊高幾公尺（架在船台上、船身橫著朝路，隔著護牆才看得到整個船身）。"""
    sp, b = Soup(name), Builder('b')
    if lift:
        return _boat_on_slip(sp, b, lift)
    _hull(b, M())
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


def rocks_low(name, seed):
    """草坡上的矮石堆：三四顆扁石頭，縫裡長一點草；0.9 公尺以下、沒有碰撞，車開過去才不突兀。"""
    rnd = np.random.default_rng(seed)
    sp = Soup(name)
    S = [((0, 0), (1.05, 0.80, 0.80))] + [((1.25 * math.cos(a), 0.85 * math.sin(a)), (0.40 + 0.25 * rnd.random(), 0.30 + 0.25 * rnd.random(), 0.36 + 0.2 * rnd.random())) for a in (0.2 + seed, 2.3 + seed, 4.1 + seed)]
    for i, ((x, z), (w, h, d)) in enumerate(S):
        f = lambda p, c=(x, 0.0, z), r=(w, h, d), i=i: np.maximum(SC.ellipsoid(p, c, r) + 0.05 * np.sin(p[:, 0] * 4 + i) * np.sin(p[:, 2] * 5 + p[:, 1] * 3), -p[:, 1])  # noqa: E731
        v, n, t, _ = SC.sculpt(f, (x - w - 0.2, -0.15, z - d - 0.2), (x + w + 0.2, h + 0.2, z + d + 0.2), max(w, h) / 6, 170 if i == 0 else 80, None, 0.5, sym=False)
        t = t[v[t][:, :, 1].max(1) > 0.03]
        c = np.where((np.floor(v[:, 1:2] / 0.26 + 0.4 * np.sin(v[:, :1] * 2 + i)).astype(int) % 2) == 0, lin('#dcb98c'), lin('#c0926a'))
        sp.add(v, t, n[t], (c * (0.55 + 0.45 * np.clip(v[:, 1:2] / 0.35, 0, 1)))[t], SK.paint())
    b = Builder(name + '_g')
    for k in range(16):                                                 # 石縫裡的草
        a = 2 * math.pi * k / 16 + seed
        r = 0.95 + 0.35 * rnd.random()
        x, z, h, w = 1.15 * r * math.cos(a), 0.85 * r * math.sin(a), 0.28 + 0.22 * rnd.random(), 0.09
        for q in (0, math.pi / 2):
            ux, uz = w * math.cos(a + q), w * math.sin(a + q)
            tip = (x + 0.12 * math.cos(a), h, z + 0.12 * math.sin(a))
            b.add(([(x - ux, 0, z - uz), (x + ux, 0, z + uz), tip], [(0, 1, 2), (0, 2, 1)], False), tag(('#5c9a34', '#7bb544')[k % 2]), M())
    finish(b, sp, reach=0.3, rays=6, floor=0.7)
    return sp.build()


def scope_low(name='scope_low_a'):
    """給小朋友看海的矮望遠鏡：圓石座、深藍鏡筒、橘紅鏡口，總高不到 0.9 公尺（車開得到的草坡上用，沒有碰撞）。"""
    b = Builder(name)
    b.add(cylinder(0.62, 0.12, 16), tag('#c9cdcf'))
    b.add(cylinder(0.44, 0.12, 16), tag(WHITE), M((0, 0.12, 0)))
    b.add(cylinder(0.13, 0.30, 10), tag(NAVY), M((0, 0.22, 0)))
    m = M((0, 0.60, 0), rot=(0.0, math.pi, 0))
    b.add(cylinder(0.17, 1.0, 14, r2=0.21), tag(NAVY), m @ M((0, 0, -0.5), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(0.235, 0.14, 14), tag(ORANGE), m @ M((0, 0, 0.45), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(0.12, 0.16, 10), tag(ROPE), m @ M((0, 0, -0.62), rot=(math.pi / 2, 0, 0)))
    for s in (-1, 1):                                                   # 兩旁的矮繫船柱
        b.add(cylinder(0.14, 0.42, 10), tag(WHITE), M((s * 1.05, 0, 0.1)))
        b.add(cylinder(0.145, 0.12, 10), tag(ORANGE), M((s * 1.05, 0.16, 0.1)))
        b.add(sphere(0.19, 10, 6), tag(DEEP), M((s * 1.05, 0.46, 0.1), scale=(1, 0.6, 1)))
    return finish(b, reach=0.4, rays=10, cell=1.0)


def lighthouse(name='lighthouse_a_skin'):
    """海角的燈塔（地標，原創造型）：胖胖的白塔身繞著深藍與橘紅的寬帶，石砌平台、守塔人小屋、圓窗、
    挑出的迴廊、發光燈室、橘紅圓頂上一支船錨風向標。底座 9.6 × 8.4、總高 23.4 公尺，擺放與碰撞照 beach 的 lighthouse_a。"""
    sp, b = Soup(name), Builder('g')
    b.add(box(9.6, 0.55, 8.4, base=True), tag('#b9a88f'))               # 石砌平台：兩階、角落繫船柱
    b.add(box(9.0, 0.45, 7.8, base=True), tag('#d9ccb4'), M((0, 0.55, 0)))
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(cylinder(0.24, 0.75, 10), tag(WHITE), M((sx * 4.2, 1.0, sz * 3.6)))
            b.add(sphere(0.3, 10, 6), tag(DEEP), M((sx * 4.2, 1.8, sz * 3.6), scale=(1, 0.7, 1)))
    cx = -1.5                                                           # 塔身偏左，右邊是小屋
    prof = [(1.0, 3.10), (2.6, 2.78), (4.8, 2.46), (7.4, 2.18), (10.0, 1.98), (12.6, 1.84), (15.2, 1.76), (16.2, 1.95), (16.8, 2.35)]
    cols = (NAVY, WHITE, ORANGE, WHITE, NAVY, WHITE, ORANGE, WHITE)
    for (y0, r0), (y1, r1), c in zip(prof, prof[1:], cols):
        b.add(cylinder(r0, y1 - y0, 22, r2=r1), tag(c), M((cx, y0, 0)))
    for (y, r) in prof[1:-2]:                                           # 色帶之間一圈細邊
        b.add(torus(r + 0.02, 0.08, 22, 4), tag(ROPE), M((cx, y, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(2.75, 0.32, 22), tag(DEEP), M((cx, 16.8, 0)))        # 迴廊
    for k in range(12):
        a = 2 * math.pi * k / 12
        b.add(cylinder(0.055, 1.0, 5), tag(WHITE), M((cx + 2.6 * math.sin(a), 17.1, 2.6 * math.cos(a))))
    for y in (17.6, 18.1):
        b.add(torus(2.6, 0.06, 22, 4), tag(WHITE), M((cx, y, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(1.62, 0.5, 20), tag(WHITE), M((cx, 17.1, 0)))
    b.add(cylinder(1.42, 1.9, 20), tag('#ffe9a0'), M((cx, 17.6, 0)))
    for k in range(8):
        a = 2 * math.pi * k / 8
        b.add(box(0.13, 1.9, 0.13, base=True), tag(DEEP), M((cx + 1.45 * math.sin(a), 17.6, 1.45 * math.cos(a)), rot=(0, a, 0)))
    b.add(cylinder(2.0, 0.28, 24, r2=1.85), tag(DEEP), M((cx, 19.5, 0)))
    b.add(sphere(1.75, 20, 9), tag(ORANGE), M((cx, 19.75, 0), scale=(1, 0.92, 1)))
    b.add(cylinder(0.09, 1.0, 6), tag(DEEP), M((cx, 21.3, 0)))
    b.add(sphere(0.24, 10, 6), tag(ROPE), M((cx, 21.45, 0)))
    anchor(b, M((cx, 22.55, 0)), 0.8, ROPE, 0.16)
    b.add(box(1.3, 2.3, 0.5, base=True), tag(DEEP), M((cx, 1.0, 2.85)))  # 塔門、門簷
    b.add(cylinder(0.65, 0.5, 16), tag(DEEP), M((cx, 3.3, 2.6), rot=(math.pi / 2, 0, 0)))
    b.add(sphere(0.09, 6, 5), tag(ROPE), M((cx + 0.4, 2.1, 3.14)))
    for a, y, r in ((0.0, 6.2, 2.30), (0.0, 11.4, 1.89), (math.pi, 6.2, 2.30), (math.pi, 11.4, 1.89), (-1.4, 8.8, 2.07), (1.4, 13.8, 1.8)):
        m = M((cx, y, 0), rot=(0, a, 0))                                # 圓窗：白框、暖黃玻璃
        b.add(torus(0.5, 0.13, 14, 5), tag(DEEP), m @ M((0, 0, r + 0.02)))
        b.add(cylinder(0.46, 0.12, 16), tag('#ffd97a'), m @ M((0, 0, r - 0.06), rot=(math.pi / 2, 0, 0)))
    BK.swim_ring(b, (cx, 4.35, 2.62), 0.62, 0.2, (ORANGE, WHITE), 8, M((cx, 4.35, 2.66), rot=(math.pi / 2 - 0.12, 0, 0)) @ M((-cx, -4.35, -2.62)))
    hx = 2.75                                                           # 守塔人小屋
    b.add(box(3.6, 2.7, 4.6, base=True), tag(WHITE), M((hx, 1.0, 0)))
    b.add(box(3.7, 0.5, 4.7, base=True), tag(NAVY), M((hx, 1.0, 0)))
    for s in (-1, 1):
        P = lambda x, y, z: (hx + x, y, z)  # noqa: E731
        b.quad(*[P(s * 2.2, 3.5, 2.7), P(s * 2.2, 3.5, -2.7), P(0, 5.35, -2.7), P(0, 5.35, 2.7)][::s], tag(ORANGE))
        b.quad(*[P(s * 2.2, 3.32, 2.7), P(s * 2.2, 3.32, -2.7), P(0, 5.17, -2.7), P(0, 5.17, 2.7)][::-s], tag(LOG))
        b.quad(*[P(s * 2.2, 3.32, 2.7), P(s * 2.2, 3.32, -2.7), P(s * 2.2, 3.5, -2.7), P(s * 2.2, 3.5, 2.7)][::s], tag(WHITE))
        z = s * 2.7
        b.quad(*[P(-2.2, 3.32, z), P(-2.2, 3.5, z), P(0, 5.35, z), P(0, 5.17, z)][::-s], tag(WHITE))
        b.quad(*[P(2.2, 3.32, z), P(2.2, 3.5, z), P(0, 5.35, z), P(0, 5.17, z)][::s], tag(WHITE))
        b.add(([P(-1.8, 3.7, s * 2.3), P(1.8, 3.7, s * 2.3), P(0, 5.2, s * 2.3)], [(0, 1, 2) if s > 0 else (0, 2, 1)], False), tag(WHITE))
        b.add(box(1.1, 1.0, 0.12), tag(DEEP), M((hx + 0.6 * s, 2.75, s * 2.33)))
        b.add(box(0.9, 0.8, 0.14), tag('#ffd97a'), M((hx + 0.6 * s, 2.75, s * 2.34)))
        b.add(box(0.12, 1.0, 1.1), tag(DEEP), M((hx + 1.83, 2.75, s * 1.1)))
        b.add(box(0.14, 0.8, 0.9), tag('#ffd97a'), M((hx + 1.84, 2.75, s * 1.1)))
    b.add(box(0.6, 1.3, 0.6, base=True), tag('#c9785a'), M((hx + 0.9, 4.4, -1.2)))
    b.add(box(0.76, 0.18, 0.76, base=True), tag(DEEP), M((hx + 0.9, 5.7, -1.2)))
    finish(b, sp, reach=1.6, rays=16, cell=3.4)
    return sp.build()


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
