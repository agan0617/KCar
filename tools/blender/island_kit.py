"""把整條賽道外圍的地形切成一座島：高的地方是岩壁直落到海，低的地方緩緩降進海裡；高處長草、低處是沙。

build_track2.py 在所有東西都擺好以後才呼叫（layout 的 dressing.cliff）。只改看得到的地形，碰撞早就寫好了，不會變。
座標都是遊戲座標（Y 朝上）。
"""
import math

GRASS = ((0.62, 0.93, 0.45), (0.50, 0.82, 0.36))   # 草地：(亮處, 暗處)，乘在 js/themes.js 的地面底色上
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

    def write(self, me, smooth=True):
        """換掉 me 的內容（材質留著）。"""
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


def paint(mesh, poly, line, shade):
    """一塊地面沿草地下緣 line(p)＝0 切成沙與草，各自上色。"""
    sand, grass, _ = cut(poly, line)
    for part, pal in ((sand, SAND), (grass, GRASS)):
        if len(part) >= 3:
            mesh.add(part, [shade(p, pal) for p in part])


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

    def quad(mesh, a, b, c, d, cols, tag, out):
        ux, uy, uz = (b[k] + c[k] - a[k] - d[k] for k in range(3))
        vx, vy, vz = (d[k] + c[k] - a[k] - b[k] for k in range(3))
        nrm = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        if sum(p * q for p, q in zip(nrm, out)) < 0:
            a, b, c, d = b, a, d, c
            cols = (cols[1], cols[0], cols[3], cols[2])
        mesh.add([a, b, c, d], cols, tag)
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
