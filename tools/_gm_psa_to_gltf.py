"""把 ActorX .psa 动画合进 CUE4Parse 导出的 .glb，产出带动画的 glTF。

关键（已在 CUE4Parse-Conversion/Writers/ActorX/ActorXAnim.cs 核对）：
- 块顺序：ANIMHEAD(无 body) / BONENAMES(120B×N) / ANIMINFO(160B×1) / ANIMKEYS(32B×F×N) / SCALEKEYS(16B×F×N)
- ANIMKEYS 是 帧优先、骨骼其次：for frame: for bone
- VQuatAnimKey = Position(3f) + Orientation(4f) + Time(1f)，均为「相对父骨骼」的局部变换
- 写出时做了 MIRROR_MESH：orientation.Y *= -1、bone0 的 W *= -1、position.Y *= -1
  → 这三个都是对合运算，再施加一次即可还原成与 GLB 节点同一坐标系
- 坐标系差异（由参考位姿实测反推，误差 <1e-3）：
    PSA = UE 原始空间（厘米、Z-up）；GLB = glTF 空间（米、Y-up）
    pos_glb  = 0.01 * (x, z, y)
    quat_glb = (x, z, y, -w)
    scale    = (x, z, y)
  先撤销 MIRROR_MESH 回到 UE 空间，再套上面这条，即与 GLB 节点一致。
"""
import os, struct, json, glob, math, shutil

PSA_DIR = r'E:\Projects\GMTalker\model\gltf\actorx\DunDun\Content\DunDun\Girl_Res\Animation'
SRC_GLB = r'E:\Projects\GMTalker\model\gltf\DunDun\Content\DunDun\Girl_Res\123.glb'
TEX_DIR = r'E:\Projects\GMTalker\model\gltf\DunDun\Content\DunDun\Girl_Res\Model\Mats'
OUT_DIR = r'E:\Projects\GMTalker\model\gltf\animated'
OUT_GLB = os.path.join(OUT_DIR, 'DunDun_animated.glb')
VIEWER_MODEL = r'E:\Projects\HTLB-Platform\gmtalker-viewer\public\model\DunDun_animated.glb'

EPS = 1e-6


# ---------- GLB ----------
def read_glb(path):
    with open(path, 'rb') as f:
        d = f.read()
    off = 12
    js = bin_ = None
    while off + 8 <= len(d):
        clen, ctype = struct.unpack_from('<II', d, off)
        body = d[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(body.decode('utf-8'))
        elif ctype == 0x004E4942:
            bin_ = body
        off += 8 + clen
    return js, bin_


# ---------- PSA ----------
def parse_psa(path):
    with open(path, 'rb') as f:
        d = f.read()
    off = 0
    bones, info, keys_off, scale_off = [], None, None, None
    nframes = nbones = 0
    while off + 32 <= len(d):
        cid = d[off:off + 20].split(b'\x00')[0].decode('ascii', 'replace')
        tf, ds, dc = struct.unpack_from('<iii', d, off + 20)
        bs = off + 32
        bl = ds * dc
        body = d[bs: bs + bl]
        if cid == 'BONENAMES':
            for i in range(dc):
                nm = body[i * ds: i * ds + 64].split(b'\x00')[0].decode('utf-8', 'replace')
                flags, nchild, parent = struct.unpack_from('<Iii', body, i * ds + 64)
                qx, qy, qz, qw, px, py, pz, sx, sy, sz, lg = struct.unpack_from('<11f', body, i * ds + 76)
                bones.append(dict(name=nm, parent=parent, quat=(qx, qy, qz, qw), pos=(px, py, pz), scale=(sx, sy, sz)))
        elif cid == 'ANIMINFO':
            name = body[0:64].split(b'\x00')[0].decode('utf-8', 'replace')
            tot, root_inc, kcs, kq = struct.unpack_from('<4i', body, 128)
            kred, ttime, rate = struct.unpack_from('<3f', body, 144)
            sb, ff, nf = struct.unpack_from('<3i', body, 156)
            info = dict(name=name, totalBones=tot, animRate=rate, numFrames=nf, trackTime=ttime)
            nbones, nframes = tot, nf
        elif cid == 'ANIMKEYS':
            keys_off, keys_ds, keys_dc = bs, ds, dc
        elif cid == 'SCALEKEYS':
            scale_off, scale_ds, scale_dc = bs, ds, dc
        off = bs + bl

    # 展开 key：帧优先
    tracks = [dict(pos=[], quat=[], scale=[]) for _ in range(nbones)]
    for f in range(nframes):
        base = keys_off + f * nbones * keys_ds
        for b in range(nbones):
            px, py, pz, qx, qy, qz, qw, t = struct.unpack_from('<8f', d, base + b * keys_ds)
            # 1) 撤销 MIRROR_MESH（对合运算，再施加一次）
            qy = -qy
            if b == 0:
                qw = -qw
            py = -py
            # 2) UE(cm, Z-up) -> glTF(m, Y-up)
            tracks[b]['pos'].append((px * 0.01, pz * 0.01, py * 0.01))
            tracks[b]['quat'].append((qx, qz, qy, -qw))
    if scale_off is not None:
        for f in range(nframes):
            base = scale_off + f * nbones * scale_ds
            for b in range(nbones):
                sx, sy, sz, t = struct.unpack_from('<4f', d, base + b * scale_ds)
                rb = bones[b]['scale']
                tracks[b]['scale'].append((sx * rb[0], sz * rb[1], sy * rb[2]))

    # 参考位姿也换算到 glTF 空间，便于与 GLB 节点直接比对
    for b in bones:
        b['pos'] = (b['pos'][0] * 0.01, b['pos'][2] * 0.01, b['pos'][1] * 0.01)
        b['quat'] = (b['quat'][0], b['quat'][2], b['quat'][1], -b['quat'][3])
        b['scale'] = (b['scale'][0], b['scale'][2], b['scale'][1])
    return bones, info, tracks


# ---------- 写 glTF ----------
class GlbBuilder:
    def __init__(self, js, bin_data):
        self.js = js
        self.bin = bytearray(bin_data[:js['buffers'][0]['byteLength']])

    def _align(self):
        while len(self.bin) % 4:
            self.bin.append(0)

    def add_floats(self, flat):
        self._align()
        off = len(self.bin)
        self.bin.extend(struct.pack('<%df' % len(flat), *flat))
        bv = len(self.js.setdefault('bufferViews', []))
        self.js['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(flat) * 4})
        return bv

    def add_accessor(self, bv, count, type_, minmax=None):
        acc = {'bufferView': bv, 'componentType': 5126, 'count': count, 'type': type_}
        if minmax:
            acc['min'], acc['max'] = minmax
        idx = len(self.js.setdefault('accessors', []))
        self.js['accessors'].append(acc)
        return idx

    def write(self, path):
        self._align()
        self.js['buffers'][0]['byteLength'] = len(self.bin)
        jsb = json.dumps(self.js, separators=(',', ':')).encode('utf-8')
        while len(jsb) % 4:
            jsb += b' '
        total = 12 + 8 + len(jsb) + 8 + len(self.bin)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, total))
            f.write(struct.pack('<II', len(jsb), 0x4E4F534A))
            f.write(jsb)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942))
            f.write(bytes(self.bin))
        return total


