# -*- coding: utf-8 -*-
"""第二轮：摸清 Pillar / Quad 结构与 luck_cycle / strength / geju 的入口函数。"""
import sys, os, inspect, importlib, dataclasses
sys.path.insert(0, r"E:\Projects\HTLB-Platform\datasets\raw\tianzhi-core")
out = []

def dump_dc(modname, cls):
    try:
        m = importlib.import_module(f"tianzhi_core.{modname}")
        c = getattr(m, cls)
        if dataclasses.is_dataclass(c):
            out.append(f"{modname}.{cls}: {[f.name for f in dataclasses.fields(c)]}")
        else:
            out.append(f"{modname}.{cls}: 非dataclass; 公开={[x for x in dir(c) if not x.startswith('_')][:12]}")
    except Exception as e:
        out.append(f"{modname}.{cls}: {type(e).__name__}: {e}")

out.append("=== 数据结构 ===")
dump_dc("bazi.chart", "Pillar")
dump_dc("bazi.chart", "PillarRef")
dump_dc("bazi.chart", "LateZi")
dump_dc("bazi.geju", "PatternHit")
dump_dc("bazi.luck_cycle", "DaYun")
dump_dc("bazi.luck_cycle", "LiuNian")
dump_dc("bazi.strength", "Strength")
dump_dc("bazi.strength", "PowerItem")
dump_dc("bazi.tiaohou", "ClimateNeed")
dump_dc("bazi.tiaohou", "ClimateGods")

out.append("")
out.append("=== 各模块入口函数（含签名）===")
for mn in ("luck_cycle", "strength", "geju", "score", "hepan", "interact"):
    try:
        m = importlib.import_module(f"tianzhi_core.bazi.{mn}")
        fns = [f for f in dir(m) if not f.startswith("_")
               and callable(getattr(m, f)) and getattr(getattr(m, f), "__module__", "") == m.__name__]
        for f in fns:
            try:
                out.append(f"  {mn}.{f}{inspect.signature(getattr(m, f))}")
            except Exception:
                out.append(f"  {mn}.{f}(?)")
    except Exception as e:
        out.append(f"  {mn}: {type(e).__name__}: {e}")

out.append("")
out.append("=== Quad 类型 ===")
try:
    from tianzhi_core.bazi.chart import build_chart
    from tianzhi_core.bazi.shensha import shensha
    import tianzhi_core.bazi.shensha as S
    for n in ("Quad",):
        v = getattr(S, n, None)
        out.append(f"  shensha.Quad = {v}")
    # 实际排一盘看结构
    from datetime import datetime
    c = build_chart(datetime(1990, 5, 15, 14, 30), longitude=116.4, gender=1)
    out.append("")
    out.append("=== 实盘输出（1990-05-15 14:30 北京 男）===")
    for k in ("year", "month", "day", "hour"):
        p = getattr(c, k)
        out.append(f"  {k}: {p}")
    out.append(f"  solar={c.solar}  clock={c.clock}  correction={c.solar_correction}  late_zi={c.late_zi}")

    # 尝试构造 quad 调 shensha
    try:
        import tianzhi_core.bazi.shensha as SS
        sig = inspect.signature(SS.shensha)
        out.append(f"  shensha 签名: {sig}")
        # Quad 多半是 (年干支,月干支,日干支,时干支) 之类的 NamedTuple
        q = (f"{c.year.gan}{c.year.zhi}", f"{c.month.gan}{c.month.zhi}",
             f"{c.day.gan}{c.day.zhi}", f"{c.hour.gan}{c.hour.zhi}")
        out.append(f"  试构造 quad={q}")
        r = SS.shensha(q)
        out.append(f"  神煞前6: {[(x.name, x.pillar) for x in r[:6]]}")
    except Exception as e:
        out.append(f"  shensha 调用失败: {type(e).__name__}: {e}")
except Exception as e:
    out.append(f"实盘失败: {type(e).__name__}: {e}")

print("\n".join(out))
