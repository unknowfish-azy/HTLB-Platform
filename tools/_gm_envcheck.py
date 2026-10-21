import os, subprocess, shutil, sys, glob

def run(cmd, **kw):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120, **kw)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as ex:
        return -1, str(ex)

print("=== git ===")
print(run(["git", "--version"]))

print("\n=== cmake (pypi venv) ===")
venv_scripts = r"C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts"
cand = []
for d in (venv_scripts, os.path.join(venv_scripts, "..")):
    pass
for p in glob.glob(os.path.join(venv_scripts, "cmake*")):
    cand.append(p)
print("candidates in venv Scripts:", cand)
print(run([os.path.join(venv_scripts, "cmake.exe"), "--version"]))

print("\n=== MSVC / vswhere ===")
vswhere = r"C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe"
print("vswhere exists:", os.path.isfile(vswhere))
if os.path.isfile(vswhere):
    rc, out = run([vswhere, "-latest", "-products", "*",
                   "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                   "-property", "installationPath"])
    print("rc:", rc)
    print(out)

print("\n=== search cl.exe ===")
roots = [r"C:\Program Files\Microsoft Visual Studio", r"C:\Program Files (x86)\Microsoft Visual Studio",
         r"D:\RuanJianKaiFa", r"E:\Tools"]
hits = []
for r in roots:
    if not os.path.isdir(r):
        continue
    for dp, dn, fn in os.walk(r):
        if "cl.exe" in fn and os.path.basename(dp) in ("x64", "x86", "Hostx64", "HostX64"):
            hits.append(os.path.join(dp, "cl.exe"))
        if len(hits) > 12:
            break
    if len(hits) > 12:
        break
for h in hits[:12]:
    print("  ", h)

print("\n=== BuildTools dirs ===")
for r in roots:
    if os.path.isdir(r):
        try:
            print(r, "->", sorted(os.listdir(r))[:20])
        except Exception as ex:
            print(r, "ERR", ex)
