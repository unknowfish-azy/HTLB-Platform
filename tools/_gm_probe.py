import os

roots = [
    r"E:\Projects\HTLB-Platform\tools\dl\cue4parse",
    r"E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master",
    r"E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\GMTalkerExport",
]
for r in roots:
    print("=== EXISTS:", r, os.path.isdir(r))
    if os.path.isdir(r):
        for e in sorted(os.listdir(r))[:40]:
            print("   ", e)

# find dll / csproj anywhere under cue4parse
base = r"E:\Projects\HTLB-Platform\tools\dl\cue4parse"
hits_dll, hits_csproj = [], []
for dp, dn, fn in os.walk(base):
    dn[:] = [d for d in dn if d not in ("obj", ".git")]
    for f in fn:
        if f.endswith(".dll"):
            hits_dll.append(os.path.join(dp, f))
        elif f.endswith(".csproj"):
            hits_csproj.append(os.path.join(dp, f))
print("\n=== csproj count:", len(hits_csproj))
for p in hits_csproj[:20]:
    print("   ", p)
print("\n=== dll count:", len(hits_dll))
for p in hits_dll[:20]:
    print("   ", p)
