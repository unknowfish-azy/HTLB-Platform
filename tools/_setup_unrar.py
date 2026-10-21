import os, urllib.request, subprocess, sys

D = r"E:\Tools\unrar"
os.makedirs(D, exist_ok=True)
exe = os.path.join(D, "unrarw64.exe")
url = "https://www.rarlab.com/rar/unrarw64.exe"

if not os.path.exists(exe):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = r.read()
    with open(exe, "wb") as f:
        f.write(data)
    print("downloaded", round(len(data)/1024, 1), "KB")

# 自解压（SFX 会在当前目录释放 UnRAR.exe）
r = subprocess.run([exe], cwd=D, capture_output=True, timeout=120,
                   creationflags=0x08000000)  # CREATE_NO_WINDOW
print("sfx rc:", r.returncode)
print("files now:", os.listdir(D))

UN = os.path.join(D, "UnRAR.exe")
if os.path.exists(UN):
    r2 = subprocess.run([UN], capture_output=True, timeout=60)
    out = (r2.stdout or b"") + (r2.stderr or b"")
    print("unrar version:", out.decode("utf-8", "replace")[:300])
    print("UNRAR_OK")
else:
    print("UNRAR_MISSING")
