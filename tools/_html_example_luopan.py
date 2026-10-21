# -*- coding: utf-8 -*-
"""整仓克隆停滞（56MB/慢网络），改用 GitHub API 精准拉取 Html-Example 中的罗盘相关文件。"""
import os, json, urllib.request, urllib.error

REPO = "CuiYanchang-Github/Html-Example"
BRANCH = "master"
DEST = r"E:\Projects\Html-Example"
os.makedirs(DEST, exist_ok=True)

def get(url, binary=False):
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read() if binary else json.loads(r.read().decode("utf-8"))

# 1) 递归取文件树
print("[1] 拉取文件树 ...")
tree = get(f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1")
paths = [t["path"] for t in tree.get("tree", []) if t["type"] == "blob"]
print(f"  仓库文件总数: {len(paths)}")

# 2) 顶层目录分布
tops = {}
for p in paths:
    tops.setdefault(p.split("/")[0], 0)
    tops[p.split("/")[0]] += 1
print("  顶层目录:", dict(sorted(tops.items(), key=lambda x: -x[1])[:25]))

# 3) 定位罗盘相关
KEYS = ["罗盘", "luopan", "compass", "zhinanzhen", "指南针", "八卦", "bagua"]
hits = [p for p in paths if any(k in p.lower() for k in KEYS)]
print(f"\n[2] 罗盘相关文件 {len(hits)} 个:")
for h in hits:
    print("   ", h)

# 4) 下载命中的文件（若某目录整段命中，把同目录一起拉）
dl = set(hits)
for h in hits:
    d = h.rsplit("/", 1)[0] if "/" in h else ""
    if d:
        for p in paths:
            if p.startswith(d + "/"):
                dl.add(p)
dl = sorted(dl)
print(f"\n[3] 实际下载 {len(dl)} 个文件 -> {DEST}")
ok = fail = 0
for p in dl:
    local = os.path.join(DEST, p.replace("/", os.sep))
    os.makedirs(os.path.dirname(local), exist_ok=True)
    try:
        data = get(f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{urllib.parse.quote(p)}", binary=True)
        with open(local, "wb") as f:
            f.write(data)
        ok += 1
        print(f"   ✓ {p}  ({len(data)} B)")
    except Exception as e:
        fail += 1
        print(f"   ✗ {p}  {e}")

print(f"\n[DONE] 成功 {ok} / 失败 {fail}")

# 5) 打印罗盘主文件内容预览
print("\n" + "=" * 70)
print("[4] 罗盘主文件预览")
for p in dl:
    if p.lower().endswith((".html", ".js", ".css")):
        local = os.path.join(DEST, p.replace("/", os.sep))
        try:
            txt = open(local, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        print(f"\n----- {p} ({len(txt)} chars) -----")
        print(txt[:2600])
