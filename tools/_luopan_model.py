# -*- coding: utf-8 -*-
"""
罗盘模型提取：从 E:\\Projects\\xuanxueapp（MartingKing/奇门排盘·风水罗盘）源码
逆向出「奇门罗盘」的完整结构模型，输出 JSON 供可视化使用。

数据来源（均已实读源码）：
  MainActivity.java : gongweishu/gongweishu2 九宫数、阴阳遁/局数、值符值使、空亡马星
  XuanxueUtil.java  : 八门/九星/长生表/宫位五行/八门生克/九星生克、时辰划分、干支
  Jieqi.java        : 节气天文引擎（VSOP87+月球+儒略日+章动+光行差+岁差）
  Lunar.java        : 农历表 1900-2050
"""
import json, os

OUT = r"E:\Projects\HTLB-Platform\datasets\normalized\luopan_model.json"

# ---- 1. 九宫空间底盘（洛书三阶幻方，上南下北古制）----
# grid 顺序 = RecyclerView 3列 GridLayoutManager 的行主序，位置 0..8
# 巽 离 坤 / 震 中 兑 / 艮 坎 乾
PALACES = ["巽", "离", "坤", "震", "中", "兑", "艮", "坎", "乾"]
GONGWEI   = [4, 9, 2, 3, 5, 7, 8, 1, 6]   # 洛书数（MainActivity.gongweishu）
GONGWEI2  = [4, 9, 2, 7, 6, 1, 8, 3, 5]   # 排天盘干时用的宫位序（gongweishu2）
WUXING    = ["木", "火", "土", "木", "土", "金", "土", "水", "金"]  # XuanxueUtil.gwWx
DIZHI     = ["辰巳", "午", "未申", "卯", "", "酉", "丑寅", "子", "亥戌"]  # 地支落宫
BAGUA     = ["巽", "离", "坤", "震", "中", "兑", "艮", "坎", "乾"]
DIRECTION = ["东南", "南", "西南", "东", "中", "西", "东北", "北", "西北"]

# 幻方校验
rows = [GONGWEI[0:3], GONGWEI[3:6], GONGWEI[6:9]]
magic = {
    "rows": [sum(r) for r in rows],
    "cols": [sum(rows[i][j] for i in range(3)) for j in range(3)],
    "diag": [rows[0][0] + rows[1][1] + rows[2][2], rows[0][2] + rows[1][1] + rows[2][0]],
}

# ---- 2. 八门 / 九星 / 八神（转盘奇门，起于坎宫）----
BAMEN = ["休门", "生门", "伤门", "杜门", "景门", "死门", "惊门", "开门"]      # 坎→乾 方向
JIUXING = ["天蓬", "天任", "天冲", "天辅", "天英", "天芮", "天柱", "天心", "天禽"]  # 坎起
BASHEN = ["值符", "腾蛇", "太阴", "六合", "白虎", "玄武", "九地", "九天"]
SANQI_LIUYI = ["戊", "己", "庚", "辛", "壬", "癸", "丁", "丙", "乙"]  # 三奇六仪（甲隐于六甲）

# ---- 3. 时辰（十二地支，XuanxueUtil.getShichen）----
SHICHEN = [("子", 23, 1), ("丑", 1, 3), ("寅", 3, 5), ("卯", 5, 7), ("辰", 7, 9),
           ("巳", 9, 11), ("午", 11, 13), ("未", 13, 15), ("申", 15, 17), ("酉", 17, 19),
           ("戌", 19, 21), ("亥", 21, 23)]

# ---- 4. 十二长生（XuanxueUtil.zhangsheng 表，10干×12态）----
ZHANGSHENG_STATES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死",
                     "墓", "绝", "胎", "养"]
GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
# 源码表中：每 12 个一组（阳干顺行），阴极干反向。直接按源码顺序重建（10×12）
ZS_RAW = [
    "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养", "长生",
    "病", "衰", "帝旺", "临官", "冠带", "沐浴", "长生", "养", "胎", "绝", "墓", "死",
    "胎", "养", "长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝",
    "绝", "墓", "死", "病", "衰", "帝旺", "临官", "冠带", "沐浴", "长生", "养", "胎",
    "胎", "养", "长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝",
    "绝", "墓", "死", "病", "衰", "帝旺", "临官", "冠带", "沐浴", "长生", "养", "胎",
    "死", "墓", "绝", "胎", "养", "长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病",
    "长生", "养", "胎", "绝", "墓", "死", "病", "衰", "帝旺", "临官", "冠带", "沐浴",
    "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养", "长生", "沐浴", "冠带", "临官",
    "临官", "冠带", "沐浴", "长生", "养", "胎", "绝", "墓", "死", "病", "衰", "帝旺",
]
# 表中索引 = 天干序(10) × 地支序(12)，即 datas.add(s + value) 的遍历序
zhangsheng = {}
for gi, g in enumerate(GAN):
    row = {}
    for zi, z in enumerate(["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]):
        row[z] = ZS_RAW[gi * 12 + zi]
    zhangsheng[g] = row

# ---- 5. 八门生克表（五行×八门 → 休死旺相囚）----
SIJI = ["木", "火", "金", "水", "土"]
BMSK_RAW = ["休", "死", "旺", "旺", "相", "死", "囚", "囚",
            "囚", "相", "休", "休", "旺", "相", "死", "死",
            "相", "休", "死", "死", "囚", "休", "旺", "旺",
            "旺", "囚", "相", "相", "死", "囚", "休", "休",
            "死", "旺", "囚", "囚", "休", "旺", "相", "相"]
bamen_shengke = {}
for wi, w in enumerate(SIJI):
    bamen_shengke[w] = {BAMEN[mi]: BMSK_RAW[wi * 8 + mi] for mi in range(8)}

# ---- 6. 九星生克表（宫位五行×九星 → 废旺囚休相）----
WUXING5 = ["金", "木", "水", "火", "土"]
JXSK_RAW = ["废", "旺", "囚", "囚", "休", "旺", "相", "相", "旺",
            "旺", "囚", "相", "相", "废", "囚", "休", "休", "囚",
            "相", "休", "废", "废", "囚", "休", "旺", "旺", "休",
            "休", "废", "旺", "旺", "相", "废", "囚", "囚", "废",
            "囚", "相", "休", "休", "旺", "相", "废", "废", "相"]
jiuxing_shengke = {}
for wi, w in enumerate(WUXING5):
    jiuxing_shengke[w] = {JIUXING[xi]: JXSK_RAW[wi * 9 + xi] for xi in range(9)}

# ---- 7. 节气引擎参数（Jieqi.java）----
JIEQI_ENGINE = {
    "sun_earth": "VSOP87 截断级数（E10/E11/E12/E13/E14/E15 黄经周期项 + E20/E21 黄纬 + E30..E33 距离）",
    "moon": "ELP-2000 简化月球理论（M10/M11/M12 黄经 + M20/M21 黄纬 + M30/M31 距离）",
    "precession": "黄道岁差多项式（preceB 8 项系数）",
    "nutation": "章动（nutB，含 171996/-1742/92025/89 主项）",
    "aberration": "周年光行差（GXC_k = 20.49552 角秒）",
    "obliquity": "黄赤交角（84381.448 角秒 起算）",
    "julian_day": "J2000 = 2451545，公历↔儒略日互换",
    "solve": "截弦法求根（jiaoCal），节气=太阳视黄经达 15° 整数倍时刻",
    "jieqi_24": ["春分", "清明", "谷雨", "立夏", "小满", "芒种", "夏至", "小暑",
                 "大暑", "立秋", "处暑", "白露", "秋分", "寒露", "霜降", "立冬",
                 "小雪", "大雪", "冬至", "小寒", "大寒", "立春", "雨水", "惊蛰"],
    "lunar_table": "lunar_info 150 项位压缩表（1900-2050），闰月/大小月/中气定朔",
}

# ---- 8. 罗盘分层模型（可视化骨架）----
layers = [
    {"name": "天盘（九星）", "count": 9, "items": JIUXING, "note": "值符随时干转，天蓬起于坎"},
    {"name": "八门（人盘）", "count": 8, "items": BAMEN, "note": "休门起于坎，值使门随时旬"},
    {"name": "八神（神盘）", "count": 8, "items": BASHEN, "note": "值符起于旬首宫，阳遁顺行阴遁逆行"},
    {"name": "地盘（三奇六仪）", "count": 9, "items": SANQI_LIUYI, "note": "戊己庚辛壬癸丁丙乙，局数定布法"},
    {"name": "宫位（洛书底盘）", "count": 9, "items": [f"{p}{GONGWEI[i]}" for i, p in enumerate(PALACES)],
     "note": "九宫飞泊：1坎2坤3震4巽5中6乾7兑8艮9离"},
]

model = {
    "source_repo": "https://github.com/MartingKing/xuanxueapp.git",
    "local_path": r"E:\Projects\xuanxueapp",
    "app_title": "奇门排盘 / 风水罗盘",
    "upstream_refs": {
        "qimen": "https://github.com/MartingKing/AAAI",
        "bazi": "https://github.com/MartingKing/DhdReactNativeCalendar",
    },
    "framework": "Android · RecyclerView 3列网格 + GridLayoutManager（罗盘=九宫矩阵）",
    "spatial_core": {
        "palaces": PALACES,
        "bagua": BAGUA,
        "directions": DIRECTION,
        "luoshu_numbers": GONGWEI,
        "luoshu_numbers_tianpan": GONGWEI2,
        "palace_wuxing": WUXING,
        "palace_dizhi": DIZHI,
        "magic_square_check": magic,
        "magic_constant": 15,
    },
    "symbol_layers": layers,
    "bamen": BAMEN, "jiuxing": JIUXING, "bashen": BASHEN,
    "sanqi_liuyi": SANQI_LIUYI,
    "shichen": [{"zhi": z, "from": a, "to": b} for z, a, b in SHICHEN],
    "zhangsheng_12": ZHANGSHENG_STATES,
    "zhangsheng_table": zhangsheng,
    "bamen_shengke": bamen_shengke,
    "jiuxing_shengke": jiuxing_shengke,
    "dun": {"yang": "冬至后阳遁（顺布九宫）", "yin": "夏至后阴遁（逆布九宫）",
            "ju_count": 9, "dunjie": 18},
    "jieqi_engine": JIEQI_ENGINE,
    "derived_params": {
        "state_space": "18遁局 × 60时柱 = 1080",
        "compression_chain": "4320(360日×12时) → 1080 → 72(24节气×3元) → 18(阴阳遁×9局)",
        "symbols_per_pan": 52,
    },
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(model, f, ensure_ascii=False, indent=2)

print("[OK] 模型已写出:", OUT)
print(f"  文件大小: {os.path.getsize(OUT)} bytes")
print()
print("=== 洛书幻方校验 ===")
print("  行和:", magic["rows"], " 列和:", magic["cols"], " 对角:", magic["diag"])
assert all(v == 15 for v in magic["rows"] + magic["cols"] + magic["diag"]), "幻方校验失败"
print("  ✅ 魔数恒为 15")
print()
print("=== 罗盘分层 ===")
for L in layers:
    print(f"  {L['name']:<12} ×{L['count']}  {' '.join(L['items'])}")
print()
print("=== 长生表抽查（甲/乙）===")
for g in ["甲", "乙"]:
    print(f"  {g}: " + " ".join(f"{z}{zhangsheng[g][z]}" for z in ["子", "丑", "寅", "卯"]))
print()
print("=== 八门生克抽查（木/火 季）===")
for w in ["木", "火"]:
    print(f"  {w}: " + " ".join(f"{m}={bamen_shengke[w][m]}" for m in BAMEN))
