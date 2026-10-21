import os, struct, sys

path = sys.argv[1] if len(sys.argv) > 1 else \
    r"E:\Projects\GMTalker\model\cooked\DunDun\Saved\Cooked\Windows\DunDun\Content\DunDun\Girl_Res\Animation\shuohua01_Anim.uasset"

b = open(path, "rb").read()
def i32(o): return struct.unpack_from("<i", b, o)[0]
def u32(o): return struct.unpack_from("<I", b, o)[0]

# --- minimal summary: find offsets we need (LegacyFileVersion=-8 layout) ---
off = 4
legacy = i32(off); off += 4
assert legacy == -8, legacy
off += 4   # UE3 version
ue4 = i32(off); off += 4
ue5 = i32(off); off += 4
off += 4   # licensee
n_custom = i32(off); off += 4
print("FileVersionUE4:", ue4, "UE5:", ue5, "customVersions:", n_custom)
off += 20 * n_custom
total_header = i32(off); off += 4
def rfstr(o):
    ln = i32(o); o += 4
    if ln == 0: return "", o
    if ln > 0:
        return b[o:o+ln].decode("utf-8", "replace").rstrip("\x00"), o + ln
    ln *= -2
    return b[o:o+ln].decode("utf-16-le", "replace").rstrip("\x00"), o + ln
folder, off = rfstr(off)
pkgflags = u32(off); off += 4
name_count = i32(off); off += 4
name_off = i32(off); off += 4
soft_cnt = i32(off); off += 4
soft_off = i32(off); off += 4
loc, off = rfstr(off)
off += 8  # gatherable
export_off = i32(off); off += 4
export_cnt = i32(off); off += 4
import_off = i32(off); off += 4
import_cnt = i32(off); off += 4

print("folder=%r pkgflags=0x%08X" % (folder, pkgflags))
print("names=%d@%d imports=%d@%d exports=%d@%d" % (name_count, name_off, import_cnt, import_off, export_cnt, export_off))

# --- name table ---
names = []
o = name_off
for i in range(name_count):
    s, o = rfstr(o)
    o += 4  # hash
    names.append(s)

print("\n=== IMPORT TABLE (%d entries, stride %d) ===" % (
    import_cnt, (export_off - import_off) // import_cnt if import_cnt else 0))
stride = (export_off - import_off) // import_cnt
for i in range(import_cnt):
    base = import_off + i * stride
    cp_i, cp_n = i32(base), i32(base + 4)
    cn_i, cn_n = i32(base + 8), i32(base + 12)
    outer = i32(base + 16)
    on_i, on_n = i32(base + 20), i32(base + 24)
    extra = i32(base + 28) if stride >= 32 else None
    def nm(idx):
        return names[idx] if 0 <= idx < len(names) else f"<bad {idx}>"
    print("[%3d] ClassPackage=%-28s ClassName=%-24s OuterIndex=%-5d ObjectName=%-30s extra=%s" % (
        i, nm(cp_i), nm(cn_i), outer, nm(on_i), extra))
    print("        raw: %s" % " ".join("%02x" % c for c in b[base:base+stride]))

print("\n=== NAME TABLE (first 40) ===")
for i, n in enumerate(names[:40]):
    print("  %3d  %s" % (i, n))
