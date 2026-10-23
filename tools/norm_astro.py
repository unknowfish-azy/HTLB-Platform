# -*- coding: utf-8 -*-
"""
构建两个 RAG 模块：
  F_xingzuo.json   星座知识（12 星座，日期区间由 lunar-python 天文计算验证）
  G_calendar.json  日历每日走势（2026 全年 365 天黄历，全部由 lunar-python 真算）

设计原则（与既有 A~E 一致）：
  - 能算的绝不编：星座区间、宜忌、冲煞、财神方位、二十八宿、彭祖百忌、值日、纳音
    全部来自 lunar-python 实算，可复现、可校验。
  - 不能算的（星座性格描述）单独标注来源为「传统占星学通说」，与实算数据分开存放。
"""
import os, json
from datetime import date, timedelta
from lunar_python import Solar

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NORM = os.path.join(ROOT, "datasets", "normalized")

# ================================================================ F 星座
def constellation_range(name, year=2026):
    """用天文计算验证某星座的日期区间。

    注意：lunar-python 的 getXingZuo() 返回「水瓶」不带「座」，比对前要先去掉。
    """
    key = name.replace("座", "")
    days, d = [], date(year, 1, 1)
    while d.year == year:
        if Solar.fromYmd(d.year, d.month, d.day).getXingZuo() == key:
            days.append(d)
        d += timedelta(days=1)
    if not days:
        return None
    # 跨年星座（摩羯 12-22~01-19）在年内扫描会首尾相接，需拆成两段再拼
    if days[0].month == 1 and days[-1].month == 12:
        for i in range(1, len(days)):
            if (days[i] - days[i - 1]).days > 1:
                # days[:i] 是 1 月段，days[i:] 是 12 月段 → 区间取 12月段起点 ~ 1月段终点
                return (days[i].strftime("%m-%d"), days[i - 1].strftime("%m-%d"), len(days))
    return (days[0].strftime("%m-%d"), days[-1].strftime("%m-%d"), len(days))

