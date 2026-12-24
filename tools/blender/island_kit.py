"""把整條賽道外圍的地形切成一座島：高的地方是岩壁直落到海，低的地方緩緩降進海裡；高處長草、低處是沙。

build_track2.py 在所有東西都擺好以後才呼叫（layout 的 dressing.cliff）。只改看得到的地形，碰撞早就寫好了，不會變。
座標都是遊戲座標（Y 朝上）。
"""
import math
import random

GRASS = ((0.70, 0.97, 0.45), (0.42, 0.75, 0.33))   # 草地：(亮處, 暗處)，乘在 js/themes.js 的地面底色上
SAND = ((1.0, 0.98, 0.93), (0.95, 0.89, 0.80))
TURF = '#5f9a37'                                    # 崖頂垂下來的草皮
STRATA = ('#e3bd8f', '#c68f61', '#dcb082', '#b97f54', '#cf9f72', '#a9734d', '#7f5a45')  # 岩壁由上往下一層一層
FOAM = '#f4fbff'


def hexc(c):
    return tuple(int(c[k:k + 2], 16) / 255 for k in (1, 3, 5))


def mix(a, b, t):
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def outer(F, nx, nz):
    """F>0 的格點裡，跟地圖邊緣連得起來的才是海；被賽道圍在裡面的留著當陸地。"""
    todo = [(iz, ix) for iz in range(nz) for ix in range(nx) if (iz in (0, nz - 1) or ix in (0, nx - 1)) and F[iz][ix] > 0]
    seen = set(todo)
    while todo:
        iz, ix = todo.pop()
        for a, b in ((iz + 1, ix), (iz - 1, ix), (iz, ix + 1), (iz, ix - 1)):
            if 0 <= a < nz and 0 <= b < nx and (a, b) not in seen and F[a][b] > 0:
                seen.add((a, b))
                todo.append((a, b))
    for iz in range(nz):
        for ix in range(nx):
            if F[iz][ix] > 0 and (iz, ix) not in seen:
                F[iz][ix] = -1.0 - F[iz][ix]
    return F


def cut(poly, f):
    """多邊形（點的清單）沿 f＝0 切開，回傳 (f<0 那塊, f>0 那塊, 切口的兩點)。"""
    lo, hi, on = [], [], []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        fa, fb = f(a), f(b)
        (lo if fa < 0 else hi).append(a)
        if (fa < 0) != (fb < 0):
            t = fa / (fa - fb)
            p = mix(a, b, max(0.001, min(0.999, t)))
            lo.append(p)
            hi.append(p)
            on.append(p)
    return lo, hi, on if len(on) == 2 else None


class Mesh:
    """頂點照位置共用、顏色存在面角上（兩個色塊的交界才是清楚的邊）。"""

    def __init__(self):
        self.v, self.f, self.c, self.key = [], [], [], {}

    def add(self, pts, cols, tag=0):
        ids = []
        for p in pts:
            k = (round(p[0], 3), round(p[1], 3), round(p[2], 3), tag)
            if k not in self.key:
                self.key[k] = len(self.v)
                self.v.append(p[:3])
            ids.append(self.key[k])
        for k in range(1, len(ids) - 1):
            t = (ids[0], ids[k], ids[k + 1])
            if len(set(t)) == 3:
                self.f.append(t)
                self.c.append((cols[0], cols[k], cols[k + 1]))

    def write(self, me, smooth=True, box=False):
        """換掉 me 的內容（材質留著）。box：岩石用，見 box_normals()。"""
        me.clear_geometry()
        me.from_pydata([(x, -z, y) for x, y, z in self.v], [], self.f)
        me.polygons.foreach_set('use_smooth', [smooth] * len(self.f))
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        at = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        k = 0
        for f in self.c:
            for c in f:
                at.data[k].color_srgb = (*(min(1.0, max(0.0, q)) for q in c), 1.0)
                k += 1
        me.color_attributes.active_color = at
        me.update()
        if box:
            box_normals(me)


