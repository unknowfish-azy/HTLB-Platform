# -*- coding: utf-8 -*-
"""勘察抓取到的三个开源数据集的实际内容与结构"""
import os, json

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw")
out = []
def w(s=""): out.append(str(s))

def tree(base, maxn=60, exts=None):
    n = 0
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '__pycache__', '.github')]
        rel = os.path.relpath(root, base)
        for f in sorted(files):
            p = os.path.join(root, f)
            try: sz = os.path.getsize(p)
            except Exception: sz = -1
            if exts and not f.endswith(tuple(exts)):
                continue
            w("%9d  %s" % (sz, ("" if rel == "." else rel + "\\") + f))
            n += 1
            if n >= maxn:
                w("  ... (truncated)")
                return

# ---------- B: SBTI ----------
w("=" * 72)
w("[B] SBTI  " + os.path.join(RAW, "SBTI"))
w("=" * 72)
sb = os.path.join(RAW, "SBTI")
tree(sb, 40)
w("")
for f in ("data/questions.json", "data/dimensions.json", "data/types.json", "data/config.json"):
    p = os.path.join(sb, f)
    w("--- %s ---" % f)
    if not os.path.exists(p):
        w("  MISSING")
        continue
    try:
        d = json.load(open(p, encoding="utf-8"))
        if isinstance(d, list):
            w("  type=list  len=%d" % len(d))
            w("  sample[0]: " + json.dumps(d[0], ensure_ascii=False)[:400])
        else:
            w("  type=dict  keys=%s" % list(d.keys())[:12])
            for k in list(d.keys())[:6]:
                v = d[k]
                w("    %s: %s" % (k, (json.dumps(v, ensure_ascii=False)[:300] if not isinstance(v, list) else "list(%d) %s" % (len(v), json.dumps(v[:1], ensure_ascii=False)[:250]))))
    except Exception as e:
        w("  ERR %r" % e)
    w("")

# ---------- C: 八字 ----------
for name in ("tianji", "chinese-metaphysics-skills", "tianzhi-core"):
    w("=" * 72)
    w("[C] %s" % name)
    w("=" * 72)
    tree(os.path.join(RAW, name), 45)
    w("")

open(os.path.join(ROOT, "tools", "_survey.log"), "w", encoding="utf-8").write("\n".join(out))
print("ok")
