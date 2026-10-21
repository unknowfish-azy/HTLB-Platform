import subprocess, sys

PY = r"C:/Users/33908/.workbuddy/binaries/python/envs/default/Scripts/python.exe"

r = subprocess.run(
    [PY, "-m", "pip", "install", "--disable-pip-version-check",
     "-i", "https://pypi.org/simple", "--timeout", "90",
     "libarchive-python"],
    capture_output=True, text=True, timeout=600)
print("RC:", r.returncode)
print((r.stdout or "")[-1500:])
print((r.stderr or "")[-1500:])
