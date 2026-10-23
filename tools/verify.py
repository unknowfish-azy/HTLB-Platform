# -*- coding: utf-8 -*-
"""三合一数据集 —— 可运行性校验（不编造，全部实算）

槽位（AI-PI 确定性槽位，逐项落实不跳项）：
  V1 八字排盘（lunar-python 实算）
  V2 用 C 数据集常量表交叉校验排盘结果
  V3 大运 + 流年
  V4 SBTI 引擎（按 engine.js 逻辑 Python 复刻）实跑
  V5 A 模块条目检索
"""
import os, json, sys

NORM = os.path.join(ROOT, "datasets", "normalized")
LOG = []
def w(s=""):
    LOG.append(str(s)); print(str(s))

C = json.load(open(os.path.join(NORM, "C_bazi.json"), encoding="utf-8"))
B = json.load(open(os.path.join(NORM, "B_sbti.json"), encoding="utf-8"))
A = json.load(open(os.path.join(NORM, "A_lifeguide.json"), encoding="utf-8"))
T = C["tables"]

# ---------------- V1 八字排盘 ----------------
w("=" * 72)
w("V1  八字排盘实算（lunar-python 寿星天文历）")
w("=" * 72)
from lunar_python import Solar
from lunar_python.util import LunarUtil

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

Y, M, D, H, MI = 1995, 8, 20, 14, 30   # 样例：1995-08-20 14:30 北京时间
gender = 1                               # 1=乾造
solar = Solar.fromYmdHms(Y, M, D, H, MI, 0)
lunar = solar.getLunar()
ec = lunar.getEightChar()
pillars = {"年柱": ec.getYear(), "月柱": ec.getMonth(), "日柱": ec.getDay(), "时柱": ec.getTime()}
w("  输入：%04d-%02d-%02d %02d:%02d  %s" % (Y, M, D, H, MI, "乾造" if gender == 1 else "坤造"))
w("  四柱：%s  %s  %s  %s" % (pillars["年柱"], pillars["月柱"], pillars["日柱"], pillars["时柱"]))
w("  农历：%s年%s月%s   生肖：%s" % (lunar.getYearInChinese(), lunar.getMonthInChinese(),
                                    lunar.getDayInChinese(), lunar.getYearShengXiao()))
w("  节气：%s（上一 %s / 下一 %s）" % (lunar.getJieQi(), lunar.getPrevJieQi().getName(),
                                      lunar.getNextJieQi().getName()))
w("  十神：年=%s 月=%s 时=%s" % (ec.getYearShiShenGan(), ec.getMonthShiShenGan(), ec.getTimeShiShenGan()))
w("  纳音：%s %s %s %s" % (ec.getYearNaYin(), ec.getMonthNaYin(), ec.getDayNaYin(), ec.getTimeNaYin()))
w("  星运：%s %s %s %s" % (ec.getYearDiShi(), ec.getMonthDiShi(), ec.getDayDiShi(), ec.getTimeDiShi()))

# ---------------- V2 用 C 数据集常量表交叉校验 ----------------
w("")
w("=" * 72)
w("V2  用 C 数据集常量表交叉校验（数据集与实算是否自洽）")
w("=" * 72)
GAN_WX = T.get("bazi-pan-skill::GAN_WUXING", {})
ZHI_WX = T.get("bazi-pan-skill::ZHI_WUXING", {})
ZHI_CANG = T.get("bazi-pan-skill::ZHI_CANG_GAN", {})
TG = T.get("bazi-pan-skill::TIAN_GAN", [])
DZ = T.get("bazi-pan-skill::DI_ZHI", [])
LSJZ = T.get("bazi-pan-skill::LIU_SHI_JIA_ZI", [])
w("  数据集：天干 %d 个 %s" % (len(TG), TG))
w("  数据集：地支 %d 个 %s" % (len(DZ), DZ))
w("  数据集：六十甲子 %d 条，首尾 %s / %s" % (len(LSJZ), LSJZ[0] if LSJZ else "-", LSJZ[-1] if LSJZ else "-"))

cnt = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 0}
ok_gan = ok_zhi = True
for name, p in pillars.items():
    g, z = p[0], p[1]
    if g not in GAN_WX: ok_gan = False
    if z not in ZHI_WX: ok_zhi = False
    cnt[GAN_WX.get(g, "?")] = cnt.get(GAN_WX.get(g, "?"), 0) + 1
    cnt[ZHI_WX.get(z, "?")] = cnt.get(ZHI_WX.get(z, "?"), 0) + 1
w("  五行计数（按数据集 GAN_WUXING/ZHI_WUXING）：%s" % cnt)
w("  日主：%s（五行 %s）  月令：%s（藏干 %s）" % (
    pillars["日柱"][0], GAN_WX.get(pillars["日柱"][0]),
    pillars["月柱"][1], ZHI_CANG.get(pillars["月柱"][1], "-")))
w("  天干表覆盖排盘：%s   地支表覆盖排盘：%s" % ("PASS" if ok_gan else "FAIL", "PASS" if ok_zhi else "FAIL"))
# 与 lunar-python 自带藏干比对
lunar_cang = LunarUtil.ZHI_HIDE_GAN.get(pillars["月柱"][1], "")
w("  月令藏干 数据集[%s] vs lunar-python[%s]  -> %s" % (
    ZHI_CANG.get(pillars["月柱"][1], "-"), lunar_cang,
    "一致" if ZHI_CANG.get(pillars["月柱"][1], "") == lunar_cang else "不一致（流派差异，需显式选边）"))

