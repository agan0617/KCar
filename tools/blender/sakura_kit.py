"""櫻花古都的場景物件（樣稿標準：圓潤蓬鬆的樹、有細節的木造建築、連續的路邊佈置）。build_props.py 的 sakura 主題用。

做法：
  - 樹冠、花叢：許多圓球的距離場融成一體（sculpt.py）再減面，法線取自距離場所以平滑；明暗（凹處、下緣暗，頂端亮）
    烘進頂點色，紋路用同一張灰階花瓣貼圖，外緣插一些花瓣小卡讓輪廓蓬鬆
  - 建築、燈籠、看台：common.Builder 拼原件，finish() 把每個材質的顏色乘上打光線算的遮蔽寫進頂點色，
    全部併成一個材質 P_JpPaint（draw call 少）；貼圖面（瓦、招牌、旗）另外一個材質
  - 貼圖在 assets_src/tex/sakura_*.png，由 tools/art/make_sakura_tex.py 畫
座標一律是遊戲座標（Y 朝上、正面朝 +Z）。
"""
import math
import os
import random

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import sculpt as SC
from common import B, Builder, M, box, cone, cylinder, hexc, sphere, torus, _lin

TEX = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'assets_src', 'tex'))
# sakura_signs.png（1024×512）的格子：左上角起算的像素 (x, y, 寬, 高)
SIGN = {**{f'nobori{i}': (i * 128 + 1, 1, 126, 382) for i in range(4)},
        **{f'noren{i}': (i * 128 + 1, 385, 126, 126) for i in range(4)},
        'gate': (513, 1, 510, 126), 'curtain': (513, 130, 510, 60),
        **{f'board{i}': (513 + (i % 2) * 256, 193 + (i // 2) * 96, 254, 94) for i in range(4)},
        'chochin': (513, 385, 254, 126), 'crest': (769, 385, 254, 126)}


PREFIX = 'sakura'  # 貼圖檔名的開頭；別的主題用 use() 換


def use(theme, **colors):
    """別的賽道共用這裡的看台、旗、燈籠串、護牆：貼圖改讀 assets_src/tex/<theme>_*.png（沒有的沿用 sakura_），
    colors 換配色（VERM 柱子、GOLD 點綴、DARK 深色）。"""
    globals().update(PREFIX=theme, **colors)


def tex_file(tex):
    p = os.path.join(TEX, f'{PREFIX}_{tex}.png')
    return p if os.path.exists(p) else os.path.join(TEX, f'sakura_{tex}.png')


def lin(c):
    return np.array([_lin(v) for v in hexc(c)])


def ramp(cols, t):
    """顏色漸層（線性空間）：cols 由暗到亮，t 0～1。"""
    C = np.array([lin(c) for c in cols])
    x = np.clip(np.asarray(t, float), 0, 1) * (len(C) - 1)
    i = np.minimum(x.astype(int), len(C) - 2)
    f = (x - i)[:, None]
    return C[i] * (1 - f) + C[i + 1] * f


# ================================================================ 材質

def _mat(name, tex=None, rough=0.8, alpha=None, emit=0.0, vcol=True):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt, p = m.node_tree, m.node_tree.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    col = None
    if tex:
        t = nt.nodes.new('ShaderNodeTexImage')
        t.image = bpy.data.images.load(tex_file(tex), check_existing=True)
        col = t.outputs['Color']
        if emit:
            nt.links.new(col, p.inputs['Emission Color'])
            p.inputs['Emission Strength'].default_value = emit
    if vcol:
        ca = nt.nodes.new('ShaderNodeVertexColor')
        if col is None:
            col = ca.outputs['Color']
        else:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0
            nt.links.new(col, mx.inputs[6])
            nt.links.new(ca.outputs['Color'], mx.inputs[7])
            col = mx.outputs[2]
    if col is not None:
        nt.links.new(col, p.inputs['Base Color'])
    if alpha == 'mask':  # 1 - (alpha < 0.5)：glTF 匯出器認得這個寫法，匯出成 alphaMode MASK
        lt = nt.nodes.new('ShaderNodeMath')
        lt.operation, lt.inputs[1].default_value = 'LESS_THAN', 0.5
        nt.links.new(t.outputs['Alpha'], lt.inputs[0])
        sub = nt.nodes.new('ShaderNodeMath')
        sub.operation, sub.inputs[0].default_value = 'SUBTRACT', 1.0
        nt.links.new(lt.outputs[0], sub.inputs[1])
        nt.links.new(sub.outputs[0], p.inputs['Alpha'])
    elif alpha == 'blend':
        nt.links.new(t.outputs['Alpha'], p.inputs['Alpha'])
        m.blend_method = 'BLEND'
    return m


def paint():
    return _mat('P_JpPaint')


def foliage():
    return _mat('P_JpFoliage', 'foliage', 0.9)


def leafcard():
    return _mat('P_JpFoliageCard', 'card', 0.9, alpha='mask')


def rooftile():
    return _mat('P_JpRoofTileTex', 'roof', 0.55)


def signs():
    return _mat('P_JpSigns', 'signs', 0.85)


def glow():
    return _mat('P_JpLanternPrint', 'signs', 0.6, emit=0.9)


# 建築用的「顏色材質」：只當標籤，finish() 會換成頂點色
_TAG = {}


def tag(color, kind='paint'):
    k = (color, kind)
    if k not in _TAG or _TAG[k].name not in bpy.data.materials:
        m = bpy.data.materials.new(f'TAG_{kind}_{color}')
        m['color'], m['kind'] = color, kind
        _TAG[k] = m
    return _TAG[k]


# ================================================================ 三角形收集器 → 一個 mesh（自訂法線、UV、頂點色）

class Soup:
    def __init__(self, name):
        self.name, self.n, self.mats = name, 0, []
        self.v, self.t, self.cn, self.uv, self.col, self.tm = [], [], [], [], [], []

    def add(self, v, t, cn, col, m, uv=None):
        """t：三角形（頂點編號）；cn、col、uv：每個三角形三個角的法線、線性色、UV。"""
        if not len(t):
            return
        if m not in self.mats:
            self.mats.append(m)
        self.v.append(np.asarray(v, float))
        self.t.append(np.asarray(t, int) + self.n)
        self.cn.append(np.asarray(cn, float))
        self.col.append(np.asarray(col, float))
        self.uv.append(np.zeros((len(t), 3, 2)) if uv is None else np.asarray(uv, float))
        self.tm.append(np.full(len(t), self.mats.index(m)))
        self.n += len(v)

    def build(self):
        v, t, cn, uv, col, tm = (np.concatenate(a) for a in (self.v, self.t, self.cn, self.uv, self.col, self.tm))
        # 同位置的點併成一個（法線、顏色、UV 存在角上，不受影響）：匯出器只合併同一個頂點的角
        used, inv = np.unique(np.round(v, 4), axis=0, return_inverse=True)
        v, t = used, inv.reshape(-1)[t]
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(np.column_stack([v[:, 0], -v[:, 2], v[:, 1]]).tolist(), [], t.tolist())
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', tm)
        me.polygons.foreach_set('use_smooth', np.ones(len(t), bool))
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
        at = me.color_attributes.new('Col', 'BYTE_COLOR', 'CORNER')
        c = np.clip(col.reshape(-1, 3), 0, 1)
        at.data.foreach_set('color', np.column_stack([c, np.ones(len(c))]).ravel())
        me.color_attributes.active_color = at
        n = cn.reshape(-1, 3)
        n = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        me.normals_split_custom_set(np.column_stack([n[:, 0], -n[:, 2], n[:, 1]]).tolist())
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob['src'] = '[]'
        return ob


# ================================================================ 樹冠、花叢

def dome(c, r, n, br, rnd, up=0.15):
    """一朵雲：中間一顆大的，外面照黃金角繞一圈圈小球。回傳 [(中心, 半徑)]。r＝(寬, 高, 深) 的半徑。"""
    out = [(np.array(c, float), np.array(r, float) * 0.78)]
    for i in range(n):
        y = 1 - (i + 0.5) / n * (1.0 + up)
        a = i * 2.39996 + rnd.uniform(-0.25, 0.25)
        q = math.sqrt(max(0.0, 1 - y * y))
        s = br * rnd.uniform(0.82, 1.2)
        out.append((np.array(c) + np.array([q * math.cos(a) * r[0], y * r[1], q * math.sin(a) * r[2]]) * 0.78, np.array([s, s * 0.9, s])))
    return out


def puff(sp, lobes, cols, target, rnd, cards=0, card=1.0, k=0.35, h=None, tex=2.4, floor=0.0, lift=0.55):
    """把 lobes 融成一體、上色、插花瓣卡。cols：由暗到亮。"""
    C = np.array([c for c, _ in lobes])
    R = np.array([r for _, r in lobes])

    def f(p):
        d = np.full(len(p), 1e3)
        for c, r in zip(C, R):
            d = SC.smin(d, SC.ellipsoid(p, c, r), k)
        return d
    lo, hi = (C - R).min(0) - 0.4, (C + R).max(0) + 0.4
    h = h or max(0.16, float((hi - lo).max()) / 34)
    v, n, t, _ = SC.sculpt(f, lo, hi, h, target, sym=False)
    y0, y1 = v[:, 1].min(), v[:, 1].max()

    def tone(p, nn):
        ao = np.zeros(len(p))
        for d, w in ((0.35, 0.4), (0.9, 0.6)):  # 往外走一段看離曲面多遠：凹處會短
            ao += w * np.clip(f(p + nn * d) / d, 0, 1)
        return 0.62 * ao ** 1.4 + 0.20 * (nn[:, 1] * 0.5 + 0.5) + 0.24 * (p[:, 1] - y0) / max(0.1, y1 - y0) - 0.04 + floor
    tn = tone(v, n)
    col = ramp(cols, tn)
    fn = np.abs(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    ax = fn.argmax(1)
    pl = np.array([[2, 1], [0, 2], [0, 1]])[ax]  # 依面的朝向挑投影軸
    uv = np.take_along_axis(v[t], pl[:, None, :].repeat(3, 1), 2) / tex
    n = n + [0, lift, 0]  # 法線往上偏一點：樹冠多吃天光、少吃地面反光，逆光也不會發灰
    n /= np.linalg.norm(n, axis=1)[:, None]
    sp.add(v, t, n[t], col[t], foliage(), uv)
    if cards:
        ar = np.linalg.norm(fn, axis=1) * (0.35 + np.clip(tn[t].mean(1), 0, 1))
        cum = np.cumsum(ar) / ar.sum()
        V, T, N, K, U = [], [], [], [], []
        for i in range(cards):
            j = int(np.searchsorted(cum, (i + rnd.random()) / cards))
            w = np.array([rnd.random() for _ in range(3)])
            w /= w.sum()
            c, nn = w @ v[t[j]], w @ n[t[j]]
            nn = nn / np.linalg.norm(nn)
            r3 = np.array([rnd.gauss(0, 1) for _ in range(3)])
            a = np.cross(nn, r3)
            a /= np.linalg.norm(a)
            b = np.cross(nn, a) * 0.72 + nn * 0.70  # 半立起來：從側面看得到花瓣伸出輪廓
            s = card * rnd.uniform(0.8, 1.25) / 2
            c = c + nn * s * 0.35
            q = len(V)
            V += [c - a * s - b * s, c + a * s - b * s, c + a * s + b * s, c - a * s + b * s]
            V += [p - nn * 0.012 for p in V[-4:]]
            T += [(q, q + 1, q + 2), (q, q + 2, q + 3), (q + 4, q + 6, q + 5), (q + 4, q + 7, q + 6)]  # 兩面都做：背面也用樹冠的法線，才不會變暗
            N += [[nn] * 3] * 4
            cc = np.minimum(w @ col[t[j]] * 1.12, 1)
            K += [[cc] * 3] * 4
            U += [[(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)], [(0, 0), (1, 1), (1, 0)], [(0, 0), (0, 1), (1, 1)]]
        sp.add(V, T, N, K, leafcard(), U)


def branch(sp, pts, radii, color, n=7, base_dark=True):
    """一根彎的枝幹（平滑法線，下暗上亮、近樹冠處再暗）。"""
    pts = [np.array(p, float) for p in pts]
    V, N, K = [], [], []
    c = lin(color)
    m = len(pts)
    for i, p in enumerate(pts):
        t = pts[min(i + 1, m - 1)] - pts[max(i - 1, 0)]
        t /= np.linalg.norm(t)
        a = np.cross(t, [0.3, 0.1, 1.0])
        a /= np.linalg.norm(a)
        b = np.cross(t, a)
        for j in range(n):
            th = 2 * math.pi * j / n
            d = a * math.cos(th) + b * math.sin(th)
            V.append(p + d * radii[i])
            N.append(d)
            K.append(c * ((0.55 if i == 0 and base_dark else 1.0) if i < m - 1 else 0.6))
    T = []
    for i in range(m - 1):
        for j in range(n):
            q, w = i * n + j, i * n + (j + 1) % n
            T += [(q, w, w + n), (q, w + n, q + n)]
    V, N, K, T = np.array(V), np.array(N), np.array(K), np.array(T)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    flip = (fn * N[T].mean(1)).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    sp.add(V, T, N[T], K[T], paint())


def tree(name, seed, clouds, trunk, cols, bark, target, cards=0, card=1.0, r=0.34, bumps=9, br=0.62, sides=7, k=0.35):
    """clouds：[(中心, (寬, 高, 深))]，每朵一根枝；trunk：樹幹的折線。"""
    rnd = random.Random(seed)
    sp = Soup(name)
    m = len(trunk)
    branch(sp, [np.array(trunk[0]) - [0, 0.15, 0]] + list(trunk), [r * 1.75] + [r * (1.15 - 0.55 * i / max(1, m - 1)) for i in range(m)], bark, sides)
    top = np.array(trunk[-1], float)
    lobes = []
    for i, (c, rr) in enumerate(clouds):
        c = np.array(c, float)
        s = np.array(trunk[-1 if i < 4 else max(1, m - 2)], float)
        mid = (s + c) / 2 + np.array([0, -0.18 * np.linalg.norm(c - s), 0])
        if np.linalg.norm(c - top) > 0.5:
            branch(sp, [s - (s - np.array(trunk[-2])) * 0.12, mid, c - [0, rr[1] * 0.3, 0]], [r * 0.55, r * 0.38, r * 0.22], bark, 5, False)
        big = max(rr)
        lobes += dome(c, rr, bumps, br * big, rnd)
    puff(sp, lobes, cols, target, rnd, cards, card, k)
    return sp.build()


SAKURA = ('#e0609a', '#ff92bf', '#ffbfd9', '#fff0f6')
MAPLE = ('#a8231c', '#d23a22', '#f4742c', '#ffb74a')
MAPLE2 = ('#a83a14', '#e8741f', '#ffa630', '#ffdc66')
PINE = ('#164a3c', '#26744a', '#4fa551', '#a5d465')
BARK, PBARK = '#6b4538', '#7a5540'


def sakura_trees():
    """名稱 → 物件。a/b/c 撒全圖；d 是有花瓣卡的大樹（起點到第一個彎、河中島用）；far 給遠處。"""
    S = {}
    ca = [((-2.3, 4.6, 0.5), (2.2, 1.55, 2.0)), ((2.2, 4.9, -0.4), (2.3, 1.6, 2.1)), ((0.1, 6.2, -0.2), (2.4, 1.6, 2.3)), ((0.4, 4.7, 2.2), (1.9, 1.3, 1.7)), ((-0.3, 4.8, -2.3), (1.9, 1.3, 1.7))]
    ta = [(0, 0, 0), (0.15, 1.3, 0.05), (0, 2.8, 0)]
    S['sakura_a'] = tree('sakura_a', 11, ca, ta, SAKURA, BARK, 640, 34, 1.15, bumps=7, br=0.42)
    cb = [((0.2, 8.4, 0), (2.0, 1.5, 2.0)), ((-1.8, 6.4, 0.6), (1.9, 1.35, 1.8)), ((1.7, 6.6, -0.5), (2.0, 1.4, 1.8)), ((0.3, 5.0, 1.8), (1.7, 1.1, 1.5)), ((-0.2, 5.4, -1.8), (1.7, 1.2, 1.5))]
    S['sakura_b'] = tree('sakura_b', 12, cb, [(0, 0, 0), (-0.1, 1.8, 0), (0.1, 3.6, 0), (0.1, 5.4, 0)], SAKURA, BARK, 640, 34, 1.1, bumps=7, br=0.42)
    cc = [((1.9, 4.3, 0.2), (2.0, 1.35, 1.8)), ((0.0, 5.0, 0.4), (1.7, 1.2, 1.6)), ((2.6, 3.2, -1.4), (1.3, 0.9, 1.2))]
    S['sakura_c'] = tree('sakura_c', 13, cc, [(0, 0, 0), (0.25, 1.1, 0), (0.9, 2.4, 0.1)], SAKURA, BARK, 480, 26, 1.0, r=0.26, bumps=8, br=0.44)
    cd = [((-3.6, 5.4, 0.8), (2.6, 1.7, 2.4)), ((3.5, 5.7, -0.4), (2.7, 1.8, 2.5)), ((-0.2, 8.0, -0.2), (3.0, 1.9, 2.8)), ((0.8, 5.6, 3.5), (2.4, 1.5, 2.1)), ((-0.6, 5.9, -3.5), (2.5, 1.6, 2.2)), ((-2.4, 7.0, -1.8), (2.0, 1.4, 1.9)), ((2.3, 7.3, 1.6), (2.1, 1.4, 1.9))]
    S['sakura_d'] = tree('sakura_d', 14, cd, [(0, 0, 0), (0.3, 1.2, 0.1), (0.1, 2.4, 0), (0.1, 3.6, 0)], SAKURA, BARK, 1700, 150, 1.15, r=0.55, bumps=11, br=0.36, sides=9, k=0.28)
    S['sakura_far'] = tree('sakura_far', 15, [((-1.4, 4.5, 0), (2.4, 1.7, 2.3)), ((1.5, 5.2, 0.2), (2.4, 1.8, 2.3))], [(0, 0, 0), (0, 3.2, 0)], SAKURA, BARK, 190, bumps=5, br=0.5, sides=5)
    return S


def maple_trees():
    S = {}
    S['maple_a'] = tree('maple_a', 21, [((-1.8, 4.2, 0.5), (1.9, 1.1, 1.8)), ((1.8, 4.5, -0.4), (2.0, 1.15, 1.8)), ((0, 5.8, 0), (1.9, 1.25, 1.8)), ((0.2, 4.2, 1.9), (1.6, 0.9, 1.4))],
                        [(0, 0, 0), (0.1, 1.2, 0), (0, 2.5, 0)], MAPLE, BARK, 560, 26, 1.0, r=0.28, bumps=7, br=0.42)
    S['maple_b'] = tree('maple_b', 22, [((0, 7.2, 0), (1.6, 1.5, 1.6)), ((-1.2, 5.4, 0.4), (1.7, 1.3, 1.6)), ((1.2, 5.3, -0.3), (1.8, 1.3, 1.6)), ((0, 4.0, 0.3), (2.0, 1.1, 1.9))],
                        [(0, 0, 0), (0, 1.5, 0), (0.1, 3.2, 0)], MAPLE2, BARK, 560, 26, 1.0, r=0.28, bumps=7, br=0.42)
    S['maple_c'] = tree('maple_c', 23, [((-1.5, 3.5, 0.2), (1.8, 1.1, 1.6)), ((0.6, 4.4, 0.1), (1.9, 1.2, 1.7)), ((1.9, 3.1, -0.6), (1.2, 0.8, 1.1))],
                        [(0, 0, 0), (-0.25, 1.0, 0), (-0.3, 2.1, 0.1)], ('#7c1530', '#bf2438', '#ee4f3c', '#ff9450'), BARK, 440, 22, 0.95, r=0.24, bumps=7, br=0.42)
    S['maple_far'] = tree('maple_far', 24, [((-1.0, 4.0, 0), (1.9, 1.4, 1.8)), ((1.1, 4.8, 0.1), (1.9, 1.5, 1.8))], [(0, 0, 0), (0, 3, 0)], MAPLE, BARK, 170, bumps=5, br=0.5, sides=5)
    return S


def pine_trees():
    """庭園松：彎的樹幹，一朵朵修剪成雲狀的針葉團。"""
    S = {}

    def pads(L):
        return [((x, y, z), (r, r * 0.5, r * 0.92)) for x, y, z, r in L]
    S['pine_jp_a'] = tree('pine_jp_a', 31, pads([(0.5, 7.6, 0.1, 1.7), (-1.9, 5.9, 0.6, 1.6), (2.4, 5.2, -0.3, 1.7), (-0.6, 4.3, -1.9, 1.5), (-1.6, 3.4, 1.6, 1.5)]),
                          [(0, 0, 0), (0.6, 1.8, 0.1), (0.1, 3.8, -0.1), (0.7, 5.6, 0), (0.5, 7.0, 0.1)], PINE, PBARK, 620, 0, r=0.36, bumps=8, br=0.36, k=0.22)
    S['pine_jp_b'] = tree('pine_jp_b', 32, pads([(1.6, 4.8, 0, 1.8), (3.0, 3.6, 0.5, 1.4), (-0.5, 3.9, 0.7, 1.5), (0.9, 3.3, -1.6, 1.3)]),
                          [(0, 0, 0), (-0.4, 1.1, 0), (0.3, 2.3, 0), (1.3, 3.5, 0)], PINE, PBARK, 520, 0, r=0.34, bumps=8, br=0.36, k=0.22)
    S['pine_jp_c'] = tree('pine_jp_c', 33, pads([(0, 9.3, 0, 1.3), (0.2, 7.6, 0.2, 1.8), (-0.3, 5.9, -0.1, 2.2), (0.2, 4.1, 0.1, 2.6)]),
                          [(0, 0, 0), (0.1, 2.5, 0), (-0.1, 5.5, 0), (0, 8.6, 0)], PINE, PBARK, 600, 0, r=0.36, bumps=10, br=0.34, k=0.22)
    S['pine_far'] = tree('pine_far', 34, pads([(0, 6.6, 0, 1.7), (0.2, 4.6, 0.1, 2.4)]), [(0, 0, 0), (0, 5, 0)], PINE, PBARK, 170, 0, bumps=5, br=0.42, sides=5)
    return S


def shrub(name, seed, L, cols, target, cards, card=0.6, box_=None):
    """花叢；box_=(長, 深)：外面加一圈木花台。L：[(x, z, 半徑)]"""
    rnd = random.Random(seed)
    sp = Soup(name)
    lobes = []
    y = 0.35 if box_ else 0.0
    for x, z, r in L:
        lobes += dome((x, y + r * 0.42, z), (r, r * 0.8, r * 0.95), 8, r * 0.38, rnd)
    puff(sp, lobes, cols, target, rnd, cards, card, k=0.12, tex=1.5, h=0.1)
    if box_:
        b = Builder('bed')
        w, d = box_
        W, D = tag('#8a5a3a'), tag('#5b3a28')
        for sz in (-1, 1):
            b.add(box(w, 0.42, 0.1, base=True), W, M((0, 0, sz * d / 2)))
            b.add(box(w + 0.16, 0.08, 0.18, base=True), D, M((0, 0.42, sz * d / 2)))
        for sx in (-1, 1):
            b.add(box(0.1, 0.42, d, base=True), W, M((sx * w / 2, 0, 0)))
            b.add(box(0.18, 0.08, d, base=True), D, M((sx * w / 2, 0.42, 0)))
            for sz in (-1, 1):
                b.add(box(0.2, 0.56, 0.2, base=True), D, M((sx * w / 2, 0, sz * d / 2)))
        finish(b, sp)
    return sp.build()


# ================================================================ 建築：Builder → 頂點色

def _kind(m):
    """材質 → (種類, 線性色)。tag() 的照標籤；build_props 的 pmat：發光的留著原材質，屋瓦換成瓦的貼圖，其餘併進頂點色。"""
    if 'kind' in m:
        return m['kind'], lin(m['color'])
    p = m.node_tree.nodes['Principled BSDF']
    if p.inputs['Emission Strength'].default_value > 0:
        return m, np.ones(3)
    c = np.array(p.inputs['Base Color'].default_value[:3])
    if m.name == 'P_JpRoofTile' or m.name == 'P_JpCopperRoof':
        return 'roof', np.minimum(c * 2.0, 1)
    return 'paint', c


def finish(b, sp=None, reach=1.3, rays=20, cell=1.9, ground=True, floor=0.34, strict=False):
    """strict：判斷「埋住的面」時多看幾個點，大片屋頂的邊角才不會被誤刪。
    把 Builder（材質用 tag()）轉成帶遮蔽的三角形。大面先切細（cell 公尺），屋簷下、牆腳的暗部才烘得出來。"""
    own = sp is None
    sp = sp or Soup(b.name)
    me = b.mesh()
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv.active
    for _ in range(4):
        es = {e for fc in bm.faces if fc.calc_area() > 0.7 for e in fc.edges if e.calc_length() > cell}
        if not es:
            break
        bmesh.ops.subdivide_edges(bm, edges=list(es), cuts=1, use_grid_fill=True)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    tree_ = BVHTree.FromBMesh(bm)
    kk = np.arange(rays) + 0.5
    r, a = np.sqrt(kk / rays), kk * math.pi * (3 - math.sqrt(5))
    hemi = np.column_stack([r * np.cos(a), r * np.sin(a), np.sqrt(1 - r * r)])
    cache = {}

    def ao(p, n, key):
        if key in cache:
            return cache[key]
        n = np.array(n)
        up = np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([1.0, 0, 0])
        tx = np.cross(up, n)
        tx /= np.linalg.norm(tx)
        dirs = hemi @ np.stack([tx, np.cross(n, tx), n])
        o = Vector(p) + Vector(n) * 0.012
        hit = 0.0
        for d in dirs.tolist():
            dist = tree_.ray_cast(o, d, reach)[3]
            if ground and d[2] < -1e-3:
                g = max(0.0, -o.z / d[2])
                if g < reach and (dist is None or g < dist):
                    dist = g
            if dist is not None:
                hit += 1 - (dist / reach) ** 1.5
        cache[key] = floor + (1 - floor) * (1 - hit / rays) ** 1.35
        return cache[key]
    same = {}
    buried = floor + (1 - floor) * 0.05 ** 1.35  # 幾乎每條光線都馬上打到東西：埋在牆裡或貼著地，看不到
    mats = b.mats
    kinds = [_kind(m) for m in mats]
    groups = {}
    for fc in bm.faces:
        m = mats[fc.material_index]
        kind, color = kinds[fc.material_index]
        g = groups.setdefault(kind, ([], [], [], []))
        cen = fc.calc_center_median()
        n = fc.normal
        base = color
        if isinstance(kind, str) and kind in ('paint', 'roof'):
            pts = [cen] + [lp.vert.co.lerp(cen, 0.06) for lp in fc.loops]
            if strict:
                pts += [p.lerp(cen, q) for p in [lp.vert.co for lp in fc.loops] + [(e.verts[0].co + e.verts[1].co) / 2 for e in fc.edges] for q in (0.3, 0.65)]
            if all(ao(q, n, (round(q.x, 2), round(q.y, 2), round(q.z, 2), round(n.x, 1), round(n.y, 1), round(n.z, 1))) <= buried for q in pts):
                continue
        for lp in fc.loops:
            p = lp.vert.co
            nn = lp.vert.normal if fc.smooth else n
            q = p.lerp(cen, 0.06)
            key = (round(q.x, 2), round(q.y, 2), round(q.z, 2), round(nn.x, 1), round(nn.y, 1), round(nn.z, 1))
            shade = ao(q, nn, key) if isinstance(kind, str) and kind != 'glow' else 1.0
            g[0].append((p.x, p.z, -p.y))
            g[1].append((nn.x, nn.z, -nn.y))
            # 同一點、同方向的角共用平均值：共面的三角形才會共用頂點，檔案小一半
            w = same.setdefault((fc.material_index, round(p.x, 3), round(p.y, 3), round(p.z, 3), round(nn.x, 2), round(nn.y, 2), round(nn.z, 2)), [0.0, 0])
            w[0] += shade
            w[1] += 1
            g[2].append((base, w))
            if kind == 'roof':
                h = Vector((0, 0, 1)).cross(n)
                h = h.normalized() if h.length > 1e-4 else Vector((1, 0, 0))
                g[3].append((p.dot(h) / 0.62, p.dot(n.cross(h)) / 0.9))
            else:
                g[3].append(tuple(lp[uvl].uv) if uvl else (0, 0))
    bm.free()
    bpy.data.meshes.remove(me)
    for kind, (V, N, K, U) in groups.items():
        m = kind if not isinstance(kind, str) else {'paint': paint, 'roof': rooftile, 'sign': signs, 'glow': glow}[kind]()
        T = np.arange(len(V)).reshape(-1, 3)
        K = np.array([c * round(w[0] / w[1] * 64) / 64 for c, w in K])
        sp.add(V, T, np.round(np.array(N), 3).reshape(-1, 3, 3), K.reshape(-1, 3, 3), m, np.array(U).reshape(-1, 3, 2))
    return sp.build() if own else sp


def sign_uv(name, u0=0.0, u1=1.0, v0=0.0, v1=1.0):
    x, y, w, h = SIGN[name]
    return [((x + w * u) / 1024, 1 - (y + h * (1 - v)) / 512) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]


def board(b, name, c, w, h, mtx=None, kind='sign', two=False, uv=(0, 1, 0, 1)):
    """一片貼圖面，中心 c、面朝 +Z；two：背面也有（字不會左右相反）。"""
    x, y, z = c
    pts = [(x - w / 2, y - h / 2, z), (x + w / 2, y - h / 2, z), (x + w / 2, y + h / 2, z), (x - w / 2, y + h / 2, z)]
    m = tag('#ffffff', kind)
    T = (lambda p: tuple(mtx @ Vector(p))) if mtx is not None else (lambda p: p)
    b.quad(*[T(p) for p in pts], m, uv=sign_uv(name, *uv))
    if two:
        q = [(2 * x - px, py, z - 0.02) for px, py, _ in pts]
        b.quad(*[T(p) for p in q], m, uv=sign_uv(name, *uv))


def cloth(b, name, x0, x1, y0, y1, zf, nx=6, ny=2, two=True):
    """有波浪的布（暖簾、布幕、旗）。zf(u, v)＝往前鼓出多少。"""
    m = tag('#ffffff', 'sign')
    for back in ((False, True) if two else (False,)):
        for i in range(nx):
            for j in range(ny):
                q, uv = [], []
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    u, v = (i + du) / nx, (j + dv) / ny
                    q.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * v, zf(u, v) - (0.02 if back else 0)))
                    uv.append(sign_uv(name, 1 - u if back else u, 1, v, 1)[0])
                if back:
                    q, uv = q[::-1], uv[::-1]
                b.quad(*q, m, uv=uv)


def lantern(b, c, r=0.24, h=0.62):
    """紅提燈：鼓形，貼印花、微微發光。"""
    x, y, z = c
    m = tag('#ffffff', 'glow')
    prof = [(-0.5, 0.55), (-0.2, 1.0), (0.2, 1.0), (0.5, 0.55)]
    n = 8
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        for (v0, r0), (v1, r1) in zip(prof, prof[1:]):
            q = [(x + r * rr * math.sin(a), y + h * v, z + r * rr * math.cos(a)) for a, v, rr in ((a0, v0, r0), (a1, v0, r0), (a1, v1, r1), (a0, v1, r1))]
            b.quad(*q, m, uv=[sign_uv('chochin', u, 1, v + 0.5, 1)[0] for u, v in ((i / n, v0), ((i + 1) / n, v0), ((i + 1) / n, v1), (i / n, v1))], smooth=True)
    K = tag('#2a211c')
    for sy in (-1, 1):
        b.add(cylinder(r * 0.6, 0.07, 8), K, M((x, y + sy * h / 2 - 0.035, z)))


GOLD, DARK, STONE, VERM = '#e8b445', '#4a3024', '#a39c90', '#e0402a'


def roof_edge(b, w, zf, y, n, color=DARK):
    """屋簷下的一排椽木頭。"""
    for i in range(n):
        b.add(box(0.12, 0.12, 0.5), tag(color), M((-w / 2 + w * (i + 0.5) / n, y, zf)))


def machiya(kit, name, w=6.6, d=8.5, wall='#f3e6cd', wood='#5a382a', tile='#5f7396', noren=0, sign=0, floors=2, umbrella=True, seed=1):
    """町家：石基、格子門面、凹進去的入口＋暖簾、木招牌、瓦頂小屋簷、二樓亮燈的格窗與欄杆、木板牆裙、側窗、提燈。
    kit：build_props 的 gable_roof 等函式。"""
    b = Builder(name)
    W, D2, P, R = tag(wood), tag(DARK), tag(wall), tag(tile, 'roof')
    IN, LT = tag('#2c1d18'), tag('#ffcf7a')
    fz = d / 2
    h1, h2 = 3.0, 2.4
    b.add(box(w + 0.5, 0.35, d + 0.6, base=True), tag(STONE))
    b.add(box(2.0, 0.18, 0.5, base=True), tag('#8d877c'), M((-w / 4, 0, fz + 0.5)))
    # 本體：入口凹進去（門面分左右兩塊）
    ex0, ex1 = -w / 2 + 0.35, -w / 2 + 2.35
    b.add(box(w, h1, d - 0.9, base=True), P, M((0, 0.35, -0.45)))
    b.add(box(w / 2 - ex1, h1, 0.9, base=True), P, M(((w / 2 + ex1) / 2, 0.35, fz - 0.45)))
    b.add(box(0.35, h1, 0.9, base=True), P, M((-w / 2 + 0.175, 0.35, fz - 0.45)))
    ec = (ex0 + ex1) / 2
    b.add(box(2.0, 0.5, 0.9, base=True), P, M((ec, h1 - 0.15, fz - 0.45)))
    b.add(box(1.8, 2.3, 0.05, base=True), LT, M((ec, 0.35, fz - 0.88)))        # 拉門（紙透出燈光）
    for k in range(5):
        b.add(box(0.07, 2.3, 0.08, base=True), W, M((ec - 0.88 + k * 0.44, 0.35, fz - 0.84)))
    for y in (1.0, 1.7, 2.35):
        b.add(box(1.8, 0.06, 0.07), W, M((ec, y, fz - 0.84)))
    # 柱、樑
    for x in (-w / 2, ex1, w / 2):
        b.add(box(0.26, h1 + (h2 if floors > 1 and x != ex1 else 0), 0.26, base=True), W, M((x, 0.35, fz + 0.02)))
    for sx in (-1, 1):
        b.add(box(0.24, h1 + (h2 if floors > 1 else 0), 0.24, base=True), W, M((sx * w / 2, 0.35, -fz)))
        b.add(box(0.12, 0.2, d), W, M((sx * w / 2, 3.25, 0)))
        b.add(box(0.10, 1.15, d - 0.3, base=True), W, M((sx * (w / 2 + 0.02), 0.35, 0)))      # 木板牆裙
        for k in range(8):
            b.add(box(0.06, 1.15, 0.07, base=True), D2, M((sx * (w / 2 + 0.09), 0.35, -fz + 0.6 + k * (d - 1.2) / 7)))
        for zc in (-d / 5, d / 5):                                                              # 側窗
            b.add(box(0.08, 1.0, 1.3), LT, M((sx * (w / 2 + 0.01), 2.25, zc)))
            for k in range(5):
                b.add(box(0.12, 1.0, 0.06), W, M((sx * (w / 2 + 0.03), 2.25, zc - 0.6 + k * 0.3)))
            for y in (1.72, 2.78):
                b.add(box(0.2, 0.1, 1.55), W, M((sx * (w / 2 + 0.04), y, zc)))
    b.add(box(w + 0.3, 0.26, 0.3), W, M((0, 3.3, fz + 0.03)))
    # 格子窗
    x0, x1 = ex1 + 0.3, w / 2 - 0.3
    b.add(box(x1 - x0, 1.75, 0.05), LT, M(((x0 + x1) / 2, 2.05, fz + 0.01)))
    n = int((x1 - x0) / 0.24)
    for k in range(n + 1):
        b.add(box(0.075, 1.8, 0.1), W, M((x0 + (x1 - x0) * k / n, 2.05, fz + 0.07)))
    for y in (1.12, 2.1, 2.98):
        b.add(box(x1 - x0 + 0.2, 0.11, 0.14), W, M(((x0 + x1) / 2, y, fz + 0.08)))
    b.add(box(x1 - x0 + 0.2, 0.7, 0.12, base=True), W, M(((x0 + x1) / 2, 0.35, fz + 0.04)))
    # 暖簾、小屋簷、招牌、提燈
    cloth(b, f'noren{noren}', ex0 + 0.05, ex1 - 0.05, 1.75, 2.75, lambda u, v: fz + 0.14 + 0.07 * math.sin(u * 9.4) * (1 - v))

    def pent(y, dep):
        top, under = kit.Poly(), kit.Poly()
        a, z0, z1 = w / 2 + 0.45, fz - 0.05, fz + dep
        q = [(-a, y, z0), (a, y, z0), (a, y - 0.62, z1), (-a, y - 0.62, z1)]
        dn = lambda p: (p[0], p[1] - 0.14, p[2])  # noqa: E731
        top.face(q, (0, 1, 0.5))
        under.face([dn(p) for p in q], (0, -1, 0))
        under.face([q[2], q[3], dn(q[3]), dn(q[2])], (0, 0, 1))
        for s, (i, j) in ((1, (1, 2)), (-1, (3, 0))):
            under.face([q[i], q[j], dn(q[j]), dn(q[i])], (s, 0, 0))
        b.add(top.prim(), R)
        b.add(under.prim(), W)
        for k in range(12):
            b.add(box(0.1, 0.12, dep - 0.1), D2, M((-a + 0.25 + k * (2 * a - 0.5) / 11, y - 0.45, fz + dep / 2), rot=(0.52, 0, 0)))
    pent(4.0, 1.25)
    b.add(box(2.7, 1.05, 0.14), tag('#38241b'), M((0.9, 4.35, fz + 0.75), rot=(-0.12, 0, 0)))
    board(b, f'board{sign}', (0, 0, 0.09), 2.5, 0.92, M((0.9, 4.35, fz + 0.75), rot=(-0.12, 0, 0)))
    for x in (ex1 + 0.05, -w / 2 - 0.05):
        lantern(b, (x, 2.75, fz + 0.75), 0.23, 0.62)
    y2 = 0.35 + h1
    if floors > 1:
        b.add(box(w - 0.1, h2, d - 0.3, base=True), P, M((0, y2, -0.1)))
        for xc in (-w / 4, w / 4):                                  # 二樓的窗
            b.add(box(w / 2 - 0.9, 1.05, 0.06), LT, M((xc, y2 + 1.45, fz - 0.23)))
            m = 7
            for k in range(m + 1):
                b.add(box(0.07, 1.1, 0.1), W, M((xc - (w / 2 - 0.9) / 2 + (w / 2 - 0.9) * k / m, y2 + 1.45, fz - 0.18)))
            for y in (0.88, 2.02):
                b.add(box(w / 2 - 0.6, 0.12, 0.2), W, M((xc, y2 + y, fz - 0.17)))
        b.add(box(w + 0.1, 0.2, 0.3), W, M((0, y2 + h2 - 0.05, fz - 0.2)))
        y2 += h2
    H = 2.4 if floors > 1 else 2.0
    top, under = kit.gable_roof(w / 2 + 0.75, fz + 1.0, fz + 1.0, H, 0.22, cols=6, rows=5, expo=1.25, sori=0.28)
    b.add(top, R, M((0, y2 - 0.1, 0)))
    b.add(under, W, M((0, y2 - 0.1, 0)))
    roof_edge(b, w + 1.0, fz + 0.62, y2 + 0.0, 12)
    for k, (hh, dd) in enumerate(((0.28, 0.62), (0.2, 0.44), (0.16, 0.6))):    # 屋脊三層
        b.add(box(w + 1.5 - 0.1 * k, hh, dd, base=True), tag('#7d92b4' if k == 1 else '#4e6184'), M((0, y2 - 0.12 + H + 0.24 * k, 0)))
    for sx in (-1, 1):
        b.add(cylinder(0.36, 0.22, 10), tag('#4e6184'), M((sx * (w / 2 + 0.72) - 0.11, y2 + H + 0.25, 0), rot=(0, 0, -math.pi / 2)))   # 鬼瓦
        b.add(cylinder(0.17, 0.28, 8), tag(GOLD), M((sx * (w / 2 + 0.72) - 0.14, y2 + H + 0.25, 0), rot=(0, 0, -math.pi / 2)))
        P2 = kit.Poly()
        P2.face([(sx * (w / 2 - 0.05), y2 - 0.1, -fz), (sx * (w / 2 - 0.05), y2 - 0.1, fz - 0.2), (sx * (w / 2 - 0.05), y2 + H - 0.35, 0)], (sx, 0, 0))
        b.add(P2.prim(), P)
        b.add(box(0.14, H * 0.8, 0.2, base=True), W, M((sx * (w / 2 - 0.02), y2, 0)))
        b.add(box(0.14, 0.18, d * 0.5), W, M((sx * (w / 2 - 0.02), y2 + H * 0.36, 0)))
    if umbrella:                                                     # 野點傘＋紅布長椅
        ux, uz = w / 2 - 1.1, fz + 1.75
        b.add(box(1.9, 0.1, 0.65), tag('#d8303a'), M((ux, 0.5, uz)))
        b.add(box(1.8, 0.22, 0.6), tag('#b02430'), M((ux, 0.36, uz)))
        for sx in (-1, 1):
            b.add(box(0.1, 0.4, 0.5, base=True), W, M((ux + sx * 0.75, 0, uz)))
        b.add(cylinder(0.045, 2.7, 6), W, M((ux + 0.55, 0, uz)))
        b.add(cone(1.35, 0.55, 12, smooth=True), tag('#e2313f'), M((ux + 0.55, 2.35, uz)))
        b.add(cylinder(0.4, 0.05, 12), tag('#fff3e0'), M((ux + 0.55, 2.72, uz)))
    return finish(b)


def tenshu(kit, name='castle_a'):
    """天守：微彎的石垣、三層白牆黑窗、藍瓦、千鳥破風、金鯱。寬 22 m、高約 27 m。"""
    b = Builder(name)
    P, R, W, K = tag('#fffaf0'), tag('#5d86a8', 'roof'), tag('#5a382a'), tag('#2b2a33')
    y = 0.0
    prof = [(11.0, 0), (9.9, 2.2), (9.1, 4.6), (8.7, 7.0)]
    rnd = random.Random(4)
    for (a0, y0), (a1, y1) in zip(prof, prof[1:]):   # 石垣：一塊塊深淺不同的石頭
        rows = 2
        for q in range(rows):
            t0, t1 = q / rows, (q + 1) / rows
            aa, ab = a0 + (a1 - a0) * t0, a0 + (a1 - a0) * t1
            ya, yb = y0 + (y1 - y0) * t0, y0 + (y1 - y0) * t1
            for s in range(4):
                n = 9
                for i in range(n):
                    u0, u1 = -1 + 2 * i / n, -1 + 2 * (i + 1) / n
                    o = rnd.uniform(0, 0.16)
                    pts = [(u0 * aa, ya, aa + o), (u1 * aa, ya, aa + o), (u1 * ab, yb, ab + o), (u0 * ab, yb, ab + o)]
                    m = M(rot=(0, s * math.pi / 2, 0))
                    c = rnd.choice(('#a7a096', '#959089', '#b6ada0', '#8a8781'))
                    b.quad(*[tuple(m @ Vector(p)) for p in pts], tag(c))
    for (a0, y0), (a1, y1) in zip(prof, prof[1:]):   # 石頭後面墊一層，縫裡看到的是暗色
        b.add(cylinder(a0 * math.sqrt(2) * 0.998, y1 - y0, 4, r2=a1 * math.sqrt(2) * 0.998, smooth=False), tag('#6d6963'), M((0, y0, 0), rot=(0, math.pi / 4, 0)))
    b.add(box(17.6, 0.5, 17.6, base=True), tag('#8a8781'), M((0, 6.7, 0)))
    y = 7.1
    for t, (s, h) in enumerate(((14.0, 3.9), (10.8, 3.5), (7.8, 3.3))):
        b.add(box(s, h, s, base=True), P, M((0, y, 0)))
        b.add(box(s + 0.16, 0.9, s + 0.16, base=True), K, M((0, y, 0)))          # 下見板
        for r in range(4):
            m = M(rot=(0, r * math.pi / 2, 0))
            n = 4 - t
            for i in range(n):
                x = (i - (n - 1) / 2) * s / n
                b.add(box(1.5, 1.35, 0.1), K, m @ M((x, y + 2.0, s / 2 + 0.03)))
                for j in range(4):
                    b.add(box(0.1, 1.35, 0.14), P, m @ M((x - 0.57 + j * 0.38, y + 2.0, s / 2 + 0.07)))
                b.add(box(1.8, 0.14, 0.3), W, m @ M((x, y + 2.75, s / 2 + 0.1)))
            b.add(box(s, 0.2, 0.2), W, m @ M((0, y + h - 0.35, s / 2 + 0.06)))
        a = s / 2 + 1.7
        rh = 2.0 if t < 2 else 3.0
        if t < 2:
            top, under = kit.hip_roof(a, a, 0.0, rh * 1.9, 0.28, lift=0.7, per=6, rows=5, expo=1.45)
        else:
            top, under = kit.hip_roof(a, a - 0.6, 2.6, rh, 0.28, lift=0.7, per=6, rows=5, expo=1.45)
        b.add(top, R, M((0, y + h - 0.1, 0)))
        b.add(under, W, M((0, y + h - 0.1, 0)))
        if t < 2:                                                                 # 千鳥破風（前後左右）
            for r in range(4 if t == 0 else 2):
                m = M(rot=(0, r * math.pi / 2, 0)) @ M((0, y + h + 0.35, a - 1.75), rot=(0, 0, 0))
                gt, gu = kit.gable_roof(1.5, 2.1, 2.1, 1.9, 0.2, cols=2, rows=3, expo=1.2, sori=0.2)
                g = m @ M(rot=(0, math.pi / 2, 0))
                b.add(gt, R, g)
                b.add(gu, tag('#fff3dc'), g)
                P2 = kit.Poly()
                P2.face([(-1.7, 0.1, 1.2), (1.7, 0.1, 1.2), (0, 1.6, 1.2)], (0, 0, 1))
                b.add(P2.prim(), P, m)
                b.add(cylinder(0.24, 0.1, 8), tag(GOLD), m @ M((0, 0.65, 1.2), rot=(math.pi / 2, 0, 0)))
        y += h + (1.1 if t < 2 else 0)
    y += 2.7
    b.add(box(6.2, 0.45, 0.6, base=True), tag('#46688a'), M((0, y, 0)))
    for sx in (-1, 1):                                                            # 金鯱
        x = sx * 2.8
        b.add(sphere(0.42, 8, 6), tag(GOLD), M((x, y + 0.75, 0), scale=(1, 0.9, 0.8)))
        b.add(cone(0.4, 1.3, 8, smooth=True), tag(GOLD), M((x + sx * 0.1, y + 0.9, 0), rot=(0, 0, sx * 0.35)))
        b.add(box(0.7, 0.5, 0.1), tag(GOLD), M((x - sx * 0.35, y + 2.0, 0), rot=(0, 0, sx * 0.6)))
    return finish(b, cell=3.2, reach=2.4, rays=16)


# ================================================================ 路邊佈置

def nobori(i, name):
    """直式旗：竹竿＋被風吹的旗面（兩面都看得懂）。"""
    b = Builder(name)
    b.add(cylinder(0.05, 4.6, 6), tag('#e9dfc0'))
    b.add(cylinder(0.22, 0.25, 8, r2=0.14), tag('#57534e'))
    b.add(sphere(0.1, 6, 4), tag(GOLD), M((0, 4.65, 0)))
    b.add(box(1.25, 0.05, 0.05), tag('#e9dfc0'), M((0.58, 4.4, 0)))
    cloth(b, f'nobori{i}', 0.08, 1.2, 0.95, 4.35, lambda u, v: 0.16 * math.sin(u * 4.2 + v * 3.0) * u * (1.15 - 0.4 * v), 4, 6)
    return finish(b, reach=0.5, rays=10)


def chochin_row(name, L=9.0, n=6):
    """兩根紅柱之間拉一條繩，掛一排提燈。"""
    b = Builder(name)
    for sx in (-1, 1):
        x = sx * L / 2
        b.add(cylinder(0.13, 3.9, 8, r2=0.1), tag(VERM), M((x, 0, 0)))
        b.add(cylinder(0.26, 0.3, 8, r2=0.2), tag('#57534e'), M((x, 0, 0)))
        b.add(cylinder(0.16, 0.12, 8), tag('#2a211c'), M((x, 3.75, 0)))
        b.add(sphere(0.15, 8, 5), tag(GOLD), M((x, 3.98, 0), scale=(1, 1.25, 1)))
    f = lambda x: 3.0 + 0.72 * (2 * x / L) ** 2  # noqa: E731
    m = 10
    for i in range(m):
        x0, x1 = -L / 2 + L * i / m, -L / 2 + L * (i + 1) / m
        y0, y1 = f(x0), f(x1)
        b.add(box(math.hypot(L / m, y1 - y0), 0.04, 0.04), tag('#3a2a22'), M(((x0 + x1) / 2, (y0 + y1) / 2, 0), rot=(0, 0, math.atan2(y1 - y0, L / m))))
    for i in range(n):
        x = -L / 2 + L * (i + 0.75) / (n + 0.5)
        lantern(b, (x, f(x) - 0.45, 0), 0.27, 0.7)
    return finish(b, reach=0.5, rays=10)


def stand(name='stand_a', w=11.0):
    """桟敷看台：木架三排、紅白布幕、棚頂旗海、動物觀眾（原創：圓頭小動物）。"""
    b = Builder(name)
    rnd = random.Random(9)
    W, D = tag('#a8744a'), tag('#6b4530')
    rows = 3
    for r in range(rows):
        y, z = 0.9 + r * 0.95, 1.7 - r * 1.35
        b.add(box(w, 0.16, 1.4), W, M((0, y, z)))
        b.add(box(w, 0.75, 0.1, base=True), D, M((0, y - 0.8 if r else 0.1, z + 0.68)))
        for i in range(9):
            x = -w / 2 + w * (i + 0.5) / 9 + rnd.uniform(-0.15, 0.15)
            fur, ear = rnd.choice((('#e58a3a', 0), ('#fff2dc', 1), ('#8a5b42', 2), ('#f2c46a', 0), ('#c9c4d4', 1), ('#ffffff', 2)))
            shirt = rnd.choice(('#2f7fd8', '#e2313f', '#ffc83d', '#3aa35c', '#ff8fb4', '#7a55c8'))
            hop = rnd.choice((0, 0, 0.12, 0.22))
            b.add(cylinder(0.3, 0.55, 7, r2=0.2), tag(shirt), M((x, y + 0.08 + hop, z - 0.1)))
            b.add(sphere(0.3, 8, 6), tag(fur), M((x, y + 0.86 + hop, z - 0.08), scale=(1.1, 0.95, 1)))
            for sx in (-1, 1):
                if ear == 0:
                    b.add(cone(0.11, 0.24, 4), tag(fur), M((x + sx * 0.19, y + 1.05 + hop, z - 0.1)))
                elif ear == 1:
                    b.add(sphere(0.1, 5, 4), tag(fur), M((x + sx * 0.13, y + 1.28 + hop, z - 0.1), scale=(0.8, 2.3, 0.6)))
                else:
                    b.add(sphere(0.12, 5, 4), tag(fur), M((x + sx * 0.25, y + 1.1 + hop, z - 0.1)))
                b.add(box(0.05, 0.08, 0.03), tag('#241a18'), M((x + sx * 0.11, y + 0.9 + hop, z + 0.21)))
    zf = 2.55
    cloth(b, 'curtain', -w / 2, w / 2, 0.12, 0.98, lambda u, v: zf + 0.05 * math.sin(u * 60), 22, 1, two=False)
    b.add(box(w + 0.2, 0.1, 0.14), D, M((0, 1.02, zf)))
    for sx in (-1, 1):
        for z in (zf - 0.1, -1.7):
            b.add(box(0.2, 5.2, 0.2, base=True), tag(VERM), M((sx * (w / 2 + 0.05), 0, z)))
        b.add(box(0.1, 3.4, 4.1, base=True), D, M((sx * w / 2, 0, 0.3)))
    b.add(box(w, 4.9, 0.1, base=True), D, M((0, 0, -1.75)))
    b.add(box(w + 1.0, 0.16, 5.4), tag('#fff3e0'), M((0, 5.35, 0.45), rot=(0.1, 0, 0)))
    cloth(b, 'curtain', -w / 2 - 0.5, w / 2 + 0.5, 4.45, 5.15, lambda u, v: 3.15 + 0.04 * math.sin(u * 50), 16, 1)
    for i in range(6):
        lantern(b, (-w / 2 + w * (i + 0.5) / 6, 4.2, 3.0), 0.24, 0.6)
    return finish(b, cell=2.2, rays=14)


def start_gate(kit, name='gate_start_a', inner=9.1):
    """起點大門：朱紅雙柱、瓦頂、賽事橫幅、起跑燈。寬約 20 m（柱子內緣離中心 inner）。"""
    b = Builder(name)
    R_, K = tag(VERM), tag('#2a2426')
    for sx in (-1, 1):
        x = sx * (inner + 0.45)
        b.add(cylinder(0.45, 9.4, 14, r2=0.4), R_, M((x, 0, 0)))
        b.add(cylinder(0.56, 0.9, 14), K, M((x, 0, 0)))
        b.add(cylinder(0.5, 0.16, 14), tag(GOLD), M((x, 0.9, 0)))
        b.add(cylinder(0.5, 0.16, 14), tag(GOLD), M((x, 6.1, 0)))
        lantern(b, (sx * (inner - 0.7), 5.35, 0), 0.5, 1.35)
        b.add(box(1.9, 0.16, 0.16), K, M((sx * (inner - 0.2), 6.1, 0)))
    W = 2 * inner + 3.0
    b.add(box(W, 0.5, 0.55), R_, M((0, 6.45, 0)))
    b.add(box(W + 0.8, 0.55, 0.65), R_, M((0, 9.05, 0)))
    for x in np.linspace(-inner + 1, inner - 1, 7):
        b.add(box(0.3, 2.1, 0.3, base=True), R_, M((x, 6.7, 0)))
    for sz in (1, -1):
        m = M(rot=(0, 0 if sz > 0 else math.pi, 0))
        b.add(box(10.6, 2.5, 0.12), K, m @ M((0, 7.75, 0.34)))
        board(b, 'gate', (0, 7.75, 0.42), 10.2, 2.35, m)
        for i in range(5):                                   # 起跑燈
            b.add(cylinder(0.27, 0.14, 12), tag('#ff4334'), m @ M((-1.5 + i * 0.75, 6.0, 0.3), rot=(math.pi / 2, 0, 0)))
        b.add(box(4.0, 0.75, 0.24), K, m @ M((0, 6.0, 0.08)))
    top, under = kit.gable_roof(W / 2 + 1.1, 1.9, 1.9, 1.35, 0.22, cols=12, rows=4, expo=1.35, sori=0.55)
    b.add(top, tag('#4f7fa6', 'roof'), M((0, 9.4, 0)))
    b.add(under, tag('#7a4a32'), M((0, 9.4, 0)))
    b.add(box(W + 2.2, 0.34, 0.5), tag('#3f6688'), M((0, 10.85, 0)))
    for sx in (-1, 1):
        b.add(sphere(0.34, 8, 6), tag(GOLD), M((sx * (W / 2 + 1.1), 11.0, 0)))
    b.add(cylinder(0.62, 0.3, 16), tag(GOLD), M((0, 11.35, -0.15), rot=(math.pi / 2, 0, 0)))
    return finish(b, cell=2.0)


def giboshi(name='wallpost_a'):
    """護牆的柱子：白柱＋金色寶珠頂。"""
    b = Builder(name)
    b.add(box(0.62, 1.5, 0.62, base=True), tag('#fff4e2'), M((0, -0.4, 0)))
    b.add(box(0.74, 0.14, 0.74, base=True), tag(VERM), M((0, 1.06, 0)))
    b.add(cylinder(0.16, 0.12, 8), tag(GOLD), M((0, 1.2, 0)))
    b.add(sphere(0.23, 8, 6), tag(GOLD), M((0, 1.46, 0)))
    b.add(cone(0.1, 0.22, 8, smooth=True), tag(GOLD), M((0, 1.62, 0)))
    return finish(b, reach=0.4, rays=12, ground=False)


# ================================================================ 地標：招福大柴犬

def shiba(kit, name='shiba_a'):
    """河中島上坐著招手的大柴犬（原創造型）：戴紅圍巾與金鈴，前面抱一面賽事金牌。模型高 14 m，擺到賽道上再放大。"""
    E, C, B_, R = SC.ellipsoid, SC.capsule, SC.rbox, SC.rot
    k = 0.55

    def body(p):
        d = E(p, (0, 3.1, -0.1), (2.75, 3.1, 2.45))                          # 身體
        d = SC.smin(d, E(p, (0, 7.6, 0.25), (3.05, 2.6, 2.6)), 0.7)           # 頭
        d = SC.smin(d, E(p, (0, 6.95, 2.35), (1.25, 0.9, 1.15)), 0.5)         # 吻部
        for s in (-1, 1):
            d = SC.smin(d, E(p, (s * 1.75, 7.0, 0.9), (1.45, 1.35, 1.5)), 0.6)  # 臉頰
            ear = SC.smax(E(p, (s * 1.95, 9.75, 0.0), (0.95, 1.55, 0.62), R(0, 0, -s * 0.28)), -E(p, (s * 1.95, 9.7, 0.75), (0.5, 0.95, 0.45), R(0, 0, -s * 0.28)), 0.15)
            d = SC.smin(d, ear, 0.35)
            d = SC.smin(d, E(p, (s * 2.05, 1.15, 1.0), (1.35, 1.2, 1.9)), 0.5)  # 後腿
            d = SC.smin(d, E(p, (s * 1.75, 0.55, 2.35), (0.85, 0.58, 1.0)), 0.3)  # 腳
        d = SC.smin(d, C(p, (2.0, 4.6, 0.7), (3.55, 6.1, 1.7), 0.85, 0.72), 0.45)  # 招手的那隻手（舉高）
        d = SC.smin(d, E(p, (3.75, 7.2, 1.85), (0.92, 1.05, 0.85)), 0.35)
        d = SC.smin(d, C(p, (-2.0, 4.4, 0.8), (-1.3, 3.0, 2.5), 0.82, 0.72), 0.4)   # 抱金牌的手
        t = np.array([(0, 2.0, -2.2), (0.4, 3.6, -3.4), (0.3, 5.0, -3.1), (0.1, 5.3, -2.3)])
        for i in range(3):
            d = SC.smin(d, C(p, t[i], t[i + 1], 0.95, 0.9), 0.5)               # 捲尾
        return d

    def cream(p):   # 臉頰、吻、胸腹、手腳前端
        d = E(p, (0, 6.55, 2.6), (2.35, 1.5, 2.1))
        d = np.minimum(d, E(p, (0, 3.2, 2.6), (1.75, 2.7, 1.6)))
        for s in (-1, 1):
            d = np.minimum(d, E(p, (s * 0.95, 9.05, 2.0), (0.5, 0.34, 0.9)))   # 眉點
            d = np.minimum(d, E(p, (s * 1.75, 0.4, 3.0), (1.1, 0.8, 0.95)))
            d = np.minimum(d, E(p, (s * 1.95, 9.7, 0.75), (0.55, 1.0, 0.5), R(0, 0, -s * 0.28)))
        d = np.minimum(d, E(p, (3.85, 7.5, 1.95), (1.15, 1.0, 1.1)))
        return np.minimum(d, E(p, (-1.2, 2.9, 2.9), (0.9, 0.9, 0.9)))
    sp = Soup(name)
    lift = 3.0
    v, n, t, _ = SC.sculpt(body, (-4.2, -0.4, -5.0), (5.2, 12.0, 4.2), 0.2, 3600, {'cream': cream}, 0.5, sym=False)
    t = t[(v[t][:, :, 1]).max(1) > 0.02]
    inside = cream(v[t].mean(1)) < 0
    ao = np.zeros(len(v))
    for d, w in ((0.6, 0.5), (1.6, 0.5)):
        ao += w * np.clip(body(v + n * d) / d, 0, 1)
    sh = (0.5 + 0.5 * ao ** 1.3) * (0.80 + 0.20 * np.clip(v[:, 1] / 6, 0, 1))
    col = np.where(inside[:, None, None], lin('#fff3dc'), lin('#f0923c')) * sh[t][:, :, None]
    v2 = v + [0, lift, 0]
    sp.add(v2, t, n[t], col, paint())
    b = Builder(name)
    up = lambda x, y, z, **q: M((x, y + lift, z), **q)  # noqa: E731
    K = tag('#2b1d1a')
    b.add(sphere(0.42, 12, 8), K, up(0, 7.35, 3.5, scale=(1.25, 0.85, 0.7)))                       # 鼻
    for s in (-1, 1):
        for i in range(15):                                                                        # 笑眼（彎弧）
            a = math.pi * (0.12 + 0.76 * i / 14)
            x, y = s * 1.28 + 0.52 * math.cos(a), 7.95 + 0.42 * math.sin(a)
            z = 0.25 + 2.6 * math.sqrt(max(0, 1 - (x / 3.05) ** 2 - ((y - 7.6) / 2.6) ** 2))
            b.add(sphere(0.17, 7, 5), K, up(x, y, z + 0.06))
        for i in range(11):                                                                        # 嘴
            a = math.pi * (1.05 + 0.9 * i / 10)
            b.add(sphere(0.1, 6, 4), K, up(s * 0.36 + 0.36 * math.cos(a), 6.78 + 0.26 * math.sin(a), 3.44 - 0.1 * abs(math.cos(a)) + 0.0))
        b.add(sphere(0.42, 10, 6), tag('#ff8f86'), up(s * 2.2, 6.85, 2.02, rot=(0, s * 0.75, 0), scale=(1.1, 0.7, 0.35)))  # 腮紅
    b.add(torus(2.15, 0.42, 24, 8), tag('#d8202f'), up(0, 5.35, 0.25, rot=(math.pi / 2 + 0.1, 0, 0), scale=(1, 1, 1)))     # 圍巾
    b.add(sphere(0.62, 12, 8), tag('#ffc93c'), up(0, 4.85, 2.65))                                  # 鈴
    b.add(torus(0.6, 0.09, 14, 5), tag('#c98a1c'), up(0, 4.85, 2.65, rot=(math.pi / 2, 0, 0)))
    b.add(cylinder(0.09, 0.3, 6), K, up(0, 4.4, 3.1))
    g = up(-0.35, 2.65, 3.15, rot=(-0.12, 0.0, 0.10))                                              # 金牌
    b.add(cylinder(1.45, 0.3, 24), tag('#ffc22e'), g @ M(rot=(math.pi / 2, 0, 0)))
    b.add(torus(1.42, 0.13, 24, 6), tag('#e39a1a'), g @ M((0, 0, 0.3)))
    b.add(cylinder(1.12, 0.06, 20), tag('#fff8ef'), g @ M((0, 0, 0.28), rot=(math.pi / 2, 0, 0)))
    board(b, 'crest', (0, 0, 0.36), 1.45, 1.45, g, uv=(0.25, 0.75, 0, 1))
    # 台座：石階＋朱紅鼓形座
    b.add(cylinder(5.0, 0.8, 20, smooth=False), tag('#9b948a'))
    b.add(cylinder(4.5, 0.7, 20, smooth=False), tag('#b3aca0'), M((0, 0.8, 0)))
    b.add(cylinder(4.05, 1.3, 24, r2=3.9), tag(VERM), M((0, 1.5, 0)))
    b.add(torus(4.08, 0.16, 24, 6), tag(GOLD), M((0, 1.62, 0), rot=(math.pi / 2, 0, 0)))
    b.add(torus(3.98, 0.2, 24, 6), tag(GOLD), M((0, 2.85, 0), rot=(math.pi / 2, 0, 0)))
    for i in range(12):
        a = 2 * math.pi * i / 12
        b.add(sphere(0.26, 8, 5), tag(GOLD), M((4.0 * math.sin(a), 2.22, 4.0 * math.cos(a)), scale=(1, 1, 0.6)))
    finish(b, sp, reach=1.0, rays=14, cell=3)
    return sp.build()


def islet(name='islet_a', r=11.0):
    """河中島：圓潤的石岸＋草頂＋小花叢（平頂高約 1.7 m，地標與樹種在上面）。"""
    rnd = random.Random(6)
    sp = Soup(name)
    n = 30
    prof = [(0.0, 1.75, '#8ed05a'), (0.62, 1.7, '#84c653'), (0.86, 1.5, '#6fb348'), (0.95, 1.15, '#8a8274'), (1.0, 0.4, '#aaa193'), (1.04, -1.6, '#6f6a62')]
    wob = [1 + 0.07 * math.sin(3 * a) + 0.05 * math.sin(5 * a + 1) + rnd.uniform(-0.02, 0.02) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    V, K = [], []
    for q, y, c in prof:
        for i in range(n):
            a = 2 * math.pi * i / n
            rr = r * q * wob[i]
            V.append((rr * math.cos(a), y, rr * math.sin(a)))
            K.append(lin(c))
    T = []
    for j in range(len(prof) - 1):
        for i in range(n):
            a, b_ = j * n + i, j * n + (i + 1) % n
            T += [(a, b_, b_ + n), (a, b_ + n, a + n)]
    V, K, T = np.array(V), np.array(K), np.array(T)
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    bad = fn[:, 1] + (fn[:, [0, 2]] * V[T].mean(1)[:, [0, 2]]).sum(1) < 0
    T[bad] = T[bad][:, ::-1]
    fn[bad] *= -1
    ok = np.linalg.norm(fn, axis=1) > 1e-6
    T, fn = T[ok], fn[ok]
    N = np.zeros_like(V)
    for q in range(3):
        np.add.at(N, T[:, q], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    N[:n] = (0, 1, 0)
    sp.add(V, T, N[T], K[T], paint())
    for i in range(9):
        a = 2 * math.pi * i / 9 + 0.2
        puff(sp, dome((r * 0.76 * math.cos(a), 1.75, r * 0.76 * math.sin(a)), (1.0, 0.75, 1.0), 6, 0.4, rnd), SAKURA if i % 3 else PINE, 90, rnd, 5, 0.7, k=0.12, tex=1.5)
    return sp.build()
