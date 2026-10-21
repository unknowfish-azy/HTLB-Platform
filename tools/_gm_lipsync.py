# -*- coding: utf-8 -*-
"""
口型（BlendShape）驱动：把音素/Viseme 时间轴 -> glTF 动画（node.weights）

输入时间轴格式（JSON）：
  [{"t": 0.0, "dur": 0.12, "p": "nn"}, ...]     # p 为音素码（见 PHONEME2MORPH）
或简写：
  [["nn", 0.12], ["ih", 0.08], ...]             # 顺序播放

用法：
  python _gm_lipsync.py demo
  python _gm_lipsync.py build <timeline.json> <out.glb>
"""
import json
import os
import struct
import sys

BASE_GLB = r'E:\Projects\GMTalker\model\gltf\animated\clips\DunDun_base.glb'
OUT_DIR = r'E:\Projects\GMTalker\model\gltf\animated\clips'

# 音素 -> morph 索引（索引取自 DunDun 的 149 个 targetNames）
#  74 aa  75 E  76 ahh_M  77 oh  78 ou  79 ih  80 RR  81 www_M
#  82 SS  83 FF  84 TH  85 PP  86 CH  87 EH  88 KK  89 nn
# 114 jawOpen
PHONEME2MORPH = {
    'AA': [('aa', 1.0)], 'AE': [('aa', 0.9)], 'AH': [('aa', 0.8)],
    'EH': [('E', 0.9)], 'EY': [('E', 0.7), ('ih', 0.4)],
    'IH': [('ih', 1.0)], 'IY': [('ih', 0.9)], 'Y': [('ih', 0.6)],
    'AO': [('oh', 1.0)], 'OW': [('oh', 0.9)],
    'UW': [('ou', 1.0)], 'UH': [('ou', 0.8)], 'OY': [('oh', 0.6), ('ou', 0.6)],
    'ER': [('RR', 0.8)], 'R': [('RR', 0.9)],
    'W': [('www_M', 1.0)],
    'S': [('SS', 1.0)], 'Z': [('SS', 0.9)],
    'F': [('FF', 1.0)], 'V': [('FF', 0.9)],
    'TH': [('TH', 1.0)], 'DH': [('TH', 0.9)],
    'P': [('PP', 1.0)], 'B': [('PP', 0.9)], 'M': [('PP', 0.8)],
    'CH': [('CH', 1.0)], 'JH': [('CH', 0.9)], 'SH': [('CH', 0.8)], 'ZH': [('CH', 0.8)],
    'K': [('KK', 1.0)], 'G': [('KK', 0.9)], 'NG': [('KK', 0.8)],
    'N': [('nn', 1.0)], 'L': [('nn', 0.8)], 'T': [('nn', 0.6)], 'D': [('nn', 0.6)],
    'SIL': [],
}

# 张口度（用于辅带驱动下颌，让口型不只在嘴唇上）
OPENNESS = {'aa': 0.85, 'ahh_M': 0.9, 'E': 0.55, 'EH': 0.55, 'oh': 0.7,
            'ou': 0.45, 'ih': 0.3, 'RR': 0.4, 'www_M': 0.35, 'SS': 0.15,
            'FF': 0.2, 'TH': 0.2, 'PP': 0.0, 'CH': 0.25, 'KK': 0.4, 'nn': 0.2}


def load_glb(path):
    with open(path, 'rb') as f:
        d = f.read()
    magic, ver, total = struct.unpack_from('<4sII', d, 0)
    assert magic == b'glTF'
    off, js, bin_ = 12, None, None
    while off < total:
        clen, ct = struct.unpack_from('<I4s', d, off)
        body = d[off + 8: off + 8 + clen]
        if ct == b'JSON':
            js = json.loads(body.decode('utf-8'))
        elif ct == b'BIN\x00':
            bin_ = body
        off += 8 + clen
    return js, bin_


def write_glb(path, js, bin_):
    jb = json.dumps(js, separators=(',', ':')).encode('utf-8')
    jb += b' ' * ((4 - len(jb) % 4) % 4)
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


