from pygltflib import GLTF2

P = r'E:\Projects\GMTalker\model\gltf\animated\DunDun_animated.glb'
g = GLTF2().load(P)

print('parsed ok')
print('  scenes=%d nodes=%d meshes=%d materials=%d skins=%d' % (
    len(g.scenes), len(g.nodes), len(g.meshes), len(g.materials), len(g.skins)))
print('  animations=%d  accessors=%d  bufferViews=%d  textures=%d  images=%d' % (
    len(g.animations), len(g.accessors), len(g.bufferViews), len(g.textures), len(g.images)))
print('  asset:', g.asset.generator, '| version', g.asset.version)

for a in g.animations:
    dur = 0.0
    if a.samplers:
        acc = g.accessors[a.samplers[0].input]
        if acc.max:
            dur = acc.max[0] if isinstance(acc.max, list) else acc.max
    print('    - %-22s samplers=%-4d channels=%-4d duration=%.3fs' % (
        a.name, len(a.samplers), len(a.channels), dur))

for m in g.materials:
    bt = m.pbrMetallicRoughness.baseColorTexture
    tex = g.textures[bt.index] if bt is not None else None
    img = g.images[tex.source].name if (tex and tex.source is not None) else None
    print('    material %-10s metallic=%s roughness=%s texture=%s' % (
        m.name, m.pbrMetallicRoughness.metallicFactor,
        m.pbrMetallicRoughness.roughnessFactor, img))

# 抽样读一段动画数据
a = g.animations[2]
ch = a.channels[0]
s = a.samplers[ch.sampler]
out = g.accessors[s.output]
bv = g.bufferViews[out.bufferView]
blob = g.binary_blob()
import struct
n = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[out.type]
vals = [struct.unpack_from('<%df' % n, blob, bv.byteOffset + i * 4 * n)
        for i in (0, 1, out.count // 2, out.count - 1)]
print()
print('sample anim=%s node=%s path=%s' % (a.name, g.nodes[ch.target.node].name, ch.target.path))
for v in vals:
    print('   ', tuple(round(x, 5) for x in v))
