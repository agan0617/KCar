"""椰林海灘的場景物件：椰子樹、熱帶植物、小攤、衝浪板、陽傘、旗幟、大章魚地標。build_props.py 的 beach 主題用。

共用的做法（頂點色烘明暗、Soup、finish、招牌貼圖格子）在 sakura_kit.py，這裡只放海灘才有的造型。
座標一律是遊戲座標（Y 朝上、正面朝 +Z）。
"""
import math
import random

import numpy as np
from mathutils import Vector

import sakura_kit as SK
import sculpt as SC
from common import Builder, M, box, cone, cylinder, sphere, torus
from sakura_kit import Soup, board, cloth, finish, lin, ramp, tag

TEAL, WHITE, CORAL, SUN, NAVY, PINK = '#0fa3b1', '#f1ead8', '#ff6b4a', '#ffc933', '#17486b', '#ff7fa5'
SAND, WOOD, LOG = '#f0d08c', '#b9794a', '#8a5a3a'
LEAF = ('#0f6b45', '#1f9a4c', '#5cc748', '#b7e85a')
LEAF2 = ('#0d6f5a', '#17a06a', '#4fcf78', '#aef07a')
LEAF3 = ('#3a7a1e', '#62ab2c', '#9bd63c', '#e0f36a')


def use():
    """招牌貼圖與共用物件（看台、燈籠串、旗）換成海灘的配色。"""
    SK.use('beach', VERM=CORAL, GOLD=SUN, DARK=NAVY)


# ================================================================ 椰子樹、熱帶植物

def _smooth(V, T):
    N = np.zeros_like(V)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    for q in range(3):
        np.add.at(N, T[:, q], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]


def frond(sp, base, yaw, L, W, rise, drop, cols, seg=9, notch=0.55, dark=0.0):
    """一片拱起來的大葉：中肋高、兩側垂，邊緣有缺刻；上下兩面都有。base 暗、尖端亮。"""
    d, s = np.array([math.sin(yaw), 0, math.cos(yaw)]), np.array([math.cos(yaw), 0, -math.sin(yaw)])
    base = np.array(base, float)

    def mid(t):
        return base + d * L * (t - 0.12 * t ** 3) + np.array([0, rise * t - drop * t * t, 0])
    V, K = [], []
    for i in range(seg + 1):
        t = i / seg
        w = W * math.sin(math.pi * min(1, 0.10 + 0.90 * t) ** 0.8) ** 0.75 if i < seg else 0.0
        out = i % 2 == 1
        ww = w * (1.0 if out else 1 - notch)
        te = min(1.0, t + (0.05 if out else -0.02))
        c = mid(t)
        e = mid(te) - np.array([0, 0.42 * ww, 0])
        g = ramp(cols, [0.12 + 0.62 * t - dark, 0.30 + 0.70 * t - dark])  # 中肋、葉緣
        V += [e - s * ww, c, e + s * ww]
        K += [g[1], g[0], g[1]]
    V, K, T = np.array(V), np.array(K), []
    for i in range(seg):
        a = 3 * i
        for q in (0, 1):
            T += [(a + q, a + q + 1, a + q + 4), (a + q, a + q + 4, a + q + 3)]
    T = np.array(T)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    T = T[np.linalg.norm(fn, axis=1) > 1e-6]
    N = _smooth(V, T)
    if N[:, 1].sum() < 0:
        T, N = T[:, ::-1], -N
    N[-3:] = N[-3:].mean(0)  # 葉尖的三個點疊在一起，法線要一致
    N = N + d * 0.25 + [0, 0.45, 0]  # 法線往上、往外偏：逆光也不會發灰
    N /= np.linalg.norm(N, axis=1)[:, None]
    sp.add(V, T, N[T], K[T], SK.paint())
    D = np.array([d * 0.35 + [0, -0.4, 0] + x * s * 0.5 for x in (-1, 0, 1)] * (seg + 1))
    D[-3:] = D[-2]
    D /= np.linalg.norm(D, axis=1)[:, None]
    T = T[:, ::-1]
    sp.add(V - [0, 0.05, 0], T, D[T], K[T] * 0.62, SK.paint())


def trunk(sp, pts, r0, r1, rings, sides=8, cols=('#7d4f33', '#c98f5c'), belly=0.0):
    """一節一節的樹幹（平滑法線）。pts：折線，照弧長內插。"""
    P = np.array(pts, float)
    at = np.linspace(0, len(P) - 1, rings * 2 + 1)
    C = np.array([[np.interp(a, range(len(P)), P[:, k]) for k in range(3)] for a in at])
    m = len(C)
    V, N, K = [], [], []
    for i, c in enumerate(C):
        t = i / (m - 1)
        r = (r0 + (r1 - r0) * t ** 0.8 + belly * math.sin(math.pi * min(1, t * 1.25)) ** 2) * (1.10 if i % 2 else 0.90) * (1.35 if i == 0 else 1)
        for j in range(sides):
            a = 2 * math.pi * j / sides
            n = np.array([math.sin(a), 0, math.cos(a)])
            V.append(c + n * r)
            N.append(n + [0, 0.18, 0])
            K.append((lin(cols[1]) if i % 2 else lin(cols[0])) * (0.62 if t > 0.9 else 0.70 if i == 0 else 1.0))
    T = []
    for i in range(m - 1):
        for j in range(sides):
            q, w = i * sides + j, i * sides + (j + 1) % sides
            T += [(q, w, w + sides), (q, w + sides, q + sides)]
    V, N, K, T = np.array(V), np.array(N), np.array(K), np.array(T)
    sp.add(V, T, N[T], K[T], SK.paint())


def ball(sp, c, r, col, seg=7, ring=5, lo=0.55, m=None):
    """平滑的圓球（下暗上亮）；r 可給 (x, y, z)。"""
    r = np.array(r if hasattr(r, '__len__') else (r, r, r), float)
    U = np.array([(math.sin(math.pi * i / ring) * math.sin(2 * math.pi * j / seg), math.cos(math.pi * i / ring), math.sin(math.pi * i / ring) * math.cos(2 * math.pi * j / seg))
                  for i in range(ring + 1) for j in range(seg)])
    T = []
    for i in range(ring):
        for j in range(seg):
            a, b = i * seg + j, i * seg + (j + 1) % seg
            T += ([(a, a + seg, b + seg)] if i < ring else []) + ([(a, b + seg, b)] if i else [])
    T = np.array([t for t in T if np.linalg.norm(np.cross(U[t[1]] - U[t[0]], U[t[2]] - U[t[0]])) > 1e-6])
    N = U / r
    N /= np.linalg.norm(N, axis=1)[:, None]
    K = lin(col) * (lo + (1 - lo) * (U[:, 1:2] * 0.5 + 0.5))
    sp.add(np.array(c) + U * r, T, N[T], K[T], SK.paint())


