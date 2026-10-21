import os, subprocess, re, sys

DOTNET = r"E:\Tools\dotnet\dotnet.exe"
PROJ = r"E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\GMTalkerExport"
DLL = os.path.join(PROJ, "bin", "Release", "net10.0", "GMTalkerExport.dll")
MAPPINGS = ["FindingFrankie_UE54.usmap", "DeconstructionSim_UE53.usmap",
            "DarkAndDarker_UE55.usmap", "ArkSurvivalAscended_UE55.usmap"]

env = dict(os.environ)
env["GMTALKER_FATAL"] = "1"

mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
filt = sys.argv[2] if len(sys.argv) > 2 else "DunDun_SkeletonMesh"

for m in MAPPINGS:
    print("=" * 78)
    print("MAPPING:", m, " MODE:", mode, " FILTER:", filt)
    p = subprocess.run([DOTNET, DLL, mode, m, filt], cwd=PROJ, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=1800, env=env)
    out = p.stdout
    keep = []
    for ln in out.split("\n"):
        if any(k in ln for k in ("RESOLVE FAIL", "runtime type", "SkeletalMaterials",
                                 "ReferenceSkeleton", "LODModels", "Skeleton   ",
                                 "ImportedBounds", "BoneCount", "LOAD FAIL",
                                 "MappingsException", "Exception", "MorphTargets",
                                 "OK  ", "OK   ", "FAIL ", "EXPORT DONE", "queued")):
            keep.append(ln.rstrip())
    print("\n".join(keep) if keep else "(no interesting lines)")
    if p.returncode != 0:
        print("EXIT", p.returncode)
        print(p.stderr[:2000])
    print()
