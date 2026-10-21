import subprocess, os

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
PROJ = r"E:\Projects\HTLB-Platform\gmtalker-viewer"

env = dict(os.environ)
env.pop("SERVER__PORT", None)
env.pop("SERVER__HOST", None)

r = subprocess.run([NODE, NPM, "install", "--no-audit", "--no-fund"],
                   cwd=PROJ, env=env, capture_output=True, text=True,
                   timeout=900)
print("RC:", r.returncode)
print((r.stdout or "")[-2000:])
print((r.stderr or "")[-2000:])
print("INSTALL_DONE")
