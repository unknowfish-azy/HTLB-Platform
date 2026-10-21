import json, struct

P = r'E:\Projects\GMTalker\model\gltf\animated\DunDun_animated.glb'
with open(P, 'rb') as f:
    d = f.read()
off = 12
js = None
while off + 8 <= len(d):
    clen, ctype = struct.unpack_from('<II', d, off)
    body = d[off + 8: off + 8 + clen]
    if ctype == 0x4E4F534A:
        js = json.loads(body.decode('utf-8'))
    off += 8 + clen

print('materials:')
for i, m in enumerate(js.get('materials', [])):
    print('  [%d] name=%r  pbr=%s' % (i, m.get('name'), json.dumps(m.get('pbrMetallicRoughness', {}))[:160]))
print()
print('textures:', len(js.get('textures', [])), ' images:', len(js.get('images', [])), ' samplers:', len(js.get('samplers', [])))
print()
for mi, mesh in enumerate(js.get('meshes', [])):
    print('mesh[%d] %r' % (mi, mesh.get('name')))
    for pi, pr in enumerate(mesh.get('primitives', [])):
        print('   prim[%d] material=%s attrs=%s' % (pi, pr.get('material'), sorted(pr.get('attributes', {}))))
