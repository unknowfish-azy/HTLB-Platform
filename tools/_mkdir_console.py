import os

ROOT = r"E:\Projects\HTLB-Platform\htlb-console"
dirs = [
    "src\\components\\ui",
    "src\\lib",
    "src\\pages",
]
for d in dirs:
    p = os.path.join(ROOT, d)
    os.makedirs(p, exist_ok=True)
    print("dir:", p, os.path.isdir(p))
