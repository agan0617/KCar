"""產生卡丁車與駕駛（戴耳機的柴犬 Komugi）。

用法（在 repo 根目錄）：
  <Blender>\\blender.exe -b --factory-startup -P tools\\blender\\build_kart.py -- .
輸出 assets\\kart.glb。車頭朝 +Z（遊戲座標）、原點在地面中心。
three.js 端靠物件名稱找零件：Body、Driver、Wheel_FL/FR/RL/RR（原點在輪心，可轉）、Exhaust_L/R（排氣口位置）。
材質名稱也有用：對手換色的對象寫在 js\\kart_model.js 的 RECOLOR；KartRed 等是烤漆。
外殼、尾翼、駕駛是距離場雕出來的一體曲面（sculpt.py），小零件是原件；陰影（AO）烘在頂點色。
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import M, box, cylinder, empty, export_glb, mat, reset_scene, sphere  # noqa: E402
from sculpt import (Model, bake_ao, capsule, curve, cyl_x, ellipsoid, rbox, ring, rot, sculpt,  # noqa: E402
                    smax, smin)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ROOT = os.path.abspath(argv[0] if argv else '.')
OUT = os.path.join(ROOT, 'assets', 'kart.glb')
reset_scene()

red = mat('KartRed', '#e8322b', rough=0.35)
white = mat('KartWhite', '#f7f7f7', rough=0.4)
black = mat('KartBlack', '#24262b', rough=0.6)
metal = mat('KartMetal', '#c9d1d9', rough=0.22, metal=0.9)
yellow = mat('KartYellow', '#ffc21a', rough=0.4)
tire_m = mat('KartTire', '#2a2a2d', rough=0.88)
light_m = mat('KartLight', '#fff6d6', emit=1.2)
tail_m = mat('KartTail', '#ff2a2a', emit=1.2)
fur = mat('ShibaFur', '#e8953f', rough=0.85)
fur_dark = mat('ShibaFurDark', '#b9632a', rough=0.85)
cream = mat('ShibaCream', '#fff4e2', rough=0.85)
ear_in = mat('ShibaEarInner', '#f3a79a', rough=0.85)
nose_m = mat('ShibaNose', '#1c1513', rough=0.18)
eye_hi = mat('EyeShine', '#ffffff', emit=0.6)
hoodie = mat('Hoodie', '#22a699', rough=0.8)
phone = mat('Headphone', '#2b2f36', rough=0.3, metal=0.4)
phone2 = mat('HeadphoneAccent', '#7fe3d4', rough=0.35)

HALF_PI = math.pi / 2


# ---------------------------------------------------------------- 原件：車床（繞 Y 軸轉）、沿路徑掃出的管子、擠出

def lathe(profile, seg=24, close=False, caps=True):
    """profile：[(高度 y, 半徑), …]。close：首尾接起來（輪胎）。"""
    v, f = [], []
    for y, r in profile:
        for i in range(seg):
            a = 2 * math.pi * i / seg
            v.append((r * math.cos(a), y, r * math.sin(a)))
    n = len(profile)
    for j in range(n if close else n - 1):
        k = (j + 1) % n
        for i in range(seg):
            i2 = (i + 1) % seg
            f.append((j * seg + i, k * seg + i, k * seg + i2, j * seg + i2))
    if caps and not close:
        f.append(tuple(range(seg)))
        f.append(tuple((n - 1) * seg + i for i in reversed(range(seg))))
    return v, f, True


def tube(path, ra, rb=None, sides=8, up=(0, 0, 1)):
    """沿 path 掃出的管子；截面是橢圓（ra 沿 up 的垂直方向、rb 沿 up）。"""
    rb = rb or ra
    P = [Vector(p) for p in path]
    v, f = [], []
    for i, p in enumerate(P):
        t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        s = t.cross(Vector(up)).normalized()
        u = s.cross(t)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            v.append(tuple(p + s * ra * math.cos(a) + u * rb * math.sin(a)))
    for i in range(len(P) - 1):
        for k in range(sides):
            k2 = (k + 1) % sides
            f.append((i * sides + k, i * sides + k2, (i + 1) * sides + k2, (i + 1) * sides + k))
    f.append(tuple(reversed(range(sides))))
    f.append(tuple((len(P) - 1) * sides + k for k in range(sides)))
    return v, f, True


def helix(a, b, R, r, turns, n=7, sides=4):
    """避震彈簧。"""
    a, b = Vector(a), Vector(b)
    ax = (b - a).normalized()
    s = ax.cross(Vector((0, 0, 1))).normalized()
    u = ax.cross(s)
    cnt = int(turns * n)
    pts = [a + (b - a) * (i / cnt) + (s * math.cos(i / n * 2 * math.pi) + u * math.sin(i / n * 2 * math.pi)) * R
           for i in range(cnt + 1)]
    return tube(pts, r, sides=sides, up=ax)


def extrude(outline, h, chamfer):
    """平面外形（XY）往 +Z 擠出 h，正面倒角（背面看不到，不封）。"""
    n = len(outline)
    k = [1 - chamfer / math.hypot(x, y) for x, y in outline]
    v = [(x, y, 0) for x, y in outline] + [(x, y, h - chamfer) for x, y in outline] + [(x * q, y * q, h) for (x, y), q in zip(outline, k)]
    f = [tuple(range(2 * n, 3 * n))]
    for a in (0, n):
        f += [(a + i, a + (i + 1) % n, a + n + (i + 1) % n, a + n + i) for i in range(n)]
    return v, f, True


def surface_at(f, x, y, z0):
    """從正前方 z0 往後看，(x, y) 打到曲面 f 的點與朝外的法線（貼燈、貼五官用）。"""
    zs = z0 - np.arange(0, 1.0, 0.001)
    line = np.column_stack([np.full_like(zs, x), np.full_like(zs, y), zs])
    a = line[[np.argmax(f(line) < 0)]]
    g = np.array([f(a + d)[0] - f(a - d)[0] for d in np.eye(3) * 0.004])
    return a[0], g / np.linalg.norm(g)


# ================================================================ 車身外殼（一體成形）
WHEELS = {'FL': (0.66, 0.29, 0.72, 0.29, 0.28), 'FR': (-0.66, 0.29, 0.72, 0.29, 0.28),
          'RL': (0.70, 0.34, -0.72, 0.34, 0.38), 'RR': (-0.70, 0.34, -0.72, 0.34, 0.38)}


def mirror(p):
    """左右對稱：都當成 +x 那一側算。"""
    q = p.copy()
    q[:, 0] = np.abs(q[:, 0])
    return q


def cockpit(p):
    return rbox(p, (0, 0.86, -0.17), (0.33, 0.46, 0.47), 0.17)


def engine_bay(p):
    return rbox(p, (0, 0.80, -0.95), (0.27, 0.24, 0.17), 0.06)


def tail_recess(p):
    return rbox(p, (0, 0.455, -1.36), (0.375, 0.125, 0.2), 0.055)


def grille(p):
    return rbox(p, (0, 0.275, 1.40), (0.175, 0.052, 0.2), 0.045)


def intake(p):
    return rbox(p, (0.575, 0.37, 0.42), (0.085, 0.075, 0.2), 0.04, rot(0.1, 0.12, 0))


def wells(p):
    f = smax(cyl_x(p, 0.29, 0.72, 0.335), 0.41 - p[:, 0], 0.04)
    r = smax(cyl_x(p, 0.34, -0.72, 0.385), 0.49 - p[:, 0], 0.04)
    return np.minimum(f, r)


def shell(p):
    p = mirror(p)
    x, y, z = p.T
    # 中央車體：截面是帶斜肩的梯形，寬、高沿車長變化
    w = curve(z, [(-1.25, 0.40), (-1.0, 0.47), (-0.5, 0.52), (0.0, 0.50), (0.35, 0.43), (0.7, 0.355), (1.0, 0.33), (1.2, 0.26), (1.33, 0.13)])
    yt = curve(z, [(-1.25, 0.63), (-1.0, 0.69), (-0.6, 0.70), (-0.1, 0.63), (0.25, 0.665), (0.45, 0.65), (0.8, 0.565), (1.1, 0.45), (1.26, 0.36), (1.34, 0.28)])
    yb = curve(z, [(-1.25, 0.30), (-0.95, 0.17), (0.0, 0.13), (0.9, 0.14), (1.2, 0.18), (1.34, 0.22)])
    side = (x - w + (y - 0.35) * 0.22) / 1.024
    top = y - yt + x * x * 0.35
    shoulder = (x - w + y - yt + 0.13) * 0.7071
    hull = smax(smax(smax(side, shoulder, 0.05), top, 0.05), yb - y, 0.07)
    hull = smax(hull, -1.235 - z - (y - 0.4) * 0.12, 0.05)
    # 引擎蓋中間的隆起
    bulge = ellipsoid(p, (0, 0.50, 0.66), (0.17, 0.155, 0.56), rot(0.25, 0, 0))
    d = smin(hull, smax(bulge, x - 0.135, 0.03), 0.03)
    # 側箱：前面有進氣口
    pod = rbox(p, (0.49, 0.32, -0.02), (0.215, 0.175, 0.42), 0.08, rot(0, 0.06, 0))
    pod = smax(pod, (x - 0.70 + (y - 0.36) * 1.0) * 0.7071, 0.04)
    d = smin(d, pod, 0.07)
    # 前葉子板：淚滴形，往後收進側箱
    ff = ellipsoid(p, (0.655, 0.43, 0.665), (0.19, 0.30, 0.47), rot(-0.10, 0.06, 0))
    ff = smax(ff, ((x - 0.655) * 0.75 + (y - 0.43) - 0.30) * 0.8, 0.03)
    ff = smax(ff, 0.37 + (z - 0.72) * 0.12 - y, 0.05)
    ff = smin(ff, rbox(p, (0.565, 0.60, 0.68), (0.12, 0.065, 0.24), 0.055, rot(-0.04, 0, 0)), 0.05)  # 內壁加厚，輪拱才不會挖穿
    d = smin(d, ff, 0.12)
    # 後葉子板：寬肩，尾端切平放尾燈
    rf = ellipsoid(p, (0.685, 0.49, -0.70), (0.225, 0.365, 0.62), rot(0.07, 0, 0))
    rf = smax(rf, ((x - 0.685) * 0.8 + (y - 0.49) - 0.365) * 0.78, 0.03)
    rf = smax(rf, 0.43 - (z + 0.72) * 0.05 - y, 0.05)
    rf = smax(rf, -1.20 - z - (y - 0.6) * 0.25, 0.045)
    rf = smin(rf, rbox(p, (0.585, 0.69, -0.70), (0.125, 0.075, 0.27), 0.06), 0.05)  # 內壁加厚，輪拱才不會挖穿
    d = smin(d, rf, 0.09)
    for cut, k in ((wells, 0.03), (cockpit, 0.045), (engine_bay, 0.03), (tail_recess, 0.03), (intake, 0.03), (grille, 0.03)):
        d = smax(d, -cut(p), k)
    return d


def f_cavity(p):
    p = mirror(p)
    d = np.minimum(np.minimum(cockpit(p) - 0.028, engine_bay(p) - 0.022), np.minimum(tail_recess(p) - 0.018, intake(p) - 0.014))
    return np.minimum(np.minimum(d, grille(p) - 0.014), wells(p) - 0.006)


def sill_line(p):
    """白色下圍的上緣：從車頭往後慢慢上揚。"""
    return p[:, 1] - curve(p[:, 2], [(-1.25, 0.36), (-0.5, 0.30), (0.4, 0.235), (0.9, 0.26), (1.3, 0.30)])


def f_white(p):
    p = mirror(p)
    x, y, z = p.T
    stripe = np.maximum(x - curve(z, [(0.2, 0.085), (0.9, 0.105), (1.35, 0.15)]), 0.2 - z)
    return np.minimum(sill_line(p), stripe)


def lid_line(p):
    """引擎蓋的分件縫：圓角長方形。"""
    qx, qz = np.abs(p[:, 0]) - 0.17, np.abs(p[:, 2] - 0.70) - 0.27
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - 0.07


SEAM = 0.0065  # 分件縫的半寬
seams = {}
for key, line in (('sill', sill_line), ('lid', lid_line)):
    # 一條縫是兩條分色線夾出來的
    seams[key + '1'] = lambda p, line=line: line(p) - SEAM
    seams[key + '2'] = lambda p, line=line: line(p) + SEAM


def is_seam(i):
    return (i['sill1'] & ~i['sill2']) | (i['lid1'] & ~i['lid2'] & (i['中心'][:, 1] > 0.38))


print('[kart] 外殼')
body = Model('Body')
body.surface(
    sculpt(shell, (-1.0, 0.06, -1.36), (1.0, 0.98, 1.44), 0.0165, 2250,
           {'cavity': f_cavity, 'white': f_white, **seams},
           detail={'cavity': 0.13, 'white': 0.09, 'sill1': 0.12, 'sill2': 0.12, 'lid1': 0.045, 'lid2': 0.045}),
    [(black, lambda i: i['cavity'] | (i['中心'][:, 1] < 0.155)), (black, is_seam), (white, lambda i: i['white']), (red, None)])


# ---------------------------------------------------------------- 前保險桿、後保險桿、擴散器、尾翼、座椅
def front_bumper(p):
    # 末端收在前輪前面：輪子打到底（0.42 弧度）時胎角會往前、往內轉，太長或太往後彎就會插進輪胎
    p = mirror(p)
    q = p.copy()
    q[:, 2] += curve(p[:, 0], [(0, 0), (0.25, 0.02), (0.55, 0.14), (0.72, 0.25)])
    return rbox(q, (0, 0.215, 1.30), (0.62, 0.055, 0.075), 0.05)


body.surface(sculpt(front_bumper, (-0.8, 0.1, 0.75), (0.8, 0.34, 1.46), 0.016, 440), white)


def rear_bumper(p):
    p = mirror(p)
    q = p.copy()
    q[:, 2] -= curve(p[:, 0], [(0, 0), (0.3, 0.015), (0.5, 0.1)])
    q[:, 1] -= curve(p[:, 0], [(0, 0), (0.3, 0.0), (0.5, 0.05)])
    return rbox(q, (0, 0.265, -1.315), (0.49, 0.05, 0.065), 0.045)


body.surface(sculpt(rear_bumper, (-0.6, 0.16, -1.46), (0.6, 0.42, -1.1), 0.014, 300), white)


def diffuser(p):
    q = mirror(p)
    d = rbox(q, (0, 0.19, -1.13), (0.40, 0.055, 0.17), 0.03, rot(0.25, 0, 0))
    for fx in (0.09, 0.25):
        d = smin(d, rbox(q, (fx, 0.17, -1.19), (0.016, 0.055, 0.12), 0.012), 0.015)
    return d


body.surface(sculpt(diffuser, (-0.5, 0.06, -1.42), (0.5, 0.3, -0.9), 0.013, 260), black)

WING_Y, WING_Z = 0.965, -1.14


def wing_rise(x):
    return curve(x, [(0, 0.0), (0.42, 0.0), (0.56, 0.02), (0.64, 0.08), (0.70, 0.16)])


def wing(p):
    p = mirror(p)
    q = p.copy()
    q[:, 1] -= WING_Y + wing_rise(p[:, 0]) - (p[:, 2] - WING_Z) * 0.22
    q[:, 2] -= WING_Z - curve(p[:, 0], [(0, 0.0), (0.45, 0.02), (0.7, 0.09)])
    chord = curve(p[:, 0], [(0, 0.15), (0.45, 0.15), (0.62, 0.135), (0.70, 0.11)])
    foil = rbox(q * np.column_stack([np.ones(len(p)), np.ones(len(p)), 0.15 / chord]), (0, 0, 0), (0.70, 0.030, 0.15), 0.028)
    return foil


body.surface(sculpt(wing, (-0.78, 0.86, -1.46), (0.78, 1.28, -0.88), 0.012, 560, {
    'tip': lambda p: 0.507 - np.abs(p[:, 0]), 'seam': lambda p: 0.493 - np.abs(p[:, 0])}, detail=0.12),
    [(white, lambda i: i['tip']), (black, lambda i: i['seam']), (red, None)])
for sx in (-1, 1):
    path = [(0.2 * sx, 0.62, -0.86), (0.2 * sx, 0.78, -0.93), (0.205 * sx, 0.88, -1.03), (0.21 * sx, 0.955, -1.12)]
    body.prim(tube(path, 0.014, 0.036, 6, up=(0, 0.45, 1)), black, M())


def seat(p):
    p = mirror(p)
    x, y, z = p.T
    q = p.copy()
    q[:, 2] -= curve(x, [(0, 0.0), (0.18, 0.01), (0.30, 0.12)])  # 兩側往前包
    b = rbox(q, (0, 0.70, -0.585), (0.29, 0.31, 0.055), 0.05, rot(-0.2, 0, 0))
    b = smax(b, (x * 0.75 + (y - 0.98)) * 0.8 - 0.12, 0.05)
    return smin(b, rbox(p, (0, 0.46, -0.32), (0.27, 0.06, 0.27), 0.05), 0.08)


body.surface(sculpt(seat, (-0.4, 0.36, -0.78), (0.4, 1.1, 0.02), 0.017, 420), black)

# ---------------------------------------------------------------- 引擎：V 型雙缸、進氣喇叭；排氣管
body.prim(box(0.34, 0.15, 0.24), black, M((0, 0.62, -0.95)), bevel=(0.02, 2))
fins = []
for i in range(3):
    fins += [(i * 0.045, 0.062), (i * 0.045, 0.086), (i * 0.045 + 0.024, 0.086), (i * 0.045 + 0.024, 0.062)]
for sx in (-1, 1):
    lean = M((0.075 * sx, 0.67, -0.95), rot=(0, 0, -0.62 * sx))
    body.prim(lathe(fins + [(0.135, 0.066), (0.165, 0.05)], 10), metal, lean)
    body.prim(lathe([(0.0, 0.026), (0.05, 0.024), (0.09, 0.03), (0.115, 0.048), (0.108, 0.036), (0.06, 0.014)], 10), metal,
              M((0.07 * sx, 0.72, -0.86)))
    # 排氣管：從引擎彎下來，尾端是粗的消音筒與外翻的管口
    ex = [(0.15 * sx, 0.66, -0.98), (0.22 * sx, 0.60, -1.04), (0.235 * sx, 0.52, -1.1), (0.235 * sx, 0.475, -1.2)]
    body.prim(tube(ex, 0.038, sides=10, up=(1, 0, 0.01)), metal, M())
    can = [(0, 0.045), (0.015, 0.074), (0.2, 0.078), (0.215, 0.07), (0.235, 0.07), (0.275, 0.088), (0.29, 0.088),
           (0.285, 0.07), (0.2, 0.058)]
    body.prim(lathe(can, 16), metal, M((0.235 * sx, 0.475, -1.2), rot=(-HALF_PI, 0, 0)))
    body.prim(cylinder(0.06, 0.005, 14), black, M((0.235 * sx, 0.475, -1.405), rot=(-HALF_PI, 0, 0)))
EXHAUST = (0.235, 0.475, -1.49)

# ---------------------------------------------------------------- 號碼牌（56＝こむぎ的諧音）
body.prim(box(0.25, 0.135, 0.02), yellow, M((0, 0.455, -1.205)), bevel=(0.02, 2))


def digits(text, m, mtx, size):
    cu = bpy.data.curves.new('num', 'FONT')
    cu.body, cu.size, cu.align_x, cu.align_y = text, size, 'CENTER', 'CENTER'
    cu.offset, cu.extrude, cu.resolution_u = size * 0.035, 0.003, 2
    ob = bpy.data.objects.new('num', cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    prim = [tuple(v.co) for v in me.vertices], [tuple(p.vertices) for p in me.polygons], False
    bpy.data.objects.remove(ob)
    body.prim(prim, m, mtx)


digits('56', black, M((0, 0.455, -1.2175), rot=(0, math.pi, 0)), 0.14)
# 車頭圓牌
nose_rot = M((0, 0.408, 1.232), rot=(-0.78, 0, 0)) @ M(rot=(HALF_PI, 0, 0))
body.prim(lathe([(-0.02, 0.1), (0.012, 0.1), (0.02, 0.09)], 24), black, nose_rot)
body.prim(cylinder(0.082, 0.004, 24), yellow, nose_rot @ M((0, 0.0185, 0)))
digits('56', black, nose_rot @ M((0, 0.024, 0), rot=(-HALF_PI, 0, 0)), 0.115)

# ---------------------------------------------------------------- 燈
for sx in (-1, 1):
    # 尾燈：黑色燈座裡一圈紅燈、中間白色倒車燈
    tl = M((0.675 * sx, 0.605, -1.202), rot=(-HALF_PI - 0.24, 0, 0)) @ M(scale=(1.55, 1, 1))
    body.prim(lathe([(-0.03, 0.066), (0.012, 0.072), (0.02, 0.064), (0.012, 0.056)], 20), black, tl)
    body.prim(lathe([(0.0, 0.056), (0.022, 0.05), (0.028, 0.036), (0.012, 0.026)], 20), tail_m, tl)
    body.prim(lathe([(0.0, 0.026), (0.022, 0.018), (0.026, 0.008)], 12), light_m, tl)
    # 頭燈：貼在葉子板前端的曲面上
    pos, nrm = surface_at(shell, 0.655 * sx, 0.545, 1.4)
    hl = Matrix.Translation(Vector(pos)) @ Vector((0, 1, 0)).rotation_difference(Vector(nrm)).to_matrix().to_4x4() @ M(scale=(1.2, 1, 1))
    body.prim(lathe([(-0.045, 0.07), (0.010, 0.076), (0.020, 0.066), (0.010, 0.058)], 18), black, hl)
    body.prim(lathe([(0.0, 0.058), (0.022, 0.046), (0.032, 0.02)], 16), light_m, hl)

    # ------------------------------------------------------------ 懸吊：上下 A 臂、避震器、半軸
    for hy, wy in ((0.24, 0.23), (0.40, 0.36)):
        for dz in (-0.12, 0.12):
            body.prim(tube([(0.33 * sx, hy, 0.72 + dz), (0.545 * sx, wy, 0.72)], 0.016, sides=6), metal, M())
    for a, b in (((0.44, 0.24, 0.66), (0.36, 0.50, 0.66)), ((0.465, 0.20, -1.03), (0.43, 0.47, -1.0))):
        a, b = (a[0] * sx, a[1], a[2]), (b[0] * sx, b[1], b[2])
        body.prim(tube([a, b], 0.018, sides=6), metal, M())
        body.prim(helix(a, b, 0.036, 0.0115, 3), yellow, M())
    body.prim(tube([(0.36 * sx, 0.33, -0.72), (0.56 * sx, 0.34, -0.72)], 0.035, sides=10), metal, M())
    body.prim(tube([(0.30 * sx, 0.20, -1.1), (0.54 * sx, 0.22, -0.80)], 0.02, sides=6), metal, M())

# ---------------------------------------------------------------- 方向盤（駕駛握著，跟車身一起）
SW = M((0, 0.735, 0.30), rot=(-0.62, 0, 0))  # 盤面朝駕駛
N = 20
body.prim(tube([(0, 0.60, 0.44), (0, 0.735, 0.31)], 0.022, sides=8), black, M())
v, f = [], []
for i in range(N):
    a = 2 * math.pi * i / N
    for k in range(7):
        b = 2 * math.pi * k / 7
        rr = 0.165 + 0.021 * math.cos(b)
        v.append((rr * math.cos(a), rr * math.sin(a) * 0.92, 0.021 * math.sin(b)))
        f.append((i * 7 + k, (i + 1) % N * 7 + k, (i + 1) % N * 7 + (k + 1) % 7, i * 7 + (k + 1) % 7))
body.prim((v, f, True), black, SW)
body.prim(box(0.30, 0.036, 0.014), metal, SW, bevel=(0.005, 1))
body.prim(lathe([(-0.02, 0.045), (0.016, 0.045), (0.024, 0.034)], 14), yellow, SW @ M(rot=(-HALF_PI, 0, 0)))

# ================================================================ 駕駛：Komugi
print('[kart] 駕駛')
DRIVER = (0, 0.42, -0.36)
H = np.array([0, 1.315, -0.33])  # 頭的中心
drv = Model('Driver', DRIVER)
EAR = H + [0.205, 0.235, -0.03]
EAR_R = rot(-0.1, 0.22, -0.26)


def ear_hollow(p):
    q = (p - EAR) @ EAR_R
    return ellipsoid(q, (0.0, 0.085, 0.088), (0.068, 0.125, 0.062))


def head(p):
    p = mirror(p)
    q = p - H
    d = ellipsoid(q, (0, 0.01, 0), (0.365, 0.325, 0.325))
    d = smin(d, ellipsoid(q, (0.195, -0.125, 0.075), (0.19, 0.165, 0.205)), 0.10)       # 臉頰
    d = smin(d, capsule(q, (0.27, -0.15, -0.02), (0.395, -0.215, -0.055), 0.085, 0.022), 0.05)  # 頰毛
    d = smin(d, capsule(q, (0.25, -0.215, -0.04), (0.335, -0.29, -0.06), 0.06, 0.016), 0.04)
    d = smin(d, ellipsoid(q, (0, -0.105, 0.335), (0.135, 0.098, 0.135)), 0.07)          # 口鼻
    e = (p - EAR) @ EAR_R
    e = e * [1, 1, 1.75]
    ear = capsule(e, (0, -0.02, 0), (0, 0.215, 0), 0.128, 0.022) * 0.7
    ear = smax(ear, -ear_hollow(p), 0.025)
    return smin(d, ear, 0.05)


def zig(q, n):
    """毛的鋸齒邊：沿水平角度的三角波。"""
    a = np.arctan2(q[:, 0], q[:, 2]) / math.pi * n
    return np.abs((a % 1) * 2 - 1) * 2 - 1


def f_cream(p):
    q = mirror(p) - H
    x, y, z = q.T
    back = np.clip((0.1 - z) / 0.2, 0, 1)
    lim = curve(z, [(-0.33, -0.165), (-0.1, -0.14), (0.1, -0.055), (0.22, -0.02), (0.3, -0.05), (0.42, -0.03)])
    d = y - lim - zig(q, 9) * 0.035 * back
    return d


def f_dark(p):
    """後腦杓的深色毛：頭頂往後頸收成 V 字，耳朵背面也是深色。"""
    q = mirror(p) - H
    x, y, z = q.T
    cap = -0.07 + np.minimum(x * 1.5, 0.10 + np.abs(x - 0.13) * 1.3) - y  # 中間長、兩旁短的三個尖
    cap = np.maximum(cap, z - 0.05 + x * 0.3 - 0.0)
    e = (mirror(p) - EAR) @ EAR_R
    ear = np.maximum(e[:, 2] + 0.012, 0.075 - e[:, 1])
    return np.minimum(np.maximum(cap, 0.0 + y - 0.36), ear)


drv.surface(sculpt(head, H - [0.5, 0.42, 0.42], H + [0.5, 0.56, 0.54], 0.0145, 1500, {
    'cream': f_cream, 'dark': f_dark, 'ear': lambda p: ear_hollow(mirror(p)) - 0.004}, detail={'cream': 0.05, 'dark': 0.06, 'ear': 0.05}), [
    (ear_in, lambda i: i['ear']), (cream, lambda i: i['cream']), (fur_dark, lambda i: i['dark']), (fur, None)])


def on_face(x, y):
    return surface_at(head, H[0] + x, H[1] + y, H[2] + 0.56)


def stuck(prim, m, x, y, lift, scale, tilt=0.0):
    """貼在臉上的零件：原件的 +Z 對到臉的法線。"""
    pos, n = on_face(x, y)
    R = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4()
    drv.prim(prim, m, Matrix.Translation(Vector(pos + n * lift)) @ R @ Matrix.Rotation(tilt, 4, 'Z') @ M(scale=scale))


for sx in (-1, 1):
    stuck(sphere(1, 18, 9), nose_m, 0.152 * sx, 0.035, -0.006, (0.060, 0.080, 0.024), 0.08 * sx)       # 大眼睛
    stuck(sphere(1, 8, 5), eye_hi, 0.152 * sx + 0.016, 0.066, 0.0125, (0.021, 0.025, 0.007))          # 高光
    stuck(sphere(1, 6, 4), eye_hi, 0.152 * sx - 0.020, 0.004, 0.0125, (0.010, 0.011, 0.005))
    stuck(sphere(1, 12, 5), cream, 0.128 * sx, 0.168, -0.004, (0.050, 0.030, 0.012), -0.3 * sx)          # 白眉
    stuck(sphere(1, 10, 5), ear_in, 0.262 * sx, -0.085, -0.002, (0.042, 0.026, 0.006))                 # 腮紅
    # 嘴：從鼻子下面往兩邊彎的線
    pts = [on_face(px * sx, py) for px, py in ((0.0, -0.10), (0.003, -0.128), (0.012, -0.146), (0.028, -0.156), (0.047, -0.156), (0.065, -0.147), (0.078, -0.130))]
    drv.prim(tube([a + n * 0.001 for a, n in pts], 0.0065, sides=4), nose_m, M())
stuck(sphere(1, 14, 8), nose_m, 0, -0.062, 0.006, (0.047, 0.032, 0.024))                                # 鼻頭


def torso(p):
    p = mirror(p)
    x, y, z = p.T
    d = ellipsoid(p, (0, 0.70, -0.33), (0.225, 0.31, 0.19))
    d = smin(d, capsule(p, (0.0, 0.89, -0.35), (0.165, 0.875, -0.33), 0.10, 0.09), 0.06)
    arm = smin(capsule(p, (0.185, 0.875, -0.32), (0.325, 0.715, -0.09), 0.09, 0.078),
               capsule(p, (0.325, 0.715, -0.09), (0.215, 0.745, 0.13), 0.078, 0.07), 0.03)
    d = smin(d, arm, 0.045)
    d = smin(d, ring(p, (0.215, 0.747, 0.135), 0.05, 0.026, rot(HALF_PI, 0, 0) @ rot(0, 0, 0.45)), 0.012)   # 袖口
    # 帽兜：圍著脖子一圈，後面垂下一包
    d = smin(d, ring(p, (0, 0.985, -0.35), 0.165, 0.062, rot(0.16, 0, 0)), 0.025)
    hood = ellipsoid(p, (0, 0.955, -0.525), (0.19, 0.115, 0.105), rot(0.35, 0, 0))
    return smin(d, hood, 0.04)


drv.surface(sculpt(torso, (-0.48, 0.36, -0.7), (0.48, 1.12, 0.26), 0.0155, 1100), hoodie)


def paw(p):
    p = mirror(p)
    d = ellipsoid(p, (0.172, 0.752, 0.245), (0.066, 0.075, 0.088), rot(-0.3, 0.3, 0))
    d = smin(d, capsule(p, (0.135, 0.79, 0.235), (0.105, 0.80, 0.285), 0.032, 0.026), 0.02)
    return d


drv.surface(sculpt(paw, (-0.3, 0.62, 0.1), (0.3, 0.9, 0.4), 0.0125, 400), cream)
for sx in (-1, 1):  # 帽繩
    drv.prim(tube([(0.055 * sx, 0.955, -0.165), (0.062 * sx, 0.90, -0.128), (0.06 * sx, 0.82, -0.125)], 0.009, sides=5), cream, M())

# ---------------------------------------------------------------- 耳機
for sx in (-1, 1):
    cup = M(tuple(H + [0.335 * sx, 0.0, -0.03])) @ M(rot=(0, 0, -HALF_PI * sx))
    drv.prim(lathe([(-0.02, 0.10), (0.012, 0.128), (0.04, 0.13), (0.052, 0.118)], 18), phone, cup)       # 耳墊
    drv.prim(lathe([(0.045, 0.116), (0.055, 0.124), (0.07, 0.124), (0.08, 0.114)], 18), phone2, cup)      # 亮色環
    drv.prim(lathe([(0.07, 0.112), (0.095, 0.10), (0.106, 0.078), (0.1, 0.066)], 18), phone, cup)        # 外殼
    drv.prim(lathe([(0.095, 0.066), (0.108, 0.058), (0.112, 0.03)], 14), phone2, cup)
band = []
for i in range(19):
    a = math.pi * i / 18
    band.append(tuple(H + [0.392 * math.cos(a), 0.02 + 0.375 * math.sin(a), -0.03 - 0.115 * math.sin(a)]))
drv.prim(tube(band, 0.017, 0.040, 8, up=(0, 0.25, 1)), phone, M())
drv.prim(tube([tuple(Vector(b) + (Vector(b) - Vector(H)).normalized() * 0.012) for b in band[5:14]], 0.012, 0.022, 6, up=(0, 0.25, 1)), phone2, M())

# ================================================================ 輪子（原點在輪心）：寬胎、人字胎紋、五爪鋁圈
print('[kart] 輪子')
wheels = {}
for name, (x, y, z, r, w) in WHEELS.items():
    wm = Model('Wheel_' + name, (x, y, z))
    side = 1 if x > 0 else -1
    T = M((x, y, z)) @ M(rot=(0, 0, -HALF_PI * side))  # 局部 +Y＝朝外
    hw, rb, ri = w / 2, r - 0.02, r * 0.63
    prof = [(-hw * 0.80, ri), (-hw * 0.99, r * 0.76), (-hw * 0.94, r * 0.87), (-hw * 0.72, rb * 0.985), (0, rb),
            (hw * 0.72, rb * 0.985), (hw * 0.94, r * 0.87), (hw * 0.99, r * 0.76), (hw * 0.86, ri)]
    wm.prim(lathe(prof, 24, close=True), tire_m, T)
    lugs = 13
    for i in range(lugs):
        for s in (-1, 1):
            pitch = 2 * math.pi / lugs
            a0 = (i + (0.5 if s > 0 else 0)) * pitch
            # 每塊胎紋：從胎面中線斜著包到胎肩
            top, bot = [], []
            for u, rr, sh in ((0.05, r, 0.0), (0.66, r * 0.992, 0.42), (0.97, r * 0.895, 0.62)):
                for e in (-1, 1):
                    a = a0 + pitch * (sh + e * 0.31)
                    top.append((rr * math.cos(a), s * hw * u, rr * math.sin(a)))
                    a = a0 + pitch * (sh + e * 0.37)
                    q = rr - 0.03
                    bot.append((q * math.cos(a), s * hw * u * (1.0 if u < 0.9 else 0.95), q * math.sin(a)))
            loop = [0, 2, 4, 5, 3, 1]
            f = [(0, 1, 3, 2), (2, 3, 5, 4)] + [(loop[k], loop[(k + 1) % 6], 6 + loop[(k + 1) % 6], 6 + loop[k]) for k in range(6)]
            wm.prim((top + bot, f, True), tire_m, T)
    # 鋁圈：深盤、五爪、中心蓋
    wm.prim(lathe([(-hw * 0.7, ri * 1.0), (hw * 0.3, ri * 0.92)], 20), tire_m, T)
    wm.prim(lathe([(hw * 0.3, ri * 0.92), (hw * 0.80, ri * 0.93), (hw * 0.93, ri * 0.98), (hw * 0.93, ri * 1.04), (hw * 0.8, ri * 1.06)], 26, caps=False), metal, T)
    out = []
    for i in range(40):
        a = 2 * math.pi * i / 40
        rr = ri * (0.40 + 0.52 / (1 + math.exp(-7 * (math.cos(5 * a) - 0.15))))
        out.append((rr * math.cos(a), rr * math.sin(a)))
    wm.prim(extrude(out, 0.035, 0.009), yellow, T @ M((0, hw * 0.70, 0), rot=(-HALF_PI, 0, 0)), angle=30)
    wm.prim(lathe([(hw * 0.7, ri * 0.3), (hw * 0.70 + 0.045, ri * 0.27), (hw * 0.70 + 0.053, ri * 0.2)], 12), metal, T)
    wheels[name] = wm

empty('Exhaust_L', EXHAUST)
empty('Exhaust_R', (-EXHAUST[0], EXHAUST[1], EXHAUST[2]))

# ================================================================ 烘 AO、輸出
print('[kart] 烘 AO')
RAYS = 14 if 'fast' in argv else 48  # 試做時加 fast：少打光線、快一點
static = [body, drv]
for m, ao in zip(static, bake_ao(static, static + list(wheels.values()), rays=RAYS)):
    m.build(*ao)
for side in 'LR':
    # 輪子會轉，陰影不能帶方向：只算輪子自己的遮蔽，不含地面與車身
    for ax in 'FR':
        wm = wheels[ax + side]
        wm.build(bake_ao([wm], rays=RAYS, reach=0.2, ground=False)[0][0])

n = {m.name: m.count for m in static + list(wheels.values())}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
export_glb(OUT)
for m in static:
    c = np.bincount(m.arrays()[3])
    print('[kart]', m.name, {a.name: int(b) for a, b in zip(m.mats, c)}, '最大零件', max(len(t) for t in m.t))
print(f'[kart] wrote {OUT} ({os.path.getsize(OUT) // 1024} KB) 三角形 {sum(n.values())} {n}')
