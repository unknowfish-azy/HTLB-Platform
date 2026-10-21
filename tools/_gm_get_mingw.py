import os, sys, time, urllib.request

ARCH = r"E:\安装包"
DEST = r"E:\Tools\mingw64"
os.makedirs(ARCH, exist_ok=True)
os.makedirs(r"E:\Tools", exist_ok=True)

URLS = [
    "https://github.com/niXman/mingw-builds-binaries/releases/download/13.2.0-rt_v11-rev1/x86_64-13.2.0-release-posix-seh-msvcrt-rt_v11-rev1.7z",
    "https://github.com/niXman/mingw-builds-binaries/releases/download/14.2.0-rt_v12-rev0/x86_64-14.2.0-release-posix-seh-msvcrt-rt_v12-rev0.7z",
]
out = os.path.join(ARCH, "mingw64.7z")


def dl(url):
    print("GET", url, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r, open(out, "wb") as f:
        total = int(r.headers.get("Content-Length", 0))
        print("  content-length:", total, flush=True)
        done = 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if done % (8 << 20) < (1 << 20):
                print("  %d/%d (%.1fs)" % (done, total, time.time() - t0), flush=True)
    print("  done %d bytes in %.1fs" % (os.path.getsize(out), time.time() - t0), flush=True)
    return True


for u in URLS:
    try:
        if dl(u):
            print("OK ->", out)
            break
    except Exception as ex:
        print("  FAILED:", ex, flush=True)
else:
    print("ALL FAILED")
    sys.exit(1)
