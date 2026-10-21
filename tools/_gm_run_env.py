import os, subprocess, sys, time

DOTNET = r"E:\Tools\dotnet\dotnet.exe"
PROJ = r"E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\GMTalkerExport"
DLL = os.path.join(PROJ, "bin", "Release", "net10.0", "GMTalkerExport.dll")

env = dict(os.environ)
env["GMTALKER_FATAL"] = os.environ.get("GMTALKER_FATAL", "1")

args = sys.argv[1:]
cmd = [DOTNET, DLL] + args
print("CMD:", " ".join(f'"{c}"' for c in cmd), " GMTALKER_FATAL=", env.get("GMTALKER_FATAL"))
t0 = time.time()
p = subprocess.run(cmd, cwd=PROJ, capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=1800, env=env)
print("EXIT:", p.returncode, " elapsed %.1fs" % (time.time() - t0))
print("===== STDOUT =====")
print(p.stdout)
print("===== STDERR =====")
print(p.stderr)
