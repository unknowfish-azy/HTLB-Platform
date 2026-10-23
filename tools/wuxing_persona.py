# -*- coding: utf-8 -*-
"""
五行人格分析 —— 基于八字日主五行 + 倪海厦十四主星（D 模块）
=============================================================

为什么放在这一层
----------------
「五行属什么、对应什么性格」是**确定性推导**（日主 -> 五行 -> 主星），
不是知识问答。让 LLM 凭记忆答必然出错，故与八字排盘同层：算出来的，可复现。

数据来源
--------
* 排盘：tools/fortune_api.py（底层 tianzhi-core，MIT）
* 主星五行映射：datasets/normalized/D_wuxing_gua.json（上游 nihaixia，MulanPSL-2.0 声明）

推导链
------
出生时间 -> 四柱 -> 日主（如 庚）-> 五行（金）
        -> 十四主星中同五行的主星（武曲/七杀）-> 人格画像

命令行:
    python tools/wuxing_persona.py 1990-05-15T14:30 --gender male
    python tools/wuxing_persona.py 1990-05-15T14:30 --json
"""
import argparse
import datetime as dt
import json
import os
import sys

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, os.path.join(ROOT, "tools"))

import fortune_api as F  # noqa: E402

D_PATH = os.path.join(ROOT, "datasets", "normalized", "D_wuxing_gua.json")

#: 天干 -> 五行
GAN_WUXING = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
    "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
}

#: 地支 -> 五行（本气）
ZHI_WUXING = {
    "子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
    "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水",
}

#: 五行生克
WUXING_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
WUXING_KE = {"木": "土", "火": "金", "土": "水", "金": "木", "水": "火"}

#: 五行 -> 传统意象（用于人格描述，标注为文化意象而非事实）
WUXING_IMAGE = {
    "木": "生发、条达、进取，如树木向上",
    "火": "炎上、光明、热情，如火焰外放",
    "土": "承载、包容、稳重，如大地厚载",
    "金": "收敛、刚毅、决断，如金石锐利",
    "水": "润下、智慧、流动，如水之就下",
}

#: 五行 -> 倾向性建议（文化参照，非事实断言）
WUXING_HINT = {
    "木": "宜疏泄条达，忌郁结；对应仁",
    "火": "宜明达外放，忌亢烈；对应礼",
    "土": "宜厚重守信，忌板滞；对应信",
    "金": "宜刚毅果决，忌过锐；对应义",
    "水": "宜聪慧通达，忌过柔；对应智",
}

def load_d_module():
    with open(D_PATH, encoding="utf-8") as f:
        return json.load(f)

def _wuxing_count(si_zhu: dict) -> dict:
    """统计四柱天干地支的五行分布"""
    cnt = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 0}
    for pos in ("year", "month", "day", "hour"):
        gz = (si_zhu or {}).get(pos) or ""
        if len(gz) >= 2:
            g, z = gz[0], gz[1]
            cnt[GAN_WUXING.get(g, "")] = cnt.get(GAN_WUXING.get(g, ""), 0) + 1
            cnt[ZHI_WUXING.get(z, "")] = cnt.get(ZHI_WUXING.get(z, ""), 0) + 1
    return cnt

def persona_from_paipan(r: dict) -> dict:
    """从**已排好的命盘结果**推导五行人格。

    供 agent_bridge 复用（同一出生时间只排一次盘），避免重复计算。
    """
    si_zhu = r.get("pillars") or {}
    day_master = r.get("day_master") or ""
    dm_wuxing = GAN_WUXING.get(day_master, "")

    strength = r.get("strength") or {}
    yongshen = r.get("yongshen") or {}

    d = load_d_module()
    stars_all = d.get("tables", {}).get("十四主星", {})
    matched = [
        {"name": k, "wuxing": v.get("五行", ""), "feature": v.get("特性", "")}
        for k, v in stars_all.items() if v.get("五行") == dm_wuxing
    ]

    cnt = _wuxing_count(si_zhu)
    # 找出缺失的五行（文化意象：缺水＝缺官杀等，非事实断言）
    missing = [w for w, c in cnt.items() if c == 0]

    sheng = WUXING_SHENG.get(dm_wuxing, "")
    ke = WUXING_KE.get(dm_wuxing, "")

    return {
        "input": r.get("input", {}),
        "si_zhu": si_zhu,
        "day_master": day_master,
        "day_master_wuxing": dm_wuxing,
        "strength_label": strength.get("label"),
        "strength_category": strength.get("category"),
        "yongshen": {
            "yong": yongshen.get("yong"),
            "xi": yongshen.get("xi"),
            "ji": yongshen.get("ji"),
            "method": yongshen.get("method"),
        },
        "wuxing_count": cnt,
        "missing_wuxing": missing,
        "matched_stars": matched,
        "star_count": len(matched),
        "sheng": sheng,
        "ke": ke,
        "image": WUXING_IMAGE.get(dm_wuxing, ""),
        "hint": WUXING_HINT.get(dm_wuxing, ""),
        "source": {
            "paipan": "tianzhi-core (MIT)",
            "stars": "nihaixia (MulanPSL-2.0 声明)",
        },
        "caveat": "五行人格为传统术数的文化参照，非客观心理测评，不可作诊断依据",
    }

def wuxing_persona(birth, gender="male", lng=None, city=None) -> dict:
    """五行人格分析（独立入口）。

    参数
    ----
    birth   : 出生时间（str/datetime）
    gender  : male/female
    lng     : 经度（真太阳时修正）
    city    : 城市名（查经度）

    返回
    ----
    dict：日主、五行、主星特质、五行分布、生克、文化意象与建议
    """
    r = F.paipan(birth, gender=gender, longitude=lng, city=city)
    return persona_from_paipan(r)

# --------------------------------------------------------------------------
def _parse_birth(s):
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError("无法解析时间：%r" % s)

def main():
    ap = argparse.ArgumentParser(description="五行人格分析")
    ap.add_argument("birth", help="出生时间，如 1990-05-15T14:30")
    ap.add_argument("--gender", default="male")
    ap.add_argument("--lng", type=float)
    ap.add_argument("--city")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    res = wuxing_persona(_parse_birth(a.birth), gender=a.gender,
                         lng=a.lng, city=a.city)

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return 0

    print("出生：%s" % res["input"].get("birth"))
    print("四柱：%s %s %s %s" % (res["si_zhu"].get("year"), res["si_zhu"].get("month"),
                                res["si_zhu"].get("day"), res["si_zhu"].get("time")
                                if "time" in res["si_zhu"] else res["si_zhu"].get("hour")))
    print("日主：%s（五行：%s）" % (res["day_master"], res["day_master_wuxing"]))
    print("日主强弱：%s" % res["strength_label"])
    print("五行分布：%s" % res["wuxing_count"])
    if res["missing_wuxing"]:
        print("缺失五行：%s（文化意象，非事实）" % "、".join(res["missing_wuxing"]))
    print("生克：%s 生 %s；%s 克 %s" % (res["day_master_wuxing"], res["sheng"],
                                      res["day_master_wuxing"], res["ke"]))
    ys = res["yongshen"]
    print("喜用神：用%s 喜%s 忌%s（%s）" % (ys.get("yong"), ys.get("xi"),
                                          ys.get("ji"), ys.get("method")))
    print("对应主星（%d 颗）：" % res["star_count"])
    for s in res["matched_stars"]:
        print("  - %s（%s）：%s" % (s["name"], s["wuxing"], s["feature"]))
    print("意象：%s" % res["image"])
    print("建议：%s" % res["hint"])
    return 0

if __name__ == "__main__":
    sys.exit(main())
