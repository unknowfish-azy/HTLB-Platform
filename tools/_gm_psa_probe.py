import os, struct, glob

PSA_DIR = r'E:\Projects\GMTalker\model\gltf\actorx\DunDun\Content\DunDun\Girl_Res\Animation'

def chunks(data):
    off = 0
    out = []
    while off + 32 <= len(data):
        cid = data[off:off+20].split(b'\x00')[0].decode('ascii', 'replace')
        typeflag, datasize, datacount = struct.unpack_from('<iii', data, off+20)
        body = data[off+32: off+32+datasize*max(datacount, 1) if datasize > 0 else off+32]
        out.append((cid, typeflag, datasize, datacount, off))
        off += 32 + datasize * max(datacount, 1)
        if datasize == 0:
            break
    return out

for p in sorted(glob.glob(os.path.join(PSA_DIR, '*.psa'))):
    with open(p, 'rb') as f:
        d = f.read()
    print('=' * 70)
    print(os.path.basename(p), len(d), 'bytes')
    for cid, tf, ds, dc, off in chunks(d):
        print('  chunk %-12s typeFlag=%d dataSize=%d dataCount=%d @%d' % (cid, tf, ds, dc, off))
        if cid == 'ANIMHEAD' and ds >= 164:
            b = d[off+32: off+32+ds*dc]
            name = b[0:64].split(b'\x00')[0].decode('utf-8', 'replace')
            group = b[64:128].split(b'\x00')[0].decode('utf-8', 'replace')
            (totalBones, rootInclude, keyCompStyle, keyQuotum, keyReduction,
             trackTime, animRate, startBone, firstRawFrame, numRawFrames) = struct.unpack_from('<7i f 3i', b, 128)
            print('      name=%r group=%r' % (name, group))
            print('      totalBones=%d rootInclude=%d keyCompStyle=%d keyQuotum=%d' % (totalBones, rootInclude, keyCompStyle, keyQuotum))
            print('      trackTime=%d animRate=%g startBone=%d firstRawFrame=%d numRawFrames=%d' % (
                trackTime, animRate, startBone, firstRawFrame, numRawFrames))
            print('      duration=%.4fs' % (numRawFrames / animRate if animRate else 0))
        if cid == 'BONENAMES':
            b = d[off+32: off+32+ds*dc]
            names = []
            for i in range(dc):
                nm = b[i*ds: i*ds+64].split(b'\x00')[0].decode('utf-8', 'replace')
                flags, nchild, parent = struct.unpack_from('<3i', b, i*ds+64)
                names.append((nm, flags, nchild, parent))
            print('      first 8 bones:', names[:8])
            print('      last 3 bones :', names[-3:])
        if cid == 'RAWKEYS':
            print('      key stride=%d  total keys=%d  (=%d bones x %d frames)' % (
                ds, dc, 0, 0))
            b = d[off+32: off+32+ds*dc]
            qx, qy, qz, qw, px, py, pz, t = struct.unpack_from('<8f', b, 0)
            print('      key[0]: quat=(%.4f %.4f %.4f %.4f) pos=(%.3f %.3f %.3f) time=%.5f' % (qx, qy, qz, qw, px, py, pz, t))
            if ds == 32 and dc >= 2:
                qx, qy, qz, qw, px, py, pz, t = struct.unpack_from('<8f', b, ds)
                print('      key[1]: quat=(%.4f %.4f %.4f %.4f) pos=(%.3f %.3f %.3f) time=%.5f' % (qx, qy, qz, qw, px, py, pz, t))
