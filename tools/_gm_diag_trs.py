import os, struct, json, math

PSA = r'E:\Projects\GMTalker\model\gltf\actorx\DunDun\Content\DunDun\Girl_Res\Animation\shuohua01_Anim.psa'
GLB = r'E:\Projects\GMTalker\model\gltf\DunDun\Content\DunDun\Girl_Res\123.glb'
import importlib.util
spec = importlib.util.spec_from_file_location('m', r'E:\Projects\HTLB-Platform\tools\_gm_psa_to_gltf.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

js, bin_ = m.read_glb(GLB)
nodes = js['nodes']
by_name = {n.get('name'): i for i, n in enumerate(nodes) if n.get('name')}
bones, info, tracks = m.parse_psa(PSA)

print('%-22s %-34s | %-34s' % ('bone', 'PSA ref  T / R', 'GLB node T / R'))
for b in bones[:16]:
    ni = by_name.get(b['name'])
    n = nodes[ni]
    nt = n.get('translation', [0, 0, 0])
    nr = n.get('rotation', [0, 0, 0, 1])
    ns = n.get('scale', [1, 1, 1])
    print('%-22s' % b['name'])
    print('    psa  T=(%9.3f %9.3f %9.3f)  Q=(%7.4f %7.4f %7.4f %7.4f)' % (
        b['pos'][0], b['pos'][1], b['pos'][2], *b['quat']))
    print('    glb  T=(%9.3f %9.3f %9.3f)  Q=(%7.4f %7.4f %7.4f %7.4f)  S=(%.3f %.3f %.3f)' % (
        nt[0], nt[1], nt[2], nr[0], nr[1], nr[2], nr[3], ns[0], ns[1], ns[2]))

# 看 key[0] vs ref
print()
print('key[0] vs ref (前 6 骨):')
for b in bones[:6]:
    i = bones.index(b)
    print('  %-22s ref T=%s  key0 T=%s' % (b['name'],
          tuple(round(x, 3) for x in b['pos']), tuple(round(x, 3) for x in tracks[i]['pos'][0])))
    print('  %-22s ref Q=%s  key0 Q=%s' % ('', tuple(round(x, 4) for x in b['quat']),
          tuple(round(x, 4) for x in tracks[i]['quat'][0])))

# 统计各轴比例，排查单位/镜像
print()
print('ratio |pos_glb| / |pos_psa| for bones with |T|>0.01:')
ratios = []
for b in bones:
    ni = by_name.get(b['name'])
    nt = nodes[ni].get('translation', [0, 0, 0])
    lp = math.sqrt(sum(x * x for x in b['pos']))
    ln = math.sqrt(sum(x * x for x in nt))
    if lp > 0.01 and ln > 0.01:
        ratios.append((ln / lp, b['name'], tuple(round(x, 3) for x in b['pos']), tuple(round(x, 3) for x in nt)))
ratios.sort()
for r in ratios[:3] + ratios[-3:]:
    print('   %.4f  %-22s psa=%s glb=%s' % r)
