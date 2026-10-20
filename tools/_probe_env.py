import os, sys, subprocess

NODE1 = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM1 = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
NODE2 = r"D:\RuanJianKaiFa\RuanJianKaiFa Package\nodejs\node.exe"
NPM2 = r"D:\RuanJianKaiFa\RuanJianKaiFa Package\nodejs\node_modules\npm\bin\npm-cli.js"

for p in [NODE1, NPM1, NODE2, NPM2]:
    print(("OK  " if os.path.exists(p) else "MISS"), p)

node = NODE1 if os.path.exists(NODE1) else NODE2
print("--- node -v")
print(subprocess.run([node, "-v"], capture_output=True, text=True).stdout.strip())
print("--- registry ping")
npm = NPM1 if os.path.exists(NPM1) else NPM2
r = subprocess.run([node, npm, "ping"], capture_output=True, text=True, cwd=os.path.dirname(node))
print("rc=", r.returncode)
print((r.stdout or "")[-800:])
print((r.stderr or "")[-800:])
