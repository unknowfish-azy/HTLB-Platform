import struct, os, sys

def read_fstring(b, p):
    ln = struct.unpack_from('<i', b, p)[0]
    if ln < 0:
        return b[p+4:p+4-2*ln].decode('utf-16-le', 'replace'), p + 4 - 2*ln
    if ln == 0:
        return '', p + 4
    return b[p+4:p+4+ln].decode('utf-8', 'replace'), p + 4 + ln

def read_str(b, p):
    ln = struct.unpack_from('<i', b, p)[0]
    if ln < 0:
        return b[p+4:p+4-2*ln].decode('utf-16-le', 'replace'), p + 4 - 2*ln + 4
    if ln == 0:
        return '', p + 8
    return b[p+4:p+4+ln].decode('utf-8', 'replace'), p + 4 + ln + 4

path = sys.argv[1] if len(sys.argv) > 1 else \
    r"E:\Projects\GMTalker\model\cooked\DunDun\Saved\Cooked\Windows\DunDun\Content\DunDun\Girl_Res\Animation\shuohua01_Anim.uasset"
ua = open(path, 'rb').read()

s, p = read_fstring(ua, 32)
pflags = struct.unpack_from('<I', ua, p)[0]; p += 4
namecount, nameoff = struct.unpack_from('<ii', ua, p); p += 8
p += 8   # soft object paths
p += 8   # gatherable
exportcount, exportoff = struct.unpack_from('<ii', ua, p); p += 8
importcount, importoff = struct.unpack_from('<ii', ua, p); p += 8
print("pkg:", s, "flags=0x%08X" % pflags)
print("names=%d@%d  imports=%d@%d  exports=%d@%d" % (namecount, nameoff, importcount, importoff, exportcount, exportoff))

names = []
pp = nameoff
for i in range(namecount):
    s2, pp = read_str(ua, pp)
    names.append(s2)
print("name table ends at %d (importoff=%d) -> %s" % (pp, importoff, "OK" if pp == importoff else "MISMATCH"))

def nm(idx):
    return names[idx] if 0 <= idx < len(names) else "<BAD:%d>" % idx

stride = (exportoff - importoff) // importcount
print("\n=== IMPORT TABLE (%d entries, stride=%d) ===" % (importcount, stride))
for i in range(importcount):
    base = importoff + i * stride
    cp = struct.unpack_from('<i', ua, base)[0]
    cn = struct.unpack_from('<i', ua, base + 8)[0]
    outer = struct.unpack_from('<i', ua, base + 16)[0]
    on = struct.unpack_from('<i', ua, base + 20)[0]
    extra = struct.unpack_from('<i', ua, base + 28)[0] if stride >= 32 else None
    extra2 = struct.unpack_from('<i', ua, base + 24)[0]
    print("[%3d] CP=%-26s CN=%-26s Outer=%-5d Obj=%-34s (+24)=%d (+28)=%d" % (
        i, nm(cp), nm(cn), outer, nm(on), extra2, extra if extra is not None else -999))

print("\n=== NAMES ===")
for i, n in enumerate(names):
    print("  %3d  %s" % (i, n))
