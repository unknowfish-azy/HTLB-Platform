# -*- coding: utf-8 -*-
"""把带多动画的 GLB 拆成「每个动画一个文件」，并盘点 morph target（口型）命名"""
import json
import os
import struct
import sys
import shutil

SRC = r'E:\Projects\GMTalker\model\gltf\animated\DunDun_animated.glb'
OUT_DIR = r'E:\Projects\GMTalker\model\gltf\animated\clips'


def load_glb(path):
    with open(path, 'rb') as f:
        d = f.read()
    magic, ver, total = struct.unpack_from('<4sII', d, 0)
    assert magic == b'glTF', magic
    off = 12
    js = None
    bin_ = None
    while off < total:
        clen, ctype = struct.unpack_from('<I4s', d, off)
        body = d[off + 8: off + 8 + clen]
        if ctype == b'JSON':
            js = json.loads(body.decode('utf-8'))
        elif ctype == b'BIN\x00':
            bin_ = body
        off += 8 + clen
    return js, bin_


def write_glb(path, js, bin_):
    # json chunk 需 4 字节对齐（空格填充）
    jb = json.dumps(js, separators=(',', ':')).encode('utf-8')
    pad = (4 - len(jb) % 4) % 4
    jb += b' ' * pad
    bb = bin_ + b'\x00' * ((4 - len(bin_) % 4) % 4)
    total = 12 + 8 + len(jb) + 8 + len(bb)
    out = bytearray()
    out += struct.pack('<4sII', b'glTF', 2, total)
    out += struct.pack('<I4s', len(jb), b'JSON')
    out += jb
    out += struct.pack('<I4s', len(bb), b'BIN\x00')
    out += bb
    with open(path, 'wb') as f:
        f.write(bytes(out))
    return total


def collect_accessors_from_mesh(js):
    """mesh 用到的 accessor：attributes + targets + indices"""
    acc = set()
    for m in js.get('meshes', []):
        for p in m.get('primitives', []):
            for v in p.get('attributes', {}).values():
                acc.add(v)
            for t in p.get('targets', []):
                for v in t.values():
                    acc.add(v)
            if 'indices' in p:
                acc.add(p['indices'])
    return acc


def collect_accessors_from_skin(js):
    acc = set()
    for s in js.get('skins', []):
        if 'inverseBindMatrices' in s:
            acc.add(s['inverseBindMatrices'])
    return acc


