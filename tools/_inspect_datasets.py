# -*- coding: utf-8 -*-
"""巡检 datasets/ 目录现状：各数据源的体量、文件类型分布、是否已有 RAG 产物。"""
import os
import json
from collections import defaultdict

ROOT = r"E:\Projects\HTLB-Platform\datasets"
RAW = os.path.join(ROOT, "raw")

def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f}{u}"
        n /= 1024
    return f"{n:.1f}TB"

def main():
    out = []
    if not os.path.isdir(ROOT):
        print("NO datasets dir")
        return
    out.append(f"=== datasets 顶层 ===")
    for name in sorted(os.listdir(ROOT)):
        p = os.path.join(ROOT, name)
        kind = "DIR" if os.path.isdir(p) else "FILE"
        size = human(os.path.getsize(p)) if kind == "FILE" else "-"
        out.append(f"  [{kind}] {name}  {size}")

    if not os.path.isdir(RAW):
        print("\n".join(out))
        return

    out.append("")
    out.append("=== raw/ 下每个数据源 ===")
    for src in sorted(os.listdir(RAW)):
        srcp = os.path.join(RAW, src)
        if not os.path.isdir(srcp):
            continue
        cnt = defaultdict(int)
        total = 0
        files = 0
        for dirpath, dirnames, filenames in os.walk(srcp):
            dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "__pycache__")]
            for f in filenames:
                fp = os.path.join(dirpath, f)
                try:
                    total += os.path.getsize(fp)
                except OSError:
                    continue
                files += 1
                ext = os.path.splitext(f)[1].lower() or "(noext)"
                cnt[ext] += 1
        exts = ", ".join(f"{k}:{v}" for k, v in sorted(cnt.items(), key=lambda x: -x[1])[:12])
        out.append(f"\n  ● {src}  — {files} 文件 / {human(total)}")
        out.append(f"    {exts}")

    # 已有的 RAG 产物探测
    out.append("")
    out.append("=== 已存在的 RAG/索引产物探测 ===")
    keys = (".faiss", ".index", ".chroma", ".sqlite", ".db", ".parquet", ".jsonl", ".pkl", "chroma.sqlite3")
    hits = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in ("node_modules", "__pycache__")]
        for f in filenames:
            if f.endswith(keys):
                hits.append(os.path.join(dirpath, f))
    if hits:
        for h in hits[:40]:
            out.append(f"  {h}   {human(os.path.getsize(h))}")
        if len(hits) > 40:
            out.append(f"  ... 共 {len(hits)} 个")
    else:
        out.append("  （未发现任何向量库/索引文件，RAG 尚未搭建）")

    print("\n".join(out))

if __name__ == "__main__":
    main()