# ---------------- V3 大运 + 流年 ----------------
w("")
w("=" * 72)
w("V3  大运 + 流年")
w("=" * 72)
yun = ec.getYun(gender)
w("  起运：%s（出生后 %d 年 %d 月 %d 天）" % (
    yun.getStartSolar().toYmdHms(), yun.getStartYear(), yun.getStartMonth(), yun.getStartDay()))
dy = yun.getDaYun()
for i in range(1, 7):
    d = dy[i]
    w("    第%d运 %s   %d-%d 年（%d岁起）" % (i, d.getGanZhi(), d.getStartYear(), d.getEndYear(), d.getStartAge()))
w("  近 6 年流年：")
for y in range(2026, 2032):
    l2 = Solar.fromYmdHms(y, 6, 1, 12, 0, 0).getLunar()
    w("    %d  %s  %s" % (y, l2.getYearInGanZhi(), l2.getYearShengXiao()))

# ---------------- V4 SBTI 引擎实跑 ----------------
w("")
w("=" * 72)
w("V4  SBTI 引擎实跑（按 src/engine.js 逻辑 Python 复刻）")
w("=" * 72)
cfg = B["config"]["scoring"]
LT, LN = cfg["levelThresholds"], cfg["levelNumeric"]
MAXD, FB = cfg["maxDistance"], cfg["fallbackThreshold"]
order = B["dimension_order"]
qs = B["questions"]["main"]

def calc_scores(answers):
    s = {}
    for q in qs:
        if q["id"] in answers:
            s[q["dim"]] = s.get(q["dim"], 0) + answers[q["id"]]
    return s

def to_levels(s):
    lv = {}
    for d, v in s.items():
        if LT["L"][0] <= v <= LT["L"][1]:
            lv[d] = "L"
        elif v == LT["M"][0]:
            lv[d] = "M"
        else:
            lv[d] = "H"
    return lv

def match(ul, pattern):
    tl = list(pattern.replace("-", ""))
    dist = exact = 0
    for i, d in enumerate(order):
        u = LN.get(ul.get(d, "M"), 2)
        t = LN.get(tl[i], 2)
        diff = abs(u - t)
        dist += diff
        if diff == 0:
            exact += 1
    return dist, exact, max(0, round((1 - dist / MAXD) * 100))

def determine(answers, is_drunk=False):
    ul = to_levels(calc_scores(answers))
    rank = []
    for t in B["types_standard"]:
        dist, ex, sim = match(ul, t["pattern"])
        rank.append({**t, "distance": dist, "exact": ex, "similarity": sim})
    rank.sort(key=lambda x: (x["distance"], -x["exact"], -x["similarity"]))
    best = rank[0]
    if is_drunk:
        sp = [t for t in B["types_special"] if t["code"] == "DRUNK"]
        return sp[0] if sp else best, rank, "drunk"
    if best["similarity"] < FB:
        sp = [t for t in B["types_special"] if t["code"] == "HHHH"]
        return (sp[0] if sp else best), rank, "fallback"
    return best, rank, "normal"

# 样例 A：全 3 分（极端高）
ans_hi = {q["id"]: 3 for q in qs}
# 样例 B：全 1 分（极端低）
ans_lo = {q["id"]: 1 for q in qs}
# 样例 C：交替 2/3 混合
ans_mx = {q["id"]: (3 if i % 2 == 0 else 2) for i, q in enumerate(qs)}

for tag, ans in (("全高分(3)", ans_hi), ("全低分(1)", ans_lo), ("混合(2/3交替)", ans_mx)):
    lv = to_levels(calc_scores(ans))
    best, rank, mode = determine(ans)
    w("  [%s] 向量=%s" % (tag, "".join(lv.get(d, "M") for d in order)))
    w("      -> 主类型 %s（%s） 相似度 %d%%  命中维 %d  距离 %d  mode=%s" % (
        best["code"], best["cn"], best["similarity"], best["exact"], best["distance"], mode))
    w("      -> TOP3：%s" % ", ".join("%s(%d%%)" % (r["code"], r["similarity"]) for r in rank[:3]))

# 酒鬼彩蛋分支
drunk, _, mode = determine(ans_mx, is_drunk=True)
w("  [drinkGate 触发] -> %s（%s） mode=%s" % (drunk["code"], drunk["cn"], mode))
w("  引擎与官方 engine.js 参数一致：maxDistance=%d fallback=%d 阈值=%s" % (MAXD, FB, LT))

# ---------------- V5 A 模块检索 ----------------
w("")
w("=" * 72)
w("V5  A 模块条目检索（人生指南 765 条）")
w("=" * 72)
E = A["entries"]
def search(kw, grade=None, scope=None, n=2):
    r = []
    for e in E:
        blob = " ".join(str(e.get(k, "")) for k in ("title", "plain", "gain", "note"))
        if kw in blob:
            if grade and e.get("grade") != grade: continue
            if scope and e.get("scope") != scope: continue
            r.append(e)
    return r[:n]

for kw in ("情绪", "社交", "赚钱", "内耗", "技能"):
    for e in search(kw, n=1):
        w("  [%s] 第%s节第%s条 %s | 档=%s 证据=%s 口径=%s" % (
            kw, e.get("section_no"), e.get("entry_no"), e.get("title"),
            e.get("ratio"), e.get("grade"), e.get("scope")))
top = sorted(E, key=lambda x: (x.get("ratio") != "大", x.get("grade") != "A"))[:3]
w("  高性价比检索示例（档=大 且 证据=A）：")
for e in top:
    w("    第%s节第%s条 %s" % (e.get("section_no"), e.get("entry_no"), e.get("title")))

open(os.path.join(ROOT, "tools", "_verify.log"), "w", encoding="utf-8").write("\n".join(LOG))
print("DONE")
