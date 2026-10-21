import os, struct, uuid, sys

path = sys.argv[1] if len(sys.argv) > 1 else \
    r"E:\Projects\GMTalker\model\cooked\DunDun\Saved\Cooked\Windows\DunDun\Content\DunDun\Girl_Res\Model\DunDun_SkeletonMesh.uasset"

b = open(path, "rb").read()
print("file:", path, "size:", len(b))
off = 0
def u32(o): return struct.unpack_from("<I", b, o)[0]
def i32(o): return struct.unpack_from("<i", b, o)[0]
def u64(o): return struct.unpack_from("<Q", b, o)[0]

tag = u32(0); off = 4
print("Tag: 0x%08X (expect 0x9E2A83C1)" % tag)
legacyFileVersion = i32(off); off += 4
print("LegacyFileVersion:", legacyFileVersion)
if legacyFileVersion != -4:
    print("legacy path, stop"); raise SystemExit
legacyUE3Version = i32(off); off += 4
print("LegacyUE3Version:", legacyUE3Version)
fileVersionUE4 = i32(off); off += 4
fileVersionUE5 = i32(off); off += 4
print("FileVersionUE4:", fileVersionUE4, " FileVersionUE5:", fileVersionUE5)
fileVersionLicenseeUE4 = i32(off); off += 4
print("FileVersionLicenseeUE4:", fileVersionLicenseeUE4)

n = i32(off); off += 4
print("CustomVersionContainer count:", n)
custom = []
for i in range(n):
    g = uuid.UUID(bytes_le=b[off:off+16]); off += 16
    v = i32(off); off += 4
    custom.append((str(g), v))
for g, v in custom:
    print("    %s  => %d" % (g, v))

totalHeaderSize = i32(off); off += 4
# FString FolderName
def read_fstring(o):
    ln = i32(o); o += 4
    if ln == 0:
        return "", o
    if ln > 0:
        s = b[o:o+ln].decode("utf-8", "replace").rstrip("\x00"); o += ln
    else:
        ln = -ln * 2
        s = b[o:o+ln].decode("utf-16-le", "replace").rstrip("\x00"); o += ln
    return s, o
folder, off = read_fstring(off)
print("FolderName: %r" % folder)
packageFlags = u32(off); off += 4
print("PackageFlags: 0x%08X" % packageFlags)
nameCount = i32(off); off += 4
nameOffset = i32(off); off += 4
print("NameCount:", nameCount, "NameOffset:", nameOffset)
if packageFlags & 0x20000000:  # PKG_ContainsMapData? (not standard) skip
    pass
softObjectPathsCount = i32(off); off += 4
softObjectPathsOffset = i32(off); off += 4
print("SoftObjectPathsCount:", softObjectPathsCount, "Offset:", softObjectPathsOffset)
localizationId, off = read_fstring(off)
print("LocalizationId: %r" % localizationId)
gatherableTextDataCount = i32(off); off += 4
gatherableTextDataOffset = i32(off); off += 4
print("GatherableTextData:", gatherableTextDataCount, gatherableTextDataOffset)
exportOffset = i32(off); off += 4
exportCount = i32(off); off += 4
importOffset = i32(off); off += 4
importCount = i32(off); off += 4
dependsOffset = i32(off); off += 4
print("ExportOffset:", exportOffset, "ExportCount:", exportCount)
print("ImportOffset:", importOffset, "ImportCount:", importCount)
print("DependsOffset:", dependsOffset)
softPackageReferencesCount = i32(off); off += 4
softPackageReferencesOffset = i32(off); off += 4
print("SoftPackageRefs:", softPackageReferencesCount, softPackageReferencesOffset)
searchableNamesOffset = i32(off); off += 4
thumbnailTableOffset = i32(off); off += 4
print("SearchableNamesOffset:", searchableNamesOffset, "ThumbnailTableOffset:", thumbnailTableOffset)
guid = uuid.UUID(bytes_le=b[off:off+16]); off += 16
print("Guid:", guid)
generationCount = i32(off); off += 4
print("GenerationCount:", generationCount)
for i in range(generationCount):
    ec = i32(off); off += 4
    en = i32(off); off += 4
    print("   gen[%d] exportCount=%d nameCount=%d" % (i, ec, en))
savedByEngineVersion_major = u32(off); off += 4
savedByEngineVersion_minor = u32(off); off += 4
savedByEngineVersion_patch = u32(off); off += 4
savedByEngineVersion_changelist = u32(off); off += 4
savedByEngineVersion_branch, off = read_fstring(off)
print("SavedByEngineVersion: %d.%d.%d CL%d branch=%r" % (
    savedByEngineVersion_major, savedByEngineVersion_minor,
    savedByEngineVersion_patch, savedByEngineVersion_changelist, savedByEngineVersion_branch))
compat_major = u32(off); off += 4
compat_minor = u32(off); off += 4
compat_patch = u32(off); off += 4
compat_changelist = u32(off); off += 4
compat_branch, off = read_fstring(off)
print("CompatibleWithEngineVersion: %d.%d.%d CL%d branch=%r" % (
    compat_major, compat_minor, compat_patch, compat_changelist, compat_branch))
compressionFlags = u32(off); off += 4
n_comp = i32(off); off += 4
print("CompressionFlags:", compressionFlags, "compressedChunks:", n_comp)
for i in range(n_comp):
    off += 8 * 2 + 4 + 4  # compressed/uncompressed offsets+size
packageSource = u32(off); off += 4
print("PackageSource: 0x%08X" % packageSource)
n_add = i32(off); off += 4
print("additionalPackagesToCook count:", n_add)
for i in range(n_add):
    s, off = read_fstring(off)
    print("   ", s)
textureAllocations = i32(off); off += 4
print("TextureAllocations:", textureAllocations)
assetRegistryDataOffset = i32(off); off += 4
bulkDataStartOffset = i64_off = struct.unpack_from("<q", b, off)[0]; off += 8
print("AssetRegistryDataOffset:", assetRegistryDataOffset, "BulkDataStartOffset:", bulkDataStartOffset)
worldTileInfoDataOffset = i32(off); off += 4
print("WorldTileInfoDataOffset:", worldTileInfoDataOffset)
n_chunkid = i32(off); off += 4
print("ChunkIDs count:", n_chunkid)
for i in range(n_chunkid):
    cid = i32(off); off += 4
    print("   chunkId", cid)
preloadDependencyCount = i32(off); off += 4
preloadDependencyOffset = i32(off); off += 4
print("PreloadDependencyCount:", preloadDependencyCount, "Offset:", preloadDependencyOffset)
print("\nAFTER PRELOAD: offset =", off, " TotalHeaderSize =", totalHeaderSize,
      " NameOffset =", nameOffset)
print("remaining to NameOffset:", nameOffset - off)
print("\nHEX at current offset (128 bytes):")
for i in range(0, 128, 16):
    ch = b[off+i:off+i+16]
    print("%08X  %-47s  %s" % (off+i, " ".join("%02x" % c for c in ch),
                               "".join(chr(c) if 32 <= c < 127 else "." for c in ch)))
