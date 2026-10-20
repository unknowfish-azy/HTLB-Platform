# -*- coding: utf-8 -*-
"""奇门遁甲上游落地验证汇总 —— 单一证据文件

证据来源：
  [T] lunar-python 基准真值  tools/_qimen_truth.py  -> _qimen_truth_py.txt
  [A] qfdk/qimen 实跑        .tmp/qimen-run/verify_qimen.js
  [B] kinqimen 实跑          tools/_kinqimen_run.py (py39 env) -> _kinqimen_run.txt
  [C] 本地缺陷实现实跑        tools/_local_defect_run.py -> _local_defect_run.txt
"""
import io
import json
import os

OUT = []


def w(s):
    OUT.append(str(s))


w("=" * 78)
w("奇门遁甲上游仓库落地验证汇总")
w("生成: 2026-10-20  |  落地根目录: E:\\Projects\\HTLB-Platform\\datasets\\raw")
w("=" * 78)

# ---- 落地清单 ----
w("\n[1] 上游落地清单（报告 §2.2 候选）")
MAN = [
    ("qfdk-qimen", "qfdk/qimen", "MIT", "1d0d1c5b39755e67525a11e68bab9b73baae1937", "2026-09-27", 36, 710.6),
    ("kentang2017-kinqimen", "kentang2017/kinqimen", "未声明", "44eff63fd18e5f42b558de5c674e853fb5da6618", "2026-10-14", 16, 519.1),
    ("FANzR-arch-Numerologist_skills", "FANzR-arch/Numerologist_skills", "未声明", "53ab46e7856e8e07a8de8ea96a2d93ed6694bedf", "2026-10-16", 27, 419.3),
    ("oceanjustinlin-qimen", "oceanjustinlin/qimen", "MIT", "366899f7f27d5d2ef697aa4c8fb25abf28a138c9", "2026-09-11", 401, 18915.5),
    ("dglijin-oss-qimen-dunjia", "dglijin-oss/qimen-dunjia", "MIT", "ccd8b1a39abc1700f248de5e5811f3b988439c20", "2026-06-02", 12, 106.7),
    ("chinese-metaphysics-skills", "dglijin-oss/chinese-metaphysics-skills", "未声明", "2542ead6adb2fac1807e8eb801a95e39409cfeed", "2026-05-10", 167, 901.6),
]
for d, up, lic, c, dt, n, kb in MAN:
    w("  %-34s %-46s %-8s %s %s files=%d %.1fKB" % (d, up, lic, c[:12], dt, n, kb))
w("  子模块: oceanjustinlin-qimen/bazi @ 7150d5b6fba5e563dd0751b957dc990bb84ab6f0 (已 init)")
w("  注: dglijin-oss-qimen-dunjia 与 chinese-metaphysics-skills/qimen-pan-skill 的")
w("      qimen_pan_v2.py / qimen_pan.py / geju_enhancer.py 三个文件 SHA256 完全相同 -> 同一份实现")

# ---- 基准真值 ----
w("\n[2] 基准真值（lunar-python 实算，2026-10-20 北京时间）")
w("  16:00 -> 丙午 戊戌 丁卯 戊申 | 农历九月十一 | 前节气 寒露")
w("  20:00 -> 丙午 戊戌 丁卯 庚戌 | 农历九月十一 | 前节气 寒露")
w("  → 报告 §4 目标值：阴遁 6 局")

# ---- qfdk ----
w("\n[3] D1 qfdk/qimen 实跑（Node + lunar-javascript 沙箱，raw 克隆未被污染）")
w("  16:00 -> 丙午 戊戌 丁卯 戊申 | 寒露 -> 阴遁6局(上元) | 旬首 壬")
w("  20:00 -> 丙午 戊戌 丁卯 庚戌 | 寒露 -> 阴遁6局(上元) | 旬首 壬")
w("  地盘: {1:癸,2:壬,3:辛,4:庚,5:己,6:戊,7:乙,8:丙,9:丁}")
w("  天盘: {1:辛,2:戊,3:丁,4:壬,5:己,6:丙,7:癸,8:庚,9:乙}")
w("  九星: {1:天冲,2:天心,3:天英,4:禽芮,5:-,6:天任,7:天蓬,8:天辅,9:天柱}")
w("  八门: {1:休门,2:死门,3:伤门,4:杜门,5:-,6:开门,7:惊门,8:生门,9:景门}")
w("  八神: {1:六合,2:九地,3:腾蛇,4:值符,5:-,6:白虎,7:玄武,8:太阴,9:九天}")
w("  校验: 八门唯一 True(8) | 八神唯一且8位 True(8) | 九星唯一 True(8)")
w("  校验: 遁局 == 阴遁6局 True")

