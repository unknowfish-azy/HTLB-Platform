"""在 htlb-console 中安装 framer-motion（本机 Bash shim 损坏，用 Python 调 npm-cli.js）。"""
import os
import subprocess
import sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPMCLI = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
PROJ = r"E:\Projects\HTLB-Platform\htlb-console"

env = dict(os.environ)
# 宿主机注入的 SERVER__* 会污染子进程配置，剔除
for k in list(env):
    if k.startswith("SERVER__"):
        env.pop(k, None)

log = open(r"E:\Projects\HTLB-Platform\tools\_install_fm.log", "w", encoding="utf-8")
proc = subprocess.run(
    [NODE, NPMCLI, "install", "--no-audit", "--no-fund", "--save", "framer-motion"],
    cwd=PROJ, env=env, stdout=log, stderr=subprocess.STDOUT,
)
log.close()

# 校验结果
check = subprocess.run(
    [NODE, "-e", "const p=require('./node_modules/framer-motion/package.json');console.log('framer-motion', p.version)"],
    cwd=PROJ, env=env, capture_output=True, text=True,
)
with open(r"E:\Projects\HTLB-Platform\tools\_install_fm.log", "a", encoding="utf-8") as f:
    f.write("\n--- check ---\n" + check.stdout + check.stderr + f"\nexit={proc.returncode}\n")
sys.exit(proc.returncode)
