import os, subprocess, time

ROOT = r"E:\Projects\HTLB-Platform"

# 1) git status + recent log
def git(args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout, p.stderr

out, err = git(["status", "--short"])
print("=== git status ===")
print(out[:6000])
print("ERR:", err[:1000])

out, _ = git(["log", "--oneline", "-5"])
print("=== git log ===")
print(out)

out, _ = git(["log", "-3", "--name-status", "--pretty=format:%h %ad %s", "--date=iso"])
print("=== recent commits with files ===")
print(out[:6000])

# 2) recently modified files (mtime desc) excluding node_modules/target/dist
recent = []
SKIP = {"node_modules", "target", "dist", ".git", ".nuxt", "build", "coverage"}
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP]
    for f in filenames:
        p = os.path.join(dirpath, f)
        try:
            st = os.stat(p)
        except OSError:
            continue
        recent.append((st.st_mtime, p))
recent.sort(reverse=True)
print("=== 40 most recently modified ===")
for m, p in recent[:40]:
    print(time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(m)), p.replace(ROOT + "\\", ""))