def flower(sp, c, n, r, col, core=SUN):
    """扶桑花：五片花瓣，貼在葉叢表面。"""
    c, n = np.array(c, float), np.array(n, float) / np.linalg.norm(n)
    a = np.cross(n, [0.2, 0.1, 1.0])
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    V, K, T = [c + n * 0.02 * r], [lin(core)], []
    for i in range(10):
        q = 2 * math.pi * i / 10
        out = 1.0 if i % 2 == 0 else 0.52
        V.append(c + (a * math.cos(q) + b * math.sin(q)) * r * out + n * r * (0.28 if out == 1 else 0.10))
        K.append(lin(col) * (1.0 if out == 1 else 0.72))
        T.append((0, 1 + i, 1 + (i + 1) % 10))
    V, K, T = np.array(V), np.array(K), np.array(T)
    if np.dot(np.cross(V[T[0][1]] - V[0], V[T[0][2]] - V[0]), n) < 0:
        T = T[:, ::-1]
    sp.add(V, T, np.broadcast_to(n + [0, 0.4, 0], (len(T), 3, 3)), K[T], SK.paint())


def palm(name, seed, pts, r0, r1, fronds, L, W, cols, rings, seg=9, sides=8, nuts=3, belly=0.0, bark=('#7d4f33', '#c98f5c')):
    """pts：樹幹折線；fronds：(上層幾片, 下層幾片)。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    trunk(sp, [np.array(pts[0]) - [0, 0.2, 0]] + list(pts), r0, r1, rings, sides, bark, belly)
    top = np.array(pts[-1], float)
    for tier, (n, rise, drop, ll, dk) in enumerate(((fronds[0], 0.52, 0.72, 0.92, 0.0), (fronds[1], 0.22, 0.86, 1.0, 0.12))):
        for i in range(n):
            y = 2 * math.pi * (i + 0.5 * tier) / n + rnd.uniform(-0.16, 0.16)
            q = L * ll * rnd.uniform(0.9, 1.08)
            frond(sp, top + [0.12 * math.sin(y), 0.05 - 0.12 * tier, 0.12 * math.cos(y)], y, q, W, rise * q, drop * q * rnd.uniform(0.9, 1.1), cols, seg, dark=dk)
    for i in range(nuts):
        a = 2 * math.pi * i / max(1, nuts) + 0.4
        ball(sp, top + [r1 * 1.5 * math.sin(a), -r1 * 1.3, r1 * 1.5 * math.cos(a)], r1 * 1.05, '#a8642f' if i % 3 else '#e59a35', 6, 4)
    return sp.build()


def palms():
    """名稱 → 物件。造型各不相同；高度跟原本同名的椰子樹一樣（擺放與碰撞沿用原本的尺寸）。"""
    S = {}
    S['palm_a'] = palm('palm_a', 1, [(0, 0, 0), (0.5, 2.6, 0), (1.3, 5.6, 0.1), (1.5, 9.2, 0.1)], 0.36, 0.23, (6, 7), 4.0, 0.72, LEAF, 8)
    S['palm_b'] = palm('palm_b', 2, [(0, 0, 0), (-0.9, 2.4, 0.1), (-1.35, 5.8, 0.2), (-0.7, 10.1, 0.1)], 0.38, 0.23, (6, 7), 4.2, 0.70, LEAF2, 9)
    S['palm_c'] = palm('palm_c', 3, [(0, 0, 0), (0.1, 1.6, 0), (0.0, 3.8, 0), (0.1, 6.0, 0)], 0.44, 0.25, (6, 7), 3.6, 0.80, LEAF3, 6, belly=0.26, nuts=4, bark=('#8a6a4a', '#d6b182'))
    S['palm_d'] = palm('palm_d', 4, [(0, 0, 0), (1.0, 1.7, 0), (1.55, 4.0, 0), (1.35, 6.6, 0)], 0.36, 0.24, (4, 6), 3.8, 0.88, LEAF, 5, 7, 6, 2)
    S['palm_e'] = palm('palm_e', 5, [(0, 0, 0), (0.1, 2.6, 0), (-0.1, 5.2, 0), (0, 8.2, 0)], 0.36, 0.23, (4, 6), 3.9, 0.86, LEAF3, 5, 7, 6, 2)
    return S


def plants():
    S = {}
    sp = Soup('plant_a')                      # 蕨葉叢
    for i in range(11):
        a = 2.4 * i
        q = 1.55 if i % 2 else 1.25
        frond(sp, (0, 0.05, 0), a, q, 0.26, q * (1.5 if i % 2 else 2.1), q * 1.35, LEAF2 if i % 2 else LEAF, 7, 0.4)
    S['plant_a'] = sp.build()
    sp = Soup('plant_b')                      # 大葉子配一串花
    for i in range(8):
        a = 2.4 * i + 0.3
        frond(sp, (0, 0.05, 0), a, 1.0, 0.36, 2.3 - 0.12 * i, 1.35, LEAF3 if i % 3 else LEAF, 5, 0.0)
    for i in range(3):
        a = 2.1 * i
        p = (0.28 * math.sin(a), 1.32 + 0.1 * i, 0.28 * math.cos(a))
        SK.branch(sp, [(0, 0, 0), (p[0] * 0.5, 0.8, p[2] * 0.5), p], [0.05, 0.04, 0.03], '#3f8a3a', 5)
        flower(sp, p, (math.sin(a), 0.9, math.cos(a)), 0.26, (CORAL, PINK, SUN)[i], WHITE)
    S['plant_b'] = sp.build()
    return S


def blooms(name, seed, L, flowers, cols=LEAF, target=300, n=26, r=0.30):
    """開滿扶桑花的矮樹叢。L：[(x, z, 半徑)]"""
    rnd = random.Random(seed)
    sp = Soup(name)
    lobes = []
    for x, z, q in L:
        lobes += SK.dome((x, q * 0.42, z), (q, q * 0.8, q * 0.95), 8, q * 0.38, rnd)
    SK.puff(sp, lobes, cols, target, rnd, k=0.12, tex=1.5, h=0.1)
    for i in range(n):
        x, z, q = L[i % len(L)]
        a, e = rnd.uniform(0, 6.28), rnd.uniform(0.25, 1.35)
        d = np.array([math.cos(e) * math.sin(a), math.sin(e), math.cos(e) * math.cos(a)])
        flower(sp, np.array([x, q * 0.42, z]) + d * np.array([q, q * 0.8, q * 0.95]) * 1.08, d, r * rnd.uniform(0.8, 1.15), flowers[i % len(flowers)], WHITE)
    return sp.build()


# ================================================================ 衝浪板、陽傘、小東西

def surfboard(sp, m, L, W, base, stripe, tip, seg=12):
    """一塊衝浪板：原點在板尾，沿 +Y 立著，正面朝 +Z。中間一條色帶、板頭一塊色塊。"""
    us = (-1.0, -0.72, -0.26, 0.26, 0.72, 1.0)
    P = lambda u, t, f: (u * W / 2 * wid(t), L * t, f * 0.055 * (1 - 0.92 * u * u) + 0.10 * L * max(0, t - 0.7) ** 2 * 3)  # noqa: E731
    wid = lambda t: max(0.02, math.sin(math.pi * min(1, 0.10 + 0.90 * t)) ** 0.52)  # noqa: E731
    for f in (1, -1):
        V = np.array([tuple(m @ Vector(P(u, i / seg, f))) for i in range(seg + 1) for u in us])
        T, K = [], []
        for i in range(seg):
            for j in range(5):
                a = i * 6 + j
                c = lin(tip if i >= seg - 3 else stripe if j == 2 else base) * (0.72 + 0.28 * min(1, (i + 1) / 4)) * (1 if f > 0 else 0.85)
                T += [(a, a + 1, a + 7), (a, a + 7, a + 6)]
                K += [[c] * 3] * 2
        T = np.array(T)
        if f < 0:
            T = T[:, ::-1]
        ok = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) > 1e-7
        N = _smooth(V, T)
        sp.add(V, T[ok], N[T[ok]], np.array(K)[ok], SK.paint())


BOARDS = ((WHITE, CORAL, SUN), (SUN, NAVY, CORAL), (TEAL, WHITE, SUN), (PINK, WHITE, NAVY), (CORAL, SUN, WHITE))


def surf_rack(name, order, posts=True):
    """一排立在沙上的衝浪板，後面一根橫木架。"""
    sp, n = Soup(name), len(order)
    for i, k in enumerate(order):
        x = (i - (n - 1) / 2) * 0.95
        surfboard(sp, M((x, -0.12, 0.1 * (i % 2)), rot=(-0.10, 0, (0.05, -0.07, 0.03, -0.04)[i % 4])), (3.0, 3.35, 2.8, 3.2)[i % 4], 0.86, *BOARDS[k])
    b = Builder('rack')
    if posts:
        w = n * 0.95 + 0.3
        for sx in (-1, 1):
            b.add(cylinder(0.09, 1.7, 7), tag(LOG), M((sx * w / 2, 0, -0.42)))
        b.add(cylinder(0.08, w + 0.4, 7), tag(WOOD), M((-(w + 0.4) / 2, 1.5, -0.42), rot=(0, 0, -math.pi / 2)))
    b.add(sphere(1.0, 12, 5), tag(SAND), M((0, -0.05, 0), scale=(n * 0.62, 0.24, 0.62)))
    finish(b, sp, reach=0.6, rays=12)
    return sp.build()


def canopy(sp, c, R, H, cols, n=12, tilt=0.0):
    """陽傘面：一片一色，傘緣垂下波浪邊；上下兩面。"""
    m = M(c, rot=(tilt, 0, 0))
    rs = ((0.0, 0.0), (0.45, -0.16), (0.8, -0.55), (1.0, -1.0))
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        am = (a0 + a1) / 2
        pt = lambda r, y, a: tuple(m @ Vector((R * r * math.sin(a), H * y, R * r * math.cos(a))))  # noqa: E731
        V, T = [], []
        for r, y in rs:
            V += [pt(r, y, a0), pt(r * 1.02, y, am), pt(r, y, a1)]
        V += [pt(0.99, -1.12, a0), pt(1.03, -1.42, am), pt(0.99, -1.12, a1)]
        for k in range(4):
            for q in (0, 1):
                a = k * 3 + q
                T += [(a, a + 3, a + 4), (a, a + 4, a + 1)]
        V, T = np.array(V), np.array(T)
        T = T[np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) > 1e-7]
        cen = np.array(tuple(m @ Vector((0, -H * 1.4, 0))))
        N = V - cen
        N /= np.linalg.norm(N, axis=1)[:, None]
        col = lin(cols[i % len(cols)])
        K = np.array([col * q for q in (1.0, 0.98, 0.94, 0.88, 0.78) for _ in range(3)])
        sp.add(V, T, N[T], K[T], SK.paint())
        sp.add(V * 1.0 - N * 0.03, T[:, ::-1], -N[T[:, ::-1]] * [1, 0.2, 1], K[T[:, ::-1]] * 0.6, SK.paint())


def parasol(name, cols, R=1.35, h=2.6):
    sp = Soup(name)
    canopy(sp, (0, h - 0.08, 0), R, 0.62, cols, 10)
    b = Builder('pole')
    b.add(cylinder(0.045, h - 0.1, 6), tag(WHITE))
    b.add(sphere(0.09, 7, 5), tag(SUN), M((0, h - 0.04, 0)))
    finish(b, sp, reach=0.4, rays=8)
    return sp.build()


def lounge_set(name, cols, seat):
    """大陽傘、兩張躺椅、小桌與椰子汁。"""
    sp = Soup(name)
    canopy(sp, (0, 3.5, 0), 2.1, 0.95, cols, 12, tilt=0.10)
    b = Builder('set')
    W = tag('#e9d2a4')
    b.add(cylinder(0.07, 3.5, 7), tag(WHITE))
    b.add(sphere(0.13, 7, 5), tag(SUN), M((0, 3.56, 0)))
    b.add(sphere(1.0, 10, 5), tag(SAND), M((0, 0, 0), scale=(0.5, 0.2, 0.5)))
    for sx in (-1, 1):
        m = M((sx * 1.35, 0, 0.35), rot=(0, sx * 0.12, 0))
        for x in (-0.36, 0.36):
            for z in (-0.75, 0.75):
                b.add(box(0.09, 0.42, 0.09, base=True), W, m @ M((x, 0, z)))
        b.add(box(0.95, 0.10, 1.75, base=True), W, m @ M((0, 0.40, 0.1)))
        b.add(box(0.85, 0.13, 1.55, base=True), tag(seat), m @ M((0, 0.49, 0.15)))
        b.add(box(0.95, 0.10, 1.0, base=True), W, m @ M((0, 0.44, -0.72), rot=(0.85 - math.pi / 2 + 0.75, 0, 0)))
        b.add(box(0.85, 0.13, 0.95, base=True), tag(seat), m @ M((0, 0.56, -0.70), rot=(0.80 - math.pi / 2 + 0.80, 0, 0)))
        b.add(cylinder(0.13, 0.7, 10), tag(WHITE), m @ M((-0.35, 0.72, -0.62), rot=(0, 0, -math.pi / 2)))
    b.add(cylinder(0.34, 0.07, 12), tag(WOOD), M((0, 0.62, 0.55)))
    b.add(cylinder(0.05, 0.62, 6), tag(WOOD), M((0, 0, 0.55)))
    b.add(sphere(0.17, 9, 6), tag('#6fae3c'), M((0, 0.83, 0.55)))
    b.add(cylinder(0.02, 0.34, 5), tag(CORAL), M((0.04, 0.88, 0.55), rot=(0, 0, -0.35)))
    finish(b, sp, reach=0.7, rays=12)
    return sp.build()


def wedge_ball(sp, c, r, cols, n=12, ring=8):
    """海灘球：一瓣一色。"""
    for i in range(n):
        V = [[r * math.sin(math.pi * k / ring) * math.sin(a), r * math.cos(math.pi * k / ring), r * math.sin(math.pi * k / ring) * math.cos(a)]
             for k in range(ring + 1) for a in (2 * math.pi * i / n, 2 * math.pi * (i + 1) / n)]
        T = [t for k in range(ring) for t in ((2 * k, 2 * k + 2, 2 * k + 3), (2 * k, 2 * k + 3, 2 * k + 1))]
        V, T = np.array(V), np.array(T)
        T = T[np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1) > 1e-7]
        N = V / r
        K = lin(WHITE if i % 2 else cols[(i // 2) % len(cols)]) * (0.6 + 0.4 * (N[:, 1:2] * 0.5 + 0.5))
        sp.add(V + np.array(c), T, N[T], K[T], SK.paint())


def swim_ring(b, c, R, r, cols, n=12, m=None):
    """游泳圈：一段一色。"""
    for i in range(n):
        b.add(torus(R, r, 3, 9, arc=2 * math.pi / n), tag(cols[i % len(cols)]), (m or M()) @ M(c, rot=(math.pi / 2, 0, 0)) @ M(rot=(0, 0, 2 * math.pi * i / n)))


def toys():
    """矮於 0.9 公尺的沙灘小東西：開放的沙灘上擺這些，車開過去不會被擋。"""
    S = {}
    sp, b = Soup('toys_a'), Builder('t')                        # 海灘球＋游泳圈
    wedge_ball(sp, (-0.95, 0.42, 0.1), 0.43, (CORAL, SUN, TEAL))
    swim_ring(b, (0.55, 0.2, 0), 0.62, 0.21, (CORAL, WHITE))
    S['toys_a'] = finish(b, sp, reach=0.5, rays=10).build()
    b = Builder('toys_b')                                       # 沙堡、小水桶
    s, s2 = tag('#e9bf74'), tag('#f6d796')
    b.add(cylinder(1.15, 0.22, 12, r2=0.95), s)
    for sx in (-1, 1):
        for sz in (-1, 1):
            b.add(cylinder(0.24, 0.42, 9, r2=0.2), s2, M((sx * 0.55, 0.2, sz * 0.5)))
            b.add(cone(0.23, 0.22, 9), s, M((sx * 0.55, 0.62, sz * 0.5)))
    b.add(box(0.95, 0.30, 0.85, base=True), s, M((0, 0.2, 0)))
    b.add(cylinder(0.32, 0.36, 10, r2=0.26), s2, M((0, 0.3, 0)))
    b.add(box(0.26, 0.15, 0.02), tag(CORAL), M((0.14, 0.80, 0)))
    b.add(cylinder(0.14, 0.32, 9, r2=0.2), tag(TEAL), M((1.35, 0, 0.5)))
    S['toys_b'] = finish(b, reach=0.5, rays=12)
    sp = Soup('toys_c')                                         # 兩塊躺在沙上的衝浪板
    surfboard(sp, M((-0.75, 0.12, -1.4), rot=(math.pi / 2 - 0.03, 0.25, 0)), 2.9, 0.86, *BOARDS[2])
    surfboard(sp, M((0.75, 0.12, -1.3), rot=(math.pi / 2 - 0.03, -0.15, 0)), 2.7, 0.86, *BOARDS[4])
    S['toys_c'] = sp.build()
    b = Builder('toys_d')                                       # 沙灘巾、保冰箱、海星
    b.add(box(1.5, 0.05, 2.3, base=True), tag(WHITE), M((-0.6, 0, 0)))
    for k in range(4):
        b.add(box(1.5, 0.055, 0.3, base=True), tag(TEAL), M((-0.6, 0.002, -0.85 + k * 0.57)))
    b.add(box(0.95, 0.5, 0.6, base=True), tag(CORAL), M((0.95, 0, -0.4)))
    b.add(box(1.02, 0.15, 0.66, base=True), tag(WHITE), M((0.95, 0.5, -0.4)))
    for k in range(5):
        a = 2 * math.pi * k / 5
        b.add(sphere(1.0, 7, 4), tag('#ff8a3d'), M((0.95 + 0.24 * math.sin(a), 0.05, 0.65 + 0.24 * math.cos(a)), rot=(0, a, 0), scale=(0.12, 0.08, 0.30)))
    S['toys_d'] = finish(b, reach=0.5, rays=12)
    L = [(-1.5, 0, 0.46), (-0.55, 0.06, 0.52), (0.5, -0.05, 0.49), (1.45, 0.05, 0.45)]
    S['bloom_low_a'] = blooms('bloom_low_a', 21, L, (CORAL, PINK, WHITE), LEAF, 260, 20, 0.22)
    S['bloom_low_b'] = blooms('bloom_low_b', 22, L, (SUN, WHITE, CORAL), LEAF2, 260, 20, 0.22)
    return S


# ================================================================ 小攤、旗串、起點門

def shack(kit, name, i, wall, roof, stripe):
    """海灘小攤：吧台、布簾、招牌、茅草頂、條紋遮陽棚。寬 5.4、深 4。"""
    b = Builder(name)
    W, D = tag(WOOD), tag(LOG)
    for sx in (-1, 1):
        for z in (-1.5, 1.4):
            b.add(cylinder(0.13, 3.3, 8), D, M((sx * 2.45, 0, z)))
    b.add(box(5.2, 0.18, 3.6, base=True), W, M((0, 0, -0.05)))
    b.add(box(4.9, 3.0, 0.12, base=True), tag(wall), M((0, 0.18, -1.5)))
    for sx in (-1, 1):
        b.add(box(0.12, 3.0, 1.7, base=True), tag(wall), M((sx * 2.4, 0.18, -0.65)))
    for k in range(10):                                         # 吧台：直木板
        b.add(box(0.46, 1.02, 0.14, base=True), tag(wall if k % 2 else WHITE), M((-2.12 + k * 0.471, 0.18, 1.25)))
    b.add(box(5.3, 0.13, 0.85, base=True), W, M((0, 1.2, 1.25)))
    b.add(box(4.6, 0.09, 0.4, base=True), W, M((0, 1.95, -1.25)))
    rnd = random.Random(40 + i)
    for k in range(9):                                          # 架上的瓶罐與水果
        c = rnd.choice((CORAL, SUN, TEAL, PINK, '#6fae3c'))
        b.add(cylinder(0.12, 0.42, 7, r2=0.08), tag(c), M((-2.0 + k * 0.5, 2.04, -1.25)))
    for k, x in enumerate((-1.9, -1.45, 1.5, 1.95)):
        b.add(sphere(0.2, 8, 6), tag(('#6fae3c', SUN, CORAL, '#6fae3c')[k]), M((x, 1.5, 1.2)))
    fur = ('#f2c46a', '#fff2dc', '#c9c4d4')[i % 3]             # 老闆（圓頭小動物）
    b.add(cylinder(0.42, 0.9, 9, r2=0.3), tag((CORAL, TEAL, NAVY)[i % 3]), M((0.2, 0.7, 0.3)))
    b.add(sphere(0.46, 11, 8), tag(fur), M((0.2, 1.95, 0.35), scale=(1.1, 0.95, 1)))
    for sx in (-1, 1):
        b.add(sphere(0.15, 7, 5), tag(fur), M((0.2 + sx * 0.36, 2.32, 0.32)))
        b.add(sphere(0.055, 6, 4), tag('#241a18'), M((0.2 + sx * 0.18, 2.0, 0.80)))
    for k in range(9):                                          # 條紋遮陽棚
        x = -2.4 + k * 0.6
        b.add(box(0.6, 0.07, 1.5), tag(stripe if k % 2 == 0 else WHITE), M((x, 3.0, 1.75), rot=(0.42, 0, 0)))
        b.add(cylinder(0.3, 0.06, 9), tag(stripe if k % 2 == 0 else WHITE), M((x, 2.70, 2.41), rot=(math.pi / 2, 0, 0)))
    top, under = kit.hip_roof(3.15, 2.5, 0.9, 1.75, 0.34, lift=0.0, per=6, rows=4, expo=1.15)
    b.add(top, tag(roof), M((0, 3.25, -0.1)))
    b.add(under, tag('#8f6a35'), M((0, 3.25, -0.1)))
    b.add(box(3.0, 1.1, 0.14), tag(LOG), M((0, 4.05, 2.05), rot=(-0.10, 0, 0)))
    board(b, f'board{i}', (0, 0, 0.09), 2.8, 0.95, M((0, 4.05, 2.05), rot=(-0.10, 0, 0)))
    for sx in (-1, 1):
        cloth(b, f'noren{i}', sx * 1.85 - 0.5, sx * 1.85 + 0.5, 1.75, 2.75, lambda u, v: 1.52 + 0.05 * math.sin(u * 9), 4, 1)
    return finish(b, cell=1.6, rays=16)


def bunting(name='bunting_a', L=9.0):
    """兩根木樁拉一條繩，掛滿彩色三角旗。"""
    b = Builder(name)
    for sx in (-1, 1):
        x = sx * L / 2
        b.add(cylinder(0.13, 4.0, 8, r2=0.1), tag(WHITE), M((x, 0, 0)))
        for k in range(3):
            b.add(cylinder(0.14, 0.42, 8), tag(CORAL), M((x, 0.5 + k * 1.1, 0)))
        b.add(sphere(0.19, 8, 6), tag(SUN), M((x, 4.08, 0)))
    f = lambda x: 3.0 + 0.85 * (2 * x / L) ** 2  # noqa: E731
    n = 14
    for i in range(n):
        x0, x1 = -L / 2 + L * i / n, -L / 2 + L * (i + 1) / n
        y0, y1, w = f(x0), f(x1), 0.05 * (1 if i % 2 else -1)
        b.add(box(math.hypot(L / n, y1 - y0), 0.035, 0.035), tag(NAVY), M(((x0 + x1) / 2, (y0 + y1) / 2, 0), rot=(0, 0, math.atan2(y1 - y0, L / n))))
        c, xm = tag((CORAL, SUN, TEAL, PINK, WHITE)[i % 5]), (x0 + x1) / 2
        p = [(x0 + 0.04, y0, 0), (xm, (y0 + y1) / 2 - 0.78, 0.12 + w), (x1 - 0.04, y1, 0)]
        b.add((p, [(0, 1, 2)], False), c)
        b.add(([(q[0], q[1], q[2] - 0.02) for q in p[::-1]], [(0, 1, 2)], False), c)
    return finish(b, reach=0.4, rays=8, floor=0.6)


def wallpost(name='wallpost_a'):
    """護牆的柱子：白柱、藍綠蓋、一顆小太陽球。"""
    b = Builder(name)
    b.add(box(0.62, 1.5, 0.62, base=True), tag(WHITE), M((0, -0.4, 0)))
    b.add(box(0.74, 0.14, 0.74, base=True), tag(TEAL), M((0, 1.06, 0)))
    b.add(sphere(0.29, 10, 7), tag(SUN), M((0, 1.44, 0)))
    return finish(b, reach=0.4, rays=12, ground=False)


def start_gate(name='gate_start_a', inner=8.0, outer=10.08, h=11.1):
    """起點門：兩塊巨大的衝浪板當門柱，中間掛賽事橫幅與起跑燈。柱子的位置照原本的拱門（inner～outer），碰撞才不會變。"""
    sp, b = Soup(name), Builder('g')
    for sx in (-1, 1):
        x = sx * (inner + outer) / 2
        for f in (0,):
            surfboard(sp, M((x, -0.4, 0), rot=(0, f, 0)), h + 0.3, outer - inner, *(BOARDS[0] if sx < 0 else BOARDS[1]), seg=20)
        b.add(sphere(1.0, 14, 6), tag(SAND), M((x, -0.1, 0), scale=(1.5, 0.6, 1.1)))
        for k in range(3):
            b.add(sphere(0.3 - 0.05 * k, 9, 6), tag((CORAL, SUN, WHITE)[k]), M((sx * (outer - 0.2 + 0.25 * k), 0.4, 0.9 - 0.3 * k)))
    W = 2 * inner + 1.0
    for y in (6.35, 9.15):                                      # 兩根竹竿
        b.add(cylinder(0.2, W + 2.2, 10), tag('#e2b866'), M((-(W + 2.2) / 2, y, 0), rot=(0, 0, -math.pi / 2)))
        for k in range(9):
            b.add(cylinder(0.23, 0.14, 10), tag('#a9762f'), M((-W / 2 + W * k / 8, y, 0), rot=(0, 0, -math.pi / 2)))
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(11.2, 2.75, 0.12), tag(NAVY), m @ M((0, 7.75, 0.18)))
        board(b, 'gate', (0, 7.75, 0.26), 10.8, 2.5, m)
        for sx in (-1, 1):
            for k in range(3):                                  # 橫幅兩旁的三角旗
                x = sx * (5.95 + k * 0.62)
                b.add(([(x - 0.3, 9.0, 0.2), (x, 7.6, 0.3), (x + 0.3, 9.0, 0.2)], [(0, 1, 2)], False), tag((CORAL, SUN, TEAL)[k]), m)
        for i in range(5):                                      # 起跑燈
            b.add(cylinder(0.27, 0.14, 12), tag('#ff4334'), m @ M((-1.5 + i * 0.75, 5.95, 0.3), rot=(math.pi / 2, 0, 0)))
        b.add(box(4.0, 0.75, 0.24), tag('#22303c'), m @ M((0, 5.95, 0.08)))
    swim_ring(b, (0, 10.35, 0), 0.95, 0.36, (CORAL, WHITE), 8, M((0, 10.35, 0), rot=(math.pi / 2, 0, 0)) @ M((0, -10.35, 0)))
    finish(b, sp, cell=2.0)
    return sp.build()


def arch(name='arch_a', inner=8.0, outer=10.08, soffit=8.61):
    """跨路拱門：橘白條紋燈塔柱、藍綠拱形橫樑（海浪、海星、扶桑花、招牌）。開口（inner、soffit）與柱子位置照 common 的 arch_a，碰撞才不會變。
    擺到路上時左右拉寬約 1.9 倍、上下 1.3 倍，圓的東西先壓窄（Q）才不會變扁。"""
    sp, b, Q = Soup(name), Builder('a'), 0.68
    b2 = Builder('deco')  # 貼在橫樑上的花與海星另外烘：一起烘的話，花後面的牆片會被當成埋住的面刪掉，破一個洞
    cx, rx, D = (inner + outer) / 2, (outer - inner) / 2, 0.95
    top = lambda x: 10.15 + 1.75 * math.cos(math.pi / 2 * min(1, abs(x) / outer)) ** 1.3  # noqa: E731
    wave = lambda x: soffit + 0.52 + 0.15 * math.sin(x * math.pi / 1.26)  # noqa: E731
    for sx in (-1, 1):
        for k in range(6):                                      # 條紋柱
            b.add(cylinder(1.0, 1.45, 16), tag(CORAL if k % 2 == 0 else WHITE), M((sx * cx, k * 1.43, 0), scale=(rx * (0.93 if k % 2 else 0.96), 1, 1.12 if k % 2 else 1.16)))
        for y, h, c in ((0, 0.55, TEAL), (soffit - 0.62, 0.62, NAVY)):
            b.add(cylinder(1.0, h, 16), tag(c), M((sx * cx, y, 0), scale=(rx, 1, 1.25)))
        b.add(cylinder(1.0, 0.4, 14, r2=0.62), tag(SAND), M((sx * (cx + 0.5), 0, 0), scale=(1.45, 1, 1.9)))  # 底部貼齊 0：物件以最低點對地，低了整座門會被墊高
        b.add(sphere(0.72, 14, 9), tag(SUN), M((sx * cx, 10.72, 0), scale=(Q, 1, 1)))
        b.add(cylinder(0.8, 0.22, 14), tag(NAVY), M((sx * cx, 10.05, 0), scale=(Q, 1, 1)))
    n = 64
    xs = [-outer + 2 * outer * i / n for i in range(n + 1)]
    for x0, x1 in zip(xs, xs[1:]):
        t0, t1, w0, w1 = top(x0), top(x1), wave(x0), wave(x1)
        for f in (1, -1):
            def q(ya, yb, yc, yd, z, c):
                p = [(x0, ya, z * f), (x1, yb, z * f), (x1, yc, z * f), (x0, yd, z * f)]
                b.quad(*(p if f > 0 else p[::-1]), tag(c))
            q(w0, w1, t1, t0, D, TEAL)
            q(soffit, soffit, w1, w0, D + 0.12, NAVY)
            q(w0, w1, w1 + 0.16, w0 + 0.16, D + 0.06, '#7fe0e0')
        b.quad((x0, soffit, -D - 0.12), (x1, soffit, -D - 0.12), (x1, soffit, D + 0.12), (x0, soffit, D + 0.12), tag(NAVY))
        b.add(box(math.hypot(x1 - x0, t1 - t0) + 0.04, 0.26, 2 * D + 0.36), tag(SUN), M(((x0 + x1) / 2, (t0 + t1) / 2, 0), rot=(0, 0, math.atan2(t1 - t0, x1 - x0))))
    for sx in (-1, 1):                                          # 橫樑兩頭的側面
        x, p = sx * outer, None
        p = [(x, soffit, sx * D), (x, soffit, -sx * D), (x, top(x), -sx * D), (x, top(x), sx * D)]
        b.quad(*p, tag(TEAL))
    for f in (1, -1):
        m = M(rot=(0, 0 if f > 0 else math.pi, 0))
        b.add(box(4.9, 2.1, 0.3), tag(NAVY), m @ M((0, 10.45, D + 0.12)))
        board(b, 'board3', (0, 10.45, D + 0.29), 4.6, 1.85, m)
        for sx in (-1, 1):
            for k in range(5):                                  # 海星
                a = 2 * math.pi * k / 5
                b2.add(sphere(1.0, 8, 5), tag(SUN), m @ M((sx * 3.75, 10.1, D + 0.05), scale=(Q, 1, 1)) @ M((0.42 * math.sin(a), 0.42 * math.cos(a), 0), rot=(0, 0, -a), scale=(0.2, 0.5, 0.14)))
            for k in range(5):                                  # 扶桑花
                a = 2 * math.pi * k / 5
                b2.add(sphere(1.0, 9, 5), tag(PINK), m @ M((sx * 6.3, 10.0, D + 0.08), scale=(Q, 1, 1)) @ M((0.38 * math.sin(a), 0.38 * math.cos(a), 0), scale=(0.33, 0.33, 0.14)))
            b2.add(sphere(0.2, 8, 6), tag(SUN), m @ M((sx * 6.3, 10.0, D + 0.18), scale=(Q, 1, 1)))
    finish(b, sp, cell=2.4, rays=16)
    finish(b2, sp, reach=0.5, rays=10, ground=False)
    return sp.build()


def floats():
    """浮在海面上的大型充氣玩具：靠海的路段路邊沒有沙灘可以擺東西，放這些。底部就是吃水線下 0.25 公尺。"""
    S = {}
    b = Builder('float_a')                                      # 黃色小鴨
    b.add(torus(1.35, 0.55, 8, 22), tag(SUN), M((0, 0.55, 0), rot=(math.pi / 2, 0, 0)))
    b.add(sphere(0.62, 12, 8), tag(SUN), M((0, 1.25, 1.2), scale=(0.8, 1.35, 0.8)))
    b.add(sphere(0.72, 14, 10), tag(SUN), M((0, 2.35, 1.3)))
    b.add(sphere(1.0, 10, 6), tag(CORAL), M((0, 2.2, 2.05), scale=(0.36, 0.13, 0.36)))
    b.add(cone(0.42, 0.9, 9), tag(SUN), M((0, 0.8, -1.6), rot=(-0.7, 0, 0)))
    for sx in (-1, 1):
        b.add(sphere(0.12, 8, 6), tag('#241a18'), M((sx * 0.34, 2.55, 1.88)))
        b.add(sphere(1.0, 10, 6), tag('#ffdd6b'), M((sx * 1.62, 0.95, -0.1), rot=(0.25, 0, 0), scale=(0.22, 0.42, 0.75)))
    S['float_a'] = finish(b, reach=0.8, rays=12, ground=False)
    b = Builder('float_b')                                      # 大游泳圈
    swim_ring(b, (0, 0.5, 0), 1.45, 0.5, (CORAL, WHITE), 12)
    S['float_b'] = finish(b, reach=0.8, rays=12, ground=False)
    return S


def sailboat(name, hull, stripes):
    """帆船：條紋主帆、前帆，高 11 公尺。路堤高、外面就是海的路段，從車上看得到的是帆。"""
    b = Builder(name)
    n = 10
    P = [(math.sin(math.pi * min(1, 0.16 + 0.84 * i / n)) ** 0.6 * 1.25 if i < n else 0.03, -3.1 + 6.6 * i / n) for i in range(n + 1)]
    up = lambda i: 1.25 + 0.55 * (i / n) ** 2  # noqa: E731
    for i in range(n):
        (w0, z0), (w1, z1) = P[i], P[i + 1]
        for sx in (-1, 1):
            for (r0, y0, r1, y1, c) in ((0.35, 0.0, 0.9, 0.62, hull), (0.9, 0.62, 1.0, None, WHITE)):
                ya, yb = (up(i), up(i + 1)) if y1 is None else (y1, y1)
                q = [(sx * w0 * r0, y0, z0), (sx * w1 * r0, y0, z1), (sx * w1 * r1, yb, z1), (sx * w0 * r1, ya, z0)]
                b.quad(*(q[::-1] if sx > 0 else q), tag(c))
        b.quad((-w1, up(i + 1) - 0.12, z1), (w1, up(i + 1) - 0.12, z1), (w0, up(i) - 0.12, z0), (-w0, up(i) - 0.12, z0), tag(WOOD))
    w, z = P[0]
    b.quad((w * 0.35, 0, z), (-w * 0.35, 0, z), (-w, up(0), z), (w, up(0), z), tag(WHITE))
    b.add(cylinder(0.11, 9.9, 8, r2=0.07), tag(LOG), M((0, 1.0, 0.5)))
    b.add(sphere(0.2, 8, 6), tag(SUN), M((0, 10.95, 0.5)))
    b.add(box(0.12, 0.12, 4.7), tag(LOG), M((0, 2.1, -1.7)))
    for f in (1, -1):                                           # 主帆：一條一色，微微鼓起
        for k in range(8):
            def e(t):
                y = 2.3 + 8.2 * t
                return [(0.42 * math.sin(math.pi * u) * (1 - t) + 0.02 * f, y, 0.36 - 4.5 * (1 - 0.96 * t) ** 0.8 * u) for u in (0, 0.33, 0.67, 1)]
            lo, hi = e(k / 8), e((k + 1) / 8)
            for j in range(3):
                q = [lo[j], lo[j + 1], hi[j + 1], hi[j]]
                b.quad(*(q if f > 0 else q[::-1]), tag(stripes[k % len(stripes)]))
        q = [(0.03 * f, 1.9, 3.5), (0.30 + 0.03 * f, 2.3, 0.75), (0.03 * f, 9.6, 0.7)]
        b.add((q if f > 0 else q[::-1], [(0, 1, 2)], False), tag(stripes[1]))
    return finish(b, reach=0.8, rays=8, ground=False)


def slide(name='slide_a'):
    """海上充氣滑水道：條紋高塔、波浪滑道、塔頂旗，高約 9.5 公尺。"""
    b = Builder(name)
    b.add(torus(3.6, 0.6, 8, 24), tag(TEAL), M((0, 0.5, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(3.5, 0.45, 20), tag(WHITE), M((0, 0.2, 0)))
    for k in range(6):
        b.add(cylinder(1.55 if k % 2 else 1.68, 1.12, 14), tag(WHITE if k % 2 else CORAL), M((0, 0.6 + k * 1.1, -1.4)))
    b.add(cone(2.1, 1.7, 14), tag(SUN), M((0, 7.25, -1.4)))
    b.add(sphere(0.3, 9, 6), tag(CORAL), M((0, 9.05, -1.4)))
    n, f = 14, lambda t: 6.1 * (1 - t) ** 1.25 + 0.55 + 0.32 * math.sin(t * 9)
    for i in range(n):                                          # 滑道與兩側的邊
        t0, t1 = i / n, (i + 1) / n
        z0, z1, y0, y1 = 0.1 + 5.6 * t0, 0.1 + 5.6 * t1, f(t0), f(t1)
        m = M((0, (y0 + y1) / 2, (z0 + z1) / 2), rot=(-math.atan2(y1 - y0, z1 - z0), 0, 0))
        L = math.hypot(y1 - y0, z1 - z0) + 0.12
        b.add(box(1.7, 0.22, L), tag(SUN if i % 2 else '#ffe08a'), m)
        for sx in (-1, 1):
            b.add(box(0.36, 0.62, L), tag(PINK), m @ M((sx * 0.98, 0.16, 0)))
    return finish(b, reach=1.0, rays=10, ground=False)


def rail_flag(i, name):
    """夾在橋欄杆外側的直式旗：沒有底座，旗桿往下穿過橋面邊緣，用一個夾套扣住橫桿。
    原點＝桿底（擺的時候 lift 給 -0.8），欄杆在 +Z 那一側 0.06～0.18 公尺、離橋面 0.42～0.82 公尺。"""
    b, Y = Builder(name), 1.1
    b.add(cylinder(0.055, Y + 4.6, 6), tag('#e9dfc0'))
    b.add(box(0.24, 0.46, 0.30), tag(NAVY), M((0, 0.8 + 0.62, 0.065)))
    b.add(sphere(0.1, 6, 4), tag(SUN), M((0, Y + 4.65, 0)))
    b.add(box(1.25, 0.05, 0.05), tag('#e9dfc0'), M((0.58, Y + 4.4, 0)))
    cloth(b, f'nobori{i}', 0.08, 1.2, Y + 0.95, Y + 4.35, lambda u, v: 0.16 * math.sin(u * 4.2 + v * 3.0) * u * (1.15 - 0.4 * v), 4, 6)
    return finish(b, reach=0.5, rays=10, ground=False)


# ================================================================ 地標：戴墨鏡的大章魚

def octopus(name='octopus_a'):
    """坐在海裡的大章魚（原創造型）：墨鏡、草帽、游泳圈，舉著一支冰淇淋跟車手揮手。模型高約 15 m，擺到賽道上再放大。"""
    E, C = SC.ellipsoid, SC.capsule
    arms = []
    for i in range(6):                                          # 趴在水面的六隻腳，尾端捲起來
        a = math.radians((28, 78, 128, -28, -78, -128)[i])
        s, c, f = math.sin(a), math.cos(a), 1 if a > 0 else -1
        q = [(2.0, 3.0, 0), (4.0, 1.3, 0), (5.8, 0.5, 0.3), (7.4, 0.9, 0.9), (7.9, 2.2, 1.3), (7.1, 3.0, 1.4)]
        arms.append([(r * s + f * w * c, y, r * c - f * w * s) for r, y, w in q])
    up = [[(2.2, 4.2, 0.6), (4.6, 4.6, 1.0), (6.1, 6.4, 1.3), (5.9, 8.6, 1.6), (5.5, 9.8, 1.8)],      # 舉冰淇淋
          [(-2.2, 4.2, 0.6), (-4.8, 4.9, 0.9), (-6.2, 7.0, 1.0), (-6.9, 9.2, 1.0), (-6.0, 10.6, 1.0)]]  # 揮手

    def curl(pts, rr, k=3):                                     # 折線 → 平滑的彎（Catmull-Rom），腳才不會有折角
        p = np.array([pts[0], *pts, pts[-1]], float)
        out, rad = [], []
        for i in range(1, len(p) - 2):
            for q in range(k):
                t = q / k
                a, b, c, d = p[i - 1:i + 3]
                out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
                rad.append(rr[i - 1] + (rr[i] - rr[i - 1]) * t)
        return [*out, p[-1]], [*rad, rr[-1]]
    chains = [curl(p, (1.25, 1.05, 0.88, 0.70, 0.52, 0.36)) for p in arms] + [curl(p, (1.15, 1.0, 0.85, 0.68, 0.50)) for p in up]

    def body(p):
        d = E(p, (0, 8.7, -0.5), (3.75, 3.7, 3.55))
        d = SC.smin(d, E(p, (0, 5.4, 0.2), (3.0, 2.7, 2.8)), 1.0)
        for pts, rr in chains:
            dd = np.full(len(p), 1e3)
            for k in range(len(pts) - 1):
                dd = SC.smin(dd, C(p, pts[k], pts[k + 1], rr[k], rr[k + 1]), 0.12)
            d = SC.smin(d, dd, 0.5)
        return d

    def spots(p):                                               # 頭上的淺色斑點
        d = np.full(len(p), 1e3)
        for x, y, z, r in ((-2.3, 11.2, 0.9, 0.7), (-3.2, 9.7, 0.6, 0.45), (2.9, 10.6, 0.6, 0.6), (3.5, 9.2, 0.0, 0.42), (2.2, 9.6, -3.4, 0.9), (-1.8, 10.0, -3.6, 0.7), (-3.4, 8.0, -2.2, 0.6)):
            d = np.minimum(d, np.linalg.norm(p - np.array([x, y, z]), axis=1) - r)
        return d
    sp = Soup(name)
    v, n, t, _ = SC.sculpt(body, (-9.6, -0.6, -9.6), (9.6, 13.2, 9.6), 0.30, 4200, {'spots': spots}, 0.5, sym=False)
    t = t[v[t][:, :, 1].max(1) > -0.1]
    ins = spots(v[t].mean(1)) < 0
    ao = np.zeros(len(v))
    for d, w in ((0.6, 0.5), (1.6, 0.5)):
        ao += w * np.clip(body(v + n * d) / d, 0, 1)
    sh = (0.45 + 0.55 * ao ** 1.3) * (0.82 + 0.18 * np.clip(v[:, 1] / 8, 0, 1))
    under = np.clip(-n[:, 1] * 1.6 - 0.25, 0, 1)[:, None] * (v[:, 1:2] < 12)  # 腳的內側偏淺
    base = lin('#ff5f6d') * (1 - under) + lin('#ffc2ae') * under
    col = np.where(ins[:, None, None], lin('#ffa08f'), base[t]) * sh[t][:, :, None]
    sp.add(v, t, n[t], col, SK.paint())
    b = Builder(name)
    K, up_ = tag('#1b2233'), lambda x, y, z, **q: M((x, y, z), **q)
    for s in (-1, 1):                                           # 墨鏡
        g = up_(s * 1.42, 8.35, 2.72, rot=(-0.02, s * 0.36, 0))
        b.add(sphere(1.0, 18, 10), tag(SUN), g @ M(scale=(1.36, 1.10, 0.34)))
        b.add(sphere(1.0, 18, 10), K, g @ M((0, 0, 0.12), scale=(1.14, 0.88, 0.36)))
        b.add(sphere(1.0, 8, 5), tag('#8fdcf0'), g @ M((-0.42, 0.34, 0.40), rot=(0, 0, 0.6), scale=(0.34, 0.13, 0.05)))
        b.add(cylinder(0.14, 2.6, 7), tag(SUN), up_(s * 2.62, 8.55, 2.3, rot=(-math.pi / 2 + 0.05, 0, 0)) @ M(rot=(0, 0, -s * 0.32)))
        b.add(sphere(0.55, 10, 6), tag('#ff9a8a'), up_(s * 2.1, 6.55, 2.35, rot=(0, s * 0.75, 0), scale=(1.1, 0.7, 0.4)))
    b.add(cylinder(0.15, 0.9, 7), tag(SUN), up_(-0.45, 8.5, 3.12, rot=(0, 0, -math.pi / 2)))
    for i in range(13):                                         # 笑臉
        a = math.pi * (1.12 + 0.76 * i / 12)
        x, y = 1.15 * math.cos(a), 6.85 + 0.85 * math.sin(a)
        z = 0.2 + 2.8 * math.sqrt(max(0, 1 - (x / 3.0) ** 2 - ((y - 5.4) / 2.7) ** 2))
        b.add(sphere(0.15, 7, 5), K, up_(x, y, max(z, 2.75) + 0.02))
    hat = up_(0.2, 12.0, -0.7, rot=(-0.10, 0, -0.12))           # 草帽
    b.add(cylinder(3.3, 0.18, 24, r2=3.1), tag('#f0cf7e'), hat)
    b.add(torus(3.2, 0.14, 24, 6), tag('#d9ae55'), hat @ M((0, 0.09, 0), rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(1.95, 0.55, 20), tag(CORAL), hat @ M((0, 0.15, 0)))
    b.add(sphere(1.0, 20, 10), tag('#f0cf7e'), hat @ M((0, 0.68, 0), scale=(1.95, 1.35, 1.95)))
    for k in range(5):                                          # 帽子上的扶桑花
        a = 2 * math.pi * k / 5
        b.add(sphere(0.42, 8, 5), tag(PINK), hat @ M((1.25 + 0.42 * math.sin(a), 0.62 + 0.42 * math.cos(a), 1.62), scale=(1, 1, 0.45)))
    b.add(sphere(0.26, 7, 5), tag(SUN), hat @ M((1.25, 0.62, 1.85)))
    swim_ring(b, (0, 4.15, 0.1), 3.55, 0.78, (CORAL, WHITE), 12)  # 游泳圈
    ic = up_(5.45, 9.7, 1.9, rot=(0, 0, -0.08))                 # 冰淇淋
    b.add(cylinder(0.16, 2.3, 10, r2=0.95), tag('#e0a04c'), ic)
    b.add(sphere(1.12, 14, 9), tag('#fff1d6'), ic @ M((0, 2.7, 0)))
    b.add(sphere(0.92, 14, 9), tag('#8fe3c8'), ic @ M((0.1, 3.95, 0)))
    b.add(sphere(0.3, 8, 6), tag('#e2313f'), ic @ M((0.15, 4.95, 0)))
    for pts, rr in (chains[7], chains[6]):                      # 舉起來的手上的吸盤
        for k in range(3, 13):
            c, r = np.array(pts[k]), rr[k] * 0.40
            b.add(sphere(1.0, 8, 5), tag('#ffd9c9'), up_(*(c + [0, 0, rr[k] * 0.93]), scale=(r, r, r * 0.45)))
    finish(b, sp, reach=1.0, rays=14, cell=3, ground=False)
    return sp.build()
