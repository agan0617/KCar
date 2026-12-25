"""楓紅峽谷的大型造景（US-047）：瀑布與水潭、岩洞口的岩框、吊橋的吊索。build_track2.py 的 canyon_scene() 用。

都只有造型、沒有碰撞，站在車到不了的地方。岩石跟岩壁同一種砂岩（canyon_rock.py 的顏色與分層）。
座標都是遊戲座標（Y 朝上）。gh(x, z)＝看得到的地面高度；nz(x, y, z)＝雜訊。
"""
import math
import random

import numpy as np

import island_kit as IK
import sakura_kit as SK
from canyon_rock import DARK, STRATA, smooth, tor
from sakura_kit import lin

TURF = ('#c9a23a', '#8f7a2a', '#d8b64a')            # 岩頂的秋草：上緣、垂下來的邊、中間
WATER = ('#7fd0ee', '#eafaff', '#a9e2f6', '#58bbe2', '#d3f3fd')


def _levels(rnd, lo, hi, thin=1.0):
    """一層一層的交界高度與每一層往外站出多少（公尺）。"""
    y, out, k = lo, [], 0
    while y < hi - 0.8 * thin:
        out.append((y, (0.75 if k % 2 else 0.0) + rnd.uniform(-0.1, 0.25)))
        y += (rnd.uniform(1.2, 1.9) if k % 3 == 1 else rnd.uniform(2.2, 3.6)) * thin
        k += 1
    return out


