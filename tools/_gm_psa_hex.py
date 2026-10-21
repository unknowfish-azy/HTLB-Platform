import os, struct

P = r'E:\Projects\GMTalker\model\gltf\actorx\DunDun\Content\DunDun\Girl_Res\Animation\shuohua01_Anim.psa'
with open(P, 'rb') as f:
    d = f.read(512)

def hexdump(b, base=0):
    for i in range(0, len(b), 16):
        row = b[i:i+16]
        print('%08X  %-47s  %s' % (base + i, ' '.join('%02X' % c for c in row),
              ''.join(chr(c) if 32 <= c < 127 else '.' for c in row)))

print('--- first 256 bytes ---')
hexdump(d[:256])

print()
print('--- int32 view (0..96) ---')
for i in range(0, 96, 4):
    print('  +%3d  int32=%12d  uint32=%12d  float=%s' % (
        i, struct.unpack_from('<i', d, i)[0], struct.unpack_from('<I', d, i)[0],
        struct.unpack_from('<f', d, i)[0]))

# scan for chunk id strings
print()
print('--- ascii strings in first 4KB of file ---')
with open(P, 'rb') as f:
    big = f.read(4096)
import re
for m in re.finditer(rb'[A-Za-z_]{4,}', big[:512]):
    print('  @%d %r' % (m.start(), m.group().decode('ascii')))