def box_normals(me):
    """遊戲貼岩石紋理時，每個頂點各自照法線挑投影方向（js/world.js 的 worldUV）。平滑法線在轉角會讓同一個三角形的
    頂點挑到不同方向，紋理就被拉成一條條直紋。這裡照每個面的朝向先決定方向，再把面角的法線夾進那個方向的範圍：
    同一個面一定用同一個方向，轉角那一圈頂點自動分開；法線只在交界附近動一點點，明暗看不出差別。"""
    out = []
    for f in me.polygons:
        fn = (f.normal.x, f.normal.z, -f.normal.y)                      # 遊戲座標（Y 朝上）
        kind = 1 if abs(fn[1]) >= 0.6 else 0 if abs(fn[0]) > abs(fn[2]) else 2
        for i in f.loop_indices:
            q = me.corner_normals[i].vector
            n = [q.x, q.z, -q.y]
            if sum(a * b for a, b in zip(n, fn)) <= 0:
                n = list(fn)
            if kind == 1:
                if abs(n[1]) < 0.66:
                    n[1] = math.copysign(0.66, fn[1])
                    h = math.hypot(n[0], n[2]) or 1.0
                    n[0], n[2] = n[0] / h * 0.751, n[2] / h * 0.751
            else:
                o = 2 - kind
                n[1] = max(-0.54, min(0.54, n[1]))
                h = math.sqrt(1 - n[1] ** 2)
                q0, q1 = abs(n[kind]), abs(n[o])
                if n[kind] * fn[kind] <= 0 or q0 < q1 * 1.08:
                    n[kind], n[o] = math.copysign(h * 0.735, fn[kind]), math.copysign(h * 0.678, n[o])
                else:
                    r = h / math.hypot(q0, q1)
                    n[kind], n[o] = n[kind] * r, n[o] * r
            out.append((n[0], -n[2], n[1]))
    me.normals_split_custom_set(out)


def paint(mesh, poly, line, shade):
    """一塊地面沿草地下緣 line(p)＝0 切成沙與草，各自上色。"""
    sand, grass, _ = cut(poly, line)
    for part, pal in ((sand, SAND), (grass, GRASS)):
        if len(part) >= 3:
            mesh.add(part, [shade(p, pal) for p in part])


def quad(mesh, a, b, c, d, cols, tag, out):
    """四邊形，正面朝 out 那一邊。"""
    ux, uy, uz = (b[k] + c[k] - a[k] - d[k] for k in range(3))
    vx, vy, vz = (d[k] + c[k] - a[k] - b[k] for k in range(3))
    nrm = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    if sum(p * q for p, q in zip(nrm, out)) < 0:
        a, b, c, d = b, a, d, c
        cols = (cols[1], cols[0], cols[3], cols[2])
    mesh.add([a, b, c, d], cols, tag)


