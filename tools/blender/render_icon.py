"""用 assets\\kart.glb 算 App 圖示：icons\\icon-512.png、icon-192.png。改了車就重跑一次。
用法：<Blender>\\blender.exe -b --factory-startup -P tools\\blender\\render_icon.py -- .
圖檔裡記著算圖用的 kart.glb 的 SHA-256（PNG 的 tEXt 欄位 kart-sha256），測試靠它看圖示有沒有跟著車更新。
"""
import hashlib
import math
import os
import struct
import sys
import zlib

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ROOT = os.path.abspath(argv[0] if argv else '.')
KART = os.path.join(ROOT, 'assets', 'kart.glb')
SIZES = (512, 192)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=KART)
sc = bpy.context.scene

world = bpy.data.worlds.new('W')
world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.25, 0.55, 1.0, 1)
bg.inputs['Strength'].default_value = 1.0
sc.world = world

cam_data = bpy.data.cameras.new('Cam')
cam_data.lens = 50
cam = bpy.data.objects.new('Cam', cam_data)
sc.collection.objects.link(cam)
# 車頭朝遊戲 +Z ＝ Blender -Y；從右前方斜上方看
target = Vector((0, 0, 0.62))
cam.location = Vector((2.6, -3.6, 2.2))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
sc.camera = cam

sun = bpy.data.lights.new('Sun', 'SUN')
sun.energy = 3.5
so = bpy.data.objects.new('Sun', sun)
so.rotation_euler = (math.radians(45), math.radians(10), math.radians(30))
sc.collection.objects.link(so)

sc.render.engine = 'BLENDER_EEVEE_NEXT'
sc.render.film_transparent = False
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'


def tag_png(path, key, value):
    """在 PNG 檔頭（IHDR）後面插一個 tEXt 欄位。"""
    with open(path, 'rb') as f:
        b = f.read()
    body = b'tEXt' + key.encode('latin-1') + b'\0' + value.encode('latin-1')
    with open(path, 'wb') as f:
        f.write(b[:33] + struct.pack('>I', len(body) - 4) + body + struct.pack('>I', zlib.crc32(body)) + b[33:])


with open(KART, 'rb') as f:
    sha = hashlib.sha256(f.read()).hexdigest()
os.makedirs(os.path.join(ROOT, 'icons'), exist_ok=True)
for size in SIZES:
    out = os.path.join(ROOT, 'icons', f'icon-{size}.png')
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.render.filepath = out
    bpy.ops.render.render(write_still=True)
    tag_png(out, 'kart-sha256', sha)
    print('[icon] wrote', out)