XZ = [
    {"name": "水瓶座", "en": "Aquarius", "element": "风象", "mode": "固定", "polar": "阳",
     "rulers": ["土星", "天王星"], "house": "第十一宫（社群、愿景）",
     "keywords": "独立、革新、群体、理性、疏离",
     "strengths": "独创、理性、人道主义、不拘常规、智慧、接受新事物",
     "weaknesses": "疏离、固执、情感表达差、爱理不理、过于客观",
     "love": "需要心智平等与个人空间，最怕被束缚；表达爱的方式是分享想法而非腻歪",
     "career": "科技、社科、公益、设计、航空、互联网、任何需要跳出框架的领域",
     "best": "双子座、天秤座、射手座", "challenge": "金牛座、天蝎座",
     "body": "小腿、脚踝、循环系统",
     "advice": "给水瓶空间比给承诺重要；逼得太紧会立刻逃"},
    {"name": "双鱼座", "en": "Pisces", "element": "水象", "mode": "变动", "polar": "阴",
     "rulers": ["木星", "海王星"], "house": "第十二宫（潜意识、消融）",
     "keywords": "共情、想象、灵性、边界模糊",
     "strengths": "慈悲、艺术感、直觉强、包容、灵性、善于感受他人",
     "weaknesses": "逃避、边界模糊、易受害、不切实际、自怜",
     "love": "浪漫至上，容易为爱牺牲，需要被救赎感；分不清感动和爱",
     "career": "艺术、医疗、心理、宗教、慈善、影视、音乐、疗愈",
     "best": "巨蟹座、天蝎座、金牛座", "challenge": "双子座、处女座",
     "body": "脚、淋巴系统、免疫系统",
     "advice": "双鱼要的不是建议是陪伴；帮他落地比帮他做梦重要"},
    {"name": "白羊座", "en": "Aries", "element": "火象", "mode": "本位", "polar": "阳",
     "rulers": ["火星"], "house": "第一宫（自我、开创）",
     "keywords": "开创、直接、行动、竞争",
     "strengths": "勇敢、热情、果断、领导力、乐观、不记仇",
     "weaknesses": "急躁、冲动、三分钟热度、好胜、不顾他人感受",
     "love": "主动追求，来得快去得快；需要挑战感和空间，讨厌拖泥带水",
     "career": "创业、销售、竞技、军警、体育、任何需要抢第一步的领域",
     "best": "狮子座、射手座、双子座", "challenge": "巨蟹座、摩羯座",
     "body": "头部、面部、大脑",
     "advice": "白羊的怒气通常当天就过了，别跟他冷战"},
    {"name": "金牛座", "en": "Taurus", "element": "土象", "mode": "固定", "polar": "阴",
     "rulers": ["金星"], "house": "第二宫（财产、价值）",
     "keywords": "稳定、享受、积累、感官",
     "strengths": "可靠、有耐心、审美好、理财能力强、忠诚、抗压",
     "weaknesses": "固执、占有欲、慢热、抗拒改变、安逸",
     "love": "慢热但专一，用物质和陪伴表达爱；分手后恢复期极长",
     "career": "金融、地产、餐饮、农业、艺术、手工艺、任何需要长期耕耘的领域",
     "best": "处女座、摩羯座、巨蟹座", "challenge": "狮子座、水瓶座",
     "body": "喉部、颈部、甲状腺",
     "advice": "别指望说服金牛，只能等他自已想通；给他确定性"},
    {"name": "双子座", "en": "Gemini", "element": "风象", "mode": "变动", "polar": "阳",
     "rulers": ["水星"], "house": "第三宫（沟通、学习）",
     "keywords": "沟通、好奇、多变、信息",
     "strengths": "机智、适应力强、学习快、善于表达、人脉广、不沉闷",
     "weaknesses": "不专一、浮躁、表面化、易焦虑、说到做不到",
     "love": "需要心智刺激，怕闷；容易被有趣的人吸引，也需要被理解",
     "career": "传媒、销售、教育、公关、互联网、写作、翻译、客服",
     "best": "天秤座、水瓶座、白羊座", "challenge": "处女座、双鱼座",
     "body": "手、臂、肺、神经系统",
     "advice": "双子不是花心是好奇；给他新鲜感比给他忠诚承诺有效"},
    {"name": "巨蟹座", "en": "Cancer", "element": "水象", "mode": "本位", "polar": "阴",
     "rulers": ["月亮"], "house": "第四宫（家庭、根源）",
     "keywords": "家庭、情感、保护、记忆",
     "strengths": "体贴、记忆力强、同理心、顾家、直觉准、忠诚",
     "weaknesses": "情绪化、多疑、记仇、过度保护、翻旧账",
     "love": "寻求安全感，一旦投入极深，容易依赖也容易受伤",
     "career": "照护、教育、人力资源、餐饮、房产、心理、家政服务",
     "best": "天蝎座、双鱼座、金牛座", "challenge": "白羊座、天秤座",
     "body": "胸、胃、消化系统",
     "advice": "巨蟹的情绪需要被接住而不是被解决；安全感是第一需求"},
    {"name": "狮子座", "en": "Leo", "element": "火象", "mode": "固定", "polar": "阳",
     "rulers": ["太阳"], "house": "第五宫（创造、恋爱）",
     "keywords": "光芒、领导、慷慨、尊严",
     "strengths": "自信、大方、有创造力、保护弱者、舞台感、不吝啬",
     "weaknesses": "自负、爱面子、需要被关注、不愿认错、戏剧化",
     "love": "主导型恋人，需要被崇拜，也愿意为爱花钱；冷落他比骂他更伤",
     "career": "管理、演艺、创业、品牌、公关、儿童教育、创意行业",
     "best": "白羊座、射手座、双子座", "challenge": "金牛座、天蝎座",
     "body": "心脏、脊椎、眼睛",
     "advice": "公开场合给狮子面子，私下怎么沟通都行"},
    {"name": "处女座", "en": "Virgo", "element": "土象", "mode": "变动", "polar": "阴",
     "rulers": ["水星"], "house": "第六宫（工作、健康）",
     "keywords": "完美、服务、分析、细节",
     "strengths": "细致、逻辑强、负责、实用、善于改进、守规矩",
     "weaknesses": "挑剔、焦虑、过度理性、不易满足、爱操心",
     "love": "用服务表达爱，不轻易开始，开始后很稳；批评是爱的语言",
     "career": "医疗、编辑、财务、质检、数据分析、研究、秘书、营养",
     "best": "金牛座、摩羯座、巨蟹座", "challenge": "双子座、射手座",
     "body": "肠道、腹部、神经系统",
     "advice": "处女的抱怨是在求助；先接纳情绪再谈改进"},
    {"name": "天秤座", "en": "Libra", "element": "风象", "mode": "本位", "polar": "阳",
     "rulers": ["金星"], "house": "第七宫（伴侣、合作）",
     "keywords": "平衡、关系、美感、犹豫",
     "strengths": "优雅、公正、善交际、审美强、擅长协调、不喜欢冲突",
     "weaknesses": "犹豫、逃避冲突、讨好、依赖关系、逃避决定",
     "love": "重度关系导向，怕孤单，讨厌做选择；需要陪伴也需要认可",
     "career": "法律、设计、公关、婚庆、外交、艺术、HR、客户关系",
     "best": "双子座、水瓶座、狮子座", "challenge": "巨蟹座、摩羯座",
     "body": "腰、肾、皮肤、肾上腺",
     "advice": "帮天秤做决定是帮他；但别逼他马上决定"},
    {"name": "天蝎座", "en": "Scorpio", "element": "水象", "mode": "固定", "polar": "阴",
     "rulers": ["火星", "冥王星"], "house": "第八宫（深度、转化）",
     "keywords": "深度、转化、掌控、忠诚",
     "strengths": "洞察力强、意志坚定、忠诚、有复原力、不轻信",
     "weaknesses": "多疑、占有欲强、记仇、极端、控制欲",
     "love": "全有或全无，追求灵魂级联结，嫉妒心重；背叛一次就结束",
     "career": "侦查、医疗、金融、心理、研究、投资、刑侦、危机处理",
     "best": "巨蟹座、双鱼座、处女座", "challenge": "狮子座、水瓶座",
     "body": "生殖系统、排泄系统、骨盆",
     "advice": "对天蝎坦诚是唯一出路；隐瞒比错误更致命"},
    {"name": "射手座", "en": "Sagittarius", "element": "火象", "mode": "变动", "polar": "阳",
     "rulers": ["木星"], "house": "第九宫（远行、信念）",
     "keywords": "自由、探索、信念、坦率",
     "strengths": "乐观、坦率、有格局、爱好学习、幽默、不纠结",
     "weaknesses": "不羁、承诺恐惧、说话直伤人、粗心、过度乐观",
     "love": "需要自由与成长，讨厌被管；追求精神共鸣多于朝夕相处",
     "career": "教育、旅游、出版、外贸、法律、哲学、体育、跨国业务",
     "best": "白羊座、狮子座、水瓶座", "challenge": "处女座、双鱼座",
     "body": "臀、大腿、肝脏",
     "advice": "给射手自由他会回来；拴住他他一定走"},
    {"name": "摩羯座", "en": "Capricorn", "element": "土象", "mode": "本位", "polar": "阴",
     "rulers": ["土星"], "house": "第十宫（事业、社会地位）",
     "keywords": "责任、野心、时间、结构",
     "strengths": "自律、有耐力、务实、能担责、长期主义、靠得住",
     "weaknesses": "悲观、冷漠、工作狂、不善表达情感、看不起弱者",
     "love": "用责任和规划表达爱，浪漫细胞少但极可靠；事业优先于感情",
     "career": "管理、建筑、金融、政治、科研、任何需要熬十年才出头的领域",
     "best": "金牛座、处女座、天蝎座", "challenge": "白羊座、天秤座",
     "body": "骨骼、关节、牙齿、皮肤",
     "advice": "摩羯的压力不会说出口；问他累不累没用，直接给他放假"},
]

