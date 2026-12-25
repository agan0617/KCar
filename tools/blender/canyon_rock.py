"""楓紅峽谷的岩壁：把地形上的陡坡換成一層一層的紅色砂岩（layout 的 dressing.rock）。

build_track2.py 在碰撞寫好、東西都擺好之後才呼叫，只改看得到的地形。做法：
  - 每個地形格點有一個「多像岩壁」的值 F（坡度夠陡的地方大於 0），三角形沿 F＝0 切開，草地與岩石的交界是清楚的線
  - 岩石那一半再照高度切成一層一層，每一層一個顏色；相鄰兩層往外站出的距離不同，中間補上小平台，看起來是真的一階一階
  - 靠近交界、靠近車開得到的地方不往外站，才跟草地接得起來，也不會變成穿得過去的假石頭
座標都是遊戲座標（Y 朝上）。
"""
import bisect
import math
import random

import island_kit as IK

# 砂岩由下往上重複的顏色：磚紅、橘紅、淺沙色交錯
STRATA = ('#a8452c', '#cf6a3c', '#b9502f', '#e2a06a', '#c55f38', '#97392a', '#d98352', '#b54c30', '#ecbd8a', '#c8653c')
DARK = (0.24, 0.10, 0.10)


def levels(seed=5, lo=-30.0, hi=130.0):
    """每一層的交界高度與往外站出多少：[(底, 站出, 顏色)]。厚薄不一。"""
    rnd, out, y, k = random.Random(seed), [], lo, 0
    while y < hi:
        thick = rnd.uniform(1.5, 2.4) if k % 3 == 1 else rnd.uniform(2.8, 4.8)
        out.append((y, (0.95 if k % 2 else 0.15) + rnd.uniform(-0.12, 0.25), IK.hexc(STRATA[k % len(STRATA)])))
        y += thick
        k += 1
    return out


def smooth(a, b, v):
    t = max(0.0, min(1.0, (v - a) / (b - a)))
    return t * t * (3 - 2 * t)


def carve(faces, point, down, nz):
    """faces：三角形（格點編號）；point(i)＝(x, y, z, F, 能往外站幾成, r, g, b)；down(x, z)＝往下坡的水平方向；nz(x, y, z)＝雜訊。
    回傳 (草地的頂點, 草地的三角形, 草地的顏色, 岩石 Mesh)。"""
    LV = levels()
    base = [q[0] for q in LV]
    gv, gc, gf, key = [], [], [], {}
    rock = IK.Mesh()

    def grass(poly):
        ids = []
        for p in poly:
            k = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
            if k not in key:
                key[k] = len(gv)
                gv.append(tuple(p[:3]))
                gc.append(tuple(p[5:8]))
            ids.append(key[k])
        for a, b in zip(ids[1:], ids[2:]):
            if len({ids[0], a, b}) == 3:
                gf.append((ids[0], a, b))
    height = lambda p: p[1] + 1.5 * nz(p[0] * 0.021, 5.0, p[2] * 0.021) + 0.5 * nz(p[0] * 0.075, 8.0, p[2] * 0.075)  # noqa: E731  層與層的交界緩緩起伏
    memo = {}

    def push(p, k):
        """岩石的點 p 在第 k 層：往外站出去的位置。"""
        q = (round(p[0], 3), round(p[1], 3), round(p[2], 3), k)
        if q not in memo:
            f = smooth(0.0, 0.7, p[3]) * p[5]
            o = f * (LV[k][1] + 1.5 * nz(p[0] * 0.10, p[1] * 0.035, p[2] * 0.10) + 0.5 * nz(p[0] * 0.27, p[1] * 0.06, p[2] * 0.27))
            dx, dz = down(p[0], p[2])
            memo[q] = (p[0] + dx * o, p[1], p[2] + dz * o)
        return memo[q]

    def tint(p, k, t):
        c = LV[k][2]
        f = 1.0 + 0.20 * nz(p[0] * 0.06, k * 1.7, p[2] * 0.06) + 0.10 * nz(p[0] * 0.21, k * 0.9, p[2] * 0.21)
        c = tuple(min(1.0, v * f) for v in c)
        return IK.mix(c, DARK, 0.05 + 0.24 * (1 - t))              # 每一層下緣暗
    for f in faces:
        tri = [point(i) for i in f]
        if max(p[3] for p in tri) <= 0:
            grass(tri)
            continue
        lo, hi, _ = IK.cut(tri, lambda p: p[3]) if min(p[3] for p in tri) < 0 else ([], tri, None)
        if len(lo) >= 3:
            grass(lo)
        if len(hi) < 3:
            continue
        hi = [(*p[:4], height(p), p[4]) for p in hi]                # 第 5 個分量：分層用的高度，沿邊線性變化，兩邊的三角形切在同一點
        k = bisect.bisect_right(base, min(p[4] for p in hi)) - 1
        rest = hi
        while len(rest) >= 3:
            top = base[k + 1]
            if max(p[4] for p in rest) <= top:
                part, rest, on = rest, [], None
            else:
                part, rest, on = IK.cut(rest, lambda p: p[4] - top)
            if len(part) >= 3:
                rock.add([push(p, k) for p in part], [tint(p, k, (p[4] - base[k]) / (top - base[k])) for p in part], k)
            if on:                                                  # 跟上面那一層之間的小平台（下層站得比較出來，朝上）或凹進去的簷底
                a, b = on
                up = LV[k][1] > LV[k + 1][1]
                c = IK.mix(LV[k][2], (1.0, 0.86, 0.66), 0.22) if up else IK.mix(LV[k + 1][2], DARK, 0.5)
                IK.quad(rock, push(a, k), push(b, k), push(b, k + 1), push(a, k + 1), (c,) * 4, f'j{k}', (0, 1 if up else -1, 0))
            k += 1
    return gv, gf, gc, rock


