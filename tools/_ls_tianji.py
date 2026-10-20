# -*- coding: utf-8 -*-
import os
CAND = [
    r"E:\Projects\HTLB-Platform\tianji",
    r"E:\Projects\HTLB-Platform\datasets\raw\tianji",
    r"E:\Projects\HTLB-Platform\datasets\raw\tianzhi-core",
]
out = []
for R in CAND:
    out.append("=" * 60)
    out.append(f"{R}  存在={os.path.isdir(R)}")
    if not os.path.isdir(R):
        continue
    for dirpath, dirnames, filenames in os.walk(R):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__", "node_modules")]
        rel = os.path.relpath(dirpath, R)
        pys = [f for f in filenames if f.endswith(".py")]
        if pys or rel == ".":
            out.append(f"  {rel}/  py={len(pys)}  {', '.join(sorted(pys)[:12])}")
print("\n".join(out[:70]))