def embed_textures(builder, js):
    """把导出目录下的 BaseColor PNG 嵌进 GLB，并挂到对应材质上。

    材质名形如 hair_002 / body_002 / eye_002 / head_002，
    按关键字匹配 dundun_<key>_BaseColor_1001.png。
    源 GLB 的 pbrMetallicRoughness 是空的（metallicFactor 默认 1.0 会渲染成金属），
    这里一并补成 metallic=0 / roughness=1 的常规角色材质。
    """
    pngs = {}
    for f in os.listdir(TEX_DIR):
        if f.lower().endswith('.png'):
            pngs[f.lower()] = os.path.join(TEX_DIR, f)

    js.setdefault('samplers', [])
    if not js['samplers']:
        js['samplers'].append({'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497})
    js.setdefault('textures', [])
    js.setdefault('images', [])

    for mi, mat in enumerate(js.get('materials', [])):
        name = (mat.get('name') or '').lower()
        key = None
        for k in ('hair', 'body', 'eye', 'head'):
            if k in name:
                key = k
                break
        if key is None:
            continue
        hit = None
        for fn, path in pngs.items():
            if 'basecolor' in fn and key + '_' in fn:
                hit = path
                break
        if hit is None:
            print('    (no texture for material %r)' % mat.get('name'))
            continue
        with open(hit, 'rb') as f:
            data = f.read()
        builder._align()
        off = len(builder.bin)
        builder.bin.extend(data)
        bv = len(js['bufferViews'])
        js['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data)})
        js['images'].append({'bufferView': bv, 'mimeType': 'image/png', 'name': os.path.basename(hit)})
        js['textures'].append({'sampler': 0, 'source': len(js['images']) - 1, 'name': os.path.basename(hit)})
        pbr = mat.setdefault('pbrMetallicRoughness', {})
        pbr['baseColorTexture'] = {'index': len(js['textures']) - 1, 'texCoord': 0}
        pbr.setdefault('metallicFactor', 0.0)
        pbr.setdefault('roughnessFactor', 1.0)
        print('    material %-10s -> %s (%d KB)' % (mat.get('name'), os.path.basename(hit), len(data) // 1024))


def varying(vals):
    f0 = vals[0]
    return any(abs(a - b) > 1e-5 for v in vals for a, b in zip(f0, v))


def main():
    js, bin_data = read_glb(SRC_GLB)
    builder = GlbBuilder(js, bin_data)
    nodes = js['nodes']
    node_by_name = {}
    for i, n in enumerate(nodes):
        if n.get('name'):
            node_by_name.setdefault(n['name'], i)

    # 参考位姿校验（BONENAMES 未做镜像，应与 GLB 节点 TRS 一致）
    psa_files = sorted(glob.glob(os.path.join(PSA_DIR, '*.psa')))
    bones0, info0, _ = parse_psa(psa_files[0])
    worst_t = worst_r = 0.0
    missing = 0
    for b in bones0:
        ni = node_by_name.get(b['name'])
        if ni is None:
            missing += 1
            continue
        n = nodes[ni]
        nt = n.get('translation', [0, 0, 0])
        nr = n.get('rotation', [0, 0, 0, 1])
        worst_t = max(worst_t, max(abs(x - y) for x, y in zip(nt, b['pos'])))
        worst_r = max(worst_r, min(
            max(abs(x - y) for x, y in zip(nr, b['quat'])),
            max(abs(x + y) for x, y in zip(nr, b['quat']))))  # q 与 -q 等价
    print('rest-pose check: maxTranslationDelta=%.6f  maxRotationDelta=%.6f  missingNodes=%d'
          % (worst_t, worst_r, missing))

    animations = []
    for p in psa_files:
        bones, info, tracks = parse_psa(p)
        nf = info['numFrames']
        rate = info['animRate'] if info['animRate'] > 0 else 30.0
        times = [i / rate for i in range(nf)]
        print('%-24s frames=%d rate=%.2f duration=%.3fs' % (info['name'], nf, rate, nf / rate))

        time_bv = builder.add_floats(times)
        # glTF 规范：min/max 恒为数组，SCALAR 也是长度 1 的数组
        time_acc = builder.add_accessor(time_bv, len(times), 'SCALAR', [[times[0]], [times[-1]]])

        samplers, channels = [], []
        moved = 0
        for bi, b in enumerate(bones):
            ni = node_by_name.get(b['name'])
            if ni is None:
                continue
            tr = tracks[bi]
            n = nodes[ni]
            nt = n.get('translation', [0, 0, 0])
            nr = n.get('rotation', [0, 0, 0, 1])

            if varying(tr['pos']) or (tr['pos'] and max(abs(x - y) for x, y in zip(tr['pos'][0], nt)) > 1e-4):
                flat = [c for v in tr['pos'] for c in v]
                bv = builder.add_floats(flat)
                acc = builder.add_accessor(bv, len(tr['pos']), 'VEC3',
                                           [[min(v[k] for v in tr['pos']) for k in range(3)],
                                            [max(v[k] for v in tr['pos']) for k in range(3)]])
                samplers.append({'input': time_acc, 'output': acc, 'interpolation': 'LINEAR'})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': ni, 'path': 'translation'}})
            if varying(tr['quat']) or (tr['quat'] and max(abs(x - y) for x, y in zip(tr['quat'][0], nr)) > 1e-4):
                flat = [c for v in tr['quat'] for c in v]
                bv = builder.add_floats(flat)
                acc = builder.add_accessor(bv, len(tr['quat']), 'VEC4')
                samplers.append({'input': time_acc, 'output': acc, 'interpolation': 'LINEAR'})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': ni, 'path': 'rotation'}})
            if tr['scale'] and varying(tr['scale']):
                flat = [c for v in tr['scale'] for c in v]
                bv = builder.add_floats(flat)
                acc = builder.add_accessor(bv, len(tr['scale']), 'VEC3',
                                           [[min(v[k] for v in tr['scale']) for k in range(3)],
                                            [max(v[k] for v in tr['scale']) for k in range(3)]])
                samplers.append({'input': time_acc, 'output': acc, 'interpolation': 'LINEAR'})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': ni, 'path': 'scale'}})
            moved += 1

        animations.append({'name': info['name'], 'samplers': samplers, 'channels': channels})
        print('    channels=%d (bones mapped=%d)' % (len(channels), moved))

    js['animations'] = animations
    embed_textures(builder, js)
    os.makedirs(OUT_DIR, exist_ok=True)
    total = builder.write(OUT_GLB)
    print()
    print('WROTE', OUT_GLB, total, 'bytes')
    print('  animations=%d  accessors=%d  bufferViews=%d  images=%d' % (
        len(js['animations']), len(js['accessors']), len(js['bufferViews']), len(js['images'])))

    # 同步一份给 gmtalker-viewer
    vdir = os.path.dirname(VIEWER_MODEL)
    if os.path.isdir(os.path.dirname(os.path.dirname(vdir))):
        os.makedirs(vdir, exist_ok=True)
        shutil.copy2(OUT_GLB, VIEWER_MODEL)
        print('COPIED ->', VIEWER_MODEL)


if __name__ == '__main__':
    main()
