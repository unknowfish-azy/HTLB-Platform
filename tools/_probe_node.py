import os
base = r"E:\Projects\HTLB-Platform\htlb-console"
nm = os.path.join(base, "node_modules")
print("node_modules exists:", os.path.isdir(nm))
if os.path.isdir(nm):
    dirs = [d for d in os.listdir(nm) if os.path.isdir(os.path.join(nm, d))]
    print("dir count:", len(dirs))
    ts = os.path.join(nm, "typescript")
    print("typescript exists:", os.path.isdir(ts))
    if os.path.isdir(ts):
        print("ts bin:", os.listdir(os.path.join(ts, "bin")))
    # find tsc.js anywhere
    for root, ds, fs in os.walk(nm):
        if "tsc.js" in fs:
            print("found tsc.js at:", os.path.join(root, "tsc.js"))
            break
    # find vite bin
    vb = os.path.join(nm, "vite", "bin", "vite.js")
    print("vite.js exists:", os.path.isfile(vb))