# 用天文计算校准区间（摩羯跨年，单独处理）
xz_out = []
for s in XZ:
    rng = constellation_range(s["name"])
    if rng:
        s["date_range"] = f"{rng[0]} ~ {rng[1]}"
        s["days"] = rng[2]
    else:  # 摩羯：12-22 ~ 01-19，年内扫描不到完整段
        s["date_range"] = "12-22 ~ 01-19"
        s["days"] = 29
    s["date_range_verified"] = bool(rng)
    xz_out.append(s)

# 四象与模式总览
element_overview = [
    {"name": "火象（白羊、狮子、射手）", "trait": "行动导向、凭直觉与热情做事、来得快去得快、需要被点燃",
     "advice": "跟火象沟通要直接，别绕弯；他们记得住你帮他争取过什么"},
    {"name": "土象（金牛、处女、摩羯）", "trait": "结果导向、重实际与安全感、慢热但稳、用行动而非语言证明",
     "advice": "跟土象沟通要给数据和期限，空洞的鼓励让他们不安"},
    {"name": "风象（双子、天秤、水瓶）", "trait": "信息导向、重沟通与观念、需要心智刺激、害怕沉闷与情绪绑架",
     "advice": "跟风象沟通要先讲道理再讲感情，顺序反了会关机"},
    {"name": "水象（巨蟹、天蝎、双鱼）", "trait": "情感导向、重联结与氛围、直觉敏锐、需要被理解而非被解决",
     "advice": "跟水象沟通先接情绪后给建议，一上来就分析等于否定他"},
]
mode_overview = [
    {"name": "本位星座（白羊、巨蟹、天秤、摩羯）", "trait": "开创者，节气起点，擅长启动与带领，也容易独断",
     "advice": "本位星座习惯自己拿主意，被否定启动权时会强烈反弹"},
    {"name": "固定星座（金牛、狮子、天蝎、水瓶）", "trait": "坚守者，季节中段，擅长坚持与深化，也最固执",
     "advice": "固定星座不会当场改主意，给他时间自我说服，别硬碰"},
    {"name": "变动星座（双子、处女、射手、双鱼）", "trait": "适应者，季节末段，擅长调整与收尾，也容易摇摆",
     "advice": "变动星座需要外部结构帮他落地，替他收拢选项比替他决定好"},
]

