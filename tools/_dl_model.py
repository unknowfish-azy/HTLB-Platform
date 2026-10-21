import os, sys, time, urllib.request

BASE = "https://hf-mirror.com/calyi/GMTalker/resolve/main/"
OUTDIR = r"E:\Projects\GMTalker\model"
FILES = ["WindowsDunDun.rar", "DunDun.rar"]

os.makedirs(OUTDIR, exist_ok=True)

def download(fname):
    dest = os.path.join(OUTDIR, fname)
    part = dest + ".part"
    url = BASE + fname
    got = os.path.getsize(part) if os.path.exists(part) else 0
    t0 = time.time()
    last_print = 0.0
    while True:
        headers = {"User-Agent": "Mozilla/5.0"}
        if got:
            headers["Range"] = f"bytes={got}-"
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=120) as resp:
                total = resp.headers.get("Content-Length")
                if resp.status == 206 and total:
                    total = int(total) + got
                elif total:
                    total = int(total)
                else:
                    total = 0
                mode = "ab" if (got and resp.status == 206) else "wb"
                if mode == "wb":
                    got = 0
                with open(part, mode) as f:
                    while True:
                        chunk = resp.read(1024 * 512)
                        if not chunk:
                            break
                        f.write(chunk)
                        got += len(chunk)
                        if time.time() - last_print > 15:
                            last_print = time.time()
                            spd = got / max(1e-6, (time.time() - t0)) / 1048576
                            print(f"  {fname}: {got/1048576:.0f} MB"
                                  f"{' / %.0f MB' % (total/1048576) if total else ''}"
                                  f"  {spd:.1f} MB/s", flush=True)
            break
        except Exception as e:
            print(f"  retry after error: {type(e).__name__} {str(e)[:120]}", flush=True)
            time.sleep(5)
    os.rename(part, dest)
    print(f"DONE {fname}: {got/1048576:.1f} MB in {time.time()-t0:.0f}s", flush=True)
    return dest

for f in FILES:
    p = os.path.join(OUTDIR, f)
    if os.path.exists(p) and os.path.getsize(p) > 1024 * 1024:
        print("skip existing", f, round(os.path.getsize(p)/1048576, 1), "MB")
        continue
    print("downloading", f, flush=True)
    download(f)

print("ALL_DONE")
