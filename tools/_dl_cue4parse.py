import os, urllib.request, tarfile

BASE = "E:/Projects/HTLB-Platform/tools/dl"
os.makedirs(BASE, exist_ok=True)

REPOS = [
    ("https://codeload.github.com/FabianFG/CUE4Parse/tar.gz/refs/heads/master", "cue4parse"),
    ("https://codeload.github.com/FabianFG/CUE4Parse-Conversion/tar.gz/refs/heads/master", "cue4parse-conv"),
]

for url, name in REPOS:
    tgz = os.path.join(BASE, name + ".tar.gz")
    if not os.path.exists(tgz):
        print("downloading", url, flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=300) as r:
            data = r.read()
        with open(tgz, "wb") as f:
            f.write(data)
        print("downloaded", name, round(len(data)/1048576, 2), "MB", flush=True)
    else:
        print("exists", name, flush=True)

    dest = os.path.join(BASE, name)
    if not os.path.isdir(dest):
        with tarfile.open(tgz, "r:gz") as tf:
            tf.extractall(dest)
    top = [d for d in os.listdir(dest) if os.path.isdir(os.path.join(dest, d))]
    print(name, "->", top, flush=True)

print("ALL_DONE")
