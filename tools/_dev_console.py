import subprocess, os

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
CWD = r"E:\Projects\HTLB-Platform\htlb-console"

env = dict(os.environ)
env.pop("SERVER__PORT", None)
env.pop("SERVER__HOST", None)

subprocess.run([NODE, NPM, "run", "dev"], cwd=CWD, env=env)
