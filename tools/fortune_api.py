# -*- coding: utf-8 -*-
"""
HTLB 排盘工具层 —— 确定性计算，不走检索
========================================

为什么这一层必须存在
--------------------
八字排盘、格局、喜用神、大运流年是**确定性算法**，不是知识问答。
让 LLM 直接「回忆」四柱干支，或把排盘结果塞进向量库去模糊匹配，
必然产生幻觉——这正是 md 数据集里 FANzR-arch/Numerologist_skills、
qianye-wuyu/yueyuan-bazi 反复强调要防的事。

所以架构上把它和 RAG 分开：
    排盘 / 格局 / 喜用神 / 大运  ->  本模块（算出来的，可复现）
    断语 / 人生策略 / 人格解读   ->  rag_search.py（检索出来的，可溯源）

底层引擎：tianzhi-core（MIT，位于 datasets/raw/tianzhi-core）

命令行:
    python tools/fortune_api.py 1990-05-15T14:30 --gender male --lng 116.4
    python tools/fortune_api.py 1990-05-15T14:30 --json
"""
import os
import sys
import json
import argparse
import datetime as dt
import dataclasses

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "datasets", "raw")
TZ_SRC = os.path.join(RAW, "tianzhi-core")
if TZ_SRC not in sys.path:
    sys.path.insert(0, TZ_SRC)

from tianzhi_core.bazi.chart import build_chart, Chart          # noqa: E402
from tianzhi_core.bazi import (                                  # noqa: E402
    shishen, strength, geju, yongshen, tiaohou,
    shensha as shensha_m, luck_cycle, interact, score, hepan,
)

# gender: 0 男 1 女（tianzhi-core 约定，只影响大运顺逆）
_GENDER = {
    "male": 0, "m": 0, "男": 0, "0": 0, 0: 0,
    "female": 1, "f": 1, "女": 1, "1": 1, 1: 1,
}

# 常用城市经度（用于真太阳时修正）；不提供则不做修正
CITY_LNG = {
    "北京": 116.407, "上海": 121.474, "广州": 113.264, "深圳": 114.058,
    "杭州": 120.155, "南京": 118.797, "成都": 104.066, "重庆": 106.551,
    "武汉": 114.305, "西安": 108.940, "天津": 117.201, "苏州": 120.585,
    "郑州": 113.625, "长沙": 112.939, "青岛": 120.383, "沈阳": 123.429,
    "哈尔滨": 126.535, "昆明": 102.833, "福州": 119.306, "合肥": 117.283,
    "济南": 117.121, "太原": 112.549, "南昌": 115.892, "贵阳": 106.630,
    "兰州": 103.834, "石家庄": 114.514, "呼和浩特": 111.671, "乌鲁木齐": 87.617,
    "拉萨": 91.114, "南宁": 108.320, "海口": 110.199, "台北": 121.565,
    "香港": 114.173, "澳门": 113.549,
}

# ---------------------------------------------------------------- 工具

def _safe(x):
    """dataclass / tuple / 基础类型 -> JSON 友好结构。"""
    if dataclasses.is_dataclass(x) and not isinstance(x, type):
        return {k: _safe(v) for k, v in dataclasses.asdict(x).items()}
    if isinstance(x, dict):
        return {str(k): _safe(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_safe(v) for v in x]
    if isinstance(x, dt.datetime):
        return x.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)

def _quad(chart) -> dict:
    """Chart -> tianzhi-core 各模块通用的 Quad（Mapping[str, (干, 支)]）。"""
    return {
        "year": (chart.year.gan, chart.year.zhi),
        "month": (chart.month.gan, chart.month.zhi),
        "day": (chart.day.gan, chart.day.zhi),
        "hour": (chart.hour.gan, chart.hour.zhi),
    }