def append_bin(js, bin_, payload):
    """把 bytes 追加到 BIN 末尾，返回新 bufferView 索引"""
    b = bytearray(bin_)
    while len(b) % 4:
        b += b'\x00'
    off = len(b)
    b += payload
    js['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(payload)})
    js['buffers'][0]['byteLength'] = len(b)
    return len(js['bufferViews']) - 1, bytes(b)


def resolve(p, idx):
    """音素码解析：优先 ARPAbet，查不到则回退到「直接就是 morph 名」"""
    up = p.upper()
    if up in PHONEME2MORPH:
        return PHONEME2MORPH[up]
    for cand in (p, up, up.lower()):
        if cand in idx:
            return [(cand, 1.0)]
    return []


def build(timeline, out_path, anim_name='lipsync', fps_hint=None):
    js, bin_ = load_glb(BASE_GLB)
    names = js['meshes'][0]['extras']['targetNames']
    n = len(names)
    idx = {nm: i for i, nm in enumerate(names)}

    # 找带 mesh 的节点，确保有 weights（glTF 要求可动画的 weights 必须声明）
    node_i = None
    for i, nd in enumerate(js['nodes']):
        if 'mesh' in nd:
            node_i = i
            break
    if node_i is None:
        raise RuntimeError('no node with mesh')
    js['nodes'][node_i]['weights'] = [0.0] * n

    # 展开时间轴
    times = []
    frames = []
    t = 0.0
    for item in timeline:
        if isinstance(item, list):
            p, dur = item[0], item[1]
        else:
            p, dur = item['p'], item['dur']
            t = item.get('t', t)
        mixes = resolve(p, idx)
        cur = [0.0] * n
        for nm, w in mixes:
            if nm in idx:
                cur[idx[nm]] = w
        elif_ = None
        # 辅带下颌
        peak = max([OPENNESS.get(nm, 0.0) * w for nm, w in mixes] or [0.0])
        if 'jawOpen' in idx:
            cur[idx['jawOpen']] = round(peak * 0.8, 4)
        # 音素内部做 attack/hold/release 三段，避免机械的方波
        times.append(t)
        frames.append([0.0] * n)
        times.append(t + dur * 0.25)
        frames.append(cur)
        times.append(t + dur * 0.75)
        frames.append(cur)
        times.append(t + dur)
        frames.append([0.0] * n)
        t += dur

    # 写 buffer
    tb = b''.join(struct.pack('<f', v) for v in times)
    wb = b''.join(struct.pack('<f', v) for fr in frames for v in fr)
    t_bv, bin_ = append_bin(js, bin_, tb)
    w_bv, bin_ = append_bin(js, bin_, wb)

    js['accessors'].append({'bufferView': t_bv, 'componentType': 5126, 'count': len(times),
                            'type': 'SCALAR', 'min': [min(times)], 'max': [max(times)]})
    t_acc = len(js['accessors']) - 1
    wmin = [min(f[i] for f in frames) for i in range(n)]
    wmax = [max(f[i] for f in frames) for i in range(n)]
    js['accessors'].append({'bufferView': w_bv, 'componentType': 5126, 'count': len(frames),
                            'type': 'SCALAR', 'min': wmin, 'max': wmax})
    w_acc = len(js['accessors']) - 1

    js.setdefault('animations', []).append({
        'name': anim_name,
        'samplers': [{'input': t_acc, 'output': w_acc, 'interpolation': 'LINEAR'}],
        'channels': [{'sampler': 0, 'target': {'node': node_i, 'path': 'weights'}}],
    })

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    sz = write_glb(out_path, js, bin_)
    print('WROTE %s  %.3f MB' % (out_path, sz / 1048576.0))
    print('  keys=%d  morph=%d  duration=%.3fs  node=%d' % (len(times), n, times[-1], node_i))
    active = sorted({names[i] for fr in frames for i, v in enumerate(fr) if v > 0})
    print('  驱动到的 morph: %s' % active)


DEMO = [['nn', 0.10], ['ih', 0.12], ['SIL', 0.06],
        ['ahh_M', 0.10], ['aa', 0.14], ['ou', 0.12], ['www_M', 0.08], ['SIL', 0.10]]

if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'demo'
    if mode == 'demo':
        build(DEMO, os.path.join(OUT_DIR, 'DunDun_lipsync_demo.glb'))
    else:
        tl = json.load(open(sys.argv[2], encoding='utf-8'))
        build(tl, sys.argv[3])
