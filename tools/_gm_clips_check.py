# -*- coding: utf-8 -*-
"""用独立解析器 pygltflib 复核拆分后的每个 GLB"""
import os, glob, json
from pygltflib import GLTF2

D = r'E:\Projects\GMTalker\model\gltf\animated\clips'
for p in sorted(glob.glob(os.path.join(D, '*.glb'))):
    try:
        g = GLTF2().load(p)
        nmesh = len(g.meshes or [])
        prims = sum(len(m.primitives) for m in (g.meshes or []))
        tgt = max((len(pp.targets or []) for m in (g.meshes or []) for pp in m.primitives), default=0)
        an = [a.name for a in (g.animations or [])]
        ch = sum(len(a.channels) for a in (g.animations or []))
        skin = len(g.skins or [])
        joints = len(g.skins[0].joints) if g.skins else 0
        img = len(g.images or [])
        mat = len(g.materials or [])
        # buffer 长度对齐
        bl = g.buffers[0].byteLength if g.buffers else 0
        ok = 'OK  '
        if bl % 4: ok = 'BAD '
        print('%s%-34s %6.2fMB mesh=%d prim=%d morph=%d joints=%d img=%d mat=%d anim=%s ch=%d' % (
            ok, os.path.basename(p), os.path.getsize(p) / 1048576.0,
            nmesh, prims, tgt, joints, img, mat, an, ch))
    except Exception as e:
        print('FAIL %-34s %s: %s' % (os.path.basename(p), type(e).__name__, e))
