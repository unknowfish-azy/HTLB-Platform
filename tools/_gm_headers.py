import os, struct, binascii

def hexdump(b, base=0, n=256):
    out = []
    for i in range(0, min(len(b), n), 16):
        chunk = b[i:i+16]
        out.append("%08X  %-47s  %s" % (
            base + i,
            " ".join("%02x" % c for c in chunk),
            "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)))
    return "\n".join(out)

P = r"E:\Projects\GMTalker\model\paks"

for name in ("global.utoc", "DunDun-Windows.utoc"):
    fp = os.path.join(P, name)
    if not os.path.exists(fp):
        print("missing", name); continue
    b = open(fp, "rb").read(512)
    print("=" * 70)
    print(name, "size:", os.path.getsize(fp))
    print(hexdump(b))
    magic = b[:16]
    ver = struct.unpack_from("<I", b, 16)[0]
    print("TocMagic :", magic)
    print("TocVersion:", ver)
    # common field offsets
    for off, label in [(20, "f20"), (24, "TocHeaderSize"), (28, "TocEntryCount"),
                       (32, "TocCompressedBlockEntryCount"), (36, "TocCompressedBlockEntrySize"),
                       (40, "CompressionMethodNameCount"), (44, "CompressionMethodNameLength"),
                       (48, "CompressionBlockSize"), (52, "DirectoryIndexSize"),
                       (56, "PartitionCount")]:
        print("  +%-2d %-32s = %d" % (off, label, struct.unpack_from("<I", b, off)[0]))

# pak: FPakInfo at tail
for name in ("DunDun-Windows.pak",):
    fp = os.path.join(P, name)
    if not os.path.exists(fp):
        continue
    sz = os.path.getsize(fp)
    print("\n" + "=" * 70)
    print(name, "size:", sz)
    f = open(fp, "rb")
    head = f.read(256)
    print("--- head ---")
    print(hexdump(head))
    for tailn in (100, 150, 200, 256):
        f.seek(sz - tailn)
        tail = f.read(tailn)
        idx = tail.find(binascii.a2hex(b"") if False else bytes.fromhex("E1F2A15A"))
        if idx >= 0:
            print("--- FPakInfo magic found at %d bytes from EOF ---" % (tailn - idx))
            inf = tail[idx:]
            print(hexdump(inf, 0, 80))
            enc, encIdx, magic, ver, idxSz, idxHashOff, idxEncrypted = struct.unpack_from("<IIIIIQB", inf, 0)
            print("EncryptionKeyGuid(16b) ...")
            print("bEncrypted=%d bIndexEncrypted=%d magic=0x%08X version=%d indexSize=%d indexOffset=%d bIndexIsFrozenIdxEncryptedByte=%d" %
                  (enc, encIdx, magic, ver, idxSz, idxHashOff, idxEncrypted))
            break
    else:
        print("FPakInfo magic not found in last 256 bytes")
