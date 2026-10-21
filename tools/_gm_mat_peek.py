import os, json

base = r'E:\Projects\GMTalker\model\gltf\DunDun\Content\DunDun\Girl_Res'
for rel in ['body_002.json', 'Model/Mats/body.json', 'Model/Mats/head.json']:
    p = os.path.join(base, rel)
    print('=' * 60)
    print(rel, os.path.isfile(p))
    if os.path.isfile(p):
        with open(p, 'r', encoding='utf-8', errors='replace') as f:
            print(f.read()[:900])
