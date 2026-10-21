import struct, os, sys, io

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
p += 8
p += 8
exportcount, exportoff = struct.unpack_from('<ii', ua, p); p += 8
importcount, importoff = struct.unpack_from('<ii', ua, p); p += 8

out = io.StringIO()
out.write("pkg: %s flags=0x%08X\n" % (s, pflags))
out.write("names=%d@%d imports=%d@%d exports=%d@%d\n" % (namecount, nameoff, importcount, importoff, exportcount, exportoff))

names = []
pp = nameoff
for i in range(namecount):
    s2, pp = read_str(ua, pp)
    names.append(s2)
out.write("name table ends at %d (importoff=%d) -> %s\n" % (pp, importoff, "OK" if pp == importoff else "MISMATCH"))

def nm(idx):
    if 0 <= idx < len(names):
        return names[idx]
    return "<BAD:%d>" % idx

stride = (exportoff - importoff) // importcount
out.write("\n=== IMPORT TABLE (%d entries, stride=%d) ===\n" % (importcount, stride))
for i in range(importcount):
    base = importoff + i * stride
    cp = struct.unpack_from('<i', ua, base)[0]
    cn = struct.unpack_from('<i', ua, base + 8)[0]
    outer = struct.unpack_from('<i', ua, base + 16)[0]
    on = struct.unpack_from('<i', ua, base + 20)[0]
    e24 = struct.unpack_from('<i', ua, base + 24)[0]
    e28 = struct.unpack_from('<i', ua, base + 28)[0] if stride >= 32 else -999
    out.write("[%3d] CP=%-26s CN=%-26s Outer=%-5d Obj=%-34s (+24)=%d (+28)=%d\n" % (
        i, nm(cp), nm(cn), outer, nm(on), e24, e28))

out.write("\n=== NAMES ===\n")
for i, n in enumerate(names):
    out.write("  %3d  %s\n" % (i, n))

txt = out.getvalue()
# strip anything non-printable just in case
txt = "".join(ch if ch == "\n" or 32 <= ord(ch) < 127 else "?" for ch in txt)
open(r"E:\Projects\HTLB-Platform\tools\_gm_imports3.txt", "w", encoding="ascii").write(txt)
print("written, lines:", txt.count("\n"))