def wall(edges, grad, nz, water):
    """岩壁：沿海岸線 edges（一段一段的兩點）往下長。每一層各自一個顏色，層與層之間是清楚的邊；最下面一圈浪花。
    grad(x, z)＝往海的方向；nz(x, y, z)＝雜訊。回傳 (岩壁 Mesh, 浪花 Mesh)。"""
    rock, foam, prof = Mesh(), Mesh(), {}
    n = len(STRATA)

    def column(p):
        k = (round(p[0], 2), round(p[2], 2))
        if k in prof:
            return prof[k]
        x, y, z = p[:3]
        gx, gz = grad(x, z)
        h = max(0.0, y - water + 4.0)
        at = lambda o, yy: (x + gx * o, yy, z + gz * o)  # noqa: E731
        turf = min(1.1, 0.25 * h)
        rows = [at(0, y), at(0.7, y - 0.25 * turf), at(0.55, y - turf)]
        for i in range(n):  # 每一層：先往外站出一小階，再往下
            t0, t1 = i / n, (i + 1) / n
            w = lambda t: 0.16 * h * t + min(1.0, h / 14) * 2.3 * nz(x * 0.055, t * 2.2, z * 0.055)  # noqa: E731
            step = 0.10 * min(6.0, h / n) + 0.25 * min(1.0, h / 10)
            wave = lambda t: t + (0.0 if t in (0, 1) else 0.045 * nz(x * 0.035, t * 3.0, z * 0.035 + 7.0))  # noqa: E731  岩層高低起伏，不是一條條水平線
            y0, y1 = (y - turf - (h - turf) * wave(t) for t in (t0, t1))
            rows += [at(0.5 + w(t0) + step * (i % 2), y0), at(0.5 + w(t1) + step * (i % 2) + 0.12 * h / n, y1)]
        sea = 0.5 + 0.16 * h * 0.8 + 1.0 + min(1.0, h / 14) * 2.3 * nz(x * 0.055, 1.8, z * 0.055)
        prof[k] = rows, (at(max(0.0, sea - 2.5), water + 0.12), at(sea + 1.2 + 1.4 * abs(nz(x * 0.16, 9.0, z * 0.16)), water + 0.12)), h
        return prof[k]

    for p, q in edges:
        (ra, fa, ha), (rb, fb, hb) = column(p), column(q)
        gx, gz = grad((p[0] + q[0]) / 2, (p[2] + q[2]) / 2)
        if max(p[1], q[1]) > water + 0.4:
            t = hexc(TURF)
            dark = mix(t, (0, 0, 0), 0.35)
            quad(rock, ra[0], rb[0], rb[1], ra[1], (t,) * 4, 'g', (gx, 0.6, gz))
            quad(rock, ra[1], rb[1], rb[2], ra[2], (t, t, dark, dark), 'g', (gx, 0.0, gz))
            for i in range(n):
                k = 3 + 2 * i
                c = hexc(STRATA[i])
                f = 1.0 + 0.16 * nz(p[0] * 0.09, i * 1.7, p[2] * 0.09)      # 同一層也有深淺
                c = tuple(min(1.0, v * f) for v in c)
                lo = mix(c, (0.25, 0.14, 0.12), 0.24)
                quad(rock, ra[k - 1], rb[k - 1], rb[k], ra[k], (mix(c, (0.2, 0.1, 0.1), 0.35 if i % 2 else 0.1),) * 4, f's{i}', (gx * 0.4, 1.0 if i % 2 else -1.0, gz * 0.4))
                quad(rock, ra[k], rb[k], rb[k + 1], ra[k + 1], (c, c, lo, lo), f'r{i}', (gx, 0.15, gz))
            quad(foam, fa[0], fb[0], fb[1], fa[1], (hexc(FOAM),) * 4, 0, (0, 1, 0))
    return rock, foam


