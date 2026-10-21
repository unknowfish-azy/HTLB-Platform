import os

root = r'E:\Projects\HTLB-Platform\gmtalker-viewer'
for dp, dn, fn in os.walk(os.path.join(root, 'src')):
    for f in fn:
        p = os.path.join(dp, f)
        print('%8d  %s' % (os.path.getsize(p), os.path.relpath(p, root)))
print()
for rel in ['index.html', 'src/main.js', 'src/main.ts']:
    p = os.path.join(root, rel)
    if os.path.isfile(p):
        print('=' * 60)
        print(rel)
        with open(p, 'r', encoding='utf-8', errors='replace') as f:
            print(f.read()[:2500])
