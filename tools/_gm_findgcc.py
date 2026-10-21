import os

targets = ("g++.exe", "gcc.exe", "mingw32-make.exe", "make.exe", "clang++.exe", "ninja.exe")
roots = [r"C:\\", r"D:\\", r"E:\\"]
skip_dirs = {"Windows", "$Recycle.Bin", "System Volume Information", "AppData",
             "node_modules", ".git", "ProgramData"}
hits = {t: [] for t in targets}
scanned = 0

for root in roots:
    for dp, dn, fn in os.walk(root):
        base = os.path.basename(dp)
        if base in skip_dirs or base.startswith("."):
            dn[:] = []
            continue
        dn[:] = [d for d in dn if d not in skip_dirs and not d.startswith(".")]
        scanned += 1
        for f in fn:
            if f.lower() in targets:
                hits[f.lower()].append(os.path.join(dp, f))
        if scanned > 60000:
            break

for t in targets:
    lst = hits[t]
    print(f"=== {t}: {len(lst)} ===")
    for p in lst[:15]:
        print("   ", p)

print("\n=== D:\\RuanJianKaiFa\\C++ ===")
p = r"D:\RuanJianKaiFa\C++"
if os.path.isdir(p):
    for e in sorted(os.listdir(p))[:40]:
        print("   ", e)
