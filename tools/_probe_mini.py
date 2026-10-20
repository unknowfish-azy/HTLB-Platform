import os, sys

ROOT = r"D:\d\SmartOpsAgent"
print("=== ROOT ===")
for n in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, n)
    print(("DIR " if os.path.isdir(p) else "FILE"), n)

print()
print("=== TOP 2 LEVELS ===")
for root, dirs, files in os.walk(ROOT):
    depth = root[len(ROOT):].count(os.sep)
    if depth > 1:
        dirs[:] = []
        continue
    ind = "  " * depth
    print(ind + os.path.basename(root) + "/")
    for f in sorted(files)[:40]:
        print(ind + "  " + f)
    dirs[:] = [d for d in dirs if not d.startswith((".", "__", "node_modules", "venv", ".git"))]

print()
print("=== MINI KEYWORD SCAN ===")
hits = []
skip = {".git", "node_modules", "__pycache__", "venv", ".venv", "dist", "build", ".idea", ".next"}
for root, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")]
    if os.path.basename(root).lower() in ("minimind", "mini"):
        hits.append("DIRNAME: " + root)
    for f in files:
        if "mini" in f.lower():
            hits.append("FILE: " + os.path.join(root, f))
for h in hits[:120]:
    print(h)
print("total hits:", len(hits))
