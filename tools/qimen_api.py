# -*- coding: utf-8 -*-
"""
HTLB 奇门遁甲排盘工具层 —— 确定性计算，不走检索
=================================================

为什么放在这一层
----------------
奇门排盘是**确定性算法**（时柱 + 节气 -> 局 -> 九宫盘面），不是知识问答。
让 LLM「回忆」阴遁几局、八门怎么排，必然产生幻觉。
与八字同构：算的归算，检索归检索。

底层算法来源
------------
`qfdk/qimen`（MIT，github.com/qfdk/qimen，2017 起持续维护，★206）
—— 本文件是其在 Python 侧的**逐模块等价实现**，已与上游实跑逐盘比对
   （比对脚本 tools/_qimen_compare.js vs tools/_qimen_api_check.py，
    证据见 tools/_qimen_verify.log）。

**不采用** datasets/raw/chinese-metaphysics-skills/qimen-pan-skill：
该实现实测存在硬缺陷（节气误判冬至 -> 阴阳遁/局数全错、月柱非法干支
「己子」、八神八门重复），见 88-奇门遁甲-逆向溯源报告.md §4。

历法底座：lunar-python（寿星天文历），与八字层 tianzhi-core 同源。

上游算法要点（与上游 lib/*.js 一一对应）
----------------------------------------
* 地盘 dipan.js  : 三奇六仪按局数起，阳遁宫号递增 / 阴遁递减（含中宫 5）
* 天盘 qimen.js  : 转盘排法 —— 值符宫(旬首六仪地盘宫)转到时干落宫
* 九星 jiuxing.js: 九星随时干转动；天禽寄坤二宫（该宫显示「禽芮」）；
                    中宫不显示九星
* 八门 bamen.js  : 值使门「加时」定位 —— 从值符宫起，按九宫数字顺序
                    阳顺阴逆走「时柱旬内序数」步；八门整体按洛书飞宫转动
* 八神 bashen.js : 值符在值符落宫；阳遁顺时针、阴遁逆时针排布

命令行:
    python tools/qimen_api.py 2026-10-20T16:00 --json
    python tools/qimen_api.py 2026-10-20T16:00 --method 日家
"""
import argparse
import datetime as dt
import json
import sys

from lunar_python import Solar

# --------------------------------------------------------------------------
# 常量（来自报告 §3.2 参数表）
# --------------------------------------------------------------------------

#: 三奇六仪顺序
SAN_QI_LIU_YI = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]

#: 九宫飞泊数序：1坎 2坤 3震 4巽 5中 6乾 7兑 8艮 9离
GONG_NAMES = {
    "1": "坎", "2": "坤", "3": "震", "4": "巽", "5": "中",
    "6": "乾", "7": "兑", "8": "艮", "9": "离",
}

#: 洛书九宫飞宫顺序（不含中宫 5）
LUO_SHU_ORDER = ["1", "8", "3", "4", "9", "2", "7", "6"]

#: 逆时针顺序（阴遁八神用）
COUNTER_CLOCKWISE_ORDER = ["1", "6", "7", "2", "9", "4", "3", "8"]

#: 九星原位分布（jiuxing.js BASIC_XING）
BASIC_XING = {
    "1": "天蓬", "8": "天任", "3": "天冲", "4": "天辅", "9": "天英",
    "2": "天芮", "7": "天柱", "6": "天心", "5": "天禽",
}

#: 八门原位分布（bamen.js BASIC_MEN）
BASIC_MEN = {
    "1": "休门", "8": "生门", "3": "伤门", "4": "杜门",
    "9": "景门", "2": "死门", "7": "惊门", "6": "开门", "5": "",
}

