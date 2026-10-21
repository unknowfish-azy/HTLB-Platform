# -*- coding: utf-8 -*-
"""修复 Html-Example 空克隆，并在两仓库中定位「罗盘 / luopan / compass」相关文件。"""
import os, subprocess, shutil

BASE = r"E:\Projects"
HTML = os.path.join(BASE, "Html-Example")
XY  = os.path.join(BASE, "xuanxueapp")
URL = "https://github.com/CuiYanchang-Github/Html-Example.git"

def run(args, cwd=None, timeout=300):
    try:
        p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"

# 1) 若 Html-Example 是空壳（无 .git 且无文件）→ 删空目录后重克
if os.path.isdir(HTML):
    has_git = os.path.isdir(os.path.join(HTML, ".git"))
    entries = os.listdir(HTML)
    print(f"[CHECK] Html-Example 存在: .git={has_git} 条目={entries}")
    if not has_git and not entries:
        os.rmdir(HTML)
        print("[FIX ] 空目录已删除，重新克隆")
        rc, out, err = run(["git", "clone", "--depth", "1", URL, HTML], timeout=600)
        print(f"  clone rc={rc}")
        if out: print("  OUT:", out[:800])
        if err: print("  ERR:", err[:800])
    elif not has_git and entries:
        print("[WARN] 目录非空但无 .git，不删，手动检查")
else:
    os.makedirs(HTML, exist_ok=True)
    rc, out, err = run(["git", "clone", "--depth", "1", URL, HTML], timeout=600)
    print(f"[CLONE] Html-Example rc={rc}")
    if out: print("  OUT:", out[:800])
    if err: print("  ERR:", err[:800])

# 2) 两仓库中搜罗盘相关关键词
KEYS = ["罗盘", "luopan", "compass", "zhenfa", "八卦", "寻龙", "fengshui", "风水", "玄学", "九宫", "八卦镜"]
EXTS = (".java", ".kt", ".js", ".html", ".css", ".vue", ".ts", ".json", ".xml", ".md", ".py", ".gradle")

def scan(root, label):
    print("=" * 70)
    print(f"[SCAN] {label}: {root}")
    if not os.path.isdir(root):
        print("  目录不存在")
        return
    hits, allfiles = [], []
    for r, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__", "build", ".gradle", ".idea")]
        for f in files:
            full = os.path.join(r, f)
            allfiles.append(full)
            low = full.lower()
            if any(k.lower() in low for k in KEYS) or f.lower().endswith(EXTS) and any(
                    k.lower() in f.lower() for k in KEYS):
                hits.append(full)
    print(f"  源码/资源文件总数(排除构建目录): {len(allfiles)}")
    print(f"  【文件名含罗盘关键词】{len(hits)} 个:")
    for h in hits[:80]:
        print("   ", os.path.relpath(h, root))

scan(XY, "xuanxueapp (Android)")
scan(HTML, "Html-Example")

# 3) Html-Example 完整目录树（深度4）
print("=" * 70)
print("[TREE] Html-Example (深度4)")
if os.path.isdir(HTML):
    for r, dirs, files in os.walk(HTML):
        dirs[:] = [d for d in dirs if d not in (".git",)]
        depth = r[len(HTML):].count(os.sep)
        if depth > 4:
            dirs[:] = []
            continue
        rel = os.path.relpath(r, HTML)
        print("  " + ("  " * depth) + (rel if rel != "." else "Html-Example/"))
        for f in sorted(files)[:30]:
            print("  " + ("  " * (depth + 1)) + f)
        if len(files) > 30:
            print("  " + ("  " * (depth + 1)) + f"...(另有 {len(files)-30})")
