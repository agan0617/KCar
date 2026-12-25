"""把 GLB 裡的資料換成比較小的格式（畫面看不出差別），建置腳本匯出後呼叫。

- 法線：每軸 32 位元小數 → 8 位元（KHR_mesh_quantization，three.js 直接支援）
- 頂點色：32 位元小數 → 16 位元
- 索引：用不到 32 位元的改 16 位元
- 內容完全一樣的資料只存一份
- tight（檔案很緊的賽道才開）：貼圖座標整份落在 0～1 的改 16 位元；byte_colors 點名的物件頂點色改 8 位元（上面還疊岩石紋理，看不出階梯）；
  沒有貼圖的物件材質（P_ 開頭、護牆頂蓋）不存貼圖座標（路面、加速帶的貼圖是遊戲另外貼的，要留著）

用法：slim('assets/sakura.glb')；單獨跑：python glb_slim.py <glb>
"""
import json
import struct
import sys

import numpy as np

FMT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WID = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def slim(path, tight=False, byte_colors=()):
    raw = open(path, 'rb').read()
    n = struct.unpack_from('<I', raw, 12)[0]
    g = json.loads(raw[20:20 + n])
    body = raw[28 + n:]
    acc, bvs = g['accessors'], g['bufferViews']
    for m in g['materials']:  # 匯入再匯出後，鏤空材質的透明度偶爾變成 0.5，剛好卡在門檻上，畫面會變成一片雜點
        q = m.get('pbrMetallicRoughness', {})
        if m.get('alphaMode') == 'MASK' and q.get('baseColorFactor', [1] * 4)[3] == 0.5:
            q['baseColorFactor'][3] = 1

    def read(a):
        v = bvs[a['bufferView']]
        w, t = WID[a['type']], np.dtype(FMT[a['componentType']])
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = v.get('byteStride') or w * t.itemsize
        rows = np.frombuffer(body, np.uint8, count=st * (a['count'] - 1) + w * t.itemsize, offset=o)
        idx = np.arange(a['count'])[:, None] * st + np.arange(w * t.itemsize)[None]
        return rows[idx].copy().view(t).reshape(a['count'], w)

    if tight:
        for m in g['meshes']:
            for p in m['primitives']:
                mt = g['materials'][p['material']]
                if mt['name'].startswith(('P_', 'WallBannerCap')) and 'Texture' not in json.dumps(mt):
                    p['attributes'].pop('TEXCOORD_0', None)
        used = sorted({i for m in g['meshes'] for p in m['primitives'] for i in (p['indices'], *p['attributes'].values())}
                      | {i for n_ in g['nodes'] for i in n_.get('extensions', {}).get('EXT_mesh_gpu_instancing', {}).get('attributes', {}).values()})
        at = {old: new for new, old in enumerate(used)}
        g['accessors'] = acc = [acc[i] for i in used]
        for m in g['meshes']:
            for p in m['primitives']:
                p['indices'] = at[p['indices']]
                p['attributes'] = {k: at[i] for k, i in p['attributes'].items()}
        for n_ in g['nodes']:
            q = n_.get('extensions', {}).get('EXT_mesh_gpu_instancing', {}).get('attributes', {})
            q.update({k: at[i] for k, i in q.items()})
    role, byte = {}, set()
    for m in g['meshes']:
        for p in m['primitives']:
            role[p['indices']] = 'index'
            for k, i in p['attributes'].items():
                role[i] = k
                if k == 'COLOR_0' and m['name'] in byte_colors:
                    byte.add(i)
    out, new_bv, seen = bytearray(), [], {}

    def store(data, stride=None, target=None):
        key = (data, stride, target)
        if key not in seen:
            while len(out) % 4:
                out.append(0)
            v = {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(data)}
            if stride:
                v['byteStride'] = stride
            if target:
                v['target'] = target
            out.extend(data)
            seen[key] = len(new_bv)
            new_bv.append(v)
        return seen[key]

    quant = False
    for i, a in enumerate(acc):
        d, r, stride = read(a), role.get(i), None
        target = {'index': 34963, None: None}.get(r, 34962)
        if r == 'NORMAL' and a['componentType'] == 5126:
            q = np.clip(np.rint(d * 127), -127, 127).astype(np.int8)
            d, stride, quant = np.hstack([q, np.zeros((len(q), 1), np.int8)]), 4, True  # 每筆補滿 4 位元組才對得齊
            a.update(componentType=5120, normalized=True)
            a.pop('min', None), a.pop('max', None)
        elif i in byte and a['componentType'] in (5126, 5123):
            q = np.clip(d / (65535 if a['componentType'] == 5123 else 1), 0, 1)
            q = q if q.shape[1] == 4 else np.hstack([q, np.ones((len(q), 1))])
            d = np.rint(q * 255).astype(np.uint8)
            a.update(componentType=5121, normalized=True, type='VEC4')
            a.pop('min', None), a.pop('max', None)
        elif tight and r == 'TEXCOORD_0' and a['componentType'] == 5126 and d.min() > -1e-4 and d.max() < 1 + 1e-4:
            d, quant = np.rint(np.clip(d, 0, 1) * 65535).astype(np.uint16), True
            a.update(componentType=5123, normalized=True)
            a.pop('min', None), a.pop('max', None)
        elif r == 'COLOR_0' and a['componentType'] == 5126:
            q = np.rint(np.clip(d, 0, 1) * 65535).astype(np.uint16)
            d = q if q.shape[1] == 4 else np.hstack([q, np.full((len(q), 1), 65535, np.uint16)])
            a.update(componentType=5123, normalized=True, type='VEC4')
            a.pop('min', None), a.pop('max', None)
        elif r == 'index' and a['componentType'] == 5125 and d.max() < 65535:
            d = d.astype(np.uint16)
            a['componentType'] = 5123
        a.pop('byteOffset', None)
        a['bufferView'] = store(d.tobytes(), stride, target)
    for im in g.get('images', []):
        v = bvs[im['bufferView']]
        o = v.get('byteOffset', 0)
        im['bufferView'] = store(body[o:o + v['byteLength']])
    while len(out) % 4:
        out.append(0)
    g['bufferViews'], g['buffers'] = new_bv, [{'byteLength': len(out)}]
    if quant:
        for k in ('extensionsUsed', 'extensionsRequired'):
            g[k] = sorted(set(g.get(k, [])) | {'KHR_mesh_quantization'})
    js = json.dumps(g, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    js += b' ' * (-len(js) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(js) + len(out)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
        f.write(struct.pack('<II', len(out), 0x004E4942) + out)
    return len(raw), 28 + len(js) + len(out)


if __name__ == '__main__':
    print(slim(sys.argv[1]))