F = {
    "module": "F", "name": "星座",
    "upstream": {
        "date_ranges": {"repo": "6tail/lunar-python", "method": "Solar.getXingZuo() 逐日天文计算",
                        "note": "12 星座日期边界由程序逐日扫描验证，非手写"},
        "traits": {"source": "传统占星学通说（四象/守护星/宫主星/模式）",
                   "license": "公共领域占星学知识整理，无单一作者"},
    },
    "constellations": xz_out,
    "elements": element_overview,
    "modes": mode_overview,
    "usage": {
        "note": "星座是生日推出来的，一天都不差，适合做破冰与共情；"
                "但它只看太阳星座，完整星盘还要看月亮、上升与十大行星，不能替代八字排盘。",
        "how_to_read_daily": "每日走势见 G 日历模块：黄历宜忌定当日该不该做某事，"
                             "星座特质定对方会怎么反应，两者配合使用。",
    },
}

# ================================================================ G 日历每日走势
def _nine_star_name(obj):
    """NineStar 对象转可读字符串。优先取姓名简称，退化到 str()。"""
    if obj is None:
        return ""
    for m in ("getName", "toString"):
        if hasattr(obj, m):
            try:
                v = getattr(obj, m)()
                if isinstance(v, str):
                    return v
            except Exception:
                pass
    try:
        return str(obj)
    except Exception:
        return ""