def stack(rock, foam, x, z, r, h, seed, nz, water, n=28, small=False):
    """海上的岩柱：跟崖壁同一種岩石（材質 Cliff）。每一層厚薄、進出、顏色都不一樣，層與層的交界高低起伏；
    頂上一塊厚草皮往下垂，腳邊一圈大小不一的落石與浪花。(x, z)＝中心、r＝半徑、h＝高出水面多少。"""
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    N3 = lambda a, y, k: nz(math.sin(a) * 1.3 + seed * 3.1, y, math.cos(a) * 1.3 + k)  # noqa: E731
    corners = sorted((2 * math.pi * (i + rnd.uniform(-0.28, 0.28)) / 6, rnd.uniform(0.92, 1.24)) for i in range(6))  # 平面是不規則的六角形

    def poly(a):
        a %= 2 * math.pi
        c = [(corners[-1][0] - 2 * math.pi, corners[-1][1])] + corners + [(corners[0][0] + 2 * math.pi, corners[0][1])]
        (a0, r0), (a1, r1) = next((p, q) for p, q in zip(c, c[1:]) if p[0] <= a <= q[0])
        return r0 * r1 * math.sin(a1 - a0) / (r0 * math.sin(a - a0) + r1 * math.sin(a1 - a) or 1.0)
    lump = lambda a, c, w: max(0.0, math.cos(min(math.pi / 2, abs((a - c + math.pi) % (2 * math.pi) - math.pi) / w * math.pi / 2)))  # noqa: E731
    a_out, a_in = ph[0], ph[0] + 2.5                                    # 凸台、缺角各在哪個方位

    def outline(a, t=0.5):
        o = poly(a) + 0.04 * math.sin(5 * a + ph[2])
        if not small:
            o += 0.42 * lump(a, a_out, 0.75) * (1.0 if t < 0.44 else 0.0) - 0.30 * lump(a, a_in, 0.6) * (1.0 if t > 0.62 else 0.0)
        return o
    lean = (0.10 * h * math.sin(ph[3]), 0.10 * h * math.cos(ph[3]))
    turf = 0.0 if small else max(1.5, 0.085 * h)                         # 草皮厚度
    top, bot = h - turf * 0.8, -3.0
    m = max(4, round(h / 3.2))
    w = [rnd.uniform(0.45, 1.0) if i % 2 else rnd.uniform(0.9, 2.1) for i in range(m)]
    lev = [top]                                                         # 每一層的交界高度（由上往下）
    for q in w:
        lev.append(lev[-1] - (top - bot) * q / sum(w))
    amp = [0.0] + [0.42 * min(lev[k - 1] - lev[k], lev[k] - lev[k + 1]) for k in range(1, m)] + [0.0]
    edge = lambda k, a: lev[k] + amp[k] * (0.7 * math.sin(a + ph[4] + k * 0.9) + 0.6 * N3(a, k * 1.7, 5.0))  # noqa: E731
    taper = lambda y: 0.86 + 0.10 * math.sin(3.0 * (1 - y / h) + 0.4) + 0.34 * max(0.0, 1 - y / (0.42 * h)) ** 1.6  # noqa: E731  腰細、腳寬
    push, cols = [], []
    for k in range(m):
        push.append((0.055 if k % 2 else -0.045) + rnd.uniform(-0.03, 0.03))
        cols.append(rnd.choice([c for c in STRATA[:6] if not cols or c != cols[-1]]))

    def P(a, y, dr=0.0):
        t = y / h
        R = r * outline(a, t) * (taper(y) + dr + 0.10 * N3(a, y * 0.16, 1.0))
        up = 0.0 if small else -0.13 * h * max(0.0, t - 0.45) / 0.55 * (0.5 + 0.5 * math.tanh(3.0 * math.sin(a - a_in + 1.2)))  # 頂面一邊高一邊低
        return (x + lean[0] * t + R * math.sin(a), water + y + up, z + lean[1] * t + R * math.cos(a))
    A = [2 * math.pi * i / n for i in range(n + 1)]
    for i in range(n):
        a0, a1 = A[i], A[(i + 1) % n]
        am = (A[i] + A[i + 1]) / 2
        out = (math.sin(am), 0.1, math.cos(am))
        for k in range(m):
            c = hexc(cols[k])
            f = 1.0 + 0.16 * N3(am, k * 2.3, 9.0)
            c = tuple(min(1.0, q * f) for q in c)
            lo = mix(c, (0.25, 0.14, 0.12), 0.26)
            ya, yb = (edge(k, a0), edge(k + 1, a0)), (edge(k, a1), edge(k + 1, a1))
            U = [(0.0, push[k] - 0.02), (0.45, push[k] + 0.012), (1.0, push[k] - 0.012)]  # 每一層中段微鼓
            for (u0, d0), (u1, d1) in zip(U, U[1:]):
                q = [P(a, y[0] + (y[1] - y[0]) * u, d) for a, y, u, d in ((a0, ya, u0, d0), (a1, yb, u0, d0), (a1, yb, u1, d1), (a0, ya, u1, d1))]
                quad(rock, *q, (mix(c, lo, u0),) * 2 + (mix(c, lo, u1),) * 2, f'k{seed}{k}', out)
            if k + 1 < m:                                               # 層與層之間的小平台或凹槽
                d0, d1 = push[k] - 0.012, push[k + 1] - 0.02
                up = d1 > d0
                g = mix(hexc(cols[k + 1]), (0.2, 0.1, 0.1), 0.05 if up else 0.4)
                quad(rock, P(a0, ya[1], d0), P(a1, yb[1], d0), P(a1, yb[1], d1), P(a0, ya[1], d1), (g,) * 4, f'j{seed}{k}', (0, 1 if up else -1, 0))
        g0, g1, g2 = hexc('#79b944'), hexc(TURF), mix(hexc(TURF), (0, 0, 0), 0.32)
        if small:                                                       # 小岩柱沒有草，頂面是石頭
            c = hexc(cols[0])
            quad(rock, P(a0, top, push[0] - 0.02), P(a1, top, push[0] - 0.02), P(a1, top + 0.05 * h, -0.42), P(a0, top + 0.05 * h, -0.42), (c,) * 4, f't{seed}', (0, 1, 0))
            rock.add([P(a0, top + 0.05 * h, -0.42), P(a1, top + 0.05 * h, -0.42), (x + lean[0], water + top + 0.07 * h, z + lean[1])], (c,) * 3, f't{seed}')
            continue
        hang = [turf * (0.95 + 0.75 * abs(math.sin(a * 4 + ph[5])) + 0.5 * N3(a, 3.0, 2.0)) for a in (a0, a1)]  # 草皮邊緣一垂一垂的
        hang = [g * (1.0 + 0.9 * lump(a, a_out + 0.6, 0.9)) for a, g in zip((a0, a1), hang)]
        rings = [[P(a, top + 0.02 * h - g, push[0] + 0.02) for a, g in zip((a0, a1), hang)], [P(a, top + 0.02 * h - 0.6 * g, push[0] + 0.085) for a, g in zip((a0, a1), hang)],
                 [P(a, top + 0.45 * turf, push[0] + 0.07) for a in (a0, a1)], [P(a, top + 1.0 * turf, push[0] - 0.10) for a in (a0, a1)],
                 [P(a, top + 1.35 * turf, -0.42) for a in (a0, a1)]]
        for (p0, p1), (q0, q1), c0, c1, o in zip(rings, rings[1:], (g2, g2, g1, g0), (g2, g1, g0, g0), (0.0, 0.1, 0.8, 3.0)):
            quad(rock, p0, p1, q1, q0, (c0, c0, c1, c1), f'g{seed}', (out[0], o, out[2]))
        rock.add([rings[-1][0], rings[-1][1], (x + lean[0], water + top + 1.5 * turf, z + lean[1])], (g0,) * 3, f'g{seed}')
    # 腳邊的落石
    boulders = []
    for k in range(5 if small else 11):
        a = 2 * math.pi * (k + rnd.uniform(-0.3, 0.3)) / (5 if small else 11)
        q = r * rnd.choice((0.13, 0.17, 0.22, 0.30)) * (0.8 if small else 1.0)
        R = r * outline(a, 0.0) * taper(0.0) + q * rnd.uniform(0.1, 0.7)
        boulders.append((a, R, q))
        blob(rock, (x + R * math.sin(a), water + q * 0.12, z + R * math.cos(a)), (q, q * rnd.uniform(0.7, 0.95), q * rnd.uniform(0.8, 1.1)), hexc(rnd.choice(STRATA[:5])), seed * 50 + k, nz)
    # 浪花：貼著柱腳與落石外圍，寬窄不一
    rim = []
    for a in A[:-1]:
        R = r * outline(a, 0.0) * taper(0.0)
        for b, Rb, q in boulders:
            d = abs((a - b + math.pi) % (2 * math.pi) - math.pi) * Rb
            if d < q:
                R = max(R, Rb + math.sqrt(q * q - d * d) * 0.95)
        rim.append((R - 0.12 * r, R + r * (0.10 + 0.16 * abs(N3(a, 7.0, 4.0))) + 0.9))
    for i in range(n):
        j = (i + 1) % n
        q = [(x + R * math.sin(a), water + 0.14, z + R * math.cos(a)) for R, a in ((rim[i][0], A[i]), (rim[j][0], A[j]), (rim[j][1], A[j]), (rim[i][1], A[i]))]
        quad(foam, *q, (hexc(FOAM),) * 4, f'f{seed}', (0, 1, 0))


def blob(mesh, c, rad, col, tag, nz, n=9, m=5):
    """一顆不規則的石頭：下半沉在水裡，上面亮、貼水的地方暗。"""
    def P(i, j):
        a, b = 2 * math.pi * (i % n) / n, math.pi * j / m
        d = (math.sin(b) * math.sin(a), math.cos(b), math.sin(b) * math.cos(a))
        k = 1 + 0.32 * nz(d[0] * 1.4 + tag, d[1] * 1.4, d[2] * 1.4)
        return tuple(q + v * w * k for q, v, w in zip(c, d, rad))
    dark = mix(col, (0.2, 0.12, 0.1), 0.45)
    for j in range(m - 1):
        for i in range(n):
            am = 2 * math.pi * (i + 0.5) / n
            bm = math.pi * (j + 0.5) / m
            c0, c1 = (mix(col, dark, max(0.0, q / m - 0.15)) for q in (j, j + 1))
            quad(mesh, P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1), (c0, c0, c1, c1), f'b{tag}', (math.sin(bm) * math.sin(am), math.cos(bm), math.sin(bm) * math.cos(am)))
