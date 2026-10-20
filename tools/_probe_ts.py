import subprocess, os, json

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
CWD = r"E:\Projects\HTLB-Platform\htlb-console"

env = dict(os.environ)
env.pop("SERVER__PORT", None)
env.pop("SERVER__HOST", None)

r = subprocess.run([NODE, NPM, "ls", "typescript", "vite", "react", "tailwindcss", "--depth=0"],
                   cwd=CWD, env=env, capture_output=True, text=True)
print(r.stdout or "", r.stderr or "")

pkg = json.load(open(os.path.join(CWD, "package.json"), encoding="utf-8"))
print("deps:", json.dumps(pkg.get("dependencies", {}), indent=2, ensure_ascii=False))
print("devDeps:", json.dumps(pkg.get("devDependencies", {}), indent=2, ensure_ascii=False))