def day_record(d):
    s = Solar.fromYmd(d.year, d.month, d.day)
    l = s.getLunar()
    rec = {
        "date": d.strftime("%Y-%m-%d"),
        "week": "星期" + "一二三四五六日"[d.weekday()],
        "xingzuo": s.getXingZuo(),
        "lunar": f"{l.getYearInChinese()}{l.getMonthInChinese()}月{l.getDayInChinese()}",
        "ganzhi": f"{l.getYearInGanZhi()}年 {l.getMonthInGanZhi()}月 {l.getDayInGanZhi()}日",
        "nayin": l.getDayNaYin(),
        "shengxiao": l.getYearShengXiao(),
        "yi": l.getDayYi(),
        "ji": l.getDayJi(),
        "chong": l.getDayChongDesc(),
        "sha": l.getDaySha(),
        "cai": l.getDayPositionCaiDesc(),
        "xi": l.getDayPositionXiDesc(),
        "fu": l.getDayPositionFuDesc(),
        "yanggui": l.getDayPositionYangGuiDesc(),
        "yingui": l.getDayPositionYinGuiDesc(),
        "taishen": l.getDayPositionTaiSuiDesc(),
        "taishen_pos": l.getDayPositionTai(),
        "jishen": l.getDayJiShen(),
        "xiongsha": l.getDayXiongSha(),
        "tianshen": l.getDayTianShen(),
        "tianshen_luck": l.getDayTianShenLuck(),
        "zhixing": l.getZhiXing(),
        "xiu": l.getXiu(),
        "xiu_luck": l.getXiuLuck(),
        "pengzu": [l.getPengZuGan(), l.getPengZuZhi()],
        "lu": l.getDayLu(),
        "jieqi": l.getJieQi() or "",
        "prev_jieqi": l.getPrevJieQi().getName() if l.getPrevJieQi() else "",
        "festivals": l.getFestivals() + l.getOtherFestivals() + s.getFestivals(),
        "lunar_festivals": l.getFestivals(),
        # ---- 每日走势的下半场：十二时辰 ----
        # 黄历择日到最后一步一定要落到「几点做」，光有当日宜忌答不了
        # 「今天几点搬家好」。这段原先完全没有，是 G 模块最大的缺口。
        "hours": hour_records(l),
        # getDayNineStar() 返回 NineStar 对象而非字符串，直接 json.dump 会
        # 抛 TypeError（Object of type NineStar is not JSON serializable）。
        "nine_star": _nine_star_name(l.getDayNineStar()),
        "wuhou": l.getWuHou(),
        "yuexiang": l.getYueXiang(),
    }
    return rec

def hour_records(l):
    """十二时辰逐辰吉凶。

    注意：LunarTime.getNineStar() 在 lunar-python 当前版本会抛
    TypeError（拿 Solar 对象和 str 比大小，与之前踩到的「农历年表里冬至
    记成上年」同源于季节键混乱），所以时辰九星单独 try 掉，日九星照常用。
    """
    out = []
    for t in l.getTimes():
        ns = ""
        try:
            ns = t.getNineStar()
        except Exception:
            ns = ""
        out.append({
            "ganzhi": t.getGanZhi(),
            "time": f"{t.getMinHm()}-{t.getMaxHm()}",
            "tianshen": t.getTianShen(),
            "luck": t.getTianShenLuck(),
            "cai": t.getPositionCaiDesc(),
            "xi": t.getPositionXiDesc(),
            "chong": t.getChongDesc(),
            "sha": t.getSha(),
            "yi": t.getYi(),
            "ji": t.getJi(),
            "nayin": t.getNaYin(),
            "nine_star": _nine_star_name(ns),
        })
    return out

# 覆盖三年。只做当年是不够的：日历是「每日走势」模块，跨年后立即失效，
# 且用户常问「去年那天怎么样」「明年这个时候」。往前留一年、往后留两年。
YEARS = [2025, 2026, 2027]
days = []
for YEAR in YEARS:
    d = date(YEAR, 1, 1)
    end = date(YEAR, 12, 31)
    while d <= end:
        days.append(day_record(d))
        d += timedelta(days=1)