def _parse_birth(s):
    if isinstance(s, dt.datetime):
        return s
    s = str(s).strip().replace("/", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%dT%H:%M", "%Y-%m-%d", "%Y年%m月%d日%H时%M分", "%Y年%m月%d日"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"无法解析出生时间：{s!r}（支持 1990-05-15 14:30 / 1990年5月15日14时30分）")

def norm_gender(g) -> int:
    key = g if not isinstance(g, str) else g.strip().lower()
    if key in _GENDER:
        return _GENDER[key]
    raise ValueError(f"gender 只能是 男/male/0 或 女/female/1，收到 {g!r}")

# ---------------------------------------------------------------- 主接口

def paipan(birth, gender=0, longitude=None, city=None, use_true_solar=True,
           late_zi="next_day", luck_count=8, year_span=(-3, 8)):
    """排一整张盘。返回结构化 dict，任何子模块失败都不影响其他部分。"""
    t = _parse_birth(birth)
    g = norm_gender(gender)

    if longitude is None and city:
        longitude = CITY_LNG.get(str(city).strip())
    lng = float(longitude) if longitude is not None else 0.0

    chart = build_chart(t, longitude=lng, gender=g,
                        use_true_solar=use_true_solar, late_zi=late_zi)
    q = _quad(chart)

    res = {
        "input": {
            "birth": t.strftime("%Y-%m-%d %H:%M"),
            "gender": "男" if g == 0 else "女",
            "longitude": lng,
            "true_solar": bool(use_true_solar and lng),
        },
        "pillars": {
            "year": f"{chart.year.gan}{chart.year.zhi}",
            "month": f"{chart.month.gan}{chart.month.zhi}",
            "day": f"{chart.day.gan}{chart.day.zhi}",
            "hour": f"{chart.hour.gan}{chart.hour.zhi}",
        },
        "day_master": chart.day.gan,
        "solar_time": chart.solar.strftime("%Y-%m-%d %H:%M:%S") if chart.solar else None,
        "solar_correction_min": round(chart.solar_correction, 2) if chart.solar_correction else 0.0,
        "late_zi": chart.late_zi,
    }

    def try_call(label, fn, *a, **kw):
        try:
            return _safe(fn(*a, **kw))
        except Exception as e:
            return {"_error": f"{type(e).__name__}: {e}"}

    # 十神：注意 ten_god(target, day_gan) 的参数顺序
    res["ten_gods"] = {
        pos: try_call("ten_god", shishen.ten_god, gan, chart.day.gan)
        for pos, (gan, _zhi) in q.items()
    }

    res["strength"] = try_call(
        "strength", strength.day_master_strength, q)
    res["element_power"] = try_call(
        "element_power", strength.element_power, q)
    res["ten_god_power"] = try_call(
        "ten_god_power", strength.ten_god_power, q)

    res["pattern"] = try_call("pattern", geju.month_pattern, q)
    res["pattern_hits"] = try_call("scan", geju.scan_patterns, q)

    res["yongshen"] = try_call("yongshen", yongshen.select, q)
    res["tiaohou"] = try_call("tiaohou", tiaohou.climate_need, q)

    res["shensha"] = try_call("shensha", shensha_m.shensha, q)
    res["xunkong"] = try_call("xunkong", shensha_m.xun_kong,
                              chart.day.gan, chart.day.zhi)

    res["interactions"] = try_call("interact", interact.combine, q)

    # 大运
    res["dayun"] = {
        "start_age": try_call("start_age", luck_cycle.start_age, chart),
        "forward": try_call("is_forward", luck_cycle.is_forward, chart),
        "list": try_call("dayun_list", luck_cycle.dayun_list, chart, luck_count),
    }

    # 流年
    now = dt.datetime.now()
    cy = now.year
    res["liunian"] = try_call(
        "liunian", luck_cycle.liunian, chart, cy + year_span[0], cy + year_span[1])

    # ---- 当前节点：算卦最高频的问题是「今年怎么样」，这里一次性算全
    cur = {"year": cy}
    try:
        yp = luck_cycle.year_pillar(cy)
        cur["year_gz"] = f"{yp.gan}{yp.zhi}"
    except Exception as e:
        cur["year_gz"] = None
        cur["year_gz_error"] = str(e)

    dl = res["dayun"].get("list")
    if isinstance(dl, list):
        for d in dl:
            if not isinstance(d, dict):
                continue
            sy, ey = d.get("start_year"), d.get("end_year")
            if sy and ey and sy <= cy <= ey:
                pil = d.get("pillar") or {}
                cur["dayun_gz"] = f"{pil.get('gan','')}{pil.get('zhi','')}"
                cur["dayun_age"] = f"{d.get('start_age')}-{d.get('end_age')}岁"
                break

    if cur.get("year_gz"):
        cur["interaction"] = try_call(
            "interact", interact.combine, q,
            year_gz=cur.get("year_gz"), dayun_gz=cur.get("dayun_gz"))

        # 流年评分：把喜用神转成五行喜忌喂进去
        ys = res.get("yongshen") or {}
        def _wx(*keys):
            vals, out = [], []
            for k in keys:
                v = ys.get(k) if isinstance(ys, dict) else None
                if isinstance(v, str):
                    vals.append(v)
                elif isinstance(v, (list, tuple)):
                    vals.extend(v)
            for v in vals:
                out.extend([c for c in v if c in "木火土金水"])
            return sorted(set(out))
        fav, unfav = _wx("yong", "xi"), _wx("ji", "chou")
        cur["favorable"] = fav
        cur["unfavorable"] = unfav
        cur["score"] = try_call(
            "score_year", score.score_year, q, cur["year_gz"],
            dayun_gz=cur.get("dayun_gz"),
            favorable=fav or None, unfavorable=unfav or None)

    res["current"] = cur
    res["_quad"] = {k: "".join(v) for k, v in q.items()}
    return res

# ---------------------------------------------------------------- 输出格式

def to_text(r: dict, verbose: bool = False) -> str:
    """把排盘结果压成一段人话，可直接贴进 LLM prompt。"""
    L = []
    p = r["pillars"]
    L.append(f"【四柱】{p['year']} {p['month']} {p['day']} {p['hour']}"
             f"　日主：{r['day_master']}")
    inp = r["input"]
    ts = ""
    if inp["true_solar"]:
        ts = f"（真太阳时 {r.get('solar_time')}，修正 {r.get('solar_correction_min')} 分钟）"
    L.append(f"【输入】{inp['birth']}　{inp['gender']}　经度 {inp['longitude']}{ts}")

    tg = r.get("ten_gods", {})
    if tg and not any(isinstance(v, dict) and "_error" in v for v in tg.values()):
        L.append("【十神】" + "　".join(
            f"{k}:{v}" for k, v in tg.items() if not isinstance(v, dict)))

    st = r.get("strength") or {}
    if isinstance(st, dict) and "label" in st:
        L.append(f"【日主强弱】{st.get('label')}（{st.get('category')}）"
                 f"　生扶 {st.get('support')} / 克泄 {st.get('drain')}"
                 f"　净 {st.get('net')}　比值 {st.get('ratio')}")
        if st.get("root_note"):
            L.append("　通根：" + "、".join(st["root_note"]))

    pat = r.get("pattern") or {}
    if isinstance(pat, dict) and pat.get("name"):
        L.append(f"【格局】{pat['name']}（{pat.get('basis')}）"
                 f"　透干：{'、'.join(pat.get('transparent_at') or []) or '无'}")

    ys = r.get("yongshen") or {}
    if isinstance(ys, dict) and ys.get("yong"):
        def _j(v):
            """喜忌字段可能是 str 也可能是 list，统一成可读串。"""
            if isinstance(v, (list, tuple)):
                return "、".join(str(x) for x in v)
            return v if v else "—"
        L.append(f"【喜用神】用 {_j(ys.get('yong'))}　喜 {_j(ys.get('xi'))}"
                 f"　忌 {_j(ys.get('ji'))}　仇 {_j(ys.get('chou'))}"
                 f"　闲 {_j(ys.get('xian'))}"
                 f"　取法：{ys.get('method')}")

    th = r.get("tiaohou") or {}
    if isinstance(th, dict) and th.get("gods"):
        gg = th["gods"]
        kept = gg.get("gans") if isinstance(gg, dict) else gg
        L.append(f"【调候】{'、'.join(kept or []) or '无'}"
                 f"　依据：{(gg or {}).get('source', '') if isinstance(gg, dict) else ''}"
                 f"　剔除：{'、'.join(th.get('dropped') or []) or '无'}")

    ss = r.get("shensha") or []
    if isinstance(ss, list) and ss:
        items = [f"{x.get('name')}@{x.get('pillar')}" for x in ss[:12] if isinstance(x, dict)]
        L.append(f"【神煞】{'、'.join(items)}"
                 + (f" 等 {len(ss)} 项" if len(ss) > 12 else ""))

    xk = r.get("xunkong")
    if isinstance(xk, (list, tuple)) and xk:
        L.append(f"【旬空】{'、'.join(xk)}")

    dy = r.get("dayun") or {}
    dl = dy.get("list")
    if isinstance(dl, list) and dl:
        seg = []
        for d in dl[:8]:
            if not isinstance(d, dict):
                continue
            pil = d.get("pillar") or {}
            gz = f"{pil.get('gan','')}{pil.get('zhi','')}"
            seg.append(f"{gz}({d.get('start_age')}-{d.get('end_age')}岁/{d.get('start_year')}年)")
        sa = dy.get("start_age")
        age = sa[0] if isinstance(sa, (list, tuple)) and sa else sa
        L.append(f"【大运】{'顺' if dy.get('forward') else '逆'}行"
                 f"　起运 {age} 岁　" + " → ".join(seg))

    ln = r.get("liunian")
    if isinstance(ln, list) and ln:
        seg = []
        for y in ln[:12]:
            if not isinstance(y, dict):
                continue
            pil = y.get("pillar") or {}
            seg.append(f"{y.get('year')}:{pil.get('gan','')}{pil.get('zhi','')}")
        L.append(f"【流年】" + "　".join(seg))

    cur = r.get("current") or {}
    if isinstance(cur, dict) and cur.get("year_gz"):
        seg = f"【当前】{cur['year']} 年（{cur['year_gz']}）"
        if cur.get("dayun_gz"):
            seg += f"　大运 {cur['dayun_gz']}（{cur.get('dayun_age')}）"
        L.append(seg)
        sc = cur.get("score")
        if isinstance(sc, dict) and not sc.get("_error"):
            bd = sc.get("breakdown") or {}
            L.append(f"　流年评分 {sc.get('score')}（{sc.get('stance')}）"
                     f"　十神 {sc.get('ten_god') or '—'}"
                     + (f"　构成：{json.dumps(bd, ensure_ascii=False)}" if bd and verbose else ""))
        ia = cur.get("interaction")
        if isinstance(ia, dict) and not ia.get("_error"):
            yr = [f"{x.get('zhi')}{x.get('kind')}{x.get('target') or ''}"
                  for x in (ia.get("year_zhi_relations") or []) if isinstance(x, dict)]
            gr = [f"{x.get('gan')}{x.get('kind')}{x.get('target') or ''}"
                  for x in (ia.get("year_gan_relations") or []) if isinstance(x, dict)]
            if yr or gr:
                L.append(f"　流年作用：{'、'.join(yr + gr)}")
            if ia.get("suiyun_binglin"):
                L.append("　岁运并临（传统认为需谨慎）")

    if verbose:
        ia = r.get("interactions")
        if isinstance(ia, dict) and not ia.get("_error"):
            parts = []
            for k in ("year_zhi_relations", "dayun_zhi_relations"):
                for x in (ia.get(k) or []):
                    if isinstance(x, dict):
                        parts.append(f"{x.get('pillar')}{x.get('zhi')}{x.get('kind')}{x.get('target') or ''}")
            if parts:
                L.append("【刑冲合害】" + "、".join(parts[:14]))
        hits = r.get("pattern_hits")
        if isinstance(hits, list) and hits:
            L.append("【格局扫描】" + "、".join(
                f"{h.get('name')}({h.get('role')},力{h.get('power')})"
                for h in hits[:8] if isinstance(h, dict)))
    return "\n".join(L)

def main():
    ap = argparse.ArgumentParser(description="八字排盘（确定性计算）")
    ap.add_argument("birth", help="出生时间，如 1990-05-15T14:30 或 1990年5月15日14时30分")
    ap.add_argument("--gender", default="male", help="male/男/0 或 female/女/1")
    ap.add_argument("--lng", type=float, help="出生地经度，用于真太阳时修正")
    ap.add_argument("--city", help=f"城市名，可选：{'/'.join(list(CITY_LNG)[:12])}…")
    ap.add_argument("--no-true-solar", action="store_true", help="关闭真太阳时修正")
    ap.add_argument("--late-zi", default="next_day", choices=["next_day", "same_day"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    r = paipan(a.birth, gender=a.gender, longitude=a.lng, city=a.city,
               use_true_solar=not a.no_true_solar, late_zi=a.late_zi)
    print(json.dumps(r, ensure_ascii=False, indent=2) if a.json
          else to_text(r, verbose=a.verbose))

if __name__ == "__main__":
    main()