def remap(js, bin_, keep_anim):
    """保留全部场景资源 + keep_anim（动画名），重建紧凑 buffer。返回新 js/bin"""
    acc_keep = set()
    acc_keep |= collect_accessors_from_mesh(js)
    acc_keep |= collect_accessors_from_skin(js)

    anims = []
    if keep_anim is not None:
        for a in js.get('animations', []):
            if a.get('name') == keep_anim:
                for s in a['samplers']:
                    acc_keep.add(s['input'])
                    acc_keep.add(s['output'])
                anims = [a]
                break

    # images 走 bufferView
    bv_keep = set()
    for i in acc_keep:
        bv = js['accessors'][i].get('bufferView')
        if bv is not None:
            bv_keep.add(bv)
    for im in js.get('images', []):
        bv = im.get('bufferView')
        if bv is not None:
            bv_keep.add(bv)

    # 旧 -> 新 bufferView 映射 + 重建二进制
    order = sorted(bv_keep)
    new_bvs = []
    new_accs = []
    acc_old2new = {}
    bv_old2new = {}
    new_bin = bytearray()
    for old in order:
        bv = dict(js['bufferViews'][old])
        src_off = bv.get('byteOffset', 0)
        data = bin_[src_off: src_off + bv['byteLength']]
        while len(new_bin) % 4:
            new_bin += b'\x00'
        bv['byteOffset'] = len(new_bin)
        new_bin += data
        bv_old2new[old] = len(new_bvs)
        new_bvs.append(bv)

    for old in sorted(acc_keep):
        a = dict(js['accessors'][old])
        if a.get('bufferView') is not None:
            a['bufferView'] = bv_old2new[a['bufferView']]
        acc_old2new[old] = len(new_accs)
        new_accs.append(a)

    # 重建 meshes / skins
    def m(v):
        return acc_old2new[v]

    new_meshes = []
    for mesh in js.get('meshes', []):
        nm = dict(mesh)
        nps = []
        for p in mesh['primitives']:
            np_ = dict(p)
            np_['attributes'] = {k: m(v) for k, v in p['attributes'].items()}
            if 'targets' in p:
                np_['targets'] = [{k: m(v) for k, v in t.items()} for t in p['targets']]
            if 'indices' in p:
                np_['indices'] = m(p['indices'])
            nps.append(np_)
        nm['primitives'] = nps
        new_meshes.append(nm)

    new_skins = []
    for s in js.get('skins', []):
        ns = dict(s)
        if 'inverseBindMatrices' in ns:
            ns['inverseBindMatrices'] = m(ns['inverseBindMatrices'])
        new_skins.append(ns)

    new_images = []
    for im in js.get('images', []):
        ni = dict(im)
        if 'bufferView' in ni:
            ni['bufferView'] = bv_old2new[ni['bufferView']]
        new_images.append(ni)

    new_anims = []
    for a in anims:
        na = dict(a)
        na['samplers'] = [{'input': m(s['input']),
                           'output': m(s['output']),
                           **({'interpolation': s['interpolation']} if 'interpolation' in s else {})}
                          for s in a['samplers']]
        new_anims.append(na)

    njs = {
        'asset': js.get('asset', {'version': '2.0'}),
        'scene': js.get('scene', 0),
        'scenes': js.get('scenes', []),
        'nodes': js.get('nodes', []),
        'meshes': new_meshes,
        'skins': new_skins,
        'accessors': new_accs,
        'bufferViews': new_bvs,
        'buffers': [{'byteLength': len(new_bin)}],
    }
    for k in ('materials', 'textures', 'samplers'):
        if k in js:
            njs[k] = js[k]
    if new_images:
        njs['images'] = new_images
    if new_anims:
        njs['animations'] = new_anims
    if 'extensionsUsed' in js:
        njs['extensionsUsed'] = js['extensionsUsed']

    bb = bytes(new_bin) + b'\x00' * ((4 - len(new_bin) % 4) % 4)
    # bufferViews 的 byteLength 不变，buffers.byteLength 用对齐后长度
    njs['buffers'][0]['byteLength'] = len(bb)
    return njs, bb


def main():
    js, bin_ = load_glb(SRC)
    print('SRC animations:')
    for a in js.get('animations', []):
        nch = len(a['channels'])
        print('  - %-20s channels=%d samplers=%d' % (a.get('name'), nch, len(a['samplers'])))

    morph = []
    for m in js.get('meshes', []):
        p = m['primitives'][0]
        morph = (p.get('extras') or {}).get('targetNames', []) or []
        print('\nmesh morph targets: %d' % len(morph))
    kw = ['mouth', 'jaw', 'lip', 'teeth', 'tongue', 'viseme', 'aaa', 'iii',
          'uuu', 'eee', 'ooo', 'Fcl_', 'Face', 'kuchi', 'MTH']
    hit = [n for n in morph if any(k.lower() in n.lower() for k in kw)]
    print('口型相关 morph: %d / %d' % (len(hit), len(morph)))
    print('  样例:', hit[:25])
    print('  全部前 30:', morph[:30])

    mode = sys.argv[1] if len(sys.argv) > 1 else 'inspect'
    if mode != 'split':
        return

    os.makedirs(OUT_DIR, exist_ok=True)
    names = [a.get('name') for a in js.get('animations', [])]

    # 1) 无动画的基础网格
    njs, bb = remap(js, bin_, None)
    p = os.path.join(OUT_DIR, 'DunDun_base.glb')
    print('\nBASE  ->', p, write_glb(p, njs, bb), 'bytes')

    # 2) 每动画一个文件
    for n in names:
        safe = ''.join(c if (c.isalnum() or c in '_-') else '_' for c in (n or 'anim'))
        njs, bb = remap(js, bin_, n)
        p = os.path.join(OUT_DIR, 'DunDun_%s.glb' % safe)
        sz = write_glb(p, njs, bb)
        print('CLIP  -> %-46s %8.2f MB  anims=%d' % (
            os.path.basename(p), sz / 1048576.0, len(njs.get('animations', []))))


if __name__ == '__main__':
    main()
