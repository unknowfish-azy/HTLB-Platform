# -*- coding: utf-8 -*-
"""kinqimen 实跑验证 —— 打印完整盘面字段 + 唯一性/局数校验"""
import io
import json
import sys

BASE = r"E:\Projects\HTLB-Platform\datasets\raw\kentang2017-kinqimen"
sys.path.insert(0, BASE)

OUT = []


def w(s):
    OUT.append(str(s))


from kinqimen import Qimen  # noqa: E402

for (y, mo, d, h, mi) in [(2026, 10, 20, 20, 0), (2026, 10, 20, 16, 0)]:
    w("=" * 70)
    w("=== %04d-%02d-%02d %02d:%02d ===" % (y, mo, d, h, mi))
    for opt, tag in [(1, "拆补"), (2, "置闰")]:
        try:
            q = Qimen(y, mo, d, h, mi)
            p = q.pan(opt)
            w("\n-- %s --" % tag)
            for k in ["干支", "節氣", "排局", "局日", "旬首", "旬空",
                      "值符值使", "天乙", "馬星"]:
                v = p.get(k)
                if isinstance(v, dict):
                    v = json.dumps(v, ensure_ascii=False)
                w("  %s: %s" % (k, v))
            for grp in ["門", "星", "神"]:
                v = p.get(grp)
                w("  %s: %s" % (grp, json.dumps(v, ensure_ascii=False)))
                vals = list(v.values()) if isinstance(v, dict) else (v or [])
                vals = [x for x in vals if x not in (None, "", "中", "None")]
                w("     校验唯一(%d项): %s" % (len(vals), len(set(vals)) == len(vals)))
        except Exception as e:
            w("-- %s -- FAIL %r" % (tag, e))

io.open(r"E:\Projects\HTLB-Platform\tools\_kinqimen_run.txt", "w", encoding="utf-8").write("\n".join(OUT))
print("[LOGGED]")