def fall(cfg, gh, nz):
    """瀑布：岩壁（Mesh）、水與浪花（Soup）。cfg：{x, z, top, rx, rz, w, pool: [x, z, rx, rz, 水面高度]}。
    (x, z)＝岩壁中心，水從正面（+Z）中間的凹槽落下，w＝水面寬。水潭用一圈石頭圍出平的潭面，石頭往下插進坡裡。"""
    rnd = random.Random(7)
    m, X, Z, top, rx, rz, w = IK.Mesh(), cfg['x'], cfg['z'], cfg['top'], cfg['rx'], cfg['rz'], cfg['w']
    px, pz, prx, prz, yw = cfg['pool']
    # ---- 岩壁：從上往下看是圓角長方形，正面中間凹進去一道
    half = w / 2
    xs = [-half - 2.2, -half - 0.7, -half + 0.3, -half * 0.4, half * 0.4, half - 0.3, half + 0.7, half + 2.2]
    ang = [math.atan2(x, rz) for x in xs] + [math.atan2(v, rz) for v in (-rx * 0.62, -rx * 0.82, rx * 0.62, rx * 0.82)]
    ang += [math.radians(v) for v in (62, 74, 86, 100, 116, 135, 158, 180, 202, 225, 244, 260, 274, 286, 298)]
    ang = sorted(a % (2 * math.pi) for a in ang)
    n = len(ang)
    lo = min(gh(X + 1.15 * rx * math.sin(a), Z + 1.15 * rz * math.cos(a)) for a in ang) - 1.5
    LV = _levels(rnd, lo, top)
    LV.append((top, 0.0))

    def groove(x):
        return 1.0 - smooth(half - 0.4, half + 1.0, abs(x))

    def P(i, y, push):
        a = ang[i % n]
        s, c = math.sin(a), math.cos(a)
        r = (abs(s / rx) ** 3.4 + abs(c / rz) ** 3.4) ** (-1 / 3.4)
        t = max(0.0, (y - lo) / (top - lo))
        r *= 1.10 - 0.16 * t
        x0 = r * s
        front = smooth(0.2, 0.7, c)
        q = push + 1.3 * nz(x0 * 0.09, y * 0.05, r * c * 0.09 + 3.0) + 0.5 * nz(x0 * 0.3, y * 0.09, r * c * 0.3)
        g = groove(x0) * front
        q = q * (1 - 0.8 * g) - 3.0 * g
        lift = (1.8 * smooth(4, 13, -x0) - 2.6 * smooth(6, 14, x0) + 1.0 * smooth(half, half + 2, abs(x0)) * front) * t ** 3   # 左高右低，水口兩旁高一點
        return X + x0 + s * q, y + lift, Z + r * c + c * q
    for i in range(n):
        a = (ang[i] + ((ang[(i + 1) % n] - ang[i]) % (2 * math.pi)) / 2)
        out = (math.sin(a), 0.1, math.cos(a))
        for k in range(len(LV) - 1):
            (y0, p0), (y1, p1) = LV[k], LV[k + 1]
            c = IK.hexc(STRATA[k % len(STRATA)])
            d = IK.mix(c, DARK, 0.28)
            IK.quad(m, P(i, y0, p0), P(i + 1, y0, p0), P(i + 1, y1, p0), P(i, y1, p0), (d, d, c, c), f'w{k}', out)
            if k + 2 < len(LV):
                up = p0 > p1
                g = IK.mix(c, (1.0, 0.86, 0.66), 0.22) if up else IK.mix(c, DARK, 0.5)
                IK.quad(m, P(i, y1, p0), P(i + 1, y1, p0), P(i + 1, y1, p1), P(i, y1, p1), (g,) * 4, f'j{k}', (0, 1 if up else -1, 0))
        g0, g1, g2 = (IK.hexc(q) for q in TURF)
        e = LV[-2][1]
        a0, a1 = P(i, top, e + 0.3), P(i + 1, top, e + 0.3)
        b0, b1 = ((p[0], p[1] - 0.8, p[2]) for p in (a0, a1))
        IK.quad(m, b0, b1, a1, a0, (g1, g1, g0, g0), 'turf', out)
        m.add([a0, a1, (X, top + 1.0, Z - 1.0)], [g0, g0, g2], 'top')
    # ---- 水潭：一圈石頭（內側直直往下，外側一層層往下插進坡裡）
    N = 26
    drop = [0.35 * rnd.random() for _ in range(N)]
    wide = [1.5 + 0.9 * rnd.random() for _ in range(N)]

    def ring(i, off, y):
        a = 2 * math.pi * (i % N) / N
        return px + (prx + off) * math.sin(a), y, pz + (prz + off) * math.cos(a)
    for i in range(N):
        a = 2 * math.pi * (i + 0.5) / N
        out = (math.sin(a), 0.2, math.cos(a))
        crest = [yw + 0.85 - drop[j % N] for j in (i, i + 1)]
        foot = [min(gh(*ring(j, q, 0)[::2]) for q in (1.0, 2.5, 4.0)) - 1.2 for j in (i, i + 1)]
        c = [IK.hexc(STRATA[(k + i // 5) % len(STRATA)]) for k in range(4)]
        q0, q1 = ring(i, 0, crest[0]), ring(i + 1, 0, crest[1])
        IK.quad(m, ring(i, 0, yw - 0.6), ring(i + 1, 0, yw - 0.6), q1, q0, (IK.mix(c[0], DARK, 0.45),) * 2 + (c[0],) * 2, 'pi', tuple(-v for v in out))
        r0, r1 = ring(i, wide[i], crest[0] - 0.15), ring(i + 1, wide[(i + 1) % N], crest[1] - 0.15)
        IK.quad(m, q0, q1, r1, r0, (IK.mix(c[0], (1.0, 0.86, 0.66), 0.3),) * 4, 'pt', (0, 1, 0))
        for k in range(3):
            u0, u1 = k / 3, (k + 1) / 3
            at = lambda j, u, b: ring(j, wide[j % N] + (0.35 if k % 2 else 0.0) + 1.1 * u, (crest[b] - 0.15) * (1 - u) + foot[b] * u)  # noqa: E731, B023
            IK.quad(m, at(i, u1, 0), at(i + 1, u1, 1), at(i + 1, u0, 1), at(i, u0, 0), (IK.mix(c[k + 1], DARK, 0.3),) * 2 + (c[k + 1],) * 2, f'po{k}', out)
    # ---- 水：一條一條深淺相間的水幕，越往下越寬；前面再掛幾束長短不一的白水花
    sp = SK.Soup('CanyonWaterfall')
    mat = SK.paint()

    def quads(rows, cols, up=0.35):
        """rows：每一列的點（同樣多個）；cols(j, k)＝第 j 列第 k 個點的顏色。每一格一個四邊形，正面朝 +Z 或朝上。"""
        for r0, r1, j in zip(rows, rows[1:], range(len(rows))):
            for k in range(len(r0) - 1):
                V = np.array([r0[k], r0[k + 1], r1[k + 1], r1[k]], float)
                nn = np.cross(V[1] - V[0], V[3] - V[0])
                T = [(0, 1, 2), (0, 2, 3)]
                if nn[2] + nn[1] < 0:
                    nn, T = -nn, [(0, 2, 1), (0, 3, 2)]
                nn = nn / max(1e-9, np.linalg.norm(nn)) + (0, up, 0.2)
                C = np.array([cols(j, k), cols(j, k + 1), cols(j + 1, k + 1), cols(j + 1, k)])
                sp.add(V, T, [[nn] * 3] * 2, C[np.array(T)], mat)
    face = lambda y: Z + rz * (1.10 - 0.16 * max(0.0, (y - lo) / (top - lo))) - 3.0 + 0.75  # noqa: E731  凹槽的石面最前面在哪裡
    prof = [(top + 1.25, face(top) - 6.5, 0.62), (top + 0.55, face(top) - 1.6, 0.86), (top + 0.05, face(top) + 0.2, 0.95), (top - 0.9, face(top) + 0.9, 0.97)]   # 水從後面高一點的岩台流過來，到水口往下彎
    # ---- 水口：後面一座高一階的岩台擋住天空，兩側大石頭收口，中間一塊把水分開
    for x, z, y0, y1, r, h, sd, n_ in ((X + 0.6, Z - 8.6, top - 0.2, top - 0.5, 7.0, 7.4, 5, 10), (X - half - 0.5, face(top) - 0.6, top - 1.6, top, 1.9, 2.5, 3, 8),
                                       (X + half + 0.4, face(top) - 0.9, top - 1.6, top - 0.3, 1.7, 1.9, 9, 8), (X + 1.5, face(top) - 0.9, top - 0.6, top, 0.75, 1.15, 12, 6)):
        tor(m, x, y0, y1, z, r, h, sd, nz, n_)
    H = top - yw
    for k in range(1, 11):
        u = k / 10
        y = top - 0.9 - (H - 0.9 + 0.25) * u
        prof.append((y, max(face(y) + 0.55, face(top) + 0.9 + 1.6 * u ** 0.7), 0.97 + 0.17 * u))
    NR = 9
    edge = [(-1 + 2 * k / NR) + (0 if k in (0, NR) else rnd.uniform(-0.05, 0.05)) for k in range(NR + 1)]
    pal = [lin(WATER[(0, 1, 3, 2, 4, 3, 1, 0, 2)[k]]) for k in range(NR)]
    white = lin('#ffffff')
    for k in range(NR):                                             # 每一條自己的顏色，中間往前鼓
        rows = []
        for j, (y, z, q) in enumerate(prof):
            x0, x1 = (X + half * q * (edge[e] + (0 if e in (0, NR) else 0.05 * math.sin(j * 1.1 + e))) for e in (k, k + 1))
            b = 0.32 * smooth(1, 5, j) * (0.6 + 0.4 * (k % 2))
            y0, y1 = (y + (0.32 * math.sin(e * 1.9 + 0.6) if j < 3 else 0.0) for e in (k, k + 1))   # 水口的邊緣高低起伏，不是一條直線
            rows.append([(x0, y0, z), ((x0 + x1) / 2, (y0 + y1) / 2, z + b), (x1, y1, z)])
        L = len(prof) - 1
        f = lambda j, c=pal[k]: c * 0.97 + (white - c) * (0.55 * smooth(0.72, 1.0, j / L) + (0.45 if j in (2, 3) else 0.0))  # noqa: E731
        quads(rows, lambda j, _, f=f: f(j))
    for k in range(11):                                             # 白水花：上下都收尖
        x, u0, ln, r = X + half * rnd.uniform(-0.86, 0.86), rnd.uniform(0.02, 0.6), rnd.uniform(0.18, 0.38), rnd.uniform(0.16, 0.34)
        rows = []
        for j in range(5):
            u = min(1.0, u0 + ln * j / 4)
            y = top - 0.9 - (H - 0.9) * u
            z = max(face(y) + 0.55, face(top) + 0.9 + 1.6 * u ** 0.7) + 0.5
            g = r * math.sin(math.pi * (0.06 + 0.88 * j / 4))
            rows.append([(x - g, y, z), (x + g, y, z)])
        quads(rows, lambda j, _: white)
    # ---- 潭面：中間深藍、外圈淺，貼著石頭一圈白邊
    rings = [(0.0, '#1f8fbe'), (0.45, '#2fa4cf'), (0.72, '#5cc3e2'), (0.93, '#8fdcf0'), (0.955, '#f6feff'), (1.03, '#f6feff')]
    M_ = 26
    for (r0, c0), (r1, c1) in zip(rings, rings[1:]):
        for i in range(M_):
            a0, a1 = 2 * math.pi * i / M_, 2 * math.pi * (i + 1) / M_
            q = [(px + prx * r * math.sin(a), yw, pz + prz * r * math.cos(a)) for r, a in ((r0, a0), (r1, a0), (r1, a1), (r0, a1))]
            C = [lin(c0), lin(c1), lin(c1), lin(c0)]
            T = [(0, 1, 2), (0, 2, 3)] if r0 else [(0, 1, 2)]
            sp.add(q, T, [[(0, 1, 0)] * 3] * len(T), [[C[v] for v in t] for t in T], mat)
    # ---- 落水處的水花：一團團白色泡沫
    zf = prof[-1][1]
    for k in range(13):
        x, z = X + half * 1.2 * (-1 + 2 * (k + 0.5) / 13), zf + 0.5 + 0.9 * rnd.random()
        r = rnd.uniform(0.6, 1.15)
        _ball(sp, (x, yw + 0.12, z), (r, r * rnd.uniform(0.7, 1.15), r * 0.85), lin('#ffffff'), lin('#bfe9f7'), mat)
    for k in range(6):
        a = rnd.uniform(-1.3, 1.3)
        _ball(sp, (px + prx * 0.5 * math.sin(a), yw, pz - prz * 0.25 + 1.4 * math.cos(a)), (0.7, 0.16, 0.45), lin('#ffffff'), lin('#d3f3fd'), mat)
    return m, sp


def build(sp):
    """產生 mesh。三角形的角疊在一起時 Blender 算法線會偶發崩潰，先擋下來。"""
    v, t = np.round(np.concatenate(sp.v), 4), np.concatenate(sp.t)
    a, b, c = (v[t[:, k]] for k in range(3))
    bad = int(((a == b).all(1) | (b == c).all(1) | (a == c).all(1)).sum())
    if bad:
        raise SystemExit(f'canyon_scene：{sp.name} 有 {bad} 個三角形的角疊在一起')
    return sp.build()


def _ball(sp, c, r, hi, lo, mat, n=8, k=4):
    """上半顆圓球，上亮下暗。"""
    V, C = [], []
    for j in range(k + 1):
        e = math.pi / 2 * j / k - 0.12 * (j == 0)
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (j % 2)) / n
            V.append((c[0] + r[0] * math.cos(e) * math.sin(a), c[1] + r[1] * math.sin(e), c[2] + r[2] * math.cos(e) * math.cos(a)))
            C.append(lo + (hi - lo) * min(1.0, 0.25 + j / k))
    T = [t for j in range(k) for i in range(n) for t in ((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n), (j * n + i, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)) if j < k - 1 or t[1] < k * n]  # 頂上那一圈是同一點
    V, C, T = np.array(V), np.array(C), np.array(T)
    N = (V - c) / np.array(r) + (0, 0.7, 0)
    sp.add(V, T, N[T], C[T], mat)


def cave(m, at, y0, ai, hide, seed, nz):
    """岩洞口的岩框：一面分層的砂岩，中間開出拱形的洞，蓋住原本灰色的擋土牆，頂上長草。
    at(o, d, y)＝洞口中心往右 o、往洞外 d 公尺、高度 y 的位置；ai＝洞口半寬；hide＝(半寬, 高)：要蓋住的範圍。"""
    rnd = random.Random(seed)
    W = hide[0] + 3.4
    LV = _levels(rnd, y0 - 3.0, y0 + 16.0, 0.72)
    A = 12
    inner = [ai * math.sin(math.pi * (k / A - 0.5)) for k in range(A + 1)]
    side = [ai + (W - ai) * q for q in (0.2, 0.42, 0.62, 0.8, 0.92, 1.0)]
    O = [-v for v in side[::-1]] + inner + side
    jag = {o: rnd.uniform(-0.45, 0.45) for o in O}
    arch = lambda o: y0 + 4.2 + 3.45 * math.sqrt(max(0.0, 1 - (o / ai) ** 2))  # noqa: E731

    def topy(o):
        t = smooth(hide[0] - 0.4, W, abs(o))
        return y0 + (hide[1] + 1.0 + 1.5 * (1 - (o / W) ** 2) + jag[o]) * (1 - 0.62 * t) + 1.2 * nz(o * 0.16, seed, 1.0) * (1 - t)

    def P(o, y, push):
        d = 0.9 + push + 0.7 * nz(o * 0.21, y * 0.16, seed * 1.7) + 0.09 * max(0.0, y0 + 9 - y)
        if abs(o) <= ai + 0.01:
            d = max(d, 0.7)
        return at(o, d * (1 - 0.45 * smooth(W - 2.5, W, abs(o))), y)
    front, right = [q - p for p, q in zip(at(0, 0, 0), at(0, 1, 0))], [q - p for p, q in zip(at(0, 0, 0), at(1, 0, 0))]
    neg = lambda v: tuple(-q for q in v)  # noqa: E731
    g0, g1 = IK.hexc(TURF[0]), IK.hexc(TURF[1])
    for o0, o1 in zip(O, O[1:]):
        hole = abs(o0 + o1) / 2 < ai
        b = [arch(o) if hole else LV[0][0] for o in (o0, o1)]
        t = [topy(o) for o in (o0, o1)]
        last = 0.0
        for k, (y, push) in enumerate(LV):
            y1 = LV[k + 1][0] if k + 1 < len(LV) else y + 9
            lo_, hi_ = [min(max(y, b[j]), t[j]) for j in (0, 1)], [max(min(y1, t[j]), b[j]) for j in (0, 1)]
            if hi_[0] - lo_[0] < 0.01 and hi_[1] - lo_[1] < 0.01:
                continue
            last = push
            c = IK.hexc(STRATA[(k + seed) % len(STRATA)])
            d = IK.mix(c, DARK, 0.26)
            IK.quad(m, P(o0, lo_[0], push), P(o1, lo_[1], push), P(o1, hi_[1], push), P(o0, hi_[0], push), (d, d, c, c), f'c{seed}{k}', front)
            if y1 < min(t) and y1 > max(b) and k + 1 < len(LV):
                p1, up = LV[k + 1][1], push > LV[k + 1][1]
                g = IK.mix(c, (1.0, 0.86, 0.66), 0.22) if up else IK.mix(c, DARK, 0.5)
                IK.quad(m, P(o0, y1, push), P(o1, y1, push), P(o1, y1, p1), P(o0, y1, p1), (g,) * 4, f'd{seed}{k}', (0, 1 if up else -1, 0))
        if hole:                                                    # 洞頂的底面
            c = IK.mix(IK.hexc(STRATA[1]), DARK, 0.35)
            IK.quad(m, at(o0, -0.1, b[0]), at(o1, -0.1, b[1]), P(o1, b[1], 0.75), P(o0, b[0], 0.75), (c,) * 4, f's{seed}', (0, -1, 0))
        e = last + 0.35
        a0, a1 = P(o0, t[0], e), P(o1, t[1], e)
        IK.quad(m, (a0[0], a0[1] - 0.6, a0[2]), (a1[0], a1[1] - 0.6, a1[2]), a1, a0, (g1, g1, g0, g0), f'g{seed}', front)
        IK.quad(m, a0, a1, at(o1, -2.5, t[1] - 0.3), at(o0, -2.5, t[0] - 0.3), (g0,) * 4, f'h{seed}', (0, 1, 0))
        IK.quad(m, at(o0, -2.5, t[0] - 0.3), at(o1, -2.5, t[1] - 0.3), at(o1, -2.5, min(t[1], y0 + hide[1]) - 0.3), at(o0, -2.5, min(t[0], y0 + hide[1]) - 0.3), (g1,) * 4, f'k{seed}', neg(front))
    for s in (-1, 1):                                               # 洞口兩側的直邊
        c = IK.mix(IK.hexc(STRATA[2]), DARK, 0.3)
        IK.quad(m, at(s * ai, -0.1, y0 - 3), P(s * ai, y0 - 3, 0.75), P(s * ai, y0 + 4.25, 0.75), at(s * ai, -0.1, y0 + 4.25), (c,) * 4, f'e{seed}{s}', right if s < 0 else neg(right))


def tube(sp, pts, r, color, n=5):
    """沿著一串點的繩子。"""
    p = np.array(pts, float)
    t = np.gradient(p, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None]
    u = np.cross(t, (0, 1, 0))
    u[np.linalg.norm(u, axis=1) < 1e-3] = (1, 0, 0)              # 直立的繩子
    u /= np.maximum(np.linalg.norm(u, axis=1), 1e-6)[:, None]
    v = np.cross(u, t)
    a = 2 * math.pi * np.arange(n) / n
    N = u[:, None] * np.cos(a)[None, :, None] + v[:, None] * np.sin(a)[None, :, None]
    V = (p[:, None] + r * N).reshape(-1, 3)
    T = np.array([q for i in range(len(p) - 1) for k in range(n) for q in ((i * n + k, i * n + (k + 1) % n, (i + 1) * n + (k + 1) % n), (i * n + k, (i + 1) * n + (k + 1) % n, (i + 1) * n + k))])
    N = N.reshape(-1, 3)
    f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    T = np.where((np.einsum('ij,ij->i', f, N[T].mean(1)) < 0)[:, None], T[:, ::-1], T)
    c = lin(color) * (0.72 + 0.28 * (N[:, 1:2] * 0.5 + 0.5))
    sp.add(V, T, N[T] + (0, 0.3, 0), c[T], SK.paint())


def pennant(sp, a, b, drop, color):
    """繩上兩點之間掛的三角旗，兩面都看得到。"""
    V = np.array([a, b, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - drop, (a[2] + b[2]) / 2]], float)
    n = np.cross(V[1] - V[0], V[2] - V[0])
    n /= np.linalg.norm(n)
    for s, t in ((1, (0, 1, 2)), (-1, (0, 2, 1))):
        sp.add(V, [t], [[n * s + (0, 0.4, 0)] * 3], [[lin(color)] * 3], SK.paint())
