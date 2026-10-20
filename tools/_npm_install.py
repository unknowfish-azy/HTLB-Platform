import subprocess, os, sys

NODE = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
NPM = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node_modules\npm\bin\npm-cli.js"
CWD = r"E:\Projects\HTLB-Platform\htlb-console"

runtime = [
    "react", "react-dom", "lucide-react",
    "clsx", "tailwind-merge", "class-variance-authority",
]
dev = [
    "vite", "@vitejs/plugin-react", "typescript",
    "@types/react", "@types/react-dom", "@types/node",
    "tailwindcss", "@tailwindcss/vite", "tw-animate-css",
]

env = dict(os.environ)
env.pop("SERVER__PORT", None)
env.pop("SERVER__HOST", None)

for label, args in (("runtime", runtime), ("dev", dev)):
    cmd = [NODE, NPM, "install", "--no-audit", "--no-fund"]
    if label == "dev":
        cmd.append("-D")
    cmd += args
    print("=== RUN:", " ".join(cmd[2:]))
    r = subprocess.run(cmd, cwd=CWD, env=env, capture_output=True, text=True)
    print("rc =", r.returncode)
    print((r.stdout or "")[-2000:])
    print((r.stderr or "")[-2000:])
    if r.returncode != 0:
        sys.exit(1)
print("ALL DONE")
