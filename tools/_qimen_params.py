# -*- coding: utf-8 -*-
"""Task 88: 奇门模型参数逆向 —— 用 lunar-python 做基准真值，反推参数空间并校验本地实现"""
from itertools import product

print("=" * 74)
print("[1] 基准真值：2026-10-20 16:00 北京（lunar-python 实算）")
print("=" * 74)
try:
    from lunar_python import Solar
    s = Solar.fromYmdHms(2026, 10, 20, 16, 0, 0)
    lu = s.getLunar()
    ec = lu.getEightChar()
    print("  四柱 :", ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime())
    print("  农历 :", "%s年%s月%s" % (lu.getYearInChinese(), lu.getMonthInChinese(), lu.getDayInChinese()))
    print("  节气 :", lu.getJieQi(), "| 前一天节气:", lu.getPrevJieQi().getName() if lu.getPrevJieQi() else "-")
    print("  日主 :", ec.getDayGan(), "| 月令:", ec.getMonthZhi())
except Exception as e:
    print("  lunar-python FAIL:", repr(e))

print()
print("=" * 74)
print("[2] 干支合法性校验器（阴阳配对律）")
print("=" * 74)
GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN_YANG = set("甲丙戊庚壬")            # 阳干
ZHI_YANG = set("子寅辰午申戌")          # 阳支
# 合法六十甲子：干支同阴阳
legal = []
for i in range(60):
    g, z = GAN[i % 10], ZHI[i % 12]
    if (g in GAN_YANG) == (z in ZHI_YANG):
        legal.append(g + z)
print("  合法六十甲子数:", len(legal))
print("  前 12:", " ".join(legal[:12]))
for test in ["己子", "己丑", "戊申", "丁卯", "丙午", "甲子"]:
    ok = test in legal
    print(f"    {test}: {'合法' if ok else '❌ 非法（干支阴阳不配）'}")

print()
print("=" * 74)
print("[3] 空间底盘：洛书九宫 = 三阶幻方")
print("=" * 74)
LO = {  # 后天八卦方位 -> 洛书数
    "坎": 1, "坤": 2, "震": 3, "巽": 4, "中": 5, "乾": 6, "兑": 7, "艮": 8, "离": 9,
}
# 幻方按洛书飞布：巽4 离9 坤2 / 震3 中5 兑7 / 艮8 坎1 乾6
SQ = [[4, 9, 2],
      [3, 5, 7],
      [8, 1, 6]]
print("  九宫数字阵（上南下北，古制）:")
for r in SQ:
    print("     ", r)
rows = [sum(r) for r in SQ]
cols = [sum(SQ[i][j] for i in range(3)) for j in range(3)]
diags = [SQ[0][0] + SQ[1][1] + SQ[2][2], SQ[0][2] + SQ[1][1] + SQ[2][0]]
print("  行和:", rows, "列和:", cols, "对角和:", diags)
print("  ✅ 魔数恒为 15（三阶幻方）:", set(rows + cols + diags) == {15})
print("  九宫数序(飞泊):1坎 2坤 3震 4巽 5中 6乾 7兑 8艮 9离 ->", LO)

print()
print("=" * 74)
print("[4] 模型参数空间推导（时家奇门·转盘）")
print("=" * 74)
P = {
    "阴阳遁": 2,          # 冬至后阳遁 / 夏至后阴遁
    "局数": 9,            # 1..9
    "三奇六仪": 9,        # 戊己庚辛壬癸丁丙乙
    "九星": 9,            # 蓬芮冲辅禽心柱任英
    "八门": 8,            # 休生伤杜景死惊开
    "八神": 8,            # 值符腾蛇太阴六合白虎玄武九地九天
    "六甲旬首": 6,        # 甲子戊 甲戌己 甲申庚 甲午辛 甲辰壬 甲寅癸
    "时柱(六十甲子)": 60,
    "二十四节气": 24,
    "三元(上中下)": 3,
}
for k, v in P.items():
    print(f"    {k:<16} = {v}")
ju = P["阴阳遁"] * P["局数"]
print()
print("  派生量:")
print(f"    遁局总数      = 阴阳遁 {P['阴阳遁']} × 局数 {P['局数']} = {ju} 局（阳遁9 + 阴遁9）")
print(f"    传统 72 局    = 24节气 × 3元 = {P['二十四节气'] * P['三元(上中下)']}")
print(f"    传统 1080 局  = 18局 × 60时 = {ju * P['时柱(六十甲子)']}")
print(f"    传统 4320 局  = 360日 × 12时 = {360 * 12}")
print("    → 压缩链 4320 → 1080 → 72 → 18：即「局」这个隐变量被逐级降维")

print()
print("  单盘符号位（= 特征向量维度上界）:")
slots = {
    "地盘三奇六仪": 9, "天盘干": 9, "九星": 9, "八门": 8,
    "八神": 8, "地支落宫": 8, "中宫寄宫": 1,
}
tot = 0
for k, v in slots.items():
    print(f"    {k:<14} × {v}")
    tot += v
print(f"    {'合计符号位':<14} = {tot}")
print("    → 与旁证文章 'n ≈ 40+' 的高维特征向量量级吻合（同数量级，非同一定义）")

print()
print("  状态空间（时家奇门，输入=节气+时柱）:")
print(f"    |S| = 遁局 {ju} × 时柱 60 = {ju * 60}")
print(f"    含空亡：旬首 6 由时柱唯一决定（{60 // 10} × ... 实为 floor((idx%60)/10)）→ 不独立")
for i in range(0, 60, 10):
    print(f"      idx {i:>2}-{i+9:>2} 旬首={['甲子戊','甲戌己','甲申庚','甲午辛','甲辰壬','甲寅癸'][i//10]}")

print()
print("=" * 74)
print("[5] 本地实现 dglijin-oss/qimen-pan-skill 输出校验（实测 2026-10-20 16:00 北京）")
print("=" * 74)
got = {
    "四柱": ("丙午", "己子", "丁卯", "戊申"),
    "节气": "冬至",
    "农历": "丙午年 正月 初一",
    "九宫神": {"巽": "值符", "离": "螣蛇", "坤": "太阴", "震": "六合",
               "兑": "玄武", "艮": "九地", "坎": "九天", "乾": "值符"},
    "九宫门": {"巽": "休门", "离": "生门", "坤": "伤门", "震": "杜门",
               "兑": "死门", "艮": "惊门", "坎": "开门", "乾": "休门"},
}
print("  [BUG-1] 月柱:", got["四柱"][1], "->", "合法" if got["四柱"][1] in legal else "❌ 非法干支（己阴干 × 子阳支）")
print("  [BUG-2] 节气:", got["节气"], "-> 10月20日不可能为冬至（应在 12/21±1）❌")
print("  [BUG-3] 农历:", got["农历"], "-> 与 2026-10-20 不符（应为九月初十）❌")
shen = list(got["九宫神"].values())
dup = [x for x in set(shen) if shen.count(x) > 1]
missing = [x for x in ["值符", "螣蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"] if x not in shen]
print(f"  [BUG-4] 八神重复: {dup if dup else '无'} | 缺失: {missing} -> {'❌ 八神应唯一且8位全现' if dup or missing else '✅'}")
men = list(got["九宫门"].values())
dupm = [x for x in set(men) if men.count(x) > 1]
print(f"  [BUG-5] 八门重复: {dupm if dupm else '无'} -> {'❌ 八门应唯一' if dupm else '✅'}")
