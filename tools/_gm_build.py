import os, subprocess, sys, time

DOTNET = r"E:\Tools\dotnet\dotnet.exe"
PROJ = r"E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\GMTalkerExport\GMTalkerExport.csproj"

# 让 CUE4Parse.csproj 的 Build-Natives 目标能找到 cmake 与 MinGW 工具链
env = dict(os.environ)
env["PATH"] = os.pathsep.join([
    r"E:\Tools\mingw64\bin",
    r"C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts",
    env.get("PATH", ""),
])

cmd = [DOTNET, "build", PROJ, "-c", "Release", "--nologo"]
print("CMD:", " ".join(f'"{c}"' for c in cmd))
t0 = time.time()
p = subprocess.run(cmd, cwd=os.path.dirname(PROJ), env=env, capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=1200)
print("EXIT:", p.returncode, " elapsed %.1fs" % (time.time() - t0))
print("===== STDOUT =====")
print(p.stdout)
print("===== STDERR =====")
print(p.stderr)
