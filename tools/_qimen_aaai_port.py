# -*- coding: utf-8 -*-
"""
奇门遁甲排盘 —— 1:1 移植 MartingKing/AAAI（寕玄奇门）Java 源码。
源文件：E:\\Projects\\AAAI_qimen\\app\\src\\main\\java\\com\\bsyun\\aaai\\
        PaipanActivity.java / utils/CommmonUtil.java / utils/MatrixUtil.java
基准：lunar-python 算四柱与节气时间戳。
"""
import json
from datetime import date
from lunar_python import Solar

# ================= 常量（全部取自 CommmonUtil.java）=================
GONGWEI  = [4, 9, 2, 3, 5, 7, 8, 1, 6]          # RecyclerView position -> 宫号
GONGWEI2 = [4, 9, 2, 7, 6, 1, 8, 3, 5]          # 算法排盘用宫序
TIANPANGAN = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙", ""]
YUANFU = ["上元", "中元", "下元"] * 4            # 12 项
XS = ["甲子", "甲戌", "甲申", "甲午", "甲辰", "甲寅"]
LIUXUNSHOU = ["甲子戊", "甲戌己", "甲申庚", "甲午辛", "甲辰壬", "甲寅癸"]
YUAN_JIUXING = ["天辅", "天英", "天芮", "天冲", "天禽", "天柱", "天任", "天蓬", "天心"]
YUAN_BAMEN = ["杜门", "景门", "死门", "伤门", "中门", "惊门", "生门", "休门", "开门"]
AROUND_JIUXING = ["天辅", "天英", "天芮", "天柱", "天心", "天蓬", "天任", "天冲", "天禽"]
MATRIX_BAMEN = ["杜门", "景门", "死门", "惊门", "开门", "休门", "生门", "伤门"]
MATRIX_GONGWEI = [4, 9, 2, 7, 6, 1, 8, 3]
MATRIX_JIUXIN = ["天辅", "天英", "天芮", "天柱", "天心", "天蓬", "天任", "天冲"]
CORRECT_SHIGAN = {"甲": "戊", "乙": "乙", "丙": "丙", "丁": "丁", "戊": "癸",
                  "己": "戊", "庚": "己", "辛": "庚", "壬": "辛", "癸": "壬"}
