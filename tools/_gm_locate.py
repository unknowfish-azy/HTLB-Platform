import os, glob

root = r'E:\Tools'
print('E:\\Tools exists:', os.path.isdir(root))
if os.path.isdir(root):
    for e in sorted(os.listdir(root))[:60]:
        print('  ', e)

print('--- search for g++.exe under E:\\Tools (depth-limited) ---')
hits = []
for dirpath, dirnames, filenames in os.walk(root):
    depth = dirpath[len(root):].count(os.sep)
    if depth > 4:
        dirnames[:] = []
        continue
    for f in filenames:
        if f in ('g++.exe', 'gcc.exe', 'mingw32-make.exe', 'cmake.exe'):
            hits.append(os.path.join(dirpath, f))
    if len(hits) > 20:
        break
for h in hits[:20]:
    print('  ', h)

print('--- mingw64 top ---')
m = r'E:\Tools\mingw64'
if os.path.isdir(m):
    for e in sorted(os.listdir(m))[:40]:
        print('  ', e)
else:
    print('  missing')
