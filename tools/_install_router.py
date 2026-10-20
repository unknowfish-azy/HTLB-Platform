import subprocess, os, sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
CWD = r"E:\Projects\HTLB-Platform\htlb-console"

env = dict(os.environ)
env.pop("SERVER__PORT", None)
env.pop("SERVER__HOST", None)

r = subprocess.run([NODE, NPM, "install", "--no-audit", "--no-fund", "react-router-dom"],
                   cwd=CWD, env=env, capture_output=True, text=True)
print("rc =", r.returncode)
print(r.stdout or "")
print(r.stderr or "")
sys.exit(r.returncode)
