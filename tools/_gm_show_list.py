import json, os

p = r"E:\Projects\GMTalker\model\mappings\_listing.json"
u = json.load(open(p, encoding="utf-8"))
print("count:", len(u))
for i, x in enumerate(u):
    print("%3d  %s" % (i, x))
