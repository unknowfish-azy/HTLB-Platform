# -*- coding: utf-8 -*-
"""Html-Example 克隆中断（只有 .git 无工作区），强制删除后重克。"""
import os, subprocess, shutil

HTML = r"E:\Projects\Html-Example"
URL = "https://github.com/CuiYanchang-Github/Html-Example.git"

# 安全确认：只删我们克隆中断产生的 .git 空壳
if os.path.isdir(HTML):
    entries = os.listdir(HTML)
    print(f"[CHECK] 删除前条目: {entries}")
    assert entries == [".git"], f"拒绝删除：目录非预期内容 {entries}"
    shutil.rmtree(HTML)
    print("[RM   ] 已删除中断的空壳")

os.makedirs(HTML, exist_ok=True)
print("[CLONE] 重新克隆（深度1，超时600s）...")
p = subprocess.run(["git", "clone", "--depth", "1", URL, HTML],
                   capture_output=True, text=True, encoding="utf-8",
                   errors="replace", timeout=600)
print(f"  rc={p.returncode}")
if p.stdout: print("  OUT:", p.stdout[:800])
if p.stderr: print("  ERR:", p.stderr[:800])

# 罗列结果
n = 0
for r, dirs, files in os.walk(HTML):
    dirs[:] = [d for d in dirs if d != ".git"]
    depth = r[len(HTML):].count(os.sep)
    if depth > 4:
        dirs[:] = []
        continue
    rel = os.path.relpath(r, HTML)
    print("  " + ("  " * depth) + (rel if rel != "." else "Html-Example/"))
    for f in sorted(files)[:40]:
        print("  " + ("  " * (depth + 1)) + f)
    if len(files) > 40:
        print("  " + ("  " * (depth + 1)) + f"...(另有 {len(files)-40})")
    n += len(files)
print(f"[DONE ] 工作区文件总数: {n}")
