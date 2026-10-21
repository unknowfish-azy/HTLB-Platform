import os, struct, json, glob

PSA_DIR = r'E:\Projects\GMTalker\model\gltf\actorx\DunDun\Content\DunDun\Girl_Res\Animation'
GLTF_DIR = r'E:\Projects\GMTalker\model\gltf\DunDun\Content\DunDun\Girl_Res'


def read_glb(path):
    with open(path, 'rb') as f:
        d = f.read()
    magic, ver, length = struct.unpack_from('<III', d, 0)
    off = 12
    js = None
    bin_ = None
    while off + 8 <= len(d):
        clen, ctype = struct.unpack_from('<II', d, off)
        body = d[off + 8: off + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(body.decode('utf-8'))
        elif ctype == 0x004E4942:
            bin_ = body
        off += 8 + clen
    return js, bin_, d


def parse_psa(path):
    with open(path, 'rb') as f:
        d = f.read()
    off = 0
    bones = []
    info = None
    keys = None
    while off + 32 <= len(d):
        cid = d[off:off + 20].split(b'\x00')[0].decode('ascii', 'replace')
        tf, ds, dc = struct.unpack_from('<iii', d, off + 20)
        body_start = off + 32
        body_len = ds * dc
        body = d[body_start: body_start + body_len]
        if cid == 'BONENAMES':
            for i in range(dc):
                nm = body[i * ds: i * ds + 64].split(b'\x00')[0].decode('utf-8', 'replace')
                flags, nchild, parent = struct.unpack_from('<Iii', body, i * ds + 64)
                qx, qy, qz, qw, px, py, pz, sx, sy, sz, lg = struct.unpack_from('<11f', body, i * ds + 76)
                bones.append(dict(name=nm, parent=parent, quat=(qx, qy, qz, qw),
                                  pos=(px, py, pz), scale=(sx, sy, sz)))
        elif cid == 'ANIMINFO':
            name = body[0:64].split(b'\x00')[0].decode('utf-8', 'replace')
            group = body[64:128].split(b'\x00')[0].decode('utf-8', 'replace')
            tot, root_inc, kcs, kq = struct.unpack_from('<4i', body, 128)
            kred, ttime, rate = struct.unpack_from('<3f', body, 144)
            start_bone, first_frame, num_frames = struct.unpack_from('<3i', body, 156)
            info = dict(name=name, group=group, totalBones=tot, keyQuotum=kq,
                        trackTime=ttime, animRate=rate, numRawFrames=num_frames)
        elif cid == 'ANIMKEYS':
            keys = (dc, ds)
        off = body_start + body_len
    return bones, info, keys


psa_files = sorted(glob.glob(os.path.join(PSA_DIR, '*.psa')))
bones, info, keys = parse_psa(psa_files[0])
print('PSA:', os.path.basename(psa_files[0]))
print('  info:', info)
print('  bones parsed:', len(bones), ' key chunk:', keys)
print('  expected keys:', info['numRawFrames'] * info['totalBones'] if info else '?')
print('  bone[0..5]:', [b['name'] for b in bones[:6]])
print('  bone[-3:]:', [b['name'] for b in bones[-3:]])
print('  bone[0] ref quat:', bones[0]['quat'], 'pos:', bones[0]['pos'])

for glb in [os.path.join(GLTF_DIR, '123.glb'),
            os.path.join(GLTF_DIR, 'Model', 'DunDun_SkeletonMesh.glb')]:
    if not os.path.isfile(glb):
        print('missing', glb)
        continue
    js, bin_, raw = read_glb(glb)
    nodes = js.get('nodes', [])
    skins = js.get('skins', [])
    joint_idx = set()
    for sk in skins:
        joint_idx.update(sk.get('joints', []))
    joint_names = [nodes[i].get('name') for i in sorted(joint_idx)]
    psa_names = [b['name'] for b in bones]
    s_psa = set(psa_names)
    s_joint = set(joint_names)
    print()
    print('GLB:', os.path.basename(glb))
    print('  nodes=%d skins=%d joints=%d' % (len(nodes), len(skins), len(joint_idx)))
    print('  psa bones=%d  overlap=%d  psa_only=%d  glb_only=%d' % (
        len(s_psa), len(s_psa & s_joint), len(s_psa - s_joint), len(s_joint - s_psa)))
    print('  sample glb joint names:', joint_names[:8])
    print('  sample psa-only:', sorted(s_psa - s_joint)[:8])
    print('  sample glb-only:', sorted(s_joint - s_psa)[:8])
