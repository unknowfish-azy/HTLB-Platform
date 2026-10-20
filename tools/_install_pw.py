"""在受管 node workspace 安装 playwright-core（配合系统 Edge 使用）。"""
import os
import subprocess
import sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPMCLI = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
WORKSPACE = r"C:\Users\33908\.workbuddy\binaries\node\workspace"
LOG = r"E:\Projects\HTLB-Platform\tools\_install_pw.log"

env = dict(os.environ)
for k in list(env):
    if k.startswith("SERVER__"):
        env.pop(k, None)

with open(LOG, "w", encoding="utf-8") as log:
    p = subprocess.run(
        [NODE, NPMCLI, "install", "--no-audit", "--no-fund", "playwright-core"],
        cwd=WORKSPACE, env=env, stdout=log, stderr=subprocess.STDOUT,
    )
    log.write(f"----- exit={p.returncode} -----\n")
sys.exit(p.returncode)
