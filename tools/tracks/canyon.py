"""楓紅峽谷（規格 6.9）：8 字形。
溪谷底起跑直線（往東）→ 沿溪高速掃彎 → 右轉往南 → 三連髮夾之字坡爬上斷崖 → 崖頂楓林平台約 140° 長甩 →
吊橋往北跨過峽谷（橋下是剛才的溪邊路）→ 盲坡 → 瀑布旁下坡彎 → 岩洞（下坡隧道）→ 跳台飛越溪流 → 楓林 S 彎 → 回起跑直線。
用法：python tools/tracks/canyon.py [--sketch]  → tools/blender/canyon_layout.json、tmp_layout/canyon_sketch.png
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from layout_lib import Course  # noqa: E402

WALL_CUTS = [0.0065, 0.3628, 0.6558]  # 護牆字樣貼圖上，字與字之間的分隔條
LETTERS = {'tex': 'wall', 'cap': '#4a2a1c', 'cuts': WALL_CUTS, 'plain': 0.0165}
PLAIN = ['#9c1c20', '#fbf1d9', '#4a2a1c']  # 沒有字的護牆：深紅、米白相間，深棕頂蓋
# 三連髮夾與最後一個彎右側輪胎牆後面的護牆（沿線公尺）：換成素面，才不會只露出半個字；頭尾是字與字之間的分隔（沿路中間量，護牆寬度一改就要重算）
TYRE_BLANKS, TYRE_PANELS = [(804.418, 834.714), (1180.185, 1208.259), (1246.554, 1277.934), (3344.319, 3376.107)], 7

END_BLANKS = [(888.93, 890.2), (1479.0, 1481.96), (1666.91, 1672.5)]  # 左側護牆的盡頭剩不到一個詞：照字樣的底色收邊，不留半個字


# 村口兩側護牆的開頭（著陸坡接過來的地方）：地面比牆腳高，會蓋住字的下半截。[沿牆面的公尺數, 整面牆往上抬幾公尺]，碰撞的頂端跟著抬
WALL_LIFTS = [{'side': -1, 'at': [[3006.1, 1.04], [3009.7, 0.57], [3013.2, 0.16], [3017.2, 0.0]]},
              {'side': 1, 'at': [[3006.1, 0.36], [3009.7, 0.2], [3013.2, 0.0]]}]


def wall_blanks():
    out = [{'side': -1, 'from': a, 'to': b} for a, b in END_BLANKS]
    for a, b in TYRE_BLANKS:
        e = [round(a + (b - a) * k / TYRE_PANELS, 3) for k in range(TYRE_PANELS + 1)]
        out += [{'side': 1, 'from': e[k], 'to': e[k + 1], 'color': PLAIN[k % 2]} for k in range(TYRE_PANELS)]
    return out


FLAGS = [f'nobori_{c}' for c in 'abcd']


def row(side, a, b, step, off, *kind, **k):
    return {'side': side, 'from': a, 'to': b, 'step': step, 'off': off, 'kind': list(kind), **k}


def market():
    """起跑直線的秋收市集（3,429 公尺過起點線到 170 公尺，兩側護牆外）。
    第一排：貼著護牆的旗、三角旗、菊花與落葉；第二排：看台、栗子攤、柿子攤、乾草堆、南瓜車、水果箱、柴堆。"""
    A = ('hay_b', 'crates_a', 'pumpkins_a', 'firewood_a', 'hay_a')
    out = []
    for side, k in ((-1, 0), (1, 1)):
        for a, b in ((-104, -4), (8, 168)):
            out += [row(side, a + 4 + 6 * k, b, 24, 1.0, *FLAGS[2 * k:], *FLAGS[:2 * k]),
                    row(side, a + 15 + 8 * k, b, 32, 1.2, 'bunting_a')]
        out += [row(side, 16 + 5 * k, 48, 13, 5.4, 'stand_a'),
                row(side, 56 + 9 * k, 168, 34, 5.4, *(f'stall_{c}' for c in ('acb' if k else 'bac'))),
                row(side, -98 + 12 * k, -60, 34, 5.4, *(f'stall_{c}' for c in ('cab' if k else 'abc'))),
                *(row(side, a + 5 * k, b, 11, 4.4, *A[2 * k:], *A[:2 * k]) for a, b in ((-103, -4), (6, 168))),
                *(row(side, a + 3 * k, b, 7, 1.4, 'bloom_a', 'leaves_a', 'bloom_b', 'leaves_b') for a, b in ((-104, -3), (7, 168))),
                *(row(side, a + 4 * k, b, 15, 9.5, *A[k:], *A[:k]) for a, b in ((-102, -4), (8, 168)))]
    return out


ISLES = [(a + da, n, off, kind) for a in (1712, 1780, 1802, 1828) for da, n, off, kind in (
    (0, 1, 2.2, ('mums_low_f',)), (2, 1, 5.0, ('mums_low_g',)), (-4, 1, 4.2, ('mums_low_e',)), (7, 1, 3.4, ('mums_low_e',)))]


def bands():
    """溪谷、三連髮夾、崖頂（170～1,862 公尺）連成帶狀的花草與落葉（US-046）。
    路肩上一條落葉；護牆外種高的菊花（從車上看得到牆頂以上），低護欄外只種矮的、留視野；溪邊用石頭與蘆葦遮住水線。"""
    M, S = ('mums_a', 'mums_b', '', 'mums_c', 'stones_low_a', 'mums_b', '', 'mums_a', 'mums_c', ''), ('mums_low_a', 'mums_low_b', '', 'mums_low_c', 'reeds_low_a')  # ''＝留一個空檔
    D = ('drift_a', 'drift_b', 'drift_c')

    def band(side, a, b, at, off, gap, *kind, **k):
        return {'side': side, 'from': a, 'to': b, 'at': at, 'off': off, 'gap': gap, 'kind': list(kind), **k}
    SKIP = {1: [982, 987, 1373, 1378]}  # 隔著路面的起伏，這幾件會擋到遠處護牆的字
    FULL = {-1: [[1840, 1870]], 1: [[790, 840], [1160, 1285], [1415, 1455], [1650, 1675]]}  # 路肩上放不了落葉的路段，牆外就不留空檔
    out = []
    for side, a, b, tall in ((1, 170, 1667, True), (-1, 648, 886, True), (-1, 886, 1480, False), (-1, 1480, 1672, True), (-1, 1672, 1862, False)):
        out += [band(side, a, b, 'shoulder', 1.0, -1.2, *D[::side], loose=1, rough=0.2, skip=SKIP.get(side, [])),
                band(side, a + (3 if a == 170 else 0), b, 'behind', 1.05, -0.2, *(M[::side] if tall else S[::side]), small=['mums_low_a', 'mums_low_b', 'mums_low_c'], loose=0.5, full=FULL.get(side, []), vary=0.6 if tall and side > 0 else 0)]
    PIER_FRONT = [506, 511, 516, 521, 526, 531, 536, 541]  # 橋柱基座前面不放石頭，從 12% 處才看得到平整的底部
    return out + bands3(band, D) + [
        band(1, 374, 387, 'shoulder', 1.0, 0.1, *D, rough=0.2, wide=0.5),  # 路肩起伏大，用短一點的補
        # 溪邊開放河灘（左側，車開得到）：路肩邊的落葉與矮菊花，水線上的石頭與蘆葦，水面上的水花
        band(-1, 170, 646, 'open', -1.0, -1.2, *D, loose=1, rough=0.2),
        band(-1, 172, 646, 'open', 1.5, 4.5, 'stones_low_a', 'drift_b', 'reeds_low_a', 'drift_a', rough=0.25, loose=1, skip=[326, *PIER_FRONT]),
        band(-1, 170, 646, 'shore', 0, 0.2, 'stones_low_a', 'reeds_low_a', 'stones_low_b', 'reeds_low_b', water=0.75, rough=0.45, skip=[326, *PIER_FRONT]),
        # 吊橋前後岸邊起伏大，用短一點的
        band(-1, 425, 546, 'shore', 0, 0.1, 'stones_low_b', 'stones_low_a', 'reeds_low_a', water=0.7, rough=0.45, wide=0.5),
        band(-1, 172, 646, 'shore', 0, 1.0, 'reeds_low_b', 'reeds_low_a', 'stones_low_a', water=1.9, rough=0.45, skip=[326, *PIER_FRONT]),
        band(-1, 170, 646, 'stream', 0, 0.6, 'ripple_a', 'ripple_b', water=2.6),
        band(-1, 426, 566, 'stream', 0, -0.4, 'ripple_a', water=1.3, wide=0.5),  # 12% 處前方那一段溪面窄，用短一點的深藍水紋
        band(-1, 428, 566, 'stream', 0, 2.2, 'ripple_a', water=3.0, wide=0.5),
        band(-1, 171, 646, 'stream', 0, 2.0, 'ripple_b', 'ripple_a', water=6.5),
        # 370～545 公尺的溪床沒有水：石頭、蘆葦、落葉
        *(band(-1, a, 545, 'open', off, g, *kind, rough=0.3, skip=PIER_FRONT) for a, off, g, kind in ((372, 9.5, 2.0, ('stones_low_a', 'reeds_low_b', 'stones_low_b')), (374, 13.5, 3.5, ('reeds_low_a', 'stones_low_b', 'drift_a')))),
        # 長甩內側的開放草坡（右側，車開得到）
        band(1, 1671, 1862, 'open', -1.2, -1.2, *D, loose=1, rough=0.2),
        band(1, 1679, 1862, 'open', 0.4, 6.0, *D[::-1], loose=1, rough=0.25),  # 落葉帶局部往草地散開
        band(1, 1680, 1862, 'open', 6.8, 5.0, *D, rough=0.25, loose=1),
        # 三叢主花叢：前後兩排錯開併成一大叢，中間高、外圍低，叢與叢之間留草地
        *(band(1, a, a + n * 6, 'open', off, -0.6, *kind, rough=0.35) for a, n, off, kind in ISLES)]


def bands3(band, D):
    """稜線、吊橋、瀑布彎、跳台到楓林小村（1,862～3,429 公尺，US-047）。橋面、岩洞、缺口不放。"""
    T = ('mums_a', '', 'mums_b', '', '', 'mums_c', 'stones_low_c', '')              # 護牆外：高的菊花
    W = ('mums_low_a', '', 'stones_low_c', 'mums_low_b', '', 'mums_low_c', '')     # 低護欄外：只種矮的，留視野
    O = ('stones_low_c', 'drift_b', 'mums_low_e', 'drift_a', 'stones_low_d', 'drift_c')
    LOW = ['mums_low_a', 'mums_low_b', 'mums_low_c']
    out = []
    for side, a, b in ((-1, 1862, 2186), (1, 1862, 2186), (-1, 2281, 2376), (1, 2281, 2727), (-1, 2664, 2727), (-1, 2834, 2902), (1, 2834, 2902), (-1, 3013, 3429), (1, 3013, 3429)):
        out.append(band(side, a, b, 'shoulder', 1.0, -1.2, *D[::side], loose=1, rough=0.25, skip=[3317, 3320.3, 3324, 3328.2] if a == 3013 and side < 0 else []))  # 隔著路面起伏會擋到前面的字
    for side, a, b, kind in ((-1, 1862, 2105, W), (1, 1862, 2105, W[::-1]), (-1, 2105, 2180, T), (1, 2105, 2180, T[::-1]), (-1, 2290, 2376, T), (1, 2290, 2377, T[::-1]), (1, 2377, 2724, W),
                             (-1, 2699, 2724, T), (-1, 2836, 2900, T), (1, 2836, 2900, W), (-1, 3013, 3429, T), (1, 3013, 3429, T[::-1])):
        out.append(band(side, a, b, 'behind', 1.05, -0.2, *kind, small=LOW, loose=0.5, vary=0.4 if 'mums_a' in kind else 0, skip=[3014] if a == 3013 and side < 0 else [], full=[[3296, 3336] if side < 0 else [3336, 3384]] if a == 3013 else []))
    out += [*(band(1, a, a + 2, 'behind', 1.05, 0, 'mums_low_b', small=LOW) for a in (3350, 3362)), band(1, 3073, 3075, 'shoulder', 1.0, 0, 'drift_b', rough=0.4, wide=0.8)]  # 補箭頭牌、路肩起伏旁的空檔
    out += [band(s, a, b, 'fence', 2.6, 0.0, 'woodfence_a') for s, a, b in ((-1, 1880, 2100), (1, 1880, 2100), (1, 2384, 2720))]
    # 瀑布彎左側的開放草坡、著陸坡兩側：車開得到，只放矮的（花叢停在 2,998，不擋牆頭的字）
    out += [band(s, a, b if off < 0 or a < 2900 else 2998, 'open', off, g, *kind, loose=1, rough=0.25) for s, a, b in ((-1, 2378, 2662), (-1, 2921, 3012), (1, 2921, 3012))
            for off, g, kind in ((-1.0, -1.2, D), (1.8, 5.5, O), (6.5, 7.5, O[::-1]))]
    # 捷徑兩側（沿捷徑自己的公尺數）：矮石頭與落葉，把窄岩縫的邊界描出來
    out += [band(s, 5, 188, 'open', 1.6, 0.4, *(('stones_low_c', 'drift_a', 'stones_low_d', 'drift_b')[::s]), cut=0, rough=0.35, loose=0.3) for s in (-1, 1)]
    return out


def village():
    """楓林小村的街景（護牆外第一排）：燈籠柱、柴堆、栗子攤、旗。"""
    out = []
    for side, k in ((-1, 0), (1, 1)):
        out += [row(side, 3030 + 17 * k, 3420, 34, 2.5, 'lantern_post_a'), row(side, 3041 + 21 * k, 3420, 68, 1.0, *FLAGS[2 * k:], *FLAGS[:2 * k]),
                row(side, 3052 + 24 * k, 3400, 96, 5.2, *(('stall_c', 'firewood_a', 'hay_b') if k else ('firewood_a', 'stall_b', 'hay_b')))]
    return out


# 大松鼠：起跑正前方偏右的山坡上，五個零件擺在同一點，臉朝起跑格
SQUIRREL = [{'kind': f'squirrel_{p}', 'x': 330, 'z': 35, 'y': 27.0, 'yaw': -96, 'scale': 2.0} for p in ('base', 'body', 'face', 'acorn', 'tail')]

# 從崖頂平台會看到大松鼠的背面露出半截：在平台外側補幾棵樹擋住（起跑時看不到這裡）
SCREEN = [{'kind': k, 'x': x, 'z': z, 'yaw': w, 'scale': s} for k, x, z, w, s in (
    ('maple_orange_b', 522.6, 299.2, 0, 1.6), ('pine_a', 526.3, 294.8, 40, 1.5), ('maple_gold_b', 533, 288, 90, 1.6))]

# 溪谷、髮夾、崖頂的中景（170～1,862 公尺，US-046）：離路 20～70 公尺、車到不了、從追車鏡頭看得到的平緩地。(物件, x, z, 朝向[, 放大])；grove＝三棵一叢的楓樹（最後一欄換配色；_far＝離路 40 公尺以外，用省面的樹）
MID = (
    ('cabin_b', 166, -62, -16),
    ('grove_far', 222, 60, 2),
    ('grove_far', 373, -2, 4),
    ('grove_far', 405, 8, 5),
    ('lookout_a', 481, 31, -135, 1.35),  # 12% 處：吊橋右邊的坡頂，避開小地圖
    ('cabin_a', 708, -32, -45),
    ('grove_far', 690, -38, 9),
    ('grove_far', 727, -24, 10),
    ('cabin_b', 784, 28, -88),
    ('cabin_c', 747, 190, -177),
    ('grove_far', 729, 187, 14),
    ('cabin_b', 889, 101, -34),
    ('grove', 912, 110, 16),
    ('lookout_a', 960, 136, -77),
    ('grove_far', 944, 116, 18),
    ('cabin_a', 675, 237, 102),
    # 30% 處：岩壁頂的兩層木屋、坡腳的木屋，右側兩條髮夾之間的楓樹（那塊地太窄，放不下大岩石）
    ('maple_orange_b', 838, 193, 90, 1.1),
    ('cabin_c', 830.5, 256.5, 133, 1.2),
    ('cabin_a', 823, 230, 113, 1.15),
    ('maple_red_b', 851, 193, 40, 1.0),
    ('maple_gold_a', 826, 193, 160, 1.05),
    ('maple_orange_a', 818, 191, 0, 0.95),
    ('grove_far', 693, 232, 20),
    ('grove_far', 709, 291, 22),
    ('cabin_c', 945, 363, -148),
    ('grove_far', 922, 384, 24),
    ('grove', 852, 376, 25),
    ('grove_far', 834, 386, 27),
    ('cabin_b', 709, 309, 51),
    ('grove', 750, 391, 29),
    ('lookout_a', 568, 424, 99, 1.3),  # 50% 處的左前方
    ('grove_far', 618, 474, 32),
    ('grove_far', 550, 436, 33),
    ('cabin_a', 555, 413, 85, 1.15, 1.3),  # 墊高：從 50% 處越過護欄看得到門窗
    ('grove_far', 512, 386, 35),
)
# 獨立的大岩石：跟岩壁同一種砂岩
TORS = [
    {'x': 200, 'z': 64, 'r': 6.0, 'h': 8.5, 'seed': 2}, {'x': 333, 'z': -5, 'r': 4.2, 'h': 6.5, 'seed': 4}, {'x': 589, 'z': -69, 'r': 6.5, 'h': 9, 'seed': 8},
    {'x': 790, 'z': 66, 'r': 6, 'h': 9, 'seed': 13}, {'x': 693, 'z': 300, 'r': 7, 'h': 10, 'seed': 22}, {'x': 801, 'z': 387, 'r': 5, 'h': 7, 'seed': 27},
    {'x': 700, 'z': 466, 'r': 5.5, 'h': 8, 'seed': 31},
    # 吊橋、瀑布到楓林小村（US-047）
    {'x': 611, 'z': 154, 'r': 6, 'h': 11, 'seed': 41}, {'x': 581, 'z': -119, 'r': 6, 'h': 11, 'seed': 42}, {'x': 452, 'z': -167, 'r': 6, 'h': 12, 'seed': 43},
    {'x': 499, 'z': -367, 'r': 10, 'h': 24, 'seed': 46}, {'x': 549, 'z': -371, 'r': 9.5, 'h': 17, 'seed': 47},  # 瀑布兩旁一階一階矮下去的岩壁
    {'x': 394, 'z': -384, 'r': 5.5, 'h': 10, 'seed': 44}, {'x': 131, 'z': -293, 'r': 5.5, 'h': 9, 'seed': 45}]

# 稜線、吊橋、瀑布彎、跳台到楓林小村的中景（1,862～3,429 公尺，US-047）。村子的木屋相鄰兩棟樣式不同
MID3 = (
    ('grove_far', 497, 348, 40), ('grove', 588, 283, 41), ('grove_far', 505, 270, 42),
    ('cabin_b', 503, 234, 90), ('grove_far', 503, 206, 43), ('cabin_c', 603, 224, -90), ('grove_far', 615, 194, 44), ('grove_far', 603, 176, 45),
    ('grove_far', 487, 133, 46), ('lookout_a', 498, 106, 90), ('grove_far', 499, 85, 47),
    ('grove_far', 579, -97, 48), ('grove_far', 591, -147, 49), ('grove_far', 458, -127, 50),
    ('grove_far', 577, -217, 51), ('cabin_a', 577, -247, -80), ('grove_far', 586, -262, 52), ('grove_far', 568, -273, 53),
    ('cabin_c', 456, -385, -5), ('grove_far', 441, -394, 55), ('grove_far', 411, -383, 56), ('grove_far', 376, -384, 57),
    ('cabin_a', 353, -344, 35), ('grove_far', 324, -332, 58), ('grove', 361, -257, 59),
    ('grove_far', 161, -193, 60), ('grove_far', 161, -291, 61),
    # 村子左側（車子的左手邊，由遠到近）
    ('cabin_a', 45, -207, 175), ('grove_far', 66, -190, 64), ('grove_far', 12, -176, 65), ('cabin_c', -15, -165, -155), ('grove_far', -28, -141, 66),
    ('cabin_a', -40, -157, -168), ('grove_far', -62, -121, 67), ('cabin_c', -95, -154.7, 180), ('grove_far', -97, -124, 68),
    ('grove_far', -112, -127, 69), ('cabin_b', -131, -117, -92), ('grove_far', -118, -100, 70), ('cabin_c', -131, -94, -90),
    ('grove_far', -124, -76, 71), ('grove_far', -120, -50, 72), ('grove_far', -110, -62, 73),
    # 村子右側
    ('grove_far', 72, -291, 74), ('cabin_b', 32.5, -264, 15), ('grove_far', 9, -283, 75), ('cabin_c', -8, -241.5, 40), ('grove_far', -41, -244, 76),
    ('grove_far', -72, -228, 77), ('cabin_b', -95, -209, 0), ('grove_far', -122, -225, 78), ('cabin_c', -126, -204, 18), ('grove_far', -156, -212, 79),
    ('grove_far', -191, -174, 80), ('cabin_b', -180, -151, 70), ('grove_far', -203, -139, 81), ('cabin_c', -185, -119.5, 88), ('grove_far', -205, -105, 82), ('cabin_a', -185, -84, 90),
    ('grove_far', -205, -66, 83), ('cabin_b', -184.5, -50, 95), ('grove_far', -201, -30, 84), ('cabin_c', -174, -17, 118), ('grove_far', -180, 22, 85), ('cabin_a', -144, 15, 145), ('grove_far', -146, 41, 86),
)
PIER_POSTS = ((520.3, -53.0), (526.3, -53.0))  # 最上面那階平台上，兩根橋柱的方形柱座
# 吊橋橋柱的石砌基座（溪對岸岩壁前的兩根共用一座）：順著溪岸擺。車會從溪床開過來（在水面下，不會被送回），
# 所以照外形圍碰撞（solid，從溪床底到頂；基座三階各圍一圈，第一、三階的突出簷邊與最上面的兩個柱座另外圍；link 封住基座跟兩顆石頭之間的窄縫）。
# 左邊大石頭上半段每一圈的「底」貼著「頂」寫：牆在底下 0.6 公尺就開始擋（collision.js），這樣每個高度只有一圈在推車，兩三圈一起推會把車彈進對面的基座。靠路這邊的兩根是橋柱本身，碰撞跟著橋產生，不加基座
PIER_BASES = [{'kind': 'pier_base_a', 'x': 523.3, 'z': -53.0, 'y': -1.5, 'yaw': -23, 'scale': 1.0,
               'solid': {'grow': 0.25, 'bands': [[-6, 1.0, -3, 1], [1.0, 2.05, 1.7, 2.0, 0.02], [2.05, 6.75, 3, 5], [6.75, 9.8, 7.5, 8], [9.8, 10.25, 9.9, 10.2, 0.02],
                                   *([10.25, 11.05, 10.4, 10.9, 0.25, [x, z, 1.9]] for x, z in PIER_POSTS)],
                         'link': [[507.7, -56.5, 509.2, -55.9, -6, 0.9], [529.95, -50.1, 530.2, -50.0, -6, -0.08]]}},
              *({'kind': 'boulder_a', 'x': x, 'z': z, 'y': y, 'yaw': w, 'scale': k, 'solid': {'grow': 0.12, 'bands': b}} for x, z, y, w, k, b in (
                  (506.0, -57.6, -2.1, 130, 1.7, [[-6, -2.9, -4.5, -2.6], [-2.31, -1.45, -3.0, -1.2], [-0.86, -0.85, -1.31, 1.0], [-0.26, -0.25, -0.71, 1.0], [0.34, 0.35, -0.11, 1.0], [0.89, 0.9, 0.44, 1.0], [1.17, 1.18, 0.75, 1.0]]), (531.8, -50.0, -2.4, 80, 1.2, [[-6, -1.9, -4, -1.6, 0.02], [-1.9, -1.2, -1.7, -0.2, 0.02], [-1.2, -0.7, -1.15, -0.2], [-0.7, -0.35, -0.9, -0.2], [-0.35, -0.08, -0.45, -0.2]])))]


# 瀑布頂上的樹
FALL_TOP = [{'kind': k, 'x': x, 'z': z, 'y': y, 'yaw': w, 'scale': s} for k, x, z, y, w, s in (
    ('maple_red_far', 514.5, -368, 86.6, 0, 1.0), ('maple_gold_far', 533.5, -369, 85.2, 90, 1.0), ('pine_far', 521.5, -376, 92.6, 0, 0.7), ('maple_orange_far', 527, -377, 92.4, 200, 0.7))]


def middle():
    out, C = [], ('red', 'gold', 'orange')
    for kind, x, z, q, *sc in MID + MID3:
        if not kind.startswith('grove'):
            out.append({'kind': kind, 'x': x, 'z': z, 'yaw': q, 'scale': sc[0] if sc else 1.0, 'clear': 3.2 if kind.startswith(('maple', 'pine')) else 6.5, 'mid': True})
            if len(sc) > 1:
                out[-1]['lift'] = sc[1]
            continue
        for k, (dx, dz, form, sc) in enumerate(((0, 0, 'b', 1.15), (5.2, 2.4, 't', 1.0), (-3.6, 4.6, 'at'[q % 2], 1.05))):  # 高低、寬窄不同
            dx, dz = ((dx, dz), (-dz, dx), (-dx, -dz), (dz, -dx))[q % 4]
            out.append({'kind': f'maple_{C[(q + k) % 3]}_{form if kind == "grove" else "far"}', 'x': x + dx, 'z': z + dz, 'yaw': (q * 47 + k * 110) % 360, 'scale': sc, 'clear': 3.2, 'mid': True})
    return out


# 精細佈置（格式見 tools/blender/TRACK_V2.md 的 dressing）。只換畫面，路線不變；碰撞只多橋柱基座與旁邊兩顆石頭（solid）、村口護牆抬高的那幾公尺（walls_lift）
DRESSING = {
    'note': '整條的遠山、岩壁與楓樹，起點直線的佈置與大松鼠（US-045）；溪谷、三連髮夾到崖頂的護牆、花草帶與中景（US-046）；吊橋、瀑布、岩洞、跳台到楓林小村（US-047）',
    'lib': 'canyon',      # 自己的物件庫與護牆字樣。不能寫 look：會寫進 canyon_path.json，天空也會換掉
    'ground_far': 78,     # 離路 78 公尺以外的地形切粗
    'rock': {'from': 44, 'full': 52, 'foot': [{'side': -1, 'from': 1030, 'to': 1190}], 'tors': TORS},  # 這麼陡（度）的坡換成一層一層的紅色砂岩；foot＝沿岩腳擺碎石與落葉
    'trees': {'near': 28, 'pine': 0.08, 'mix': [[550, -306, 32]], 'settle': [1862, 150],  # mix：瀑布彎外側那一團樹打散顏色、樹冠抬高
              'clump': [[-270, -170, 125, 9]]},  # clump：3,181 公尺處正前方的空山坡，樹聚成幾叢
    # arc：髮夾內圈的牆比路中間短很多，字照牆面實際長度排才不會被擠扁
    'walls': [{'to': 182, **LETTERS}, {'to': 1862, **LETTERS, 'arc': True}, {'to': 2105, 'tex': None}, {'to': 2377, **LETTERS, 'coarse': True}, {'to': 3013, 'tex': None},
              {'to': 3429, **LETTERS, 'arc': True, 'coarse': True}, LETTERS],
    'walls_blank': wall_blanks(),
    'walls_lift': WALL_LIFTS,
    'wall_plain': PLAIN,  # 還沒印字的護牆
    'fence_spots': [{'x': 63.5, 'z': -258.2, 'r': 6, 'top': 0.35}],  # 著陸坡右側接回護牆的地方：木圍欄會蓋到護牆開頭的字
    'fence': {'rail': '#9c1c20', 'plank': '#fbf1d9', 'post': '#7a4a2c'},
    'cut': [{'side': s, 'from': -106, 'to': 170, 'off': 13} for s in (-1, 1)],  # 讓位給市集（只清沒有碰撞的）
    'late': SQUIRREL + SCREEN + PIER_BASES + FALL_TOP + middle(),
    'rows': market() + village(),
    'bands': bands(),
    'ground_plain': [42, '#b39b4c'],  # 遠處的草坡不疊草葉細紋：遠看會擠成一排排條紋
    'shade_near': {'scree_': 12, 'leaves_': 12, 'maple_': 26, 'pine_': 26},  # 省檔案（約 30 KB）：離路這麼遠以外的碎石、落葉、樹不畫貼地陰影（遊戲的影子照舊），車上看不出差別
    # 吊橋的橋塔與吊索、岩洞口的岩框、瀑布
    'scene': {'bridge': {'towers': [2181, 2290], 'low': 2.2}, 'cave': True,
              'fall': {'x': 524, 'z': -368, 'top': 86, 'rx': 17, 'rz': 12, 'w': 8, 'pool': [524, -348, 8, 7, 55.6], 'eye': [523.3, -181]}},
    'grass': 0.8,         # 草地加大範圍的金黃、赭紅、草綠變化
}

c = Course('canyon', name='楓紅峽谷', theme='autumn', difficulty=3, laps=2,
           defaults=dict(w=7.5, bank=0, curb=1.0, wallL='wall', wallR='wall', run=3.0, edge='grass'),
           note='秋天溪谷（規格 6.9）。由 tools/tracks/canyon.py 產生，不要手改這個檔。')

# ---- 溪谷底起跑直線（往東）＋沿溪高速掃彎（左手邊是溪：開放河灘）
c.go(170, y=0, tag='start', w=9.5, run=4.0)
c.turn(130, 30, y=1, tag='creek1', w=8.5, bank=-5, wallL='none', edge='sand')
c.go(50, y=2, bank=0)
c.turn(120, -45, y=2, tag='creek2', bank=6)
c.go(230, y=3, bank=0, tag='creek_st')
c.turn(130, 15, y=3, tag='creek3', bank=-3)
c.go(40, y=4, bank=0, w=8, wallL='wall')
# ---- 右轉往南、再左轉往東：進之字坡
c.turn(60, -90, y=6, tag='to_south', bank=6)                                      # → 往南
c.go(20, y=9, bank=0, tag='foot')
c.turn(56, 90, y=12, tag='to_east', bank=-6, w=8, run=5.0)                                      # → 往東
# ---- 三連髮夾之字坡（腿東西走、整體往南爬；髮夾本身平）
c.go(95, y=26, tag='leg1', bank=0, w=7.5, wallL='rail', wallR='wall', run=3.0)
c.turn(32, -180, flat=True, tag='hp1', w=8, bank=6)                               # → 往西
c.go(95, y=40, tag='leg2', bank=0, w=7.5)
c.turn(32, 180, flat=True, tag='hp2', w=8, bank=-6)                               # → 往東
c.go(95, y=53, tag='leg3', bank=0, w=7.5)
c.turn(32, -180, flat=True, tag='hp3', w=8, bank=6)                               # → 往西
# ---- 崖頂楓林平台：緩坡到頂 → 約 140° 長甩（內側碎石坡是捷徑①）
c.go(None, free=True, y=55, tag='plateau', bank=0, w=8, wallL='wall', wallR='wall')
c.turn(150, 50, y=61, tag='plat_l', bank=-3, w=8.5, run=3.0)
c.turn(80, -140, flat=True, tag='long', w=9, bank=7, wallL='rail', wallR='none', run=5.0)  # → 往北
# ---- 吊橋往北跨過峽谷（窄、兩側護欄；橋下是溪邊路）
c.go(60, y=62, tag='bridge_in', w=8.5, bank=0, wallL='rail', wallR='rail', run=3.0)
c.go(180, y=60, tag='bridge', w=6, run=1.0)
c.turn(100, 35, y=60, tag='after1', w=7.5, run=3.0, bank=-5, wallL='wall', wallR='wall')
c.turn(100, -35, y=61, tag='after2', bank=5)
c.go(150, y=61, tag='crest', bank=0, w=5.5)                                               # 盲坡（坡頂平、下坡緩）
# ---- 瀑布旁下坡彎（左彎；內側瀑布後窄岩縫是捷徑②）→ 岩洞（下坡隧道）
c.go(90, y=53, tag='pre_fall', w=7.5, wallL='none', wallR='rail')
c.turn(85, 130, y=42, tag='fall', w=8, bank=-7, wallL='none')                                   # → 往西北
c.go(70, y=36, tag='cave_in', bank=0, wallL='wall')
c.turn(150, -40, y=27, tag='cave', tunnel=True, w=7.5, bank=4)                    # 岩洞：緩右彎下坡
c.go(40, y=25, tag='cave_out', tunnel=False, bank=0)
# ---- 跳台飛越溪流（上坡起跳 → 缺口 → 著陸坡）
c.go(25, y=27.5, tag='ramp', w=8)
c.go(16, y=24.5, tag='jump', gap=True)
c.go(50, y=22, tag='land', w=10, wallL='none', wallR='none', edge='grass')
c.go(45, y=16, tag='runout', w=9)
# ---- 楓林 S 彎（下坡）→ 左轉往南 → 左轉往東接回起跑直線
c.turn(70, 40, y=15, tag='forest1', w=8, bank=-6, wallL='wall', wallR='wall')
c.go(40, y=13, bank=0)
c.turn(70, -40, y=11, tag='forest2', bank=6)
c.go(35, y=10, bank=0, tag='forest_st')
c.turn(60, 90, y=8, tag='to_south2', bank=-6, w=8.5)                                    # → 往南
c.go(None, free=True, y=5, bank=0, tag='descent')
c.turn(58, 90, y=1, tag='final', bank=-6, w=9)                                 # → 往東
c.go(100, y=0, tag='to_start', w=9.5, bank=0, run=4.0)

if '--sketch' in sys.argv:
    print(c.sketch())
    sys.exit()
c.close()
c.write()
# ---- 加速帶（4 個）
c.boost('hp1', 0.6, d=3.5, len=10, w=2.5)           # 第一個髮夾彎心內側
c.boost('long', 0.8, d=3.5, len=10, w=2.5)          # 崖頂長甩出口內側
c.boost('after2', 0.7, d=0, len=10, w=2.5)          # 過吊橋後
c.boost('cave_out', 0.5, d=0, len=12, w=3.5)        # 跳台助跑
# ---- 捷徑②：瀑布後的窄岩縫（土路、窄、兩側岩壁），切瀑布左彎的內側；高度沿兩端線性內插
ya, yb = c.pos('pre_fall', 0.65)[2], c.pos('cave_in', 0.35)[2]
vias = [c.pos('fall', f, d=dd) for f, dd in ((0.0, -22), (0.5, -37), (1.0, -19))]
vias = [(x, z, ya + (yb - ya) * k) for (x, z, _), k in zip(vias, (0.2, 0.5, 0.8))]
c.shortcut('pre_fall', 'cave_in', via=vias, w=3.5, surf='dirt', ffrac=0.65, tfrac=0.35, edge='grass', wall='none')# ---- 溪：沿溪邊路左側（開放河灘外）
segs = [('start', f / 4) for f in range(2, 5)] + [(tg, f / 4) for tg in ('creek1', 'creek2', 'creek_st', 'creek3') for f in range(0, 5)]
inner = [c.pos(tg, f, d=-18) for tg, f in segs]
outer = [c.pos(tg, f, d=-46) for tg, f in segs]
c.hazard('water', [(p[0], p[1]) for p in inner] + [(p[0], p[1]) for p in reversed(outer)], y=-1.5)
c.extra['dressing'] = DRESSING
c.write()
print(c.sketch())
c.report_tags()