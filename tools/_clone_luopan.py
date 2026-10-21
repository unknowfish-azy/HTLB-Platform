# -*- coding: utf-8 -*-
"""克隆 xuanxueapp 与 Html-Example 到 E:\\Projects\\，并罗列目录结构。
注意：本机 bash coreutils 缺失（mkdir/cd/ls 不可用），一切走 Python + 绝对路径。
"""
import os, subprocess, sys

BASE = r"E:\Projects"
REPOS = {
    "xuanxueapp": "https://github.com/MartingKing/xuanxueapp.git",
    "Html-Example": "https://github.com/CuiYanchang-Github/Html-Example.git",
}

GIT = "git"

def run(args, cwd=None):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()

os.makedirs(BASE, exist_ok=True)

for name, url in REPOS.items():
    dest = os.path.join(BASE, name)
    print("=" * 70)
    print(f"[CLONE] {name}  ->  {dest}")
    if os.path.isdir(os.path.join(dest, ".git")):
        print("  已存在，跳过克隆（如需更新请手动 pull）")
    else:
        os.makedirs(dest, exist_ok=True)
        rc, out, err = run([GIT, "clone", "--depth", "1", url, dest])
        print(f"  rc={rc}")
        if out: print("  OUT:", out[:600])
        if err: print("  ERR:", err[:600])
        if rc != 0:
            continue

    # 罗列顶层与二级目录（只看名字，避免打印 node_modules 全量）
    print(f"--- {name} 目录树（排除 node_modules/.git，深度 3）---")
    for root, dirs, files in os.walk(dest):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
        depth = root[len(dest):].count(os.sep)
        if depth > 3:
            dirs[:] = []
            continue
        indent = "  " * depth
        rel = os.path.relpath(root, dest)
        print(f"{indent}{rel if rel != '.' else name}/")
        for f in sorted(files)[:40]:
            print(f"{indent}  {f}")
        if len(files) > 40:
            print(f"{indent}  ...(另有 {len(files)-40} 个文件)")
    print()
