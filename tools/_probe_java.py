import os
ROOT = r"E:\Projects\HTLB-Platform"
out = open(r"E:\Projects\HTLB-Platform\tools\_probe_java.log", "w", encoding="utf-8")
def w(s=""):
    print(s); out.write(s + "\n")

skip = {"target", "node_modules", ".git", "__pycache__"}
for mod in ["htlb-admin", "htlb-system", "htlb-common", "htlb-framework", "htlb-knowledge", "htlb-quartz"]:
    p = os.path.join(ROOT, mod, "src")
    w("=" * 70)
    w(mod)
    w("=" * 70)
    if not os.path.isdir(p):
        w(" (no src)"); continue
    for root, dirs, files in os.walk(p):
        dirs[:] = sorted([d for d in dirs if d not in skip])
        depth = root[len(p):].count(os.sep)
        ind = "  " * depth
        rel = root[len(p):].replace("\\", "/").lstrip("/")
        if rel:
            w(ind + rel + "/")
        fl = sorted(files)
        for f in fl[:40]:
            w(ind + "  " + f)
        if len(fl) > 40:
            w(ind + "  ...%d more" % (len(fl) - 40))
    w()
out.close()
