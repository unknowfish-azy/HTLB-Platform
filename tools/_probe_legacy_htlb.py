# -*- coding: utf-8 -*-
import json, re, os, ast
out = []
def w(s=""): out.append(str(s))

# ---- A 现有结构化数据 ----
p = r"E:\Projects\HTLB-Platform\data\htlb_entries.json"
d = json.load(open(p, encoding="utf-8"))
w("[A] htlb_entries.json  top type=%s" % type(d).__name__)
if isinstance(d, dict):
    w("   keys=%s" % list(d.keys())[:10])
    for k in list(d.keys())[:3]:
        v = d[k]
        w("   %s -> %s len=%s" % (k, type(v).__name__, len(v) if hasattr(v, '__len__') else ''))
    first = None
    for k, v in d.items():
        if isinstance(v, list) and v:
            first = v[0]; break
    w("   sample entry keys=%s" % list(first.keys()) if isinstance(first, dict) else str(first)[:300])
    w("   sample: " + json.dumps(first, ensure_ascii=False)[:900])
else:
    w("   len=%d  sample: %s" % (len(d), json.dumps(d[0], ensure_ascii=False)[:900]))

w("")
p2 = r"E:\Projects\HTLB-Platform\data\htlb_sections.json"
d2 = json.load(open(p2, encoding="utf-8"))
w("[A] sections type=%s len=%s" % (type(d2).__name__, len(d2)))
w("   " + json.dumps(d2[0] if isinstance(d2, list) else list(d2.items())[0], ensure_ascii=False)[:600])

# ---- C 常量表探测 ----
w("")
w("[C] bazi-pan-skill 模块级常量")
bp = r"E:\Projects\HTLB-Platform\datasets\raw\chinese-metaphysics-skills\bazi-pan-skill\scripts\bazi_pan.py"
src = open(bp, encoding="utf-8").read()
tree = ast.parse(src)
names = []
for node in tree.body:
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id.isupper():
                try:
                    val = ast.literal_eval(node.value)
                    names.append((t.id, type(val).__name__, len(val) if hasattr(val, '__len__') else ''))
                except Exception:
                    names.append((t.id, '<non-literal>', ''))
w("   共 %d 个大写常量: %s" % (len(names), names[:60]))
w("   源码行数=%d" % src.count("\n"))

w("")
w("[C] tianji 常量探测")
for f in ("src/tianji/calendar/heavenly_stems.py", "src/tianji/calendar/earthly_branches.py",
          "src/tianji/bazi/ten_gods.py", "src/tianji/bazi/five_elements.py"):
    fp = os.path.join(r"E:\Projects\HTLB-Platform\datasets\raw\tianji", f)
    if not os.path.exists(fp):
        w("   MISSING %s" % f); continue
    s = open(fp, encoding="utf-8").read()
    t = ast.parse(s)
    ns = []
    for node in t.body:
        if isinstance(node, ast.Assign):
            for tg in node.targets:
                if isinstance(tg, ast.Name) and tg.id.isupper():
                    try:
                        v = ast.literal_eval(node.value)
                        ns.append("%s(%s,%s)" % (tg.id, type(v).__name__, len(v) if hasattr(v, '__len__') else ''))
                    except Exception:
                        ns.append("%s(?)" % tg.id)
    w("   %-46s consts=%s" % (f.split('/')[-1], ns[:25]))

w("")
w("[C] tianzhi-core 常量探测")
tp = r"E:\Projects\HTLB-Platform\datasets\raw\tianzhi-core\tianzhi_core"
for f in ("bazi/yongshen.py", "bazi/tiaohou.py", "bazi/shensha.py", "bazi/geju.py", "catalog.py"):
    fp = os.path.join(tp, f)
    if not os.path.exists(fp):
        w("   MISSING %s" % f); continue
    s = open(fp, encoding="utf-8").read()
    t = ast.parse(s)
    ns = []
    for node in t.body:
        if isinstance(node, ast.Assign):
            for tg in node.targets:
                if isinstance(tg, ast.Name) and tg.id.isupper():
                    try:
                        v = ast.literal_eval(node.value)
                        ns.append("%s(%s,%s)" % (tg.id, type(v).__name__, len(v) if hasattr(v, '__len__') else ''))
                    except Exception:
                        ns.append("%s(?)" % tg.id)
    w("   %-22s consts=%s" % (f, ns[:20]))

open(r"E:\Projects\HTLB-Platform\tools\_inspect.log", "w", encoding="utf-8").write("\n".join(out))
print("ok")
