import os

ROOT = r"E:\Projects\GMTalker"
print("exists:", os.path.isdir(ROOT))
if not os.path.isdir(ROOT):
    raise SystemExit

interesting_ext = {".usmap", ".ini", ".exe", ".pak", ".utoc", ".ucas", ".sig", ".json",
                   ".uplugin", ".txt", ".log", ".manifest", ".dll", ".pakindex"}
hits = {e: [] for e in interesting_ext}
total = 0
for dp, dn, fn in os.walk(ROOT):
    total += len(fn)
    for f in fn:
        ext = os.path.splitext(f)[1].lower()
        if ext in hits:
            hits[ext].append(os.path.join(dp, f))

print("total files:", total)
for ext, lst in hits.items():
    if not lst:
        continue
    print(f"\n=== {ext} ({len(lst)}) ===")
    for p in lst[:40]:
        print("   %12d  %s" % (os.path.getsize(p), p))

# top-level dirs
print("\n=== top-level ===")
for e in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, e)
    print("   ", "DIR " if os.path.isdir(p) else "FILE", e)

# depth-limited tree of model dir
MODEL = os.path.join(ROOT, "model")
if os.path.isdir(MODEL):
    print("\n=== model tree (<=4 levels) ===")
    for dp, dn, fn in os.walk(MODEL):
        depth = dp[len(MODEL):].count(os.sep)
        if depth > 4:
            dn[:] = []
            continue
        print("   " + "  " * depth + os.path.basename(dp) + "/" + f"   ({len(fn)} files)")
