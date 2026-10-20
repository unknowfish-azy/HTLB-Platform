import subprocess, os
base = r"E:\Projects\HTLB-Platform\htlb-console"
node = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
vite = os.path.join(base, "node_modules", "vite", "bin", "vite.js")
env = dict(os.environ)
env["PATH"] = os.path.dirname(node) + ";" + env["PATH"]
# 前台常驻，交由后台任务托管
subprocess.run([node, vite, "--port", "5177", "--host"], cwd=base, env=env)
