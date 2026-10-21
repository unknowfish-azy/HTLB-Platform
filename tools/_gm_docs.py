import os, re

ROOT = r"E:\Projects\GMTalker"
pat = re.compile(r"(unreal|ue5|ue_5|ue5\.\d|unreal\s*engine|\.uproject|usmap|引擎)", re.I)
names = re.compile(r"(readme|\.md$|dockerfile|requirements|app\.py|webui\.py|\.yaml$|\.yml$|\.json$|\.toml$|\.ini$)", re.I)

skip = {os.path.join(ROOT, "python")}
for dp, dn, fn in os.walk(ROOT):
    if any(dp.startswith(s) for s in skip):
        dn[:] = []
        continue
    dn[:] = [d for d in dn if d not in ("python", "node_modules", ".git")]
    for f in fn:
        if not names.search(f):
            continue
        p = os.path.join(dp, f)
        try:
            t = open(p, encoding="utf-8", errors="replace").read()
        except Exception:
            continue
        for m in pat.finditer(t):
            s = max(0, m.start() - 160)
            e = min(len(t), m.end() + 160)
            ctx = t[s:e].replace("\n", " | ")
            print(f"--- {os.path.relpath(p, ROOT)} @{m.start()}")
            print("   ...", ctx, "...")
