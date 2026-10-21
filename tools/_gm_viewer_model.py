import os

root = r'E:\Projects\HTLB-Platform\gmtalker-viewer'
for sub in ['public', 'public/model', 'model']:
    p = os.path.join(root, sub)
    print(sub, '->', os.path.isdir(p))
    if os.path.isdir(p):
        for e in sorted(os.listdir(p))[:20]:
            fp = os.path.join(p, e)
            print('    %12d  %s' % (os.path.getsize(fp) if os.path.isfile(fp) else -1, e))

# 顺便看看 index.html 的 script 标签与 vite 配置
for f in ['vite.config.js', 'vite.config.ts']:
    p = os.path.join(root, f)
    if os.path.isfile(p):
        print()
        print('---', f, '---')
        with open(p, 'r', encoding='utf-8', errors='replace') as fh:
            print(fh.read()[:1200])