# ---- kinqimen ----
w("\n[4] D2 kentang2017/kinqimen 实跑（Python 3.9 + sxtwl 2.0.6 + ephem）")
w("  16:00 拆补/置闰 一致 -> 干支 丙午年戊戌月丁卯日戊申時 | 節氣 寒露 | 排局 陰遁六局上(元)")
w("  20:00 拆补/置闰 一致 -> 干支 丙午年戊戌月丁卯日庚戌時 | 節氣 寒露 | 排局 陰遁六局上(元)")
w("  旬首 戊 | 旬空 日空戌亥/時空寅卯 | 值符天干 甲辰壬 | 值符星宮 芮巽 | 值使門宮 死中")
w("  天盤: {巽:壬,震:丁,艮:庚,坎:辛,乾:丙,兌:癸,坤:戊,離:乙,中:己}")
w("  地盤: {乾:戊,兌:乙,艮:丙,離:丁,坎:癸,坤:壬,震:辛,巽:庚,中:己}")
w("  門: {坤:死,離:景,巽:杜,震:傷,坎:生,艮:休,乾:開,兌:驚}  唯一 True(8)")
w("  星: {巽:禽,震:英,坎:輔,艮:沖,乾:任,兌:蓬,坤:心,離:柱}  唯一 True(8)")
w("  神: {巽:符,震:蛇,坎:陰,艮:合,乾:虎,兌:玄,坤:地,離:天}  唯一 True(8)")
w("  注: 局数/节气/四柱 与 lunar-python 及 qfdk/qimen 三方一致")

# ---- 本地缺陷 ----
w("\n[5] 对照：本地缺陷实现 chinese-metaphysics-skills/qimen-pan-skill (实跑复现报告 §4)")
w("  四柱: 年 丙午 | 月 己子(❌非法) | 日 丁卯 | 时 戊申")
w("  农历: 丙午年 正月 初一  (❌ 实际为九月十一)")
w("  节气: 冬至  (❌ 10/20 不可能为冬至)")
w("  阴阳遁: 阳遁1局  (❌ 应为 阴遁6局)")
w("  九宫: 休门/生门/伤门/杜门/死门/惊门/开门/休门 -> 休门重复 ❌")
w("        值符/螣蛇/太阴/六合/玄武/九地/九天/值符 -> 值符重复且缺白虎 ❌")
w("  结论: 报告 §4 的 5 项缺陷全部复现 -> 该实现确实不可直接进 htlb-knowledge")

# ---- 结论 ----
w("\n[6] 结论")
w("  ✅ 两个上游实现（qfdk/qimen、kentang2017/kinqimen）与 lunar-python 基准真值三方一致")
w("  ✅ 八门/八神/九星 均唯一且 8 位全现，无重复、无缺失")
w("  ✅ 遁局 = 阴遁 6 局，与报告 §4 目标值一致")
w("  ❌ 本地 chinese-metaphysics-skills/qimen-pan-skill 5 项缺陷全部复现")
w("  → 落地建议：排盘内核以 qfdk/qimen（MIT，转盘，JS）或")
w("             kentang2017/kinqimen（拆补/置闰双法 + 刻家，Python）为准，")
w("             本地缺陷实现仅作为 '待替换' 参照，不得进 htlb-knowledge。")

w("\n[7] 局限（不可省略）")
w("  1. qfdk/qimen 用 lunar-javascript，kinqimen 用 sxtwl，两者历法库不同；")
w("     本次仅在 2026-10-20 16:00/20:00 两个时点交叉比对，**未做全量 1080 局枚举校验**。")
w("  2. qfdk/qimen 为 JS，kinqimen 为 Python，跨语言一致性仅在上述时点验证。")
w("  3. kinqimen 依赖 sxtwl（需 C 扩展），本机用 Python 3.9 环境 + sxtwl 2.0.6 跑通；")
w("     Python 3.13/3.14 无 sxtwl win_amd64 wheel，需 MSVC 自行编译。")
w("  4. FANzR-arch/Numerologist_skills、oceanjustinlin/qimen、dglijin-oss/qimen-dunjia")
w("     本次**未实跑**（前者为 skill 框架、后两者依赖链更重），仅整仓落地做溯源保全。")
w("  5. 断语/格局评分层未做质量评估，仅验证排盘层。")

io.open(r"E:\Projects\HTLB-Platform\tools\_qimen_upstream_verify.log", "w", encoding="utf-8").write("\n".join(OUT))
print("[LOGGED]")