#: 八神顺序
SHEN_ORDER = ["值符", "腾蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]

#: 旬首 -> 六仪
XUN_SHOU_TO_LIU_YI = {
    "甲子": "戊", "甲戌": "己", "甲申": "庚",
    "甲午": "辛", "甲辰": "壬", "甲寅": "癸",
}

#: 旬首 -> 旬空地支
XUN_TO_KONG_WANG = {
    "甲子": ["戌", "亥"], "甲戌": ["申", "酉"], "甲申": ["午", "未"],
    "甲午": ["辰", "巳"], "甲辰": ["寅", "卯"], "甲寅": ["子", "丑"],
}

#: 地支 -> 宫位
ZHI_TO_GONG = {
    "子": "1", "丑": "8", "寅": "8", "卯": "3", "辰": "4", "巳": "4",
    "午": "9", "未": "2", "申": "2", "酉": "7", "戌": "6", "亥": "6",
}

#: 节气 -> (阴阳遁, 上中下元局数)
JIE_QI_JU_SUAN = {
    "冬至": ("yang", "174"), "惊蛰": ("yang", "174"),
    "小寒": ("yang", "285"), "大寒": ("yang", "396"), "春分": ("yang", "396"),
    "雨水": ("yang", "963"), "清明": ("yang", "417"), "立夏": ("yang", "417"),
    "立春": ("yang", "852"), "谷雨": ("yang", "528"), "小满": ("yang", "528"),
    "芒种": ("yang", "639"),
    "夏至": ("yin", "936"), "白露": ("yin", "936"), "小暑": ("yin", "825"),
    "大暑": ("yin", "714"), "秋分": ("yin", "714"), "立秋": ("yin", "258"),
    "寒露": ("yin", "693"), "立冬": ("yin", "693"), "处暑": ("yin", "147"),
    "霜降": ("yin", "582"), "小雪": ("yin", "582"), "大雪": ("yin", "471"),
}

#: 三元：符头地支 -> 元序号（0上 1中 2下），其余为下元
YUAN_BY_ZHI = {
    "子": 0, "午": 0, "卯": 0, "酉": 0,
    "寅": 1, "申": 1, "巳": 1, "亥": 1,
}

TIAN_GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
DI_ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

#: 甲己寄生（时干落宫找不到时用）
JI_SHENG = {
    "甲": "戊", "己": "戊", "乙": "己", "庚": "己", "丙": "庚", "辛": "庚",
    "丁": "辛", "壬": "辛", "戊": "壬", "癸": "壬",
}


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def gan_zhi_index(gan_zhi: str) -> int:
    """干支 -> 六十甲子序号（干%10、支%12 同时吻合的最小 n）"""
    if not gan_zhi or len(gan_zhi) < 2:
        return 0
    gi = TIAN_GAN.index(gan_zhi[0]) if gan_zhi[0] in TIAN_GAN else -1
    zi = DI_ZHI.index(gan_zhi[1]) if gan_zhi[1] in DI_ZHI else -1
    if gi < 0 or zi < 0:
        return 0
    for n in range(60):
        if n % 10 == gi and n % 12 == zi:
            return n
    return 0


def get_fu_tou_zhi(day_ganzhi: str) -> str:
    """符头地支：日柱往前取到最近的甲/己日（五日一元）"""
    n = gan_zhi_index(day_ganzhi)
    return DI_ZHI[(n - (n % 5)) % 12]


# --------------------------------------------------------------------------
# 地盘（dipan.js）
# --------------------------------------------------------------------------

def get_dipan(yin_yang: str, num: int) -> dict:
    """地盘干分布（固定底盘，不动）"""
    result = {}
    gong = num
    for i in range(9):
        result[str(gong)] = SAN_QI_LIU_YI[i]
        if yin_yang == "yang":
            gong += 1
            if gong == 10:
                gong = 1
        else:
            gong -= 1
            if gong == 0:
                gong = 9
    return result


# --------------------------------------------------------------------------
# 天盘（qimen.js distributeTianPan）
# --------------------------------------------------------------------------

def distribute_tianpan(dipan: dict, xun_shou: str, shi_gan: str,
                        yin_yang: str) -> dict:
    """天盘干分布（转盘排法）"""
    zhi_fu_gong = None
    for g in dipan:
        if dipan[g] == xun_shou and g != "5":
            zhi_fu_gong = g
            break
    if not zhi_fu_gong:
        zhi_fu_gong = "2"

    shi_gan_gong = None
    for g in dipan:
        if dipan[g] == shi_gan and g != "5":
            shi_gan_gong = g
            break
    if not shi_gan_gong and shi_gan == "甲":
        shi_gan_gong = zhi_fu_gong
    if not shi_gan_gong:
        shi_gan_gong = "2"

    zfi = LUO_SHU_ORDER.index(zhi_fu_gong)
    sgi = LUO_SHU_ORDER.index(shi_gan_gong)
    steps = (sgi - zfi + 8) % 8 if yin_yang == "yang" else (zfi - sgi + 8) % 8

    result = {}
    for i in range(8):
        di_gong = LUO_SHU_ORDER[i]
        ti = (i + steps) % 8 if yin_yang == "yang" else (i - steps + 8) % 8
        result[LUO_SHU_ORDER[ti]] = dipan[di_gong]
    result["5"] = dipan["5"]
    return result


# --------------------------------------------------------------------------
# 九星（jiuxing.js distributeJiuXing）
# --------------------------------------------------------------------------

def distribute_jiuxing(dipan: dict, xun_shou: str, shi_gan: str) -> dict:
    """九星分布（转盘，随时干转动）。天禽寄坤二宫，该宫显示「禽芮」。"""
    zhi_fu_gong = ""
    for g in dipan:
        if dipan[g] == xun_shou and g != "5":
            zhi_fu_gong = g
            break
    if not zhi_fu_gong:
        zhi_fu_gong = "2"

    zhi_fu_xing = BASIC_XING[zhi_fu_gong]

    if not shi_gan:
        jiu_xing = dict(BASIC_XING)
        return {"jiuxing": jiu_xing, "zhi_fu_gong": zhi_fu_gong,
                "zhi_fu_luo_gong": "", "zhi_fu_xing": zhi_fu_xing}

    luo_gong = ""
    for g in dipan:
        if dipan[g] == shi_gan and g != "5":
            luo_gong = g
            break
    if not luo_gong and dipan.get("5") == shi_gan:
        luo_gong = "2"
    if not luo_gong:
        luo_gong = zhi_fu_gong

    zfi = LUO_SHU_ORDER.index(zhi_fu_gong)
    lgi = LUO_SHU_ORDER.index(luo_gong)
    if zfi < 0 or lgi < 0:
        jiu_xing = dict(BASIC_XING)
        return {"jiuxing": jiu_xing, "zhi_fu_gong": zhi_fu_gong,
                "zhi_fu_luo_gong": "", "zhi_fu_xing": zhi_fu_xing}

    steps = (lgi - zfi + 8) % 8
    jiu_xing = {}
    for i in range(8):
        og = LUO_SHU_ORDER[i]
        ng = LUO_SHU_ORDER[(i + steps) % 8]
        jiu_xing[ng] = "禽芮" if og == "2" else BASIC_XING[og]
    jiu_xing["5"] = ""   # 中宫不显示九星

    return {"jiuxing": jiu_xing, "zhi_fu_gong": zhi_fu_gong,
            "zhi_fu_luo_gong": luo_gong, "zhi_fu_xing": zhi_fu_xing}


# --------------------------------------------------------------------------
# 八门（bamen.js distributeBaMen）
# --------------------------------------------------------------------------

def distribute_bamen(zhi_fu_gong: str, shi_gan_zhi: str,
                     yin_yang: str = "yang") -> dict:
    """八门分布（转盘）。值使门「加时」定位。"""
    zhi_shi_men = BASIC_MEN.get(zhi_fu_gong, "")

    # 时柱旬内序数（甲子时 = 0）
    step = gan_zhi_index(shi_gan_zhi) % 10

    # 值使门加时：九宫数字顺序，阳顺阴逆
    g = int(zhi_fu_gong)
    for _ in range(step):
        g += 1 if yin_yang == "yang" else -1
        if g > 9:
            g = 1
        if g < 1:
            g = 9
    zhi_shi_gong_raw = str(g)
    zhi_shi_gong = "2" if g == 5 else str(g)

    # 八门整体按洛书飞宫转动
    from_idx = LUO_SHU_ORDER.index(zhi_fu_gong)
    to_idx = LUO_SHU_ORDER.index(zhi_shi_gong)
    idx_step = 0 if (from_idx < 0 or to_idx < 0) else (to_idx - from_idx + 8) % 8

    ba_men = {"5": ""}
    for i in range(8):
        og = LUO_SHU_ORDER[i]
        ng = LUO_SHU_ORDER[(i + idx_step) % 8]
        ba_men[ng] = BASIC_MEN[og]

    return {"ba_men": ba_men, "zhi_shi_gong": zhi_shi_gong,
            "zhi_shi_gong_raw": zhi_shi_gong_raw, "zhi_shi_men": zhi_shi_men}


# --------------------------------------------------------------------------
# 八神（bashen.js distributeBaShen）
# --------------------------------------------------------------------------

def distribute_bashen(zhi_fu_gong: str, yin_yang: str = "yang") -> dict:
    """八神分布。值符在值符落宫；阳遁顺时针，阴遁逆时针。"""
    gong_order = (LUO_SHU_ORDER if yin_yang == "yang"
                  else COUNTER_CLOCKWISE_ORDER)
    ba_shen = {str(i): "" for i in range(1, 10)}

    if zhi_fu_gong != "5":
        ba_shen[zhi_fu_gong] = "值符"
        gi = gong_order.index(zhi_fu_gong)
        if gi != -1:
            for i in range(1, 8):
                ba_shen[gong_order[(gi + i) % 8]] = SHEN_ORDER[i]
    else:
        ba_shen["2"] = "值符"
        gi = gong_order.index("2")
        for i in range(1, 8):
            ba_shen[gong_order[(gi + i) % 8]] = SHEN_ORDER[i]
    return ba_shen


# --------------------------------------------------------------------------
# 暗干（qimen.js calculateAnGan）
# --------------------------------------------------------------------------

def calculate_an_gan(shi_gan: str, xun_shou: str, zhi_shi_gong_raw: str,
                     yin_yang: str) -> dict:
    """暗干分布：时干加到值使门落宫，三奇六仪阳顺阴逆排满九宫。"""
    is_jia = shi_gan == "甲"
    shi_yi = xun_shou if is_jia else shi_gan
    anchor = 5 if is_jia else int(zhi_shi_gong_raw)
    start = SAN_QI_LIU_YI.index(shi_yi)

    an_gan = {}
    gong = anchor
    for i in range(9):
        an_gan[str(gong)] = SAN_QI_LIU_YI[(start + i) % 9]
        if yin_yang == "yin":
            gong -= 1
            if gong == 0:
                gong = 9
        else:
            gong += 1
            if gong == 10:
                gong = 1
    return an_gan


# --------------------------------------------------------------------------
# 空亡 / 驿马
# --------------------------------------------------------------------------

def get_kong_wang(xun: str) -> list:
    return XUN_TO_KONG_WANG.get(xun, [])


def get_ma_ma(zhi: str) -> str:
    if zhi in ("寅", "午", "戌"):
        return "申"
    if zhi in ("申", "子", "辰"):
        return "寅"
    if zhi in ("巳", "酉", "丑"):
        return "亥"
    if zhi in ("亥", "卯", "未"):
        return "巳"
    return ""


# --------------------------------------------------------------------------
# 主入口
# --------------------------------------------------------------------------

def qimen_pan(when: dt.datetime, method: str = "时家") -> dict:
    """奇门遁甲排盘。

    参数
    ----
    when   : datetime，公历本地时间
    method : 时家 / 日家 / 月家 / 年家
    """
    lunar = Solar.fromYmdHms(when.year, when.month, when.day,
                             when.hour, when.minute, when.second).getLunar()

    si_zhu = {
        "year": lunar.getYearInGanZhi(),
        "month": lunar.getMonthInGanZhi(),
        "day": lunar.getDayInGanZhi(),
        "time": lunar.getTimeInGanZhi(),
    }

    # ---- 节气 ----
    if method == "月家":
        # 月家取当月节气：getJieQiList() 返回**节气名字符串列表**（非对象），
        # 索引 = 月序 * 2（每个农历月两个节气）
        jieqi_list = lunar.getJieQiList()
        idx = lunar.getMonth() * 2
        jie_qi = jieqi_list[idx] if 0 <= idx < len(jieqi_list) else ""
    else:
        jie_qi = lunar.getPrevJieQi(True).getName()

    # ---- 定元 ----
    if method in ("时家", "日家"):
        fu_tou_zhi = get_fu_tou_zhi(si_zhu["day"])
        yuan = YUAN_BY_ZHI.get(fu_tou_zhi, 2)
    elif method == "月家":
        fu_tou_zhi = si_zhu["month"][1]
        yuan = YUAN_BY_ZHI.get(fu_tou_zhi, 2)
    else:
        fu_tou_zhi = si_zhu["year"][1]
        yuan = YUAN_BY_ZHI.get(fu_tou_zhi, 2)

    # ---- 阴阳遁与局数 ----
    yin_yang, numbers = JIE_QI_JU_SUAN.get(jie_qi, ("yang", "174"))
    ju_num = int(numbers[yuan])

    # ---- 旬首 / 时干 ----
    if method == "时家":
        xun = lunar.getTimeXun()
        shi_ganzhi = si_zhu["time"]
    elif method == "日家":
        xun = lunar.getDayXun()
        shi_ganzhi = si_zhu["day"]
    elif method == "月家":
        xun = lunar.getMonthXun()
        shi_ganzhi = si_zhu["month"]
    else:
        xun = lunar.getYearXun()
        shi_ganzhi = si_zhu["year"]
    xun_shou = XUN_SHOU_TO_LIU_YI.get(xun, "戊")
    shi_gan = shi_ganzhi[0]

    # ---- 排盘（调用顺序与上游 qimen.js calculate 一致）----
    dipan = get_dipan(yin_yang, ju_num)
    tianpan = distribute_tianpan(dipan, xun_shou, shi_gan, yin_yang)
    xing = distribute_jiuxing(dipan, xun_shou, shi_gan)
    men = distribute_bamen(xing["zhi_fu_gong"], shi_ganzhi, yin_yang)
    shen = distribute_bashen(xing["zhi_fu_luo_gong"] or xing["zhi_fu_gong"],
                             yin_yang)
    an_gan = calculate_an_gan(shi_gan, xun_shou, men["zhi_shi_gong_raw"],
                              yin_yang)

    kong_wang = get_kong_wang(xun)
    # 驿马：按**时支**（时家奇门用时支定驿马，与上游 getMaStar 一致）
    ma_zhi = get_ma_ma(shi_ganzhi[1])
    yuan_name = ["上元", "中元", "下元"][yuan]

    return {
        "method": method,
        "when": when.strftime("%Y-%m-%d %H:%M:%S"),
        "lunar_date": lunar.toString(),
        "si_zhu": si_zhu,
        "jie_qi": jie_qi,
        "fu_tou_zhi": fu_tou_zhi,
        "yuan": yuan_name,
        "yin_yang": "阳遁" if yin_yang == "yang" else "阴遁",
        "ju_num": ju_num,
        "ju_full": "%s%d局（%s）" % ("阳遁" if yin_yang == "yang" else "阴遁",
                                     ju_num, yuan_name),
        "xun": xun,
        "xun_shou": xun_shou,
        "kong_wang": kong_wang,
        "kong_wang_gong": [ZHI_TO_GONG[z] for z in kong_wang
                           if z in ZHI_TO_GONG],
        "ma_zhi": ma_zhi,
        "ma_gong": ZHI_TO_GONG.get(ma_zhi, ""),
        "zhi_fu_gong": xing["zhi_fu_gong"],
        "zhi_fu_luo_gong": xing["zhi_fu_luo_gong"],
        "zhi_fu_xing": xing["zhi_fu_xing"],
        # 值符落宫 = 转动后位置（与上游 pan.zhiFuGong 语义一致）
        "zhi_fu_gong_landing": xing["zhi_fu_luo_gong"] or xing["zhi_fu_gong"],
        "zhi_shi_gong": men["zhi_shi_gong"],
        "zhi_shi_gong_raw": men["zhi_shi_gong_raw"],
        "zhi_shi_men": men["zhi_shi_men"],
        "di_pan": dipan,
        "tian_pan": tianpan,
        "jiu_xing": xing["jiuxing"],
        "ba_men": men["ba_men"],
        "ba_shen": shen,
        "an_gan": an_gan,
    }


def pan_to_gong_list(pan: dict) -> list:
    """盘面 -> 按九宫排序的列表（洛书方位：巽离坤 / 震中兑 / 艮坎乾）"""
    out = []
    for g in ["4", "9", "2", "3", "5", "7", "8", "1", "6"]:
        out.append({
            "gong": g,
            "gong_name": GONG_NAMES[g],
            "di_gan": pan["di_pan"].get(g, ""),
            "tian_gan": pan["tian_pan"].get(g, ""),
            "xing": pan["jiu_xing"].get(g, ""),
            "men": pan["ba_men"].get(g, ""),
            "shen": pan["ba_shen"].get(g, ""),
        })
    return out


def validate_pan(pan: dict) -> list:
    """盘面自校验，返回问题列表（空 = 通过）"""
    problems = []
    men = [v for v in pan["ba_men"].values() if v]
    shen = [v for v in pan["ba_shen"].values() if v]
    xing = [v for v in pan["jiu_xing"].values() if v]
    if len(men) != 8 or len(set(men)) != 8:
        problems.append("八门应 8 位唯一，实得 %d 项" % len(men))
    if len(shen) != 8 or len(set(shen)) != 8:
        problems.append("八神应 8 位唯一，实得 %d 项" % len(shen))
    # 九星：8 宫各一，其中一宫为「禽芮」（天芮+天禽同宫）
    if len(xing) != 8 or len(set(xing)) != 8:
        problems.append("九星应 8 位唯一，实得 %d 项" % len(xing))
    if "禽芮" not in xing:
        problems.append("九星缺「禽芮」（天禽应寄坤二宫）")
    di = [v for v in pan["di_pan"].values() if v]
    if sorted(di) != sorted(SAN_QI_LIU_YI):
        problems.append("地盘三奇六仪不完整：%s" % sorted(di))
    tian = [v for v in pan["tian_pan"].values() if v]
    if sorted(tian) != sorted(SAN_QI_LIU_YI):
        problems.append("天盘三奇六仪不完整：%s" % sorted(tian))
    return problems


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _parse_when(s: str) -> dt.datetime:
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError("无法解析时间：%r（支持 2026-10-20T16:00 等格式）" % s)


def main():
    ap = argparse.ArgumentParser(description="HTLB 奇门遁甲排盘")
    ap.add_argument("when", help="公历时间，如 2026-10-20T16:00")
    ap.add_argument("--method", default="时家",
                    choices=["时家", "日家", "月家", "年家"])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    when = _parse_when(a.when)
    pan = qimen_pan(when, a.method)
    problems = validate_pan(pan)

    if a.json:
        out = dict(pan)
        out["gongs"] = pan_to_gong_list(pan)
        out["validate_problems"] = problems
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0

    print("时间：%s（%s）" % (pan["when"], pan["lunar_date"]))
    print("四柱：%s %s %s %s" % (pan["si_zhu"]["year"], pan["si_zhu"]["month"],
                                pan["si_zhu"]["day"], pan["si_zhu"]["time"]))
    print("节气：%s | 符头：%s | 元：%s" % (pan["jie_qi"], pan["fu_tou_zhi"],
                                          pan["yuan"]))
    print("遁局：%s | 旬首：%s（%s）" % (pan["ju_full"], pan["xun"], pan["xun_shou"]))
    print("旬空：%s | 驿马：%s" % ("".join(pan["kong_wang"]) or "无",
                                  pan["ma_zhi"] or "无"))
    print("值符：%s（原宫%s 落宫%s）| 值使：%s（落宫%s）" %
          (pan["zhi_fu_xing"], pan["zhi_fu_gong"], pan["zhi_fu_luo_gong"],
           pan["zhi_shi_men"], pan["zhi_shi_gong"]))
    print()
    for g in ["4", "9", "2", "3", "5", "7", "8", "1", "6"]:
        print(" %s宫 %-4s %-4s %-5s  地盘=%s 天盘=%s" %
              (g, pan["ba_shen"].get(g, "") or "·", pan["ba_men"].get(g, "") or "·",
               pan["jiu_xing"].get(g, "") or "·",
               pan["di_pan"].get(g, ""), pan["tian_pan"].get(g, "")))
    if problems:
        print("\n⚠ 校验未通过：")
        for p in problems:
            print("  - " + p)
        return 1
    print("\n✅ 校验通过：八门/八神/九星各 8 位唯一，地盘天盘三奇六仪完整")
    return 0


if __name__ == "__main__":
    sys.exit(main())
