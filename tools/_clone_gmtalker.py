import subprocess, os, sys, shutil

DEST = r"E:\Projects\GMTalker"
URL = "https://github.com/GML-MMGroup/GMTalker.git"

# 清理误放进目标目录的临时脚本，保证 git clone 目标为空目录
if os.path.isdir(DEST):
    for f in os.listdir(DEST):
        p = os.path.join(DEST, f)
        if f == "_clone.py":
            os.remove(p)
            print("removed stray", p)

if os.path.isdir(DEST) and os.listdir(DEST):
    print("DEST_NOT_EMPTY", os.listdir(DEST)[:10])
    sys.exit(0)

os.makedirs(os.path.dirname(DEST), exist_ok=True)
print("cloning", URL, "->", DEST, flush=True)
r = subprocess.run(
    ["git", "clone", "--progress", URL, DEST],
    capture_output=True, text=True, timeout=3000,
)
print("RC:", r.returncode)
out = (r.stdout or "") + "\n" + (r.stderr or "")
print(out[-4000:])
if r.returncode == 0:
    print("CLONE_OK")
