import os, sys, shutil, urllib.request, tarfile, time

DEST = r"E:\Projects\GMTalker"
TAR = r"E:\Projects\_gmtalker_dl.tar.gz"
URL = "https://codeload.github.com/GML-MMGroup/GMTalker/tar.gz/refs/heads/main"

# 清理半成品 clone 目录
if os.path.isdir(DEST):
    shutil.rmtree(DEST, ignore_errors=True)
    print("cleaned half-finished clone dir")

t0 = time.time()
req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
print("downloading", URL, flush=True)
with urllib.request.urlopen(req, timeout=600) as resp:
    total = resp.headers.get("Content-Length")
    total = int(total) if total else 0
    print("content-length:", total, flush=True)
    got = 0
    with open(TAR, "wb") as f:
        while True:
            chunk = resp.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if got % (20 * 1024 * 1024) < 262144:
                print(f"  {got/1048576:.0f} MB / "
                      f"{(total/1048576 if total else 0):.0f} MB "
                      f"({time.time()-t0:.0f}s)", flush=True)
print(f"download done: {got/1048576:.1f} MB in {time.time()-t0:.0f}s", flush=True)

print("extracting...", flush=True)
with tarfile.open(TAR, "r:gz") as tf:
    tf.extractall(r"E:\Projects")
# codeload 顶层目录形如 GMTalker-main
top = None
for name in os.listdir(r"E:\Projects"):
    if name.startswith("GMTalker-") and os.path.isdir(os.path.join(r"E:\Projects", name)):
        top = os.path.join(r"E:\Projects", name)
        break
if top:
    if os.path.exists(DEST):
        shutil.rmtree(DEST, ignore_errors=True)
    os.rename(top, DEST)
    print("extracted to", DEST)
else:
    print("WARN: top dir not found, extracted as-is")

os.remove(TAR)
n = sum(len(files) for _, _, files in os.walk(DEST))
print("DONE files:", n, "elapsed:", round(time.time()-t0, 1), "s")
