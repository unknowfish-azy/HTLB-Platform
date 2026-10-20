# -*- coding: utf-8 -*-
import os, json

out = []
def w(s):
    out.append(str(s))

def walk(base, maxn=200):
    if not os.path.exists(base):
        w("NOT EXIST: %s" % base)
        return
    n = 0
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', 'target', '.svn')]
        for f in files:
            p = os.path.join(root, f)
            try:
                sz = os.path.getsize(p)
            except Exception:
                sz = -1
            w("%10d  %s" % (sz, p))
            n += 1
            if n >= maxn:
                w("... (truncated)")
                return

w("=== E:\\Projects top level ===")
try:
    for d in sorted(os.listdir("E:\\Projects")):
        w("  " + d)
except Exception as e:
    w("ERR %r" % e)

w("")
w("=== HowToLiveBetter ===")
b = "E:\\Projects\\HowToLiveBetter"
if os.path.isdir(b):
    for d in sorted(os.listdir(b))[:40]:
        w("  " + d)
    bk = os.path.join(b, "book")
    if os.path.isdir(bk):
        fs = sorted(os.listdir(bk))
        w("  book/ count=%d" % len(fs))
        for f in fs[:60]:
            w("    " + f)
else:
    w("NOT EXIST")

w("")
w("=== HTLB-Platform/data ===")
walk("E:\\Projects\\HTLB-Platform\\data", 60)

w("")
w("=== HTLB-Platform/htlb-knowledge (files) ===")
walk("E:\\Projects\\HTLB-Platform\\htlb-knowledge", 30)

w("")
w("=== HTLB-Platform root ===")
walk("E:\\Projects\\HTLB-Platform", 40)

open("E:\\Projects\\HTLB-Platform\\tools\\_probe.log", "w", encoding="utf-8").write("\n".join(out))
print("done")
