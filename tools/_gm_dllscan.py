import os

want = ("cue4parse-natives", "acl", "oo2core", "oodle")
roots = [r"E:\Tools\FModel", r"E:\Tools\UModel", r"E:\Projects\GMTalker\model",
         r"E:\Projects\HTLB-Platform\tools\dl\cue4parse"]
found = []
for r in roots:
    if not os.path.isdir(r):
        print("missing:", r); continue
    for dp, dn, fn in os.walk(r):
        for f in fn:
            lf = f.lower()
            if any(w in lf for w in want) and lf.endswith((".dll", ".so", ".dylib", ".pdb")):
                found.append((os.path.join(dp, f), os.path.getsize(os.path.join(dp, f))))

print("found:", len(found))
for p, sz in sorted(found):
    print("%10d  %s" % (sz, p))

print("\n=== FModel top-level ===")
p = r"E:\Tools\FModel"
if os.path.isdir(p):
    for e in sorted(os.listdir(p))[:60]:
        print("   ", e)
