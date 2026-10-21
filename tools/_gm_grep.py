import os, sys, re

base = sys.argv[1]
pat = sys.argv[2]
ctx = int(sys.argv[3]) if len(sys.argv) > 3 else 0
rx = re.compile(pat, re.IGNORECASE)

exts = (".cs",)
count = 0
for dp, dn, fn in os.walk(base):
    dn[:] = [d for d in dn if d not in (".git", "obj", "bin")]
    for f in fn:
        if not f.endswith(exts):
            continue
        fp = os.path.join(dp, f)
        try:
            lines = open(fp, encoding="utf-8", errors="replace").read().split("\n")
        except Exception:
            continue
        for i, ln in enumerate(lines):
            if rx.search(ln):
                count += 1
                print(f"--- {fp}:{i+1}")
                for j in range(max(0, i - ctx), min(len(lines), i + ctx + 1)):
                    print(f"  {j+1:5d}| {lines[j]}")
                print()
                if count > 60:
                    print("...(truncated)")
                    sys.exit(0)
print("total hits:", count)