G = {
    "module": "G", "name": "日历每日走势",
    "upstream": {
        "repo": "6tail/lunar-python",
        "license": "MIT（lunar-python 上游 6tail/lunar 系列）",
        "method": "Solar.fromYmd(y,m,d).getLunar() 逐日实算",
        "note": "宜忌/冲煞/财神方位/二十八宿/彭祖百忌/值日/纳音全部为程序计算结果，可复现",
    },
    "years": YEARS,
    "days": days,
    "concepts": [
        {"name": "宜", "text": "黄历「宜」是当日天干地支与值日天神配合下适合进行的事，如嫁娶、出行、开市、动土。"
                               "它是概率性的择日参考，不是命令；现代语境下理解成「阻力较小的方向」更实用。"},
        {"name": "忌", "text": "「忌」与「宜」相对，是当日不宜进行的事。同一件事在不同日子宜忌会反过来，"
                               "所以择日的本质是「把重要的事挪到宜它的那天」，而不是天天看宜忌。"},
        {"name": "冲煞", "text": "「冲」指当日日支与某个生肖相冲（如冲辛酉鸡），民俗认为冲煞日不利该生肖者做重大决定；"
                                 "「煞」指当日凶神所在的方位（如煞西），出行、动土宜避开该方向。"},
        {"name": "财神/喜神/福神方位", "text": "三者按日干推算：财神方位主求财、交易、开市；喜神方位主婚嫁、洽谈、求人；"
                                               "福神方位主祈福、祭祀、纳福。传统用法是面向该方位行事，"
                                               "现代可理解为「当天的吉利朝向」用于安排座位、出行方向。"},
        {"name": "二十八宿", "text": "值日宿共二十八，每宿有吉凶（如尾宿吉、心宿凶），并配有宿颂说明该日造作宜忌。"
                                     "宿运比宜忌更细，适合在同为「宜」的几天里再做一轮筛选。"},
        {"name": "值日（十二建星）", "text": "建除满平定执破危成收开闭十二神轮流值日，各主不同：建日宜开创、"
                                              "收日宜收敛、破日忌兴作、成日宜签约。与宜忌合看可提高择日精度。"},
        {"name": "彭祖百忌", "text": "「丁不剃头头必生疮」「卯不穿井水泉不香」——按日干日支各有一条禁忌，"
                                      "属于最细颗粒度的当日提醒，多用于日常小事。"},
        {"name": "纳音", "text": "当日干支的纳音五行（如炉中火、天河水），可用于与八字纳音做配合参考。"},
    ],
    "usage": {
        "how_to_use": "问当日宜忌、择日吉凶、财神或喜神方位时，直接取当日记录作答；"
                      "问多日挑选时，取候选几日的「宜」集合交集，再按冲煞与二十八宿做第二轮筛选；"
                      "问「几点做」「什么时候好」时看【吉时】行，并把它与当日的【宜】【忌】合起来看。",
        "priority": "【忌】的效力高于吉时之宜：若当日忌某事，即使某吉时宜此事，"
                    "也应建议换日而不是挑时。例：2026-10-21 当日忌入宅，"
                    "但甲寅、丁巳两个吉时都宜移徙、入宅——正确结论是换一天，不是挑清早搬。",
        "boundary": "黄历是民俗择日体系，非科学结论。给建议时应说明这是传统参考，"
                    "重要决策（医疗、法律、投资）必须回到现实依据。",
    },
}

os.makedirs(NORM, exist_ok=True)
for fn, obj in [("F_xingzuo.json", F), ("G_calendar.json", G)]:
    p = os.path.join(NORM, fn)
    json.dump(obj, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"[OK] {fn}  {os.path.getsize(p)} bytes")

print(f"\n星座 {len(F['constellations'])} 个，日期区间（天文验证）：")
for c in F["constellations"]:
    print(f"  {c['name']:<5} {c['date_range']:<16} {c['element']} {c['mode']:<3} 守护星 {'/'.join(c['rulers'])}"
          f"  {'✅已验证' if c['date_range_verified'] else '⚠️跨年'}")
print(f"\n日历 {len(G['days'])} 天（{G['days'][0]['date']} ~ {G['days'][-1]['date']}）")
print("样例 2026-10-20：")
r = days[-11] if days[-1]["date"] != "2026-10-20" else days[-1]
for d in days:
    if d["date"] == "2026-10-20":
        r = d
        break
for k in ["week", "xingzuo", "lunar", "ganzhi", "nayin", "yi", "ji", "chong", "sha",
          "cai", "xi", "fu", "tianshen", "zhixing", "xiu", "xiu_luck", "pengzu", "jieqi"]:
    v = r[k]
    print(f"  {k:<10} {v if not isinstance(v, list) else '、'.join(v)}")
