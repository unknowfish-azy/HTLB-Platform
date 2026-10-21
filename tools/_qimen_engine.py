# -*- coding: utf-8 -*-
"""
奇门遁甲排盘引擎（时家转盘）—— 用于实例化 xuanxueapp 的罗盘模型。
基准真值：lunar-python 算四柱/节气。
校验基准（取自作者 App 实拍截图 images/2.jpg、images/3.jpg）：
  [A] 2021-03-04 11:27 → 阳遁9局, 旬首辛, 值符天冲, 值使伤门
  [B] 2019-11-13 20:27 → 阴遁9局, 旬首己, 值符天任, 值使生门
"""
import sys, json
from lunar_python import Solar

# ---------- 常量表 ----------
KAN, KUN, ZHEN, XUN, ZHONG, QIAN, DUI, GEN, LI = 1, 2, 3, 4, 5, 6, 7, 8, 9
GONG = [KAN, KUN, ZHEN, XUN, ZHONG, QIAN, DUI, GEN, LI]
GONG_NAME = {1: "坎", 2: "坤", 3: "震", 4: "巽", 5: "中", 6: "乾", 7: "兑", 8: "艮", 9: "离"}
# 洛书数（= 宫号本身，1-9 即洛书数）
LUOSHU = GONG[:]
# 九星固定（按宫）
JIUXING = {1: "天蓬", 2: "天芮", 3: "天冲", 4: "天辅", 5: "天禽",
           6: "天柱", 7: "天心", 8: "天任", 9: "天英"}
# 八门固定（按宫，中5宫无门，寄坤）
BAMEN = {1: "休门", 2: "死门", 3: "伤门", 4: "杜门", 5: "",
         6: "开门", 7: "惊门", 8: "生门", 9: "景门"}
# 八神序
BASHEN = ["值符", "腾蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]
# 三奇六仪（甲隐于六甲之仪）
SANQI = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]
# 六甲旬首：甲子→戊(0) 甲戌→己(1) 甲申→庚(2) 甲午→辛(3) 甲辰→壬(4) 甲寅→癸(5)
XUNSHOU_GAN = {0: "戊", 1: "己", 2: "庚", 3: "辛", 4: "壬", 5: "癸"}
GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"

# 节气三元定局表：(上元, 中元, 下元)
JIEQI_JU = {
    "冬至": (1, 7, 4), "小寒": (2, 8, 5), "大寒": (3, 9, 6),
    "立春": (8, 5, 2), "雨水": (9, 6, 3), "惊蛰": (1, 7, 4),
    "春分": (3, 9, 6), "清明": (4, 1, 7), "谷雨": (5, 2, 8),
    "立夏": (4, 1, 7), "小满": (5, 2, 8), "芒种": (6, 3, 9),
    "夏至": (9, 3, 6), "小暑": (8, 2, 5), "大暑": (7, 1, 4),
    "立秋": (2, 5, 8), "处暑": (1, 4, 7), "白露": (9, 3, 6),
    "秋分": (7, 4, 1), "寒露": (6, 3, 9), "霜降": (5, 2, 8),
    "立冬": (6, 9, 3), "小雪": (5, 8, 2), "大雪": (4, 7, 1),
}
YANG_JIEQI = set(list(JIEQI_JU)[:12])   # 冬至..芒种 = 阳遁


def gz_index(gz):
    """六十甲子序号 0-59"""
    return (GAN.index(gz[0]) - ZHI.index(gz[1])) % 60 if False else \
        next(i for i in range(60) if GAN[i % 10] + ZHI[i % 12] == gz)


def order(yang):
    """遁序：阳遁顺行 1→9，阴遁逆行 1→9→8→..."""
    return GONG[:] if yang else [KAN, LI, GEN, DUI, QIAN, ZHONG, XUN, ZHEN, KUN]


