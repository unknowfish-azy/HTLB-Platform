import os

ROOT = r"E:\Projects\HTLB-Platform"
log = open(r"E:\Projects\HTLB-Platform\tools\_probe_htlb.log", "w", encoding="utf-8")
def w(s=""):
    print(s); log.write(s + "\n")

w("=== ROOT ===")
for n in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, n)
    w(("DIR  " if os.path.isdir(p) else "FILE ") + n)

for sub in ["data", "tools", "datasets", "htlb-knowledge", "sql", "doc", "bin"]:
    d = os.path.join(ROOT, sub)
    if not os.path.isdir(d):
        continue
    w()
    w("=== %s ===" % sub)
    for n in sorted(os.listdir(d))[:60]:
        p = os.path.join(d, n)
        w(("  DIR  " if os.path.isdir(p) else "  FILE ") + n)

w()
w("=== htlb-* module trees (3 levels, no target) ===")
skip = {"target", "node_modules", ".git", "__pycache__", "logs", "dist"}
for top in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, top)
    if not os.path.isdir(p) or not top.startswith("htlb-"):
        continue
    w()
    w("--- " + top + " ---")
    for root, dirs, files in os.walk(p):
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")]
        depth = root[len(p):].count(os.sep)
        if depth > 2:
            dirs[:] = []
            continue
        ind = "  " * depth
        w(ind + os.path.basename(root) + "/")
        for f in sorted(files)[:30]:
            w(ind + "  " + f)
log.close()
