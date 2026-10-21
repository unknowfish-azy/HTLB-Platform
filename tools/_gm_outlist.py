import os, json, struct

d = r"E:\Projects\GMTalker\model\gltf"
rows = []
for dp, dn, fn in os.walk(d):
    for f in fn:
        p = os.path.join(dp, f)
        rows.append((os.path.getsize(p), p))
rows.sort(key=lambda x: -x[0])
print("total files:", len(rows), " total bytes:", sum(s for s, _ in rows))
for s, p in rows:
    print("%10d  %s" % (s, os.path.relpath(p, d)))

# validate glb header
print("\n=== GLB validation ===")
for s, p in rows:
    if not p.lower().endswith(".glb"):
        continue
    with open(p, "rb") as f:
        head = f.read(12)
    magic, ver, length = struct.unpack("<III", head)
    print("%s" % os.path.basename(p))
    print("   magic=0x%08X (%s) version=%d declaredLength=%d actual=%d %s" % (
        magic, {0x46546C67: "glTF"}.get(magic, "?"), ver, length, s,
        "OK" if length == s else "LEN MISMATCH"))
    # read JSON chunk
    with open(p, "rb") as f:
        f.seek(12)
        clen, ctype = struct.unpack("<II", f.read(8))
        js = f.read(clen).decode("utf-8", "replace")
    j = json.loads(js)
    print("   meshes=%d nodes=%d materials=%d skins=%d animations=%d images=%d textures=%d accessors=%d" % (
        len(j.get("meshes", [])), len(j.get("nodes", [])), len(j.get("materials", [])),
        len(j.get("skins", [])), len(j.get("animations", [])), len(j.get("images", [])),
        len(j.get("textures", [])), len(j.get("accessors", []))))
    print("   generator:", j.get("asset", {}).get("generator"))
    if j.get("skins"):
        sk = j["skins"][0]
        print("   skin[0]: joints=%d name=%s" % (len(sk.get("joints", [])), sk.get("name")))
    for m in j.get("meshes", []):
        print("   mesh '%s' primitives=%d%s" % (
            m.get("name"), len(m.get("primitives", [])),
            " targets=" + str(len(m["primitives"][0].get("targets", []))) if m.get("primitives") else ""))
