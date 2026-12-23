"""把 GLB 裡的資料換成比較小的格式（畫面看不出差別），建置腳本匯出後呼叫。

- 法線：每軸 32 位元小數 → 8 位元（KHR_mesh_quantization，three.js 直接支援）
- 頂點色：32 位元小數 → 16 位元
- 索引：用不到 32 位元的改 16 位元
- 內容完全一樣的資料只存一份

用法：slim('assets/sakura.glb')；單獨跑：python glb_slim.py <glb>
"""
import json
import struct
import sys

import numpy as np

FMT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
WID = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def slim(path):
    raw = open(path, 'rb').read()
    n = struct.unpack_from('<I', raw, 12)[0]
    g = json.loads(raw[20:20 + n])
    body = raw[28 + n:]
    acc, bvs = g['accessors'], g['bufferViews']

    def read(a):
        v = bvs[a['bufferView']]
        w, t = WID[a['type']], np.dtype(FMT[a['componentType']])
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = v.get('byteStride') or w * t.itemsize
        rows = np.frombuffer(body, np.uint8, count=st * (a['count'] - 1) + w * t.itemsize, offset=o)
        idx = np.arange(a['count'])[:, None] * st + np.arange(w * t.itemsize)[None]
        return rows[idx].copy().view(t).reshape(a['count'], w)

    role = {}
    for m in g['meshes']:
        for p in m['primitives']:
            role[p['indices']] = 'index'
            for k, i in p['attributes'].items():
                role[i] = k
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