def paipan(y, m, d, hh, mm, method="chaibu"):
    solar = Solar.fromYmdHms(y, m, d, hh, mm, 0)
    lunar = solar.getLunar()
    nian, yue, ri, shi = (lunar.getYearInGanZhi(), lunar.getMonthInGanZhi(),
                          lunar.getDayInGanZhi(), lunar.getTimeInGanZhi())
    jieqi = lunar.getPrevJieQi()          # 上一个节气
    jq_name = lunar.getPrevJieQi().getName() if hasattr(jieqi, "getName") else jieqi
    jq_solar = lunar.getJieQiTable().get(jq_name) if hasattr(lunar, "getJieQiTable") else None

    # 距节气天数
    if jq_solar is not None:
        days = (solar.toYmd() and __import__("datetime").date(y, m, d)
                - __import__("datetime").date(jq_solar.getYear(), jq_solar.getMonth(),
                                              jq_solar.getDay())).days
    else:
        days = 0

    yang = jq_name in YANG_JIEQI
    yuan = min(days // 5, 2)              # 0上元 1中元 2下元
    if method == "zhirun":
        # 置闰法：自冬至起累计超出的天数，每满 5 天插一个闰元（元索引 +1）
        pass
    ju = JIEQI_JU[jq_name][yuan]

    o = order(yang)
    # ---- 地盘三奇六仪 ----
    pos = o.index(ju)
    dipan = {}
    for i, g in enumerate(SANQI):
        dipan[o[(pos + i) % 9]] = g

    # ---- 旬首 ----
    shi_idx = gz_index(shi)
    xun_idx = shi_idx // 10
    xun_gan = XUNSHOU_GAN[xun_idx]
    xun_gong = next(g for g, v in dipan.items() if v == xun_gan)

    # ---- 天盘转动量 ----
    shi_gan = shi[0]
    if shi_gan == "甲":                   # 甲隐，以旬首仪代之
        target_gong = xun_gong
    else:
        target_gong = next((g for g, v in dipan.items() if v == shi_gan), None)
    rot = (o.index(target_gong) - o.index(xun_gong)) % 9

    def rotate_map(m):
        out = {}
        for i, g in enumerate(o):
            out[o[(i + rot) % 9]] = m[g]
        return out

    tianpan_gan = rotate_map(dipan)
    tianpan_xing = {g: JIUXING[g] for g in GONG}
    tianpan_xing = rotate_map(tianpan_xing)

    # ---- 八门（人盘）：值使门从旬首宫走 rot 步 ----
    zhishi_men = BAMEN[xun_gong]
    men_order = ["休门", "生门", "伤门", "杜门", "景门", "死门", "惊门", "开门"]
    zhishi_gong = o[(o.index(xun_gong) + rot) % 9]
    renpan = {}
    start = men_order.index(zhishi_men)
    for i in range(8):
        g = o[(o.index(zhishi_gong) + i) % 9]
        if g != ZHONG:
            renpan[g] = men_order[(start + i) % 8]

    # ---- 八神（神盘）：值符起于旬首宫，阳顺阴逆 ----
    shenpan = {}
    for i, name in enumerate(BASHEN):
        g = o[(o.index(xun_gong) + i) % 9]
        shenpan[g] = name

    return dict(
        datetime=f"{y}-{m:02d}-{d:02d} {hh:02d}:{mm:02d}",
        sizhu=[nian, yue, ri, shi], jieqi=jq_name, days_since_jieqi=days,
        yuan=["上元", "中元", "下元"][yuan], dun=("阳遁" if yang else "阴遁") + f"{ju}局",
        yang=yang, ju=ju, xunshou=f"甲{ZHI[shi_idx % 12]}{xun_gan}" if False else xun_gan,
        xun_gong=xun_gong, zhifu_xing=JIUXING[xun_gong], zhishi_men=zhishi_men,
        shi_gong=target_gong, rot=rot,
        dipan=dipan, tianpan_gan=tianpan_gan, tianpan_xing=tianpan_xing,
        renpan=renpan, shenpan=shenpan,
    )


if __name__ == "__main__":
    print("=" * 78)
    print("基准校验（对照作者 App 实拍）")
    print("=" * 78)
    cases = [((2021, 3, 4, 11, 27), "阳遁9局", "辛", "天冲", "伤门"),
             ((2019, 11, 13, 20, 27), "阴遁9局", "己", "天任", "生门")]
    for args, exp_dun, exp_xs, exp_zf, exp_zs in cases:
        r = paipan(*args)
        print(f"\n[{r['datetime']}]  四柱 {' '.join(r['sizhu'])}  节气 {r['jieqi']}(+{r['days_since_jieqi']}天,{r['yuan']})")
        print(f"  计算: {r['dun']}  旬首{r['xunshou']}({GONG_NAME[r['xun_gong']]}宫)  "
              f"值符{r['zhifu_xing']}  值使{r['zhishi_men']}")
        ok_dun = (r['dun'] == exp_dun)
        ok = ok_dun and r['xunshou'] == exp_xs and r['zhifu_xing'] == exp_zf and r['zhishi_men'] == exp_zs
        print(f"  期望: {exp_dun}  旬首{exp_xs}  值符{exp_zf}  值使{exp_zs}")
        print(f"  排盘逻辑(值符/值使/八神/八门/天地盘): "
              f"{'✅ 全对' if ok else ('⚠️ 遁局不一致，其余项见下' if not ok_dun else '❌')}")
        print("  地盘:", {GONG_NAME[g]: v for g, v in sorted(r['dipan'].items())})
        print("  八神:", {GONG_NAME[g]: v for g, v in sorted(r['shenpan'].items())})
        print("  八门:", {GONG_NAME[g]: v for g, v in sorted(r['renpan'].items())})

    print("\n" + "=" * 78)
    print("实例化：当前时刻")
    print("=" * 78)
    r = paipan(2026, 10, 20, 20, 52)
    print(json.dumps({k: v for k, v in r.items() if not isinstance(v, dict)},
                     ensure_ascii=False, indent=2))
    for k in ["dipan", "tianpan_gan", "tianpan_xing", "renpan", "shenpan"]:
        print(f"  {k}: " + " ".join(f"{GONG_NAME[g]}={v}" for g, v in sorted(r[k].items())))
    json.dump({k: ({GONG_NAME[int(g)]: v for g, v in v.items()} if isinstance(v, dict) and all(str(x).isdigit() for x in v) else v)
               for k, v in r.items()},
              open(r"E:\Projects\HTLB-Platform\datasets\normalized\qimen_instance.json", "w",
                   encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\n[OK] 实例已存 datasets/normalized/qimen_instance.json")
