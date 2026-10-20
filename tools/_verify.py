"""htlb-console 验证：typecheck + vite build（输出重定向到日志）。"""
import os
import subprocess
import sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPMCLI = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
PROJ = r"E:\Projects\HTLB-Platform\htlb-console"
LOG = r"E:\Projects\HTLB-Platform\tools\_verify.log"

env = dict(os.environ)
for k in list(env):
    if k.startswith("SERVER__"):
        env.pop(k, None)

with open(LOG, "w", encoding="utf-8") as log:
    for args in (["run", "typecheck"], ["run", "build"]):
        log.write(f"\n===== npm {' '.join(args)} =====\n")
        log.flush()
        p = subprocess.run([NODE, NPMCLI, *args], cwd=PROJ, env=env, stdout=log, stderr=subprocess.STDOUT)
        log.write(f"----- exit={p.returncode} -----\n")
        if p.returncode != 0:
            sys.exit(p.returncode)
sys.exit(0)
