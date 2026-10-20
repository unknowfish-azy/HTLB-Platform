import os, zipfile

ZIP = r"E:\SmartOpsAgent4.2\SmartOpsAgent.zip"
OUT = r"E:\tmp\smartops_ref"
os.makedirs(OUT, exist_ok=True)

MINIZIP = r"E:\tmp\_mini.zip"
open(MINIZIP, "wb").write(b"")

z = zipfile.ZipFile(ZIP)
names = z.namelist()
print("entries:", len(names))

# print name table for a manual view (raw lines)
with open(r"E:\Projects\HTLB-Platform\tools\_probe_mini3.log", "w", encoding="utf-8") as fh:
    def w(s=""):
        print(s)
        fh.write(s + "\n")
    w("=== ALL ENTRIES (first 400) ===")
    for n in names[:400]:
        w(n)
    w()
    w("=== MINI HITS ===")
    hits = [n for n in names if "mini" in n.lower()]
    for h in hits[:200]:
        w(h)
    w("total mini hits: %d" % len(hits))
    w()
    w("=== TOP-LEVEL ===")
    tops = sorted({n.split("/")[0] for n in names})
    for t in tops:
        w(t)
