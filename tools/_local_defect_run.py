# -*- coding: utf-8 -*-
"""本地缺陷实现 (chinese-metaphysics-skills/qimen-pan-skill) 实跑对照
对照对象：报告 §4 表格 —— 与两个上游实现的差异
"""
import io
import json
import os
import subprocess
import sys

BASE = r"E:\Projects\HTLB-Platform\datasets\raw\chinese-metaphysics-skills\qimen-pan-skill\scripts"
OUT = []


def w(s):
    OUT.append(str(s))


py = sys.executable
p = subprocess.run([py, os.path.join(BASE, "qimen_pan_v2.py"),
                    "--date", "2026-10-20 16:00", "--json"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                   cwd=BASE, timeout=180)
w("[stderr] " + (p.stderr or "")[:500])
try:
    data = json.loads(p.stdout)
except Exception as e:
    w("[FAIL] 无法解析 JSON: %r" % e)
    w("[stdout 前 2000] " + (p.stdout or "")[:2000])
    data = None

if data:
    w("[顶层键] %s" % ", ".join(data.keys()))
    for k in data:
        v = data[k]
        if isinstance(v, (dict, list)):
            w("\n### %s" % k)
            w(json.dumps(v, ensure_ascii=False, indent=2)[:3000])
        else:
            w("%s: %s" % (k, v))

io.open(r"E:\Projects\HTLB-Platform\tools\_local_defect_run.txt", "w", encoding="utf-8").write("\n".join(OUT))
print("[LOGGED]")
