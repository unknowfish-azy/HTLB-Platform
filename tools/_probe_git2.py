import os, urllib.request

print("== .git dir detail ==")
p = r"E:\Projects\GMTalker\.git"
for root, dirs, files in os.walk(p):
    for f in files:
        fp = os.path.join(root, f)
        try:
            sz = os.path.getsize(fp)
            print(round(sz/1048576, 2), "MB", fp.replace(p, "."))
        except Exception as e:
            print("ERR", fp, e)

print("== tarball size probe ==")
for ref in ["refs/heads/main", "refs/heads/master"]:
    url = f"https://codeload.github.com/GML-MMGroup/GMTalker/tar.gz/{ref}"
    try:
        req = urllib.request.Request(url, method="HEAD",
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            print(ref, "->", resp.status, resp.headers.get("Content-Length"))
            break
    except Exception as e:
        print(ref, "ERR:", type(e).__name__, str(e)[:200])