def tor(m, x, y0, yc, z, r, h, seed, nz, n=13):
    """獨立的大岩石：跟岩壁同一種砂岩、一層一層，層與層厚薄、進出不一，頂上一塊長著秋草。(x, z)＝中心，y0＝周圍最低的地面，h＝高出中心地面 yc 多少。"""
    rnd = random.Random(seed)
    bot, top = y0 - 1.2, yc + h
    cor = [rnd.uniform(0.82, 1.18) for _ in range(n)]
    ph, k0 = rnd.uniform(0, 6.28), rnd.randrange(len(STRATA))
    lev, k = [bot], 0
    while lev[-1] < top - 1.2:
        lev.append(min(top, lev[-1] + (rnd.uniform(0.9, 1.5) if k % 3 == 1 else rnd.uniform(1.6, 2.6)) * max(0.8, h / 9)))
        k += 1
    lev[-1] = top
    push = [rnd.uniform(0.0, 0.05) + (0.07 if i % 2 else -0.05) for i in range(len(lev))]

    def P(i, y, d):
        i %= n
        a, t = 2 * math.pi * i / n, max(0.0, (y - yc) / h)
        R = r * cor[i] * (1.12 - 0.34 * t ** 1.5 + d + 0.10 * nz(math.cos(a) * 1.2 + seed, y * 0.18, math.sin(a) * 1.2))
        lift = 0.07 * h * math.sin(a + ph) * t                          # 層面微微傾斜
        return (x + R * math.sin(a), y + lift, z + R * math.cos(a))
    for i in range(n):
        am = 2 * math.pi * (i + 0.5) / n
        out = (math.sin(am), 0.1, math.cos(am))
        for q in range(len(lev) - 1):
            c = IK.hexc(STRATA[(q + k0) % len(STRATA)])
            lo = IK.mix(c, DARK, 0.28)
            IK.quad(m, P(i, lev[q], push[q]), P(i + 1, lev[q], push[q]), P(i + 1, lev[q + 1], push[q]), P(i, lev[q + 1], push[q]), (lo, lo, c, c), f't{seed}{q}', out)
            if q + 2 < len(lev):
                up = push[q] > push[q + 1]
                g = IK.mix(c, (1.0, 0.86, 0.66), 0.22) if up else IK.mix(c, DARK, 0.5)
                IK.quad(m, P(i, lev[q + 1], push[q]), P(i + 1, lev[q + 1], push[q]), P(i + 1, lev[q + 1], push[q + 1]), P(i, lev[q + 1], push[q + 1]), (g,) * 4, f'l{seed}{q}', (0, 1 if up else -1, 0))
        e, g0, g1 = push[len(lev) - 2], IK.hexc('#c9a23a'), IK.hexc('#8f7a2a')      # 頂上的秋草：往外垂一圈，中間鼓起來
        a0, a1 = P(i, top, e + 0.05), P(i + 1, top, e + 0.05)
        b0, b1 = ((p[0], p[1] - 0.55, p[2]) for p in (a0, a1))
        mid = (x, top + 0.06 * h + 0.3, z)
        IK.quad(m, b0, b1, a1, a0, (g1, g1, g0, g0), f'g{seed}', out)
        m.add([a0, a1, mid], [g0, g0, IK.hexc('#d8b64a')], f'h{seed}')
