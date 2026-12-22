"""Blender 腳本共用：用距離場（SDF）雕一體成形的曲面，再烘 AO 到頂點色。座標一律是遊戲座標（Y 朝上）。

流程（sculpt()）：距離場 → 等值面網格 → 減面 → 貼回曲面 → 沿「分色場」的 0 線把三角形切開（分色邊緣與分件縫
是乾淨的線，不是鋸齒）→ 法線直接取距離場的梯度（減面後反光仍然平順）。
Model 收集各零件的三角形，bake_ao() 對全部零件打光線算遮蔽，寫進頂點色 COLOR_0（three.js 會乘在材質顏色上）。
只用 Blender 內建的 numpy，不需要另外裝套件。
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from common import B, add_bevel

# ---------------------------------------------------------------- 距離場原件：p 是 (N, 3)，回傳 (N,)，負的在裡面


def smin(a, b, k):
    """平滑聯集：k 是融接的寬度。"""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    """平滑交集；smax(a, -b, k) 是平滑挖掉 b。"""
    return -smin(-a, -b, k)


def rot(rx=0.0, ry=0.0, rz=0.0):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return X @ Y @ Z


def _loc(p, c, R):
    q = p - np.asarray(c, float)
    return q if R is None else q @ R


def ellipsoid(p, c, r, R=None):
    q = _loc(p, c, R)
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def rbox(p, c, half, r, R=None):
    """圓角方塊；half 是含圓角的半邊長。"""
    q = np.abs(_loc(p, c, R)) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(axis=1), 0) - r


def capsule(p, a, b, ra, rb=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip((p - a) @ ab / (ab @ ab), 0, 1)
    rr = ra if rb is None else ra + (rb - ra) * t
    return np.linalg.norm(p - a - t[:, None] * ab, axis=1) - rr


def cyl_x(p, y, z, r):
    """軸朝 X 的無限長圓柱（輪拱）。"""
    return np.hypot(p[:, 1] - y, p[:, 2] - z) - r


def ring(p, c, R0, r, R=None):
    """圓環，軸朝局部 Y。"""
    q = _loc(p, c, R)
    return np.hypot(np.hypot(q[:, 0], q[:, 2]) - R0, q[:, 1]) - r


def curve(x, pts):
    """通過控制點 [(x, y), …] 的平滑曲線（單調三次，不會在控制點之間鼓出去）；範圍外維持端點值。"""
    X = np.array([a for a, _ in pts], float)
    Y = np.array([b for _, b in pts], float)
    h = np.diff(X)
    s = np.diff(Y) / h
    m = np.zeros_like(X)
    m[0], m[-1] = s[0], s[-1]
    for i in range(1, len(X) - 1):
        m[i] = 0 if s[i - 1] * s[i] <= 0 else 2 * s[i - 1] * s[i] / (s[i - 1] + s[i])
    x = np.clip(x, X[0], X[-1])
    i = np.clip(np.searchsorted(X, x, side='right') - 1, 0, len(h) - 1)
    t = (x - X[i]) / h[i]
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * Y[i] + (t3 - 2 * t2 + t) * h[i] * m[i]
            + (3 * t2 - 2 * t3) * Y[i + 1] + (t3 - t2) * h[i] * m[i + 1])


# ---------------------------------------------------------------- 距離場 → 網格

def _grad(f, p, e=1.5e-3):
    g = np.empty_like(p)
    for k in range(3):
        d = np.zeros(3)
        d[k] = e
        g[:, k] = (f(p + d) - f(p - d)) / (2 * e)
    return g


def _project(f, p, steps=3, limit=0.02):
    """沿梯度把點移到曲面上。"""
    for _ in range(steps):
        g = _grad(f, p)
        mv = g * (f(p) / np.maximum((g * g).sum(axis=1), 0.05))[:, None]
        n = np.linalg.norm(mv, axis=1)
        p = p - mv * np.minimum(1, limit / np.maximum(n, 1e-9))[:, None]
    return p


def _surface_nets(f, lo, hi, h):
    """等值面：每個跨過曲面的格子一個點，跨過曲面的格線一個四邊形。"""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = np.ceil((hi - lo) / h).astype(int) + 1
    ax = [lo[k] + np.arange(n[k]) * h for k in range(3)]
    D = np.empty(n)
    yz = np.stack(np.meshgrid(ax[1], ax[2], indexing='ij'), -1).reshape(-1, 2)
    for i0 in range(0, n[0], 16):  # 分段算，記憶體不會爆
        xs = ax[0][i0:i0 + 16]
        p = np.column_stack([np.repeat(xs, len(yz)), np.tile(yz, (len(xs), 1))])
        D[i0:i0 + 16] = f(p).reshape(len(xs), n[1], n[2])
    S = D < 0
    acc = np.zeros((*(n - 1), 3))
    cnt = np.zeros(n - 1)
    edges = []
    for a in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[a], sl1[a] = slice(0, -1), slice(1, None)
        cross = np.argwhere(S[tuple(sl0)] != S[tuple(sl1)])
        e1 = cross.copy()
        e1[:, a] += 1
        d0, d1 = D[tuple(cross.T)], D[tuple(e1.T)]
        pt = cross.astype(float)
        pt[:, a] += d0 / (d0 - d1)
        b, c = (a + 1) % 3, (a + 2) % 3
        ok = (cross[:, b] > 0) & (cross[:, c] > 0) & (cross[:, b] < n[b] - 1) & (cross[:, c] < n[c] - 1)
        cross, pt, d0 = cross[ok], pt[ok], d0[ok]
        quad = []
        for db, dc in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            cell = cross.copy()
            cell[:, b] += db
            cell[:, c] += dc
            np.add.at(acc, tuple(cell.T), pt)
            np.add.at(cnt, tuple(cell.T), 1)
            quad.append(np.ravel_multi_index(tuple(cell.T), tuple(n - 1)))
        q = np.stack(quad, 1)
        q[d0 >= 0] = q[d0 >= 0][:, ::-1]
        edges.append(q)
    quads = np.concatenate(edges)
    used, inv = np.unique(quads, return_inverse=True)
    v = acc.reshape(-1, 3)[used] / cnt.reshape(-1)[used][:, None] * h + lo
    return v, inv.reshape(-1, 4)


def _decimate(v, quads, target, sym):
    me = bpy.data.meshes.new('tmp')
    me.from_pydata([B(p) for p in v.tolist()], [], quads.tolist())
    ob = bpy.data.objects.new('tmp', me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new('d', 'DECIMATE')
    m.ratio = min(1.0, target / (len(quads) * 2))
    m.use_collapse_triangulate = True
    m.use_symmetry = sym
    m.symmetry_axis = 'X'
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = ev.to_mesh()
    out.calc_loop_triangles()
    co = np.empty(len(out.vertices) * 3)
    out.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    tri = np.empty(len(out.loop_triangles) * 3, int)
    out.loop_triangles.foreach_get('vertices', tri)
    ev.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return np.column_stack([co[:, 0], co[:, 2], -co[:, 1]]), tri.reshape(-1, 3)


def _split(tris, mid):
    """mid：{(小, 大): 新點編號}。把這些邊切開，鄰居一起切，不會有裂縫。"""
    out = []
    for a, b, c in tris.tolist():
        ab = mid.get((a, b) if a < b else (b, a))
        bc = mid.get((b, c) if b < c else (c, b))
        ca = mid.get((c, a) if c < a else (a, c))
        k = (ab is not None) + (bc is not None) + (ca is not None)
        if k == 0:
            out.append((a, b, c))
        elif k == 3:
            out += [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        else:
            # 轉到固定的樣子：k=1 切的是 ab；k=2 沒切的是 ca
            while (k == 1 and ab is None) or (k == 2 and ca is not None):
                a, b, c, ab, bc, ca = b, c, a, bc, ca, ab
            if k == 1:
                out += [(a, ab, c), (ab, b, c)]
            else:
                out += [(ab, b, bc), (a, ab, bc), (a, bc, c)]
    return np.array(out, int)


def _edges(tris):
    e = np.sort(np.concatenate([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]]), axis=1)
    return np.unique(e, axis=0)


def sculpt(f, lo, hi, h, target, fields=None, detail=0.03, sym=True):
    """雕一個曲面。fields：{名稱: 分色場函式}，負的一側算「在裡面」。
    回傳 (頂點, 法線, 三角形, {名稱: 每個三角形在不在裡面})。detail：分色線附近的三角形邊長上限（一個數字，或 {名稱: 數字}）。
    inside['中心'] 是每個三角形的中心點，條件要限定範圍時用。"""
    v, q = _surface_nets(f, lo, hi, h)
    v = _project(f, v, 2)
    v, t = _decimate(v, q, target, sym)
    v = _project(f, v)
    fields = fields or {}
    # 分色線附近先切細，線才會圓順
    for _ in range(3):
        e = _edges(t)
        ln = np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1)
        need = np.zeros(len(e), bool)
        for name, fn in fields.items():
            d = fn(v)
            need |= (d[e[:, 0]] * d[e[:, 1]] < 0) & (ln > (detail[name] if isinstance(detail, dict) else detail))
        e = e[need]
        if not len(e):
            break
        new = _project(f, (v[e[:, 0]] + v[e[:, 1]]) / 2, 2)
        t = _split(t, {(a, b): len(v) + i for i, (a, b) in enumerate(e.tolist())})
        v = np.concatenate([v, new])
    zero = {k: np.zeros(len(v), bool) for k in fields}
    for name, fn in fields.items():
        d = fn(v)
        d[zero[name]] = 0
        e = _edges(t)
        c = d[e[:, 0]] * d[e[:, 1]] < 0
        # 離線很近的點直接吸到線上，不要切出碎片
        ee = e[c]
        w = d[ee[:, 0]] / (d[ee[:, 0]] - d[ee[:, 1]])
        busy = np.zeros(len(v), bool)
        for z in zero.values():
            busy |= z
        for end, near, wt in ((0, w < 0.2, w), (1, w > 0.8, 1 - w)):
            for i in np.flatnonzero(near):
                a, b = ee[i][end], ee[i][1 - end]
                if not busy[a] and not zero[name][a]:
                    v[a] = v[a] + (v[b] - v[a]) * wt[i]
                    zero[name][a] = True
        d = fn(v)
        d[zero[name]] = 0
        e = e[d[e[:, 0]] * d[e[:, 1]] < 0]
        if len(e):
            a, b = v[e[:, 0]].copy(), v[e[:, 1]].copy()
            da = d[e[:, 0]]
            for _ in range(12):  # 二分找交點
                m = (a + b) / 2
                same = fn(m) * da > 0
                a[same], b[~same] = m[same], m[~same]
            new = _project(f, (a + b) / 2, 1)
            for k in zero:
                zero[k] = np.concatenate([zero[k], np.ones(len(e), bool) if k == name else zero[k][e[:, 0]] & zero[k][e[:, 1]]])
            t = _split(t, {(p, r): len(v) + i for i, (p, r) in enumerate(e.tolist())})
            v = np.concatenate([v, new])
    v = _project(f, v, 1)
    area = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    t = t[area > 1e-9]
    inside = {'中心': v[t].mean(axis=1)}
    for name, fn in fields.items():
        d = fn(v)
        d[zero[name]] = 0
        inside[name] = d[t].sum(axis=1) < 0
    g = _grad(f, v, 2.5e-3)
    return v, g / np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None], t, inside


# ---------------------------------------------------------------- 模型：收集零件 → 烘 AO → Blender 物件

class Model:
    """一個 glTF 物件。origin 是物件原點；加進來的零件一律用整台車的座標。每個材質一個 primitive。"""

    def __init__(self, name, origin=(0, 0, 0)):
        self.name, self.origin = name, np.asarray(origin, float)
        self.v, self.t, self.cn, self.tm, self.mats = [], [], [], [], []
        self.n = 0

    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def raw(self, v, t, corner_n, tm):
        self.v.append(np.asarray(v, float))
        self.t.append(np.asarray(t, int) + self.n)
        self.cn.append(np.asarray(corner_n, float))
        self.tm.append(np.asarray(tm, int))
        self.n += len(v)

    def surface(self, res, mats):
        """sculpt() 的結果。mats：材質，或 [(材質, 條件函式 (inside) → 布林陣列), …, (材質, None)]，前面的優先。"""
        v, n, t, inside = res
        if not isinstance(mats, list):
            mats = [(mats, None)]
        tm = np.full(len(t), -1)
        for m, cond in mats:
            sel = (tm < 0) if cond is None else (tm < 0) & cond(inside)
            if sel.any():
                tm[sel] = self._mi(m)
        self.raw(v, t, n[t], tm)

    def prim(self, prim, m, mtx, bevel=None, angle=40):
        """common.py 的原件（或 lathe()、tube()）；bevel=(寬度, 段數) 導圓角。"""
        verts, faces, _ = prim
        me = bpy.data.meshes.new('tmp')
        flip = mtx.to_3x3().determinant() < 0
        me.from_pydata([B(mtx @ Vector(p)) for p in verts], [], [tuple(reversed(f)) if flip else f for f in faces])
        me.validate()
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new('tmp', me)
        bpy.context.scene.collection.objects.link(ob)
        me.shade_smooth_by_angle(angle=math.radians(angle)) if hasattr(me, 'shade_smooth_by_angle') else None
        if bevel:
            add_bevel(ob, *bevel)
        else:
            for e in _sharp_edges(me, angle):
                me.edges[e].use_edge_sharp = True
            for p in me.polygons:
                p.use_smooth = True
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        out = ev.to_mesh()
        out.calc_loop_triangles()
        v = np.array([(c.co.x, c.co.z, -c.co.y) for c in out.vertices])
        t = np.array([tuple(lt.vertices) for lt in out.loop_triangles])
        cn = np.array([[(n[0], n[2], -n[1]) for n in lt.split_normals] for lt in out.loop_triangles])
        ev.to_mesh_clear()
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        self.raw(v, t, cn, np.full(len(t), self._mi(m)))

    def arrays(self):
        return np.concatenate(self.v), np.concatenate(self.t), np.concatenate(self.cn), np.concatenate(self.tm)

    def build(self, ao, seen=None):
        """seen：每個頂點看不看得到外面（bake_ao 給的）；三個角都被埋住的三角形丟掉。"""
        v, t, cn, tm = self.arrays()
        if seen is not None:
            keep = seen[t].any(axis=1)
            used, inv = np.unique(t[keep], return_inverse=True)
            v, ao, t, cn, tm = v[used], ao[used], inv.reshape(-1, 3), cn[keep], tm[keep]
        self.count = len(t)
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([B(p) for p in (v - self.origin).tolist()], [], t.tolist())
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', tm)
        me.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
        attr = me.color_attributes.new('Col', 'BYTE_COLOR', 'POINT')
        attr.data.foreach_set('color', np.column_stack([ao, ao, ao, np.ones(len(ao))]).ravel())
        me.color_attributes.active_color = attr
        n = cn.reshape(-1, 3)
        me.normals_split_custom_set(np.column_stack([n[:, 0], -n[:, 2], n[:, 1]]).tolist())
        me.update()
        assert len(me.polygons) == len(t)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = B(self.origin.tolist())
        return ob


def _sharp_edges(me, angle):
    fs = {}
    for p in me.polygons:
        for k in p.edge_keys:
            fs.setdefault(k, []).append(p.normal)
    lim = math.radians(angle)
    return [e.index for e in me.edges
            if len(fs.get(e.key, [])) == 2 and fs[e.key][0].length > 0 and fs[e.key][1].length > 0
            and fs[e.key][0].angle(fs[e.key][1]) > lim]


def bake_ao(models, occluders=None, rays=48, reach=0.5, floor=0.25, power=1.5, ground=True):
    """每個頂點往外打 rays 條光線，被擋得越近、越多就越暗。occluders：會擋光的模型（預設＝models 自己）。
    ground：把地面（y=0）也算進去，車底與輪胎下緣會自然變暗；會轉的輪子要關掉。回傳每個模型的 (AO 陣列（floor～1）, 看不看得到外面)。"""
    vs, ts, off = [], [], 0
    for m in occluders or models:
        v, t, _, _ = m.arrays()
        vs.append(v)
        ts.append(t + off)
        off += len(v)
    tree = BVHTree.FromPolygons(np.concatenate(vs).tolist(), np.concatenate(ts).tolist(), all_triangles=True)
    # 半球上均勻的方向（黃金角螺旋，餘弦加權），每次結果都一樣
    k = np.arange(rays) + 0.5
    r, a = np.sqrt(k / rays), k * math.pi * (3 - math.sqrt(5))
    hemi = np.column_stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)])
    out = []
    for m in models:
        v, t, cn, _ = m.arrays()
        n = np.zeros_like(v)
        np.add.at(n, t.ravel(), cn.reshape(-1, 3))
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        up = np.where(np.abs(n[:, [1]]) < 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
        tx = np.cross(up, n)
        tx /= np.linalg.norm(tx, axis=1)[:, None]
        ty = np.cross(n, tx)
        ao, seen = np.empty(len(v)), np.zeros(len(v), bool)
        for i in range(len(v)):
            o = v[i] + n[i] * 0.005
            dirs = hemi @ np.stack([tx[i], ty[i], n[i]])
            ov, hit = Vector(o), 0.0
            for d in dirs.tolist():
                dist = tree.ray_cast(ov, d, reach)[3]
                if dist is None or dist > 0.2:
                    seen[i] = True
                if ground and d[1] < -1e-3:
                    g = -o[1] / d[1]
                    if dist is None or g < dist:
                        dist = g if g < reach else dist
                if dist is not None:
                    hit += 1 - (dist / reach) ** 1.5
            ao[i] = 1 - hit / rays
        out.append((floor + (1 - floor) * np.clip(ao, 0, 1) ** power, seen))
    return out
