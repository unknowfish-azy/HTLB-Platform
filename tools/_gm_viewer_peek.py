import os, json

root = r'E:\Projects\HTLB-Platform\gmtalker-viewer'
for e in sorted(os.listdir(root))[:40]:
    print(' ', e)

pj = os.path.join(root, 'package.json')
if os.path.isfile(pj):
    with open(pj, 'r', encoding='utf-8', errors='replace') as f:
        j = json.load(f)
    print()
    print('name:', j.get('name'))
    print('scripts:', j.get('scripts'))
    deps = j.get('dependencies', {})
    print('deps:', list(deps)[:25])
