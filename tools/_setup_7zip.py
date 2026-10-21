import os, urllib.request, subprocess, sys, time

D = r"E:\Tools\7-Zip-Full"
exe = r"E:\Tools\7z2500-x64.exe"
url = "https://www.7-zip.org/a/7z2500-x64.exe"

if not os.path.exists(exe):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    with open(exe, "wb") as f:
        f.write(data)
    print("downloaded installer", round(len(data)/1048576, 2), "MB")

# NSIS 静默安装到指定目录
os.makedirs(D, exist_ok=True)
cmd = f'"{exe}" /S /D={D}'
print("installing:", cmd)
r = subprocess.run(cmd, shell=True, capture_output=True, timeout=300,
                   creationflags=0x08000000)
print("install rc:", r.returncode)
time.sleep(2)

z7 = os.path.join(D, "7z.exe")
print("7z.exe exists:", os.path.exists(z7))
if os.path.exists(z7):
    r2 = subprocess.run([z7], capture_output=True, timeout=60)
    out = (r2.stdout or b"") + (r2.stderr or b"")
    print("7z version:", out.decode("utf-8", "replace")[:200].replace("\n", " "))
    print("SEVENZIP_FULL_OK")
