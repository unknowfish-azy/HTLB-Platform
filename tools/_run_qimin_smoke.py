"""启动齐民要术页冒烟测试（Node + NODE_PATH 指向受管 workspace）。"""
import os
import subprocess
import sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
SCRIPT = r"E:\Projects\HTLB-Platform\tools\_qimin_smoke.mjs"
LOG = r"E:\Projects\HTLB-Platform\tools\_qimin_smoke.log"

env = dict(os.environ)
env["NODE_PATH"] = r"C:\Users\33908\.workbuddy\binaries\node\workspace\node_modules"
for k in list(env):
    if k.startswith("SERVER__"):
        env.pop(k, None)

with open(LOG, "w", encoding="utf-8") as log:
    p = subprocess.run([NODE, SCRIPT], env=env, stdout=log, stderr=subprocess.STDOUT)
    log.write(f"\n----- exit={p.returncode} -----\n")
sys.exit(p.returncode)
