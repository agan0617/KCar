"""斷崖海岸（規格 6.8）：8 字形。
港口起跑直線（往東）→ 右轉沿東岸海岸公路往南爬（懸崖 S 彎）→ 南端海角燈塔 180° 大甩 → 盲坡 → 下坡 S 掃彎 →
三連下坡髮夾 → 往北從高處跨過起跑直線（棧橋）→ 海蝕洞 → 跳台飛越海灣 → 北邊沙灘 → 西邊漁村窄巷 → 左轉接回起跑直線。
用法：python tools/tracks/coast.py [--sketch]  → tools/blender/coast_layout.json、tmp_layout/coast_sketch.png
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from layout_lib import Course  # noqa: E402

WALL_CUTS = [0.0065, 0.3628, 0.6558]  # 護牆字樣貼圖上，字與字之間的分隔條


def row(side, a, b, step, off, *kind, **k):
    return {'side': side, 'from': a, 'to': b, 'step': step, 'off': off, 'kind': list(kind), **k}


def verge(a, b, n=40):
    """開放草坡 a～b 公尺（右側，車開得到）：0.9 公尺以下、沒有碰撞、順著坡擺。花叢帶每 40 公尺留一個空檔，望遠鏡站在空檔裡。"""
    k = dict(on='open', slope=True)
    return [row(1, a + 54, b, 2 * n, 2.6, 'scope_low_a', yaw=17, **k),
            row(1, a + 32, b, n, 6.8, 'rocks_low_a', 'rocks_low_b', wide=1.9, **k),
            row(1, a + 38, b, n, 7.2, 'rocks_low_b', 'rocks_low_a', wide=1.4, **k),
            *(row(1, a + (20 + 6.1 * q) % n, b, n, 1.9, *kinds, wide=1.45, **k) for q, kinds in enumerate((('bloom_low_a', 'bloom_low_b'), ('bloom_low_b', 'bloom_low_a'), ('bloom_low_a',), ('bloom_low_b',), ('bloom_low_a', 'bloom_low_b')))),
            row(1, a + 3, b, 13, 5.2, 'bloom_low_b', 'rocks_low_a', 'bloom_low_a', wide=1.3, **k),
            row(1, a + 8, b, 15, 10.0, 'bloom_low_a', 'rocks_low_b', 'bloom_low_b', wide=1.6, **k),
            row(1, a + 14, b, 21, 17.0, 'bloom_low_b', 'bloom_low_a', 'rocks_low_a', wide=1.6, **k)]


def pier():
    """髮夾出口到棧橋（2,160～2,400 公尺，兩側低護欄）：欄杆上的旗，土堤上的漁具與花叢。"""
    flags = [f'nobori_rail_{c}' for c in 'abcd']
    return [row(-1, 2176, 2392, 18, -0.52, *flags, on='wall', lift=-0.01),
            row(1, 2185, 2392, 18, -0.52, *flags[2:], *flags[:2], on='wall', lift=-0.01),
            row(-1, 2172, 2392, 18, 4.6, 'crates_b', 'nets_a', 'anchor_a', 'rowboat_a'),
            row(1, 2168, 2392, 18, 4.6, 'rowboat_a', 'crates_a', 'nets_a', 'anchor_a'),
            row(-1, 2166, 2392, 9, 1.8, 'bloom_a', 'bloom_b'),
            row(1, 2164, 2392, 9, 1.8, 'bloom_b', 'bloom_a')]


def beach():
    """海灣沙灘（2,430～2,594 公尺，兩側開放、車開得到）：0.9 公尺以下、沒有碰撞的矮東西；圍欄外才放高的。"""
    k = dict(on='open', slope=True)
    return [*(row(s, a, 2592, 10, 3.0, *kinds, wide=1.3, **k) for s, a, kinds in ((-1, 2446, ('shade_low_a', 'toys_a', 'shade_low_b', 'toys_c')), (1, 2446, ('shade_low_b', 'toys_d', 'shade_low_a', 'toys_b')))),
            *(row(s, a, 2592, 11, 9.0, *kinds, wide=1.3, **k) for s, a, kinds in ((-1, 2446, ('toys_b', 'shade_low_a', 'toys_d', 'shade_low_b')), (1, 2450, ('toys_c', 'shade_low_b', 'toys_a', 'shade_low_a')))),
            *(row(s, a, 2592, 14, 15.5, 'shade_low_b', 'bloom_low_a', 'shade_low_a', 'bloom_low_b', **k) for s, a in ((-1, 2450), (1, 2454))),
            *(row(s, a, 2592, 14, 5.8, 'bloom_low_a', 'bloom_low_b', wide=1.3, **k) for s, a in ((-1, 2452), (1, 2451))),
            row(-1, 2440, 2590, 14, 0, 'lounge_a', 'nobori_a', 'fishstall_a', 'lounge_b', 'nobori_c', on='fence'),
            row(1, 2470, 2592, 6, 0, 'lounge_b', 'palm_b', 'nobori_b', 'fishstall_b', 'lounge_a', 'palm_c', 'nobori_d', 'fishstall_a', on='fence')]


def village():
    """漁村窄巷（2,594～2,990 公尺，兩側護牆）：小屋一間接一間不重複，中間是曬魚架、漁船、漁具，頭上跨路串旗。"""
    H = [f'cottage_{c}' for c in 'abcde']
    F = ('fishrack_a', 'rowboat_b', 'crates_b', 'fishrack_a', 'nets_a')
    wall = dict(on='wall', lift=1.04)
    low = dict(on='open', slope=True)
    return [row(-1, 2606, 2836, 14, 12.2, *(H[i] for i in (0, 1, 4, 2, 3))),
            row(1, 2600, 2962, 14, 12.2, *(H[i] for i in (2, 0, 3, 1, 4))),
            row(-1, 2599, 2832, 14, 3.9, *F),
            row(1, 2607, 2984, 14, 3.9, *F[2:], *F[:2]),
            row(-1, 2599, 2832, 14, 1.4, 'bloom_a', 'bollards_a', 'bloom_b'),
            row(1, 2607, 2984, 14, 1.4, 'bollards_a', 'bloom_b', 'bloom_a'),
            # 彎內側（2,836～2,884）與捷徑圍起來的小島（2,926～2,976）：車會越過這裡看到對面護牆的字，東西避開那幾條視線
            row(-1, 2842, 2882, 9, 1.2, 'bollards_a'),
            row(-1, 2942, 2943, 9, 6.5, 'nobori_a'),
            row(-1, 2952, 2974, 9, 6.5, 'nobori_a', 'anchor_a', 'crates_a'),  # 小島靠捷徑那一側，不在看對面字的視線上
            row(-1, 2912, 2918, 6, 18, 'anchor_a', 'nobori_a'),  # 捷徑外側
            # 捷徑進出口（車開得到）：矮東西
            *(row(-1, a, b, 6, off, 'bloom_low_a', 'toys_a', 'bloom_low_b', **low) for a, b in ((2892, 2910), (2984, 3010)) for off in (9.0, 11.5)),
            # 看台與維修站前面沒有空地：旗插在護牆頂
            row(-1, 3024, 3074, 12, -0.35, 'nobori_a', 'nobori_b', 'nobori_c', 'nobori_d', **wall),
            row(1, 3018, 3074, 12, -0.35, 'nobori_c', 'nobori_d', 'nobori_a', 'nobori_b', **wall),
            row(-1, 3010, 3032, 10, 1.4, 'bloom_a', 'bollards_a'),
            row(1, 2992, 3030, 10, 1.4, 'bollards_a', 'bloom_b', 'bloom_a'),
            *(row(1, s, s, 9, 0, 'arch_flags_a', on='span') for s in (2622, 2662, 2690, 2742, 2782, 2806, 2862)),
            row(-1, 2612, 2832, 28, 1.0, 'nobori_a', 'nobori_b', 'nobori_c', 'nobori_d'),
            row(1, 2620, 2984, 28, 1.0, 'nobori_c', 'nobori_d', 'nobori_a', 'nobori_b'),
            row(-1, 2604, 2836, 17, 18.5, 'palm_b', 'palm_c', 'palm_a'),
            row(1, 2608, 2984, 17, 18.5, 'palm_c', 'palm_a', 'palm_b')]


# 右側四處輪胎牆（有碰撞、不能搬）各擋住七個詞，改素面才不會露出「F COA」「GP」這種殘字：三連髮夾三處（Ken 2026-12-24 選 1A，US-042）、
# 最後一個彎（Ken 2026-12-24 選 2A，US-040）。頭尾對齊字與字的分隔，深藍、米白相間（跟捷徑兩旁沒有字的護牆同色），每處分成七格，兩頭都是深藍
PLAIN = ['#1b4f8f', '#f6f1e4', '#123a6b']
TYRE_BLANKS, TYRE_PANELS = [(1743.505, 1769.575), (1806.838, 1832.694), (2087.516, 2117.462), (2918.845, 2947.639)], 7


def tyre_blank():
    out = []
    for a, b in TYRE_BLANKS:
        e = [round(a + (b - a) * k / TYRE_PANELS, 3) for k in range(TYRE_PANELS + 1)]
        out += [{'side': 1, 'from': e[k], 'to': e[k + 1], 'color': PLAIN[k % 2]} for k in range(TYRE_PANELS)]
    return out


# 精細佈置（格式見 tools/blender/TRACK_V2.md 的 dressing）。只換畫面，路線與碰撞不變
DRESSING = {
    'note': '港口起跑直線到第一個彎、東岸公路、燈塔到三連髮夾的佈置，整條的懸崖與海（US-036、US-037、US-038）',
    # 整座島外圍切成岩壁直落到海（island_kit.py）；東岸公路到燈塔大彎貼著護欄外 4 公尺就是崖邊，坐在車上才看得到海
    'cliff': {'lip': 20, 'near': [{'side': -1, 'from': 300, 'to': 1290, 'lip': 4}],
              # 右彎外側（左手邊）的崖頭往海裡凸：開過來時看得到自己這一側的岩壁
              'heads': [{'side': -1, 's': 462, 'off': 31, 'r': 16.5, 'up': 7}, {'side': -1, 's': 700, 'off': 33, 'r': 18, 'up': 7},
                        {'side': -1, 's': 1050, 'off': 26, 'r': 21, 'up': 9, 'ease': 9}],  # 燈塔右邊那塊：放小攤與樹群當中景
              'stacks': [{'x': 302, 'z': 170, 'r': 7, 'h': 25, 'seed': 3, 'small': [15, -5]}]},
    'far_palm': {'kind': 'palm_far_a', 'off': 40},
    'skin_ground': ['arrow_sign_a'],  # 轉彎箭頭牌的底座要露在草地上
    # 0～282 公尺、三連髮夾右側與最後接回起點的直線是新字樣；282～1460 與 2164～2592 公尺沒有護牆，漁村從 2592 公尺起兩側都有字
    # arc：髮夾內圈的牆比路中間短很多，字照牆面實際長度排才不會被擠扁
    'walls': [{'to': 282, 'tex': 'wall', 'cap': '#123a6b', 'cuts': WALL_CUTS, 'plain': 0.0165}, {'to': 1460, 'tex': None},
              {'to': 2164, 'tex': 'wall', 'cap': '#123a6b', 'cuts': WALL_CUTS, 'plain': 0.0165, 'arc': True}, {'to': 2592, 'tex': None},
              {'to': 2990, 'tex': 'wall', 'cap': '#123a6b', 'cuts': WALL_CUTS, 'plain': 0.0165, 'arc': True},
              {'tex': 'wall', 'cap': '#123a6b', 'cuts': WALL_CUTS, 'plain': 0.0165}],
    # 棧橋的土堤蓋住左側 80～88 公尺的護牆（地形有碰撞、不能動）：這兩個詞留素面，才不會只露出半個字
    'walls_blank': [{'side': -1, 'from': 78.43, 'to': 88.60}, *tyre_blank()],
    'wall_plain': PLAIN,  # 捷徑巷弄兩旁沒有字的護牆：深藍、白相間
    'fence': {'rail': '#123a6b', 'plank': '#f6f1e4', 'post': '#c08a55'},
    'cut': [{'side': -1, 'from': -40, 'to': 285, 'off': 13}, {'side': 1, 'from': -40, 'to': 285, 'off': 13},
            {'side': -1, 'from': 2596, 'to': 3050, 'off': 17}, {'side': 1, 'from': 2600, 'to': 3050, 'off': 17}],  # 漁村：讓位給小屋
    # 大鯨魚直立探出海面：起點看過去，棧橋橫過肚子，臉、船長帽與水柱在橋面上方；海上的岩柱在 cliff 的 stacks
    'late': [{'kind': 'whale_a', 'x': 385, 'z': 2, 'y': -0.7, 'yaw': -82, 'scale': 2.85},
             # 海灣與漁村外的漁船（船底半公尺在水裡）
             *({'kind': f'boat_fish_{c}', 'x': x, 'z': z, 'y': -1.3, 'yaw': yaw, 'scale': 1.5}
               for c, x, z, yaw in (('a', 126, -318, 70), ('b', 30, -346, 115), ('a', 96, -352, 70), ('b', 156, -168, 30), ('a', -62, -312, 60), ('a', -100, -226, 150),
                                    ('b', -112, -206, 40), ('b', -196, -186, 120), ('a', -212, -96, 20)))],
    'rows': [
        # 第一排：貼著護牆的旗、三角旗、繫船柱與花叢；第二排：攤位、看台、木箱、漁網、小船
        row(-1, 6, 280, 24, 1.0, 'nobori_a', 'nobori_b', 'nobori_c', 'nobori_d'),
        row(1, 14, 280, 24, 1.0, 'nobori_c', 'nobori_d', 'nobori_a', 'nobori_b'),
        # 棧橋下兩側是陡土堤，地上放不下東西：旗插在護牆頂
        row(-1, 62, 100, 12, -0.35, 'nobori_b', 'nobori_a', 'nobori_d', 'nobori_c', on='wall', lift=1.04),
        row(1, 62, 100, 12, -0.35, 'nobori_d', 'nobori_c', 'nobori_b', 'nobori_a', on='wall', lift=1.04),
        row(-1, 14, 40, 13, 5.4, 'stand_a'),
        row(1, 20, 46, 13, 5.4, 'stand_a'),
        # 起點門兩旁的坡地（起跑畫面的左右兩邊）
        row(1, -14, 13, 9, 4.6, 'crates_b', 'rowboat_b', 'anchor_a', 'crates_a'),  # 小船架高：起跑格隔著護牆看得到船身
        row(-1, -14, 9, 9, 4.6, 'rowboat_a', 'crates_a', 'anchor_a'),
        row(1, -12, 15, 9, 10.5, 'palm_b', 'nets_a', 'palm_c'),
        row(-1, -12, 9, 9, 10.5, 'palm_c', 'nets_a', 'palm_a'),
        row(-1, 52, 278, 36, 5.4, 'fishstall_a', 'fishstall_c', 'fishstall_b'),
        row(1, 58, 278, 36, 5.4, 'fishstall_b', 'fishstall_a', 'fishstall_c'),
        row(-1, 62, 278, 18, 4.0, 'crates_a', 'nets_a', 'anchor_a', 'crates_b', 'rowboat_a', 'nets_a'),
        row(1, 68, 278, 18, 4.0, 'nets_a', 'crates_b', 'rowboat_a', 'crates_a', 'nets_a', 'anchor_a'),
        row(-1, 60, 276, 30, 1.2, 'bunting_a'),
        row(1, 72, 276, 30, 1.2, 'bunting_a'),
        row(-1, 10, 280, 12, 1.4, 'bollards_a', 'bloom_a', 'bloom_b'),
        row(1, 8, 280, 12, 1.4, 'bloom_b', 'bollards_a', 'bloom_a'),
        row(-1, 10, 280, 14, 10.5, 'palm_b', 'palm_c', 'palm_a'),
        row(1, 16, 280, 14, 10.5, 'palm_a', 'palm_b', 'palm_c'),
        row(-1, -36, 0, 12, 1.4, 'bloom_a', 'bollards_a', 'bloom_b'),
        row(1, -36, 0, 12, 1.4, 'bollards_a', 'bloom_b', 'bloom_a'),
        # 東岸公路靠山側的開放草坡（車開得到）：一律 0.9 公尺以下、沒有碰撞，順著坡擺；478～572 公尺是海蝕洞
        # 每 40 公尺一組：望遠鏡站在空位、旁邊大石頭，花叢沿路緣連成帶狀，後面再兩排
        *(r for a, b in ((302, 476), (574, 1112)) for r in verge(a, b)),
        # 圍欄後面（車到不了）有高度的中景：樹群夾小屋
        row(1, 300, 476, 11, 0, 'palm_b', 'palm_c', 'bungalow_a', 'palm_a', 'palm_b', on='fence'),
        row(1, 590, 860, 16, 0, 'palm_a', 'palm_c', 'bungalow_a', 'palm_b', on='fence'),
        # 燈塔右邊的崖頭（低護欄外）：小攤、旗、樹群
        row(-1, 1042, 1043, 9, 18, 'fishstall_a', scale=1.3),
        row(-1, 1032, 1072, 10, 13, 'nobori_a', 'nobori_c'),
        *(row(-1, a, 1076, 7, off, 'palm_b', 'palm_c', 'palm_a') for a, off in ((1053, 16), (1050, 23), (1034, 30))),
        # 盲坡與下坡掃彎（1116～1460 公尺兩側都是低護欄，車出不去）
        row(1, 1124, 1452, 36, 2.0, 'scope_a'),
        row(1, 1130, 1452, 12, 1.6, 'bloom_a', 'bloom_b', 'rock_b_skin'),
        row(1, 1136, 1452, 24, 5.5, 'rock_a_skin', 'bloom_b', 'nets_a', 'bloom_a'),
        # 三連髮夾：護牆後面的旗、三角旗、花叢、漁具與小攤
        row(1, 1466, 2160, 24, 1.0, 'nobori_a', 'nobori_c', 'nobori_b', 'nobori_d'),
        row(1, 1478, 2150, 42, 1.2, 'bunting_a'),
        row(1, 1486, 2150, 84, 5.4, 'fishstall_a', 'fishstall_b', 'fishstall_c'),
        row(1, 1470, 2156, 20, 4.2, 'crates_a', 'anchor_a', 'rowboat_a', 'crates_b', 'rock_a_skin'),
        row(1, 1464, 2158, 12, 1.4, 'bloom_a', 'bloom_b', 'bollards_a', 'bloom_b', 'bloom_a'),
        # 髮夾外側（左邊低護欄外）：只放矮的，不擋對面的景
        row(-1, 1300, 2150, 24, 1.8, 'bloom_b', 'rock_b_skin', 'bloom_a'),
        *pier(), *beach(), *village(),
    ],
}

c = Course('coast', name='斷崖海岸', theme='beach', look='coast', difficulty=3, laps=2,
           defaults=dict(w=7.5, bank=0, curb=1.0, wallL='wall', wallR='wall', run=3.0, edge='grass'),
           note='長賽道入門（規格 6.8）。由 tools/tracks/coast.py 產生，不要手改這個檔。')

# ---- 港口起跑直線（往東）
c.go(155, y=0, tag='start', w=9.5, run=4.0)
c.turn(80, -90, y=3, tag='t1', w=8.5, bank=5)                                   # → 往南
# ---- 東岸海岸公路：懸崖邊爬坡 S 彎 ×4（往南時左手邊是海：左側低護欄、右側山坡開放）
c.go(60, y=8, tag='coast_rd', w=7.5, bank=0, wallL='rail', wallR='none', edge='grass')
c.turn(55, 45, y=13, tag='s1', bank=-6)
c.go(45, y=18)
c.turn(50, -70, y=24, tag='s2', bank=7)
c.go(70, y=29, tag='cave', tunnel=True)                                            # 海蝕洞：穿過海岬
c.turn(55, 55, y=34, tag='s3', bank=-6, tunnel=False)
c.go(40, y=38)
c.turn(60, -30, y=41, tag='s4', bank=4)
c.go(150, y=46, tag='cliff_st', bank=0, w=5.5)
c.go(60, y=52, tag='pre_light', w=8)
# ---- 南端海角燈塔 180° 大甩（最高的平台；內側草坡是捷徑①）
c.turn(70, -180, flat=True, tag='light', w=8.5, bank=6, wallL='rail', wallR='none')   # → 往北
# ---- 盲坡（先上後下）→ 下坡 S 掃彎
c.go(60, y=55, tag='crest', w=8.5, bank=0, wallL='rail', wallR='rail')
c.go(70, y=50, tag='blind', w=8)
c.turn(120, 35, y=45, tag='sweep1', bank=-9, w=8)
c.turn(120, -35, y=41, tag='sweep2', bank=9)
# ---- 三連下坡髮夾（腿往東西走，整體往北下山；髮夾本身平）
c.turn(42, 90, y=39, tag='hp_in', w=7.5, bank=-7)                                 # → 往西
c.go(95, y=31, tag='leg1', bank=0, wallL='rail', wallR='wall')
c.turn(30, -180, flat=True, tag='hp1', bank=6, w=8)                                   # → 往東
c.go(95, y=24, tag='leg2', bank=0, w=7.5)
c.turn(30, 180, flat=True, tag='hp2', bank=-6, w=8)                                   # → 往西
c.go(95, y=18, tag='leg3', bank=0, w=7.5)
c.turn(30, -180, flat=True, tag='hp3', bank=6, w=8)                                   # → 往東
c.go(60, y=16, tag='leg4', bank=0, w=7.5)
c.turn(48, 90, y=14, tag='hp_out', bank=-6, w=8)                                      # → 往北
# ---- 從高處跨過起跑直線（棧橋）→ 海蝕洞（下坡隧道）→ 出洞起跳 → 飛越海灣
c.go(None, free=True, y=10, tag='bridge', w=8, bank=0, wallL='rail', wallR='rail')
c.go(25, y=12.5, tag='ramp', w=7.5)
c.go(18, y=10, tag='jump', gap=True)
c.go(48, y=3, tag='land', w=10, wallL='none', wallR='none', edge='sand')
# ---- 北邊沙灘（開放沙地、椰林）
c.turn(70, 90, y=2, tag='beach1', w=8, bank=-6)                                 # → 往西
c.go(None, free=True, y=2, tag='beach_st', bank=0)
# ---- 西邊漁村窄巷（直角彎、全牆、半寬 5.5）
c.turn(36, 90, y=2, tag='v1', w=7, bank=0, wallL='wall', wallR='wall', run=1.0, edge='grass')  # → 往南
c.go(50, y=2, tag='v_st1')
c.turn(36, -90, y=2, tag='v2')                                                   # → 往西
c.go(45, y=2, tag='v_st2')
c.turn(36, 90, y=1, tag='v3')                                                    # → 往南
c.go(60, y=1, tag='v_out', w=7.5, run=3.0)
c.turn(45, 90, y=0, tag='final', w=8.5, bank=-6, run=4.0)                        # → 往東接起跑直線
c.go(105, y=0, tag='to_start', w=9.5, bank=0)

if '--sketch' in sys.argv:
    print(c.sketch())
    sys.exit()
c.close()
c.write()
# ---- 加速帶（4 個）
c.boost('light', 0.62, d=3.5, len=10, w=2.5)        # 燈塔大甩彎心內側
c.boost('leg4', 0.3, d=0, len=10, w=3)              # 第三個髮夾出口
c.boost('bridge', 0.9, d=0, len=12, w=3.5)          # 跳台助跑
c.boost('v_out', 0.5, d=0, len=10, w=2.5)           # 漁村出口
# ---- 捷徑①：燈塔大甩內側的草坡小徑（土路、無牆）
p0, pm, p1 = c.pos('pre_light', 0.85), c.pos('light', 0.5, d=40), c.pos('crest', 0.15)
c.shortcut('pre_light', 'crest', via=[c.pos('pre_light', 1.0, d=19), c.pos('light', 0.5, d=31), c.pos('crest', 0.0, d=19)], w=4, surf='dirt', ffrac=0.75, tfrac=0.35, edge='grass', wall='none')
# ---- 捷徑②：漁村出口的巷弄斜切最後一個左彎（土路、半寬 3.5）
c.shortcut('v_out', 'to_start', via=[c.pos('final', 0.5, d=-30)], w=3.5, surf='dirt', ffrac=0.5, tfrac=0.12, edge='grass', wall='wall')
# ---- 地標
c.prop('lighthouse', 'light', 0.5, d=-30)
c.extra['dressing'] = DRESSING
# ---- 海面要挖掉的低窪地：兩個彎的路面往內傾，最低處比海面還低。四邊都要落在高過海面的地上（build_track2.py 會檢查）
c.extra['dry'] = [
    [123, 5, 194, 27],      # 第一個彎右側
    [-138, -43, -107, -6],  # 終點前最後一個彎左側
]
c.write()
print(c.sketch())
c.report_tags()