YANG_BASHEN = ["值符", "腾蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]
YIN_BASHEN = ["九天", "九地", "玄武", "白虎", "六合", "太阴", "腾蛇", "值符"]
DUNMAP = {"冬至": "174", "小寒": "285", "大寒": "396", "立春": "852", "雨水": "963",
          "惊蛰": "174", "春分": "396", "清明": "417", "谷雨": "528", "立夏": "417",
          "小满": "528", "芒种": "639", "夏至": "936", "小暑": "825", "大暑": "714",
          "立秋": "258", "处暑": "147", "白露": "936", "秋分": "714", "寒露": "693",
          "霜降": "582", "立冬": "693", "小雪": "582", "大雪": "471"}
JIEQI_ORDER = ["立春", "雨水", "惊蛰", "春分", "清明", "谷雨", "立夏", "小满", "芒种",
               "夏至", "小暑", "大暑", "立秋", "处暑", "白露", "秋分", "寒露", "霜降",
               "立冬", "小雪", "大雪", "冬至", "小寒", "大寒"]
YUEFEN = [2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 1, 1]
SIXTY = []
_gan = "甲乙丙丁戊己庚辛壬癸"
_zhi = "子丑寅卯辰巳午未申酉戌亥"
for _i in range(60):
    SIXTY.append(_gan[_i % 10] + _zhi[_i % 12])
JIAZI = [SIXTY[i*10:(i+1)*10] for i in range(6)]

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"


def dflt(s):
    return "戊" if (s is None or s == "") else s


def clockwise(lst9):
    """MatrixUtil.clockwiseTheNum：3x3 矩阵从 (0,0) 起顺时针螺旋"""
    m = [lst9[0:3], lst9[3:6], lst9[6:9]]
    seen = [[False] * 3 for _ in range(3)]
    res, i, j, d = [], 0, -1, 1
    while len(res) < 9:
        if d == 1:
            j += 1
            if j == 3 or seen[i][j]: j -= 1; d = 2
        if d == 2:
            i += 1
            if i == 3 or seen[i][j]: i -= 1; d = 3
        if d == 3:
            j -= 1
            if j < 0 or seen[i][j]: j += 1; d = 4
        if d == 4:
            i -= 1
            if i < 0 or seen[i][j]: i += 1; d = 1
        if not seen[i][j]:
            res.append(m[i][j])
        seen[i][j] = True
    return res


def rot(lst, k):
    k %= len(lst)
    return lst[k:] + lst[:k]


# ---------- CommmonUtil.getYinYangTianganMap ----------
def yin_yang_tiangan_map(isYangdun, jushu):
    m = {}
    if isYangdun:
        for i in range(10):
            if jushu > 9: jushu = 1
            m[jushu] = TIANPANGAN[i]
            jushu += 1
    else:
        for i in range(10):
            if jushu == 0: jushu = 9
            m[jushu] = TIANPANGAN[i]
            jushu -= 1
    return m


def sort_map_to_list(mp):
    return [mp.get(GONGWEI[i]) for i in range(9)]


# ---------- 主流程 ----------
def paipan(y, mo, d, hh, mi):
    solar = Solar.fromYmdHms(y, mo, d, hh, mi, 0)
    lunar = solar.getLunar()
    rigz = lunar.getDayInGanZhi()          # 日柱
    shichen = lunar.getTimeInGanZhi()      # 时柱（如 甲午）

    # ---- getPanInfo：节气（取最邻近 cur 的时刻，避开农历年归属错位）----
    cand = {}
    for yy in (y - 1, y, y + 1):
        try:
            _t = Solar.fromYmd(yy, 6, 15).getLunar().getJieQiTable()
            for name, sol in _t.items():
                if name in JIEQI_ORDER:
                    cand.setdefault(name, set()).add(sol.toYmdHms())
        except Exception:
            pass

    def _sec(t):
        return int(t[0:4] + t[5:7] + t[8:10] + t[11:13] + t[14:16] + t[17:19])

    cur = f"{y:04d}-{mo:02d}-{d:02d} {hh:02d}:{mi:02d}:00"
    csec = _sec(cur)

    def near(name):
        return min(cand[name], key=lambda t: abs(_sec(t) - csec))

    datas = {n: near(n) for n in JIEQI_ORDER if n in cand}

    # 阴阳遁：夏至 < t < 冬至 -> 阴遁
    isYangdun = not (cur > datas["夏至"] and cur < datas["冬至"])

    # 三元：日柱六十甲子序号 // 5  （作者的写法，非传统"距节气天数"）
    index = SIXTY.index(rigz)
    yuan = YUANFU[index // 5]

    # 当前节气（按月 + 节气时刻判断）
    curMonth = mo
    indexYue = [i for i in range(24) if YUEFEN[i] == curMonth]
    if curMonth == 2:
        if cur < datas[JIEQI_ORDER[indexYue[0]]]: curJieqi = JIEQI_ORDER[23]
        elif cur < datas[JIEQI_ORDER[indexYue[1]]]: curJieqi = JIEQI_ORDER[indexYue[0]]
        else: curJieqi = JIEQI_ORDER[indexYue[1]]
    else:
        if cur < datas[JIEQI_ORDER[indexYue[0]]]: curJieqi = JIEQI_ORDER[indexYue[0] - 1]
        elif cur < datas[JIEQI_ORDER[indexYue[1]]]: curJieqi = JIEQI_ORDER[indexYue[0]]
        else: curJieqi = JIEQI_ORDER[indexYue[1]]

    s = DUNMAP[curJieqi]
    jushu = int(s[0]) if yuan == "上元" else (int(s[1]) if yuan == "中元" else int(s[-1]))

    # ---- 时干相关 ----
    xunshouGan = LIUXUNSHOU[SIXTY.index(shichen) // 10][-1]
    oldShigan = shichen[0]
    recalculateshigan = "戊" if oldShigan == "甲" else oldShigan

    # ---- 地盘干 ----
    dipanganMap = yin_yang_tiangan_map(isYangdun, jushu)
    dipanganData = sort_map_to_list(dipanganMap)

    # ---- sortListData：顺时针找 index ----
    aroundDPG = clockwise([dflt(x) for x in dipanganData])
    pAroundShigan = aroundDPG.index(recalculateshigan)
    pAroundXunshou = aroundDPG.index(xunshouGan)
    if pAroundXunshou == 8: xunshouGan = aroundDPG[2]
    if pAroundShigan == 8: recalculateshigan = aroundDPG[2]
    pAroundShigan = aroundDPG.index(recalculateshigan)
    pAroundXunshou = aroundDPG.index(xunshouGan)

    # ---- 八门 ----
    zhishimen = YUAN_BAMEN[[dflt(x) for x in dipanganData].index(xunshouGan)]
    idx = SIXTY.index(shichen)
    theJiazi = int(str(idx)[0]) if idx > 10 else 0
    index1 = 0
    if shichen in JIAZI[theJiazi]:
        index1 = JIAZI[theJiazi].index(shichen)
    correspondingDpgGw = [k for k, v in dipanganMap.items() if dflt(v) == xunshouGan][0]
    if isYangdun:
        sm = index1 + correspondingDpgGw
        correctBmGw = sm - 9 if sm > 9 else sm
    else:
        ch = correspondingDpgGw - index1
        correctBmGw = 9 - abs(ch) if ch < 0 else (ch if ch > 0 else 9)
    if correctBmGw == 5: correctBmGw = 2
    sortedMenIndex = MATRIX_GONGWEI.index(correctBmGw)
    matrixMenIndex = MATRIX_BAMEN.index(zhishimen)
    resize = matrixMenIndex - sortedMenIndex
    sb = rot(MATRIX_BAMEN, resize)
    bamenMap = {MATRIX_GONGWEI[i]: sb[i] for i in range(8)}
    bamenMap[5] = ""
    bamenData = sort_map_to_list(bamenMap)

    # ---- 值符星 ----
    zhifuxing = YUAN_JIUXING[[dflt(x) for x in dipanganData].index(xunshouGan)]
    if zhifuxing == "天禽": zhifuxing = "天芮"
    newshigan = CORRECT_SHIGAN[oldShigan]
    newSGIndex = [k for k, v in dipanganMap.items() if dflt(v) == newshigan][0]
    if newSGIndex == 5: newSGIndex = 2
    sourceJXIndex = MATRIX_JIUXIN.index(zhifuxing)
    newJXIndex = MATRIX_GONGWEI.index(newSGIndex)
    gongweiChange = newJXIndex - sourceJXIndex
    if gongweiChange > 0:
        diff = sourceJXIndex + 8 - newJXIndex
        sd = rot(MATRIX_JIUXIN, diff)
    elif gongweiChange == 0:
        sd = MATRIX_JIUXIN[:]
    else:
        sd = rot(MATRIX_JIUXIN, abs(gongweiChange))
    jiuxingMap = {GONGWEI2[i]: sd[i] for i in range(8)}
    jiuxingMap[5] = "天禽"
    jiuxingData = sort_map_to_list(jiuxingMap)

    # ---- 天盘干 ----
    sourceJXMap = {AROUND_JIUXING[i]: GONGWEI2[i] for i in range(9)}
    tianpanMap = {}
    for i in range(9):
        src = sourceJXMap[jiuxingData[i]]
        tianpanMap[GONGWEI[i]] = dipanganMap.get(src)
    tianpanData = sort_map_to_list(tianpanMap)

    # ---- 八神 ----
    aroundJx = clockwise(jiuxingData)
    pJx = aroundJx.index(zhifuxing)
    if isYangdun:
        sb2 = YANG_BASHEN[:] if pJx == 0 else rot(YANG_BASHEN, 8 - pJx)
    else:
        differ = 7 - pJx
        sb2 = YIN_BASHEN[:] if differ == 0 else rot(YIN_BASHEN, differ)
    bashenMap = {GONGWEI2[i]: sb2[i] for i in range(8)}
    bashenMap[5] = ""
    bashenData = sort_map_to_list(bashenMap)

    return dict(
        datetime=f"{y}-{mo:02d}-{d:02d} {hh:02d}:{mi:02d}",
        sizhu=[lunar.getYearInGanZhi(), lunar.getMonthInGanZhi(), rigz, shichen],
        jieqi=curJieqi, yuan=yuan,
        dun=("阳遁" if isYangdun else "阴遁") + f"{jushu}局",
        isYangdun=isYangdun, jushu=jushu,
        xunshou=xunshouGan, zhifu=zhifuxing, zhishi=zhishimen,
        gongwei=GONGWEI, gong_name={4: "巽", 9: "离", 2: "坤", 3: "震", 5: "中",
                                    7: "兑", 8: "艮", 1: "坎", 6: "乾"},
        dipangan=[dflt(x) for x in dipanganData],
        tianpangan=[dflt(x) for x in tianpanData],
        jiuxing=jiuxingData, bamen=bamenData, bashen=bashenData,
        rot_info=dict(newshigan=newshigan, newSGIndex=newSGIndex,
                      sourceJXIndex=sourceJXIndex, newJXIndex=newJXIndex,
                      gongweiChange=gongweiChange),
    )


if __name__ == "__main__":
    print("=" * 80)
    print("基准校验（对照作者 App 实拍截图 images/2.jpg、3.jpg）")
    print("=" * 80)
    EXP = [((2021, 3, 4, 11, 27), "阳遁9局", "辛", "天冲", "伤门",
            ["壬", "戊", "庚", "辛", "癸", "丙", "乙", "己", "丁"],
            ["杜门", "景门", "死门", "伤门", "", "惊门", "生门", "休门", "开门"]),
           ((2019, 11, 13, 20, 27), "阴遁9局", "己", "天任", "生门",
            ["癸", "戊", "丙", "丁", "壬", "庚", "己", "乙", "辛"],
            ["杜门", "景门", "死门", "伤门", "", "惊门", "生门", "休门", "开门"])]
    for args, edun, exs, ezf, ezs, edpg, ebm in EXP:
        r = paipan(*args)
        print(f"\n[{r['datetime']}] 四柱 {' '.join(r['sizhu'])} | {r['jieqi']} {r['yuan']}")
        print(f"  遁局 {r['dun']} (期望 {edun}) {'✅' if r['dun']==edun else '❌'}")
        print(f"  旬首 {r['xunshou']} (期望 {exs}) {'✅' if r['xunshou']==exs else '❌'} | "
              f"值符 {r['zhifu']} (期望 {ezf}) {'✅' if r['zhifu']==ezf else '❌'} | "
              f"值使 {r['zhishi']} (期望 {ezs}) {'✅' if r['zhishi']==ezs else '❌'}")
        print(f"  地盘 {r['dipangan']} {'✅' if r['dipangan']==edpg else '❌ 期望'+str(edpg)}")
        print(f"  八门 {r['bamen']} {'✅' if r['bamen']==ebm else '❌ 期望'+str(ebm)}")
        print(f"  天盘 {r['tianpangan']}")
        print(f"  九星 {r['jiuxing']}")
        print(f"  八神 {r['bashen']}")
        print(f"  转动: {r['rot_info']}")

    print("\n" + "=" * 80)
    print("实例化：2026-10-20 20:52（当前）")
    print("=" * 80)
    r = paipan(2026, 10, 20, 20, 52)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    json.dump(r, open(r"E:\Projects\HTLB-Platform\datasets\normalized\qimen_instance.json",
                      "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("\n[OK] -> datasets/normalized/qimen_instance.json")
