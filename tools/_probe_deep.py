import os

ROOT = r"E:\Projects\HTLB-Platform"
log = open(r"E:\Projects\HTLB-Platform\tools\_probe_deep.log", "w", encoding="utf-8")
def w(s=""):
    print(s); log.write(s + "\n")

skip = {"target", "node_modules", ".git", "__pycache__", "logs", "dist", "build"}

def tree(p, maxdepth=3, maxfiles=25):
    if not os.path.isdir(p):
        w("  (missing) " + p); return
    for root, dirs, files in os.walk(p):
        dirs[:] = sorted([d for d in dirs if d not in skip and not d.startswith(".")])
        depth = root[len(p):].count(os.sep)
        ind = "  " * depth
        w(ind + os.path.basename(root) + "/")
        if depth < maxdepth:
            for f in sorted(files)[:maxfiles]:
                try:
                    sz = os.path.getsize(os.path.join(root, f))
                except Exception:
                    sz = -1
                w(ind + "  %-45s %10d" % (f, sz))
            if len(files) > maxfiles:
                w(ind + "  ... %d more files" % (len(files) - maxfiles))
        if depth >= maxdepth:
            dirs[:] = []

for sub in ["datasets", "datasets/rag", "datasets/normalized", "datasets/raw",
            "htlb-knowledge/src", "htlb-console/src", "htlb-console/src/pages",
            "htlb-console/src/components", "htlb-system/src", "htlb-admin/src"]:
    w()
    w("=" * 70)
    w(sub)
    w("=" * 70)
    # list files directly in too
    p = os.path.join(ROOT, sub)
    tree(p, maxdepth=3)
log.close()
