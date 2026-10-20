import subprocess, sys, os
base = r"E:\Projects\HTLB-Platform\htlb-console"
node = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
env = dict(os.environ)
env["PATH"] = os.path.dirname(node) + ";" + env["PATH"]
tsc = os.path.join(base, "node_modules", "typescript", "bin", "tsc")
vite = os.path.join(base, "node_modules", "vite", "bin", "vite.js")

r1 = subprocess.run([node, tsc, "-b"], cwd=base, env=env)
if r1.returncode != 0:
    sys.exit(r1.returncode)
r2 = subprocess.run([node, vite, "build"], cwd=base, env=env)
sys.exit(r2.returncode)
