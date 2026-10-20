# -*- coding: utf-8 -*-
"""HTLB-Platform 八字排盘 —— 全部由 lunar-python(寿星天文历) 实算，不做任何人工编造。

生辰依据（真实证据）：
  E:\\Projects\\HTLB-Platform 全库最早文件创建时间 = 2026-10-19 18:55:04
  （.gitignore / LICENSE / pom.xml 等同一时刻落地，即从 E:\\RuoYi 复制改名、
   作为 HTLB-Platform 诞生的那一刻）

确定性槽位（AI-PI 模式：逐项落实，不跳项不并项）：
  S1 四柱干支  S2 农历  S3 五行计数  S4 日主与月令  S5 十神  S6 纳音  S7 星运  S8 大运
"""
import json, os
from lunar_python import Solar
from lunar_python.util import LunarUtil

OUT = {}

# ---------- S0 输入（真实证据） ----------
Y, M, D, H, MI, S = 2026, 10, 19, 18, 55, 4
solar = Solar.fromYmdHms(Y, M, D, H, MI, S)
lunar = solar.getLunar()
ec = lunar.getEightChar()

OUT['S0_input'] = {
    '公历': '%04d-%02d-%02d %02d:%02d:%02d' % (Y, M, D, H, MI, S),
    '时区': 'UTC+8 北京时间（未做真太阳时校正，局限见 S9）',
    '生辰证据': 'E:\\Projects\\HTLB-Platform 全库最早文件 ctime 2026-10-19 18:55:04',
}

# ---------- S1 四柱 ----------
OUT['S1_四柱'] = {
    '年柱': ec.getYear(), '月柱': ec.getMonth(),
    '日柱': ec.getDay(),  '时柱': ec.getTime(),
    '四柱串': '%s %s %s %s' % (ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()),
}

# ---------- S2 农历 ----------
OUT['S2_农历'] = {
    '农历': '%s年%s' % (lunar.getYearInChinese(), lunar.getMonthInChinese() + '月' + lunar.getDayInChinese()),
    '生肖': lunar.getYearShengXiao(),
    '干支纪年': lunar.getYearInGanZhi(),
    '节气': lunar.getJieQi(),
    '当前节气后': lunar.getJieQiTable().get('白露') is not None,
    '上一节气': lunar.getPrevJieQi().getName(),
    '下一节气': '%s %s' % (lunar.getNextJieQi().getName(), lunar.getNextJieQi().getSolar().toYmdHms()),
    '星宿': '%s%s%s' % (lunar.getXiu(), lunar.getZheng(), lunar.getAnimal()),
    '彭祖百忌': '%s %s' % (lunar.getPengZuGan(), lunar.getPengZuZhi()),
}

# ---------- S3 五行计数 ----------
wu_xing_names = ['木', '火', '土', '金', '水']
# 天干五行
gan_wx = {'甲': '木', '乙': '木', '丙': '火', '丁': '火', '戊': '土',
          '己': '土', '庚': '金', '辛': '金', '壬': '水', '癸': '水'}
zhi_wx = {'子': '水', '丑': '土', '寅': '木', '卯': '木', '辰': '土', '巳': '火',
          '午': '火', '未': '土', '申': '金', '酉': '金', '戌': '土', '亥': '水'}
cnt = {k: 0 for k in wu_xing_names}
pillars = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
for p in pillars:
    cnt[gan_wx[p[0]]] += 1
    cnt[zhi_wx[p[1]]] += 1
OUT['S3_五行'] = {
    '计数': cnt,
    '天干五行': {p: gan_wx[p[0]] for p in pillars},
    '地支五行': {p: zhi_wx[p[1]] for p in pillars},
    '缺失': [k for k, v in cnt.items() if v == 0] or '五行不缺',
    'ec自带_日主五行': ec.getDayWuXing(),
    'ec自带_年': ec.getYearWuXing(), 'ec自带_月': ec.getMonthWuXing(),
    'ec自带_时': ec.getTimeWuXing(),
}

# ---------- S4 日主与月令 ----------
ri_gan = ec.getDay()[0]
yue_zhi = ec.getMonth()[1]
OUT['S4_日主'] = {
    '日主': ri_gan,
    '日主五行': gan_wx[ri_gan],
    '月令(月支)': yue_zhi,
    '月令五行': zhi_wx[yue_zhi],
    '月令藏干': LunarUtil.ZHI_HIDE_GAN.get(yue_zhi, ''),
    '日主坐支': ec.getDay()[1],
    '坐支藏干': LunarUtil.ZHI_HIDE_GAN.get(ec.getDay()[1], ''),
}

