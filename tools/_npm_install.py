import subprocess, sys, os
base = r"E:\Projects\HTLB-Platform\htlb-console"
node = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\node.exe"
npm = r"C:\Users\33908\.workbuddy\binaries\node\versions\22.22.2-3\npm.cmd"
env = dict(os.environ)
env["PATH"] = os.path.dirname(node) + ";" + env["PATH"]
env["npm_config_registry"] = env.get("npm_config_registry", "https://registry.npmmirror.com")
r = subprocess.run([npm, "install"], cwd=base, env=env)
sys.exit(r.returncode)
