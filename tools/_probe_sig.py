# -*- coding: utf-8 -*-
"""摸清 tianzhi_core 关键函数的真实签名，供封装工具层。"""
import sys, os, inspect, importlib
sys.path.insert(0, r"E:\Projects\HTLB-Platform\datasets\raw\tianzhi-core")

out = []

def sig(modname, fnname):
    try:
        m = importlib.import_module(f"tianzhi_core.bazi.{modname}")
        f = getattr(m, fnname)
        s = inspect.signature(f)
        out.append(f"{modname}.{fnname}{s}")
        doc = (inspect.getdoc(f) or "").split("\n")[0]
        if doc:
            out.append(f"    doc: {doc[:160]}")
    except Exception as e:
        out.append(f"{modname}.{fnname} -> {type(e).__name__}: {e}")

for fn in ("build_chart",):
    sig("chart", fn)
for fn in ("shensha", "xun_kong"):
    sig("shensha", fn)
for fn in ("select",):
    sig("yongshen", fn)
for fn in ("climate_need", "climate_gods", "adverse_gods"):
    sig("tiaohou", fn)

# 类结构
out.append("")
out.append("=== 关键 dataclass 字段 ===")
import dataclasses
for modname, cls in (("chart", "Chart"), ("luck_cycle", "DaYun"), ("luck_cycle", "LiuNian"),
                     ("yongshen", "YongShen"), ("shensha", "ShenSha"),
                     ("strength", "Strength"), ("geju", "Pattern")):
    try:
        m = importlib.import_module(f"tianzhi_core.bazi.{modname}")
        c = getattr(m, cls)
        if dataclasses.is_dataclass(c):
            fs = [f.name for f in dataclasses.fields(c)]
            out.append(f"  {cls}: {fs}")
        else:
            out.append(f"  {cls}: (非 dataclass) {[x for x in dir(c) if not x.startswith('_')][:10]}")
    except Exception as e:
        out.append(f"  {cls}: {type(e).__name__}: {e}")

print("\n".join(out))