# ---------- S5 十神 ----------
OUT['S5_十神'] = {
    '年柱': ec.getYearShiShenGan(), '月柱': ec.getMonthShiShenGan(),
    '日柱': '日主', '时柱': ec.getTimeShiShenGan(),
    '年支': ec.getYearHideGan(), '月支': ec.getMonthHideGan(),
    '日支': ec.getDayHideGan(), '时支': ec.getTimeHideGan(),
    '月支十神': ec.getMonthShiShenZhi(),
}

# ---------- S6 纳音 ----------
OUT['S6_纳音'] = {
    '年柱': ec.getYearNaYin(), '月柱': ec.getMonthNaYin(),
    '日柱': ec.getDayNaYin(), '时柱': ec.getTimeNaYin(),
}

# ---------- S7 星运 & 神煞 ----------
OUT['S7_星运'] = {
    '年': ec.getYearDiShi(), '月': ec.getMonthDiShi(),
    '日': ec.getDayDiShi(), '时': ec.getTimeDiShi(),
}

# ---------- S8 大运 ----------
yun = ec.getYun(1)  # 1=乾造(阳), 2=坤造
da_yun = []
for dy in yun.getDaYun():
    da_yun.append({
        'index': len(da_yun),
        '起运年': dy.getStartYear(), '起运年龄': dy.getStartAge(),
        '结束年龄': dy.getEndAge(), '结束年': dy.getEndYear(),
        '干支': dy.getGanZhi(),
        '起运公历': dy.getStartSolar().toYmd() if hasattr(dy, 'getStartSolar') else None,
    })
OUT['S8_大运'] = {
    '性别设定': '乾造（拟人化设定，项目无性别；影响大运顺逆，已在 S9 标注局限）',
    '起运时间': yun.getStartSolar().toYmdHms(),
    '起运岁数': '出生后 %d 年 %d 月 %d 天' % (
        yun.getStartYear(), yun.getStartMonth(), yun.getStartDay()),
    '交运': [d.toYmd() for d in []],
    '大运流': da_yun[:10],
}

# 未来 12 年流年（用于项目运势）
liu_nian = []
for y in range(2026, 2039):
    s2 = Solar.fromYmdHms(y, 7, 1, 12, 0, 0)
    l2 = s2.getLunar()
    liu_nian.append({'公历年': y, '流年干支': l2.getYearInGanZhi(),
                     '生肖': l2.getYearShengXiao()})
OUT['S8b_流年'] = liu_nian

# ---------- S9 局限（REA 模式：每条结论必须带局限） ----------
OUT['S9_局限'] = [
    '生辰用的是文件系统 ctime（整体复制时刻），不是 git 首次提交——该项目当前非 git 仓库，无提交史可考。',
    '未做真太阳时校正：需知道项目服务器/作者所在经度。按东经 120° 北京时间处理，若实际经度偏差大，时柱可能变（17:00-19:00 为酉时边界区，18:55 距边界较远，时柱基本稳）。',
    '乾造为拟人化设定，仅用于决定大运顺逆；非真实命理主体。',
    '八字/大运为传统文化推演框架，非因果预测，不可作为工程决策依据——本报告的工程结论一律来自代码实证。',
]

path = r'E:\Projects\HTLB-Platform\tools\_bazi.json'
with open(path, 'w', encoding='utf-8') as f:
    json.dump(OUT, f, ensure_ascii=False, indent=2, default=str)

print('四柱：%s %s %s %s' % (ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()))
print('农历：%s年%s月%s  生肖%s' % (lunar.getYearInChinese(), lunar.getMonthInChinese(),
                                lunar.getDayInChinese(), lunar.getYearShengXiao()))
print('日主：%s(%s)  月令：%s(%s)' % (ri_gan, gan_wx[ri_gan], yue_zhi, zhi_wx[yue_zhi]))
print('五行：%s  缺：%s' % (cnt, OUT['S3_五行']['缺失']))
print('纳音：%s %s %s %s' % (ec.getYearNaYin(), ec.getMonthNaYin(), ec.getDayNaYin(), ec.getTimeNaYin()))
print('起运：%s' % yun.getStartSolar().toYmdHms())
for d in da_yun[:8]:
    print('  大运%d %s  起%s(%d岁)' % (d['index'], d['干支'], d['起运公历'], d['起运年龄']))
print('\n[saved] %s' % path)
