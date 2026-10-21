import os
d = r"E:\Projects\GMTalker\model\gltf"
print("exists:", os.path.isdir(d))
if os.path.isdir(d):
    for dp, dn, fn in os.walk(d):
        for f in fn:
            fp = os.path.join(dp, f)
            print("%12d  %s" % (os.path.getsize(fp), fp))
print("--- (end) ---")
