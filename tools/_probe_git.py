import subprocess, time

# 1. 查找 git 进程（tasklist 输出为 GBK）
print("== git processes ==")
r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq git.exe", "/FO", "CSV"],
                   capture_output=True)
out = r.stdout.decode("gbk", errors="replace")
print(out[:2000])

# 2. 测试到 github.com 的连通性与速度
print("== github connectivity ==")
import urllib.request
t0 = time.time()
try:
    req = urllib.request.Request("https://github.com/GML-MMGroup/GMTalker",
                                 headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read(200000)
        print("status:", resp.status, "bytes:", len(data),
              "elapsed:", round(time.time()-t0, 1), "s")
except Exception as e:
    print("ERR:", type(e).__name__, str(e)[:300])

# 3. 测试 codeload（git 对象下载走这个 host）
print("== codeload connectivity ==")
t0 = time.time()
try:
    req = urllib.request.Request(
        "https://codeload.github.com/GML-MMGroup/GMTalker/tar.gz/refs/heads/main",
        headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        chunk = resp.read(65536)
        print("status:", resp.status, "first-chunk:", len(chunk),
              "elapsed:", round(time.time()-t0, 1), "s")
except Exception as e:
    print("ERR:", type(e).__name__, str(e)[:300])
