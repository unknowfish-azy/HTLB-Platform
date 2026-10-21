import json, struct, math, os

P = r'E:\Projects\GMTalker\model\gltf\animated\DunDun_animated.glb'
with open(P, 'rb') as f:
    d = f.read()

magic, ver, length = struct.unpack_from('<III', d, 0)
print('magic=0x%08X version=%d declared=%d actual=%d %s' % (
    magic, ver, length, len(d), 'OK' if length == len(d) else 'LEN MISMATCH'))
assert magic == 0x46546C67

off = 12
js = bin_ = None
while off + 8 <= len(d):
    clen, ctype = struct.unpack_from('<II', d, off)
    body = d[off + 8: off + 8 + clen]
    if ctype == 0x4E4F534A:
        js = json.loads(body.decode('utf-8'))
    elif ctype == 0x004E4942:
        bin_ = body
    assert clen % 4 == 0, 'chunk not 4-byte aligned'
    off += 8 + clen

buf_len = js['buffers'][0]['byteLength']
print('json ok; bin chunk=%d buffer.byteLength=%d (pad %d)' % (len(bin_), buf_len, len(bin_) - buf_len))

errs = []
# bufferView bounds
for i, bv in enumerate(js['bufferViews']):
    bo = bv.get('byteOffset', 0)
    if bo % 4:
        errs.append('bufferView %d byteOffset not 4-aligned' % i)
    if bo + bv['byteLength'] > buf_len:
        errs.append('bufferView %d out of buffer' % i)
# accessor vs bufferView
COMPSIZE = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
for i, a in enumerate(js['accessors']):
    bvi = a.get('bufferView')
    if bvi is None:
        continue  # 全零 accessor，允许无 bufferView
    bv = js['bufferViews'][bvi]
    if 'byteStride' in bv:  # 交错顶点数据
        need = (a['count'] - 1) * bv['byteStride'] + COMPSIZE[a['type']] * 4
    else:
        need = a['count'] * COMPSIZE[a['type']] * 4
    if need > bv['byteLength']:
        errs.append('accessor %d needs %d > bufferView %d' % (i, need, bv['byteLength']))
    if a.get('componentType') not in (5120, 5121, 5122, 5123, 5125, 5126):
        errs.append('accessor %d bad componentType %s' % (i, a.get('componentType')))

print('\nanimations=%d' % len(js.get('animations', [])))
names = set(n.get('name') for n in js['nodes'])
for ai, anim in enumerate(js['animations']):
    tmin = tmax = None
    for s in anim['samplers']:
        ia = js['accessors'][s['input']]
        oa = js['accessors'][s['output']]
        if ia['type'] != 'SCALAR' or 'min' not in ia or 'max' not in ia:
            errs.append('anim %d sampler input missing min/max' % ai)
        if oa['type'] not in ('VEC3', 'VEC4'):
            errs.append('anim %d sampler output type %s' % (ai, oa['type']))
        lo = ia['min'][0] if isinstance(ia['min'], list) else ia['min']
        hi = ia['max'][0] if isinstance(ia['max'], list) else ia['max']
        tmin = lo if tmin is None else min(tmin, lo)
        tmax = hi if tmax is None else max(tmax, hi)
    for c in anim['channels']:
        tgt = c['target']
        ni = tgt['node']
        if not (0 <= ni < len(js['nodes'])):
            errs.append('anim %d channel target node out of range' % ai)
        if not (0 <= c['sampler'] < len(anim['samplers'])):
            errs.append('anim %d channel sampler out of range' % ai)
    n_paths = {}
    for c in anim['channels']:
        n_paths[c['target']['path']] = n_paths.get(c['target']['path'], 0) + 1
    print('  [%d] %-22s samplers=%-4d channels=%-4d t=[%.3f, %.3f]  %s' % (
        ai, anim['name'], len(anim['samplers']), len(anim['channels']), tmin, tmax, n_paths))

print('\nerrors:', len(errs))
for e in errs[:20]:
    print('  !', e)

# 抽查：说话动画的头部/下巴骨骼是否真的在动
def read_accessor(i):
    a = js['accessors'][i]
    bv = js['bufferViews'][a['bufferView']]
    n = COMPSIZE[a['type']]
    return [struct.unpack_from('<%df' % n, bin_, bv['byteOffset'] + k * 4 * n) for k in range(a['count'])]

print('\n抽查动画幅度（前 3 个动画各取一个有代表性的骨骼）:')
for anim in js['animations'][:3]:
    print(' ', anim['name'])
    shown = 0
    for c in anim['channels']:
        node = js['nodes'][c['target']['node']]
        nm = node.get('name', '?')
        if not any(k in nm for k in ('Head', 'Jaw', 'Spine', 'Neck')):
            continue
        vals = read_accessor(anim['samplers'][c['sampler']]['output'])
        if c['target']['path'] == 'rotation':
            spread = max(sum((v[k] - vals[0][k]) ** 2 for k in range(4)) ** .5 for v in vals)
        else:
            spread = max(sum((v[k] - vals[0][k]) ** 2 for k in range(3)) ** .5 for v in vals)
        print('     %-22s %-11s spread=%.4f  frames=%d' % (nm, c['target']['path'], spread, len(vals)))
        shown += 1
        if shown >= 4:
            break
