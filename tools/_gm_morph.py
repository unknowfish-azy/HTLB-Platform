# -*- coding: utf-8 -*-
import json, struct
SRC = r'E:\Projects\GMTalker\model\gltf\animated\DunDun_animated.glb'
with open(SRC,'rb') as f: d=f.read()
off=12; js=None
while off < len(d):
    clen, ct = struct.unpack_from('<I4s', d, off)
    if ct==b'JSON': js=json.loads(d[off+8:off+8+clen].decode('utf-8')); break
    off += 8+clen
names = js['meshes'][0]['extras']['targetNames']
print('TOTAL', len(names))
for i,n in enumerate(names): print('%3d %s' % (i,n))
print('--- 口型/下颌相关 ---')
kw = ['lip','mouth','jaw','teeth','tongue','viseme','MTH','kuchi','aaa','iii','uuu','eee','ooo','Fun','Fcl']
for i,n in enumerate(names):
    if any(k.lower() in n.lower() for k in kw): print('%3d %s' % (i,n))
