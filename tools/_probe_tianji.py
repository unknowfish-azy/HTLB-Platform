# -*- coding: utf-8 -*-
"""验证八字排盘引擎可用性 —— 决定「算卦」走确定性计算还是走向量检索。"""
import sys, os

RAW = r"E:\Projects\HTLB-Platform\datasets\raw"
CANDS = [
    ("tianji", os.path.join(RAW, "tianji", "src")),
    ("tianzhi-core", os.path.join(RAW, "tianzhi-core")),
]
out = []

# 依赖检查
for pkg in ("lunar_python",):
    try:
        __import__(pkg)
        out.append(f"依赖 {pkg}: 已装")
    except Exception as e:
        out.append(f"依赖 {pkg}: 缺失 ({e})")

def probe_tianji():
    p = os.path.join(RAW, "tianji", "src")
    if p not in sys.path:
        sys.path.insert(0, p)
    try:
        from datetime import datetime
        from tianji.bazi import BaZiChart
        c = BaZiChart(birth_dt=datetime(1990, 5, 15, 14, 30), gender="male")
        out.append("")
        out.append("### tianji 排盘: OK")
        for n in ("year_pillar", "month_pillar", "day_pillar", "hour_pillar"):
            out.append(f"   {n:14} = {getattr(c, n, '?')}")
        out.append(f"   day_master    = {getattr(c, 'day_master', '?')}")
        ms = [m for m in dir(c) if not m.startswith("_") and callable(getattr(c, m, None))]
        out.append(f"   方法: {', '.join(ms[:18])}")
        return True
    except Exception as e:
        out.append(f"### tianji 排盘失败: {type(e).__name__}: {e}")
        return False

def probe_tianzhi():
    p = os.path.join(RAW, "tianzhi-core")
    if p not in sys.path:
        sys.path.insert(0, p)
    try:
        import tianzhi_core
        out.append("")
        out.append("### tianzhi_core import: OK")
        out.append(f"   包路径: {os.path.dirname(tianzhi_core.__file__)}")
        # 摸清 bazi 子模块能提供的能力
        import importlib
        for m in ("chart", "geju", "yongshen", "tiaohou", "luck_cycle",
                  "shensha", "shishen", "strength", "score", "hepan", "interact"):
            try:
                mod = importlib.import_module(f"tianzhi_core.bazi.{m}")
                fns = [f for f in dir(mod) if not f.startswith("_")
                       and callable(getattr(mod, f))]
                out.append(f"   bazi.{m:<11} -> {', '.join(fns[:8])}")
            except Exception as e:
                out.append(f"   bazi.{m:<11} -> 失败 {type(e).__name__}: {e}")
        return True
    except Exception as e:
        out.append(f"### tianzhi_core 失败: {type(e).__name__}: {e}")
        return False

t1 = probe_tianji()
t2 = probe_tianzhi()

out.append("")
out.append("=" * 60)
out.append(f"结论: tianji={'可用' if t1 else '不可用'}  tianzhi-core={'可用' if t2 else '不可用'}")
print("\n".join(out))
