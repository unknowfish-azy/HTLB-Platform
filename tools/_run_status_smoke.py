# -*- coding: utf-8 -*-
"""用 node 直跑 _status_fix_smoke.mjs；剔除宿主机注入的 SERVER__* 变量。"""
import os
import subprocess
import sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
SCRIPT = r"E:\Projects\HTLB-Platform\tools\_status_fix_smoke.mjs"

env = {k: v for k, v in os.environ.items() if not k.startswith("SERVER__")}

p = subprocess.run([NODE, SCRIPT], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=300)
print(p.stdout)
if p.stderr:
    print("--- stderr ---")
    print(p.stderr[:3000])
print("RC:", p.returncode)
sys.exit(p.returncode)
