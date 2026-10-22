# -*- coding: utf-8 -*-
"""
HTLB RAG 检索接口
================
关键词通道（FTS5 + 中文 bigram + BM25）。零第三方依赖，可被智能体直接 import。

命令行:
    python tools/rag_search.py "查询词" [-k 5] [--module A]  # 模块可选 A–L [--kind entry] [--grade A]
    python tools/rag_search.py "查询词" --json
    python tools/rag_search.py --stats

Python:
    from rag_search import search, build_context
    hits = search("2026年该不该跳槽", module="A", grade="A", top_k=5)
    ctx  = build_context(hits)
"""
import os
import re
import json
import sqlite3
import argparse
import sys
from datetime import date, timedelta

# 项目根：tools\ 的上一级。动态解析，保证 Windows / Linux 部署行为一致
#（可用环境变量 HTLB_ROOT 覆盖，测试时可指向别的副本）。
ROOT = os.environ.get("HTLB_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")

# 不传 module 时的安全默认：人生命题 + 八字断语。
# 原来默认全库 OR 检索会让 B 的短人格类型、E 的短格局抢占 BM25 前排
# （「我今年运势」曾返回 B:TYPE:IMSB）。要全库检索请显式传
# A,C,D,E,F,G,H,I,J,K,L。
DEFAULT_MODULES = ("A", "C")

CJK = r"\u4e00-\u9fff"
_TOKEN_CJK = re.compile(f"[{CJK}]+")
_TOKEN_ALNUM = re.compile(r"[a-z0-9]+")

# 日期识别：2026-10-20 / 2026/10/20 / 2026年10月20日 / 2026年10月20
# 用途是把日期规范成 20261020 当独立 token —— unicode61 会把带分隔符的日期
# 拆成 2026/10/20 三段，导致查任何一天都命中全部 365 天。
_DATE_RE = re.compile(r"(20\d{2})\s*[-/年]\s*(\d{1,2})\s*[-/月]\s*(\d{1,2})\s*[日号]?")


def today_key():
    return date.today().strftime("%Y%m%d")


def resolve_relative_date(query: str, base=None):
    """把「今天/明天/后天/昨天/周五」这类相对说法解析成日期键列表。

    「每日走势」最常见的问法恰恰不是写死日期——用户说「今天适合搬家吗」
    「明天能开业吗」。没有这一层就只能靠「日历 宜忌」这类宽泛词去撞，
    撞到哪天全看运气。
    """
    if not query:
        return []
    b = base or date.today()
    out = []
    if "今天" in query or "今日" in query:
        out.append(b.strftime("%Y%m%d"))
    for word, delta in (("昨天", -1), ("前天", -2), ("明天", 1), ("后天", 2), ("大后天", 3)):
        if word in query:
            out.append((b + timedelta(days=delta)).strftime("%Y%m%d"))
    # 周/星期/礼拜：以周一为一周起点。
    # 「下周五」必须是下一周的周五；原来按「最近一个周五」再 +7，
    # 在周三问会得到本周五，属于日期硬约束错误。
    dow_map = {"一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5, "日": 6, "天": 6}
    monday = b - timedelta(days=b.weekday())
    for m in re.finditer(
            r"(下下|上上|下|上|本|这)?\s*(?:个)?\s*(?:周|星期|礼拜)\s*([一二三四五六日天])",
            query):
        prefix = m.group(1) or ""
        target = dow_map[m.group(2)]
        if prefix == "下":
            d = monday + timedelta(days=7 + target)
        elif prefix == "下下":
            d = monday + timedelta(days=14 + target)
        elif prefix == "上":
            d = monday - timedelta(days=7) + timedelta(days=target)
        elif prefix == "上上":
            d = monday - timedelta(days=14) + timedelta(days=target)
        elif prefix in ("本", "这"):
            d = monday + timedelta(days=target)
        else:
            # 裸「周五」= 最近一个周五（含今天）
            d = b + timedelta(days=(target - b.weekday()) % 7)
        key = d.strftime("%Y%m%d")
        if key not in out:
            out.append(key)
    return out


def date_keys(text: str):
    """从文本中抽出规范日期键列表，如 ['20261020']。

    显式日期 + 相对日期（今天/明天/周三）都会解析。
    """
    out = []
    for m in _DATE_RE.finditer(text or ""):
        out.append(f"{m.group(1)}{int(m.group(2)):02d}{int(m.group(3)):02d}")
    # 相对日期补在后面：显式日期优先（get_day 取 keys[0]）
    for k in resolve_relative_date(text):
        if k not in out:
            out.append(k)
    return out

# 十二星座名：查询里出现时按「限定对象」处理，见 sign_chunk_ids()
SIGNS = ("白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座",
         "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座")
ELEMENTS = ("火象", "土象", "风象", "水象")
MODES = ("本位", "固定", "变动")

# ---------------------------------------------------------------- 意图路由
# 默认 search(module=None) 会在全库按 BM25 乱撞：问「我今年运势」
# 会翻出 B 模块的「傻者」人格。聊天入口必须先定模块，再检索。
# 这里只做**粗路由**，不替代实体/日期硬约束；命中多个模块时保留全部，
# 由 _gather 按优先级取，避免把「奇门 + 黄历」这类复合问题砍成单模块。
_ROUTE_E = (
    "奇门", "遁甲", "起局", "排盘", "排一盘", "起一盘", "看盘", "什么局",
    "值符", "值使", "八门", "九星", "八神", "九宫", "奇仪", "阴遁", "阳遁",
    "旬首", "空亡", "驿马", "算卦", "算一卦", "占卜", "问卦", "起卦",
    # 单门问答（「生门代表什么」）不一定带「八门」；「开门」太常用，留在
    # 下面的精确匹配里，避免「今天开门营业」被误判成奇门。
    "休门", "生门", "伤门", "杜门", "景门", "死门", "惊门",
)
_ROUTE_C = (
    "八字", "四柱", "命盘", "命局", "日主", "十神", "正官", "七杀", "正印",
    "偏印", "食神", "伤官", "正财", "偏财", "喜用神", "用神", "大运", "流年",
    "身强", "身弱", "月令", "日支", "时柱", "年柱", "月柱", "干支",
)
_ROUTE_G = (
    "黄历", "宜忌", "吉时", "凶时", "时辰", "择日", "吉日", "好日子", "冲煞",
    "财神方位", "喜神", "福神", "值日", "二十八宿", "彭祖百忌", "几点好",
    "几点适合", "什么时辰", "搬家", "入宅", "移徙", "开业", "开市", "开张",
    "签合同", "签约", "立券", "动土", "修造", "安葬", "嫁娶", "领证",
    "出行", "赴任", "祭祀", "祈福", "破土", "上梁", "纳财", "交易",
)
_ROUTE_F = SIGNS + ELEMENTS + MODES + (
    "星座", "星盘", "上升星座", "太阳星座", "月亮星座", "水逆", "守护星",
)
_ROUTE_B = (
    "SBTI", "MBTI", "人格", "性格测试", "人格类型", "维度",
    # 维度口语：用户问「自尊心低」时不一定会说「人格测试」
    "自尊", "自信", "自卑", "自我价值", "自我清晰",
)
# H《易经》以全本卦爻辞为主，优先于 D 的一行卦象摘要。
_ROUTE_H = (
    "易经", "周易", "卦辞", "爻辞", "彖传", "象传", "系辞", "说卦", "序卦",
    "杂卦", "十翼", "六十四卦", "64卦", "八卦", "乾卦", "坤卦", "震卦",
    "巽卦", "坎卦", "离卦", "艮卦", "兑卦", "泰卦", "否卦", "谦卦", "复卦",
    "革卦", "鼎卦", "既济", "未济",
    # 常见爻辞/象辞：用户通常直接引原句，不会带「易经」二字
    "潜龙勿用", "见龙在田", "飞龙在天", "亢龙有悔",
    "厚德载物", "自强不息", "群龙无首",
)
# 六十四卦全名。H 是唯一以卦名为入口的模块，但卦名不一定带「卦」字
# （「乾为天」「水雷屯」），所以按实体名做一次路由，避免回退到 A。
_H_GUA_NAMES = (
    "乾为天", "坤为地", "水雷屯", "山水蒙", "水天需", "天水讼", "地水师", "水地比",
    "风天小畜", "天泽履", "地天泰", "天地否", "天火同人", "火天大有", "地山谦", "雷地豫",
    "泽雷随", "山风蛊", "地泽临", "风地观", "火雷噬嗑", "山火贲", "山地剥", "地雷复",
    "天雷无妄", "山天大畜", "山雷颐", "泽风大过", "坎为水", "离为火", "泽山咸", "雷风恒",
    "天山遁", "雷天大壮", "火地晋", "地火明夷", "风火家人", "火泽睽", "水山蹇", "雷水解",
    "山泽损", "风雷益", "泽天夬", "天风姤", "泽地萃", "地风升", "泽水困", "水风井",
    "泽火革", "火风鼎", "震为雷", "艮为山", "风山渐", "雷泽归妹", "雷火丰", "火山旅",
    "巽为风", "兑为泽", "风水涣", "水泽节", "风泽中孚", "雷山小过", "水火既济", "火水未济",
)


def hexagram_no(text):
    """从全名（如「水雷屯」）反查卦序；找不到返回 None。"""
    q = text or ""
    for i, name in enumerate(_H_GUA_NAMES, 1):
        if name in q:
            return i
    return None


_ROUTE_I = ("道德经", "道德經", "老子", "道经", "德经", "上善若水", "道可道", "无为")
_ROUTE_J = (
    # 「孙子」单用极易与「孙子（孙辈）」混淆（如「孙子今年运势」），
    # 只认书名/作者/篇名，宁可漏掉「孙子怎么说」这种模糊问法。
    "孙子兵法", "孙武", "孙子曰", "兵法", "始计", "作战", "谋攻", "军形",
    "兵势", "虚实", "军争", "九变", "行军", "地形", "九地", "火攻", "用间",
    # 名句入口。用户问「知己知彼」时不一定说「孙子兵法」。
    "知己知彼", "百战不殆", "不战而屈人之兵", "攻其不备", "出奇制胜",
)
_ROUTE_K = (
    "战国策", "战国", "东周策", "西周策", "秦策", "齐策", "楚策", "赵策",
    "魏策", "韩策", "燕策", "宋卫策", "中山策", "苏秦", "张仪", "触龙", "邹忌",
    # 精读篇常用成语/典故入口
    "狐假虎威", "画蛇添足", "鹬蚌相争", "亡羊补牢", "奇货可居",
    "南辕北辙", "惊弓之鸟", "三人成虎", "前倨后恭", "狡兔三窟",
)
_ROUTE_L = (
    "齐民要术", "贾思勰", "农书", "农学", "农事", "耕作", "耕田", "耕地",
    "播种", "收种", "育苗", "嫁接", "扦插", "压条", "施肥", "轮作", "保墒",
    # 具体作物用「种X/栽X」两字入口，避免「麦」「豆」这类单字误命中日常问句
    "种麦", "种稻", "种谷", "种黍", "种豆", "种麻", "种瓜", "种葵", "种蒜",
    "种葱", "种韭", "种姜", "种芋", "种桑", "种榆", "种枣", "种桃", "种梨",
    "种柿", "种竹", "栽树", "插梨",
    "养牛", "养马", "养羊", "养猪", "养鸡", "养鹅", "养鸭", "养鱼",
    "蚕桑", "养蚕", "酿酒", "酒曲", "制曲", "酿醋", "作酱", "豆豉", "腌菜",
    "储藏", "贮存", "脯腊", "造酒",
)
# D 只保留「五行卦象 / 紫微 / 阳宅」；易经由 H 接管，避免一行摘要压过全本。
_ROUTE_D = (
    "紫微", "斗数", "阳宅", "风水", "地理五要", "龙穴砂水", "五行卦象",
)
_DATE_HINTS = ("今天", "今日", "明天", "后天", "昨天", "前天", "周", "星期", "礼拜")
_DAILY_HINTS = ("运势", "宜忌", "吉时", "凶时", "时辰", "日子", "黄历", "冲煞", "几点")
_LIFE_HINTS = ("怎么办", "怎么选", "如何选", "要不要", "该不该", "能不能",
               "可不可以", "适合", "选择", "建议", "划不划算", "值不值", "风险")
_FORTUNE_HINTS = ("运势", "财运", "偏财", "正财", "事业", "官运", "姻缘", "桃花",
                  "婚姻", "学业", "文昌", "健康", "贵人", "小人", "犯太岁", "破财", "寿元")


# 角色 id ↔ 中文名：前端传 roleId 作为协议键，中文名只用于自称。
# 旧调用方若只传中文名，resolve_role_id 会反查成 id，行为保持不变。
ROLE_NAMES = {
    "advisor": "决策参谋",
    "calc": "算账先生",
    "radar": "雷达员",
    "qimen": "奇门师傅",
    "stock": "股票分析师",
    "bazi": "八字师傅",
    "wuxing": "五行先生",
    "guji": "古籍先生",
    "gua": "卦师",
    "astro": "星座师",
}
_ROLE_IDS = {v: k for k, v in ROLE_NAMES.items()}


def resolve_role_id(role_id=None, role_name=None):
    """把角色标识归一成 id：id 优先，中文名（含旧调用方）反查。"""
    rid = (role_id or "").strip()
    if rid:
        return _ROLE_IDS.get(rid, rid)
    return _ROLE_IDS.get((role_name or "").strip(), "")


def route_query(query, role_id=None, has_birth=False, role_name=None):
    """按问题与聊天角色给出模块优先级，返回模块列表（如 ['E', 'G']）。

    这是**检索路由**，不是命理判断：只决定「去哪个库找」，不产出结论。
    未识别的问题回退到 A（人生策略），不再让默认全库检索把 B 的人格类型
    顶到前排。has_birth 只影响「八字 + 人生策略」是否同时取：
    没有出生时间时，单纯问「今年运势」不应该硬塞 A 模块的随机生活建议。
    """
    q = (query or "").strip()
    if not q:
        return ["A"]
    rid = resolve_role_id(role_id, role_name)
    mods = []

    def add(m):
        if m not in mods:
            mods.append(m)

    # 角色先验：奇门师傅/卦师只在问题确实与奇门/运势/决策有关时进 E；
    # 否则「你好」「今天几点搬家」也会被拉到奇门检索，反而挤掉 A/G。
    if rid in ("qimen", "gua") and any(
            k in q for k in _ROUTE_E + _FORTUNE_HINTS + _LIFE_HINTS):
        add("E")
    if rid == "advisor":
        add("A")
    if rid == "astro":
        add("F")
    # 功能域角色（与左侧主菜单对应）：
    # 八字师傅 / 五行先生都以命盘为入口——有 birth 时 _gather 才排盘，
    # 这里只负责把检索路由到 C；五行概念问题仍由 _ROUTE_D 的显式词接管。
    if rid in ("bazi", "wuxing"):
        add("C")
    # 古籍先生：经典四部是该角色的全部语料。命中经典术语或人生决策信号时
    # 把 H/I/J/K 一起带上（四部互证是常态），寒暄则回退 A。
    if rid == "guji" and any(k in q for k in (
            _ROUTE_H + _ROUTE_I + _ROUTE_J + _ROUTE_K + _LIFE_HINTS
            + ("经典", "古籍", "原文", "名言", "怎么理解", "什么意思", "这句话"))):
        for _m in ("H", "I", "J", "K"):
            add(_m)

    # 显式术语。E/C 放在 G 前：问「今天下午三点排一盘」时，
    # 「今天」只是起局时间，不该把问题带到黄历日课。
    if (any(k in q for k in _ROUTE_E)
            # 「天蓬星」这类单星查询不一定带「奇门/九星」
            or re.search(r"天(?:蓬|芮|冲|辅|禽|心|柱|任|英)星", q)
            # 单独问一个门（「生门」）时入口词是门名，不是「八门」
            or re.fullmatch(r"[开休生伤杜景死惊]门", q)):
        add("E")
    if any(k in q for k in _ROUTE_C):
        add("C")
    if any(k in q for k in _ROUTE_G):
        add("G")
    # 只有日期没有黄历词时，不急着进 G；「今天运势」这类日常问法才进。
    if (any(k in q for k in _DATE_HINTS)
            and any(k in q for k in _DAILY_HINTS)):
        add("G")
    if any(k in q for k in _ROUTE_F):
        add("F")
    if any(k in q for k in _ROUTE_B):
        add("B")
    if (any(k in q for k in _ROUTE_H)
            or any(name in q for name in _H_GUA_NAMES)
            or re.search(r"第\s*[0-9零〇一二两三四五六七八九十百]{1,3}\s*卦", q)):
        add("H")
    if any(k in q for k in _ROUTE_I):
        add("I")
    if any(k in q for k in _ROUTE_J):
        add("J")
    if any(k in q for k in _ROUTE_K):
        add("K")
    if any(k in q for k in _ROUTE_L):
        add("L")
    if any(k in q for k in _ROUTE_D):
        add("D")

    # 「该不该 / 能不能 / 适合」是生活决策信号，即使同时问了奇门，
    # 也要把 A 拉进来给可回查的现实建议。
    if any(k in q for k in _LIFE_HINTS):
        add("A")

    if not mods:
        if any(k in q for k in _FORTUNE_HINTS):
            add("C")
            if has_birth:
                add("A")
        else:
            add("A")
    elif "C" in mods and not any(
            m in mods for m in ("E", "G", "F", "B", "H", "I", "J", "K", "D")):
        # 八字概念题（如「正官格是什么」）不需要生活建议；
        # 有命盘且问运势时，才把 A 作为「怎么活」的落地通道。
        if any(k in q for k in _LIFE_HINTS) or (
                has_birth and any(k in q for k in _FORTUNE_HINTS)):
            add("A")
    return mods

# 单字/停用词：bigram 查询里这些 token 区分度太低，参与 OR 会稀释结果
_STOP = set("的了是在有和就不也都而要会能对着与及")


def bigram(text: str) -> str:
    """与建库端完全一致的分词逻辑，必须保持同步。"""
    if not text:
        return ""
    t = text.lower()
    toks = []
    for seg in _TOKEN_CJK.findall(t):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(_TOKEN_ALNUM.findall(t))
    return " ".join(toks)


# ---------------------------------------------------------------- 查询扩展
# 词汇不匹配是关键词检索最大的坑：用户说「换工作」，语料里写的是「跳槽/离职/转岗」，
# 于是「换工」这个 bigram 零命中，检索退化成只靠宽泛的「工作」在匹配，结果跑偏。
# 这张表把口语问法映射到语料用词，覆盖算卦场景的高频问法。
#
# ⚠️ 两张表分开，不能合并：
#   _SYN       生活类问法 → 人生指南/八词语料（模块 A/B/C/D）
#   _SYN_QIMEN 奇门口语   → 门/星/神/格局用神（模块 E）
# 曾经把两套塞进一张表，结果「换工作」这种生活问法被奇门的短 chunk 抢占前排
# （BM25 有长度偏置，yongshen 只有 240 字，A 的 entry 上千字），A 模块结果整个消失。
# 现在按检索范围启用：只有 module 含 E 时才挂奇门同义词。
_SYN = {
    # 工作 / 事业
    "换工作": "跳槽 离职 转岗 换岗 辞职",
    "跳槽": "离职 换岗 辞职 转行",
    "找工作": "求职 应聘 面试 offer",
    "失业": "裁员 被裁 待业 找工作",
    "裁员": "被裁 经济补偿 离职",
    "创业": "做生意 开公司 个体户",
    "升职": "晋升 加薪 涨工资",
    "加班": "过劳 工时 熬夜 夜班",
    "同事": "领导 职场 单位",
    # 感情 / 婚姻
    "分手": "离婚 失恋 分开",
    "离婚": "分居 婚姻 离异",
    "相亲": "介绍对象 认识人 约会",
    "结婚": "婚礼 领证 婚姻 婚育",
    "异地": "异地恋 远距离",
    "表白": "追求 告白 喜欢的人",
    # 钱
    "缺钱": "没钱 穷 省钱 收入低",
    "存钱": "储蓄 存款 攒钱",
    "理财": "投资 基金 股票 存款",
    "欠债": "负债 借钱 贷款 还钱",
    "买房": "购房 房贷 房价 首付",
    "租房": "押金 中介 房东 合同",
    "工资": "收入 薪资 报酬",
    # 健康
    "生病": "看病 就医 症状 挂号",
    "体检": "筛查 检查 早筛",
    "失眠": "睡眠 睡不着 熬夜",
    "抑郁": "情绪 心理 自杀念头 心理咨询",
    # 「情绪崩溃/热线」是求助场景的口语，语料标题写的是「自杀念头/心理援助」。
    "情绪崩溃": "抑郁 心理 自杀念头 心理咨询 热线",
    "撑不住": "崩溃 抑郁 心理 自杀念头",
    # 作息口语：「几点睡几点起」不等于「失眠」，但指向同一批睡眠条目。
    "几点睡": "睡眠 作息 规律 熬夜",
    "睡几点起": "睡眠 作息 规律 熬夜",
    # SBTI 算法问法；不加这条时「SBTI」会被题目 chunk 的短文本抢走。
    "SBTI 怎么算": "评分算法 维度 曼哈顿距离",
    "SBTI怎么算": "评分算法 维度 曼哈顿距离",
    "减肥": "减重 体重 肥胖 瘦身",
    "生病住院": "住院 手术 医保 报销",
    # 学业 / 前途
    "考研": "研究生 升学 读研",
    "留学": "出国 海外 雅思 签证",
    "高考": "志愿 填志愿 大学",
    "选专业": "专业 就业前景 学科",
    "考证": "证书 资格 技能",
    # 家 / 老人小孩
    "生孩子": "怀孕 生育 备孕 产检",
    "养老": "老人 父母 赡养 晚年",
    "带娃": "育儿 孩子 幼儿园",
    # ---- 命理口语 → 生活语料（算卦场景高频，语料里没有这些词）
    "财运": "钱 省钱 存钱 理财 收入 投资 欠债 工资",
    "偏财": "投资 副业 投机 收入",
    "正财": "工资 收入 固定工作",
    "事业": "工作 职业 跳槽 升职 创业 单位",
    "官运": "公职 编制 晋升 管理",
    "姻缘": "结婚 恋爱 相亲 婚姻 对象",
    "桃花": "恋爱 相亲 异性 交往 约会",
    "婚姻": "结婚 领证 夫妻 离婚",
    "学业": "考研 留学 高考 学习 专业 成绩",
    "文昌": "学习 考试 读书 专业",
    "健康": "体检 看病 筛查 身体 疾病",
    "贵人": "人脉 帮助 资源 关系",
    "小人": "职场 冲突 纠纷 欺负 算计",
    "犯太岁": "流年 不顺 谨慎",
    "破财": "花钱 损失 诈骗 被骗",
    "寿元": "长寿 寿命 死亡率 养生",
}

# 奇门口语 → 门/星/神/格局用神（模块 E）
# 算卦问法的落点不是生活词，而是「看哪一门、哪一星、哪一神」。
# 用户说「想要求财」，语料里对应的是生门/戊土/值符；不映射就会检索跑偏。
# 注意：口语说法极多（「东西丢了」不是「丢东西」，「出远门」不是「出行」），
# 每个都得单独列，漏一个就是零召回。
_SYN_QIMEN = {
    # 财
    "求财": "财运 生门 戊土 值符 天乙会合",
    "赚钱": "财运 生门 经商 生意",
    "生意": "求财 生门 经商",
    "经商": "求财 生门 戊土",
    "投资": "生门 六合 戊土",
    "合作": "六合 生门 戊土",
    "买房": "生门 戊土 开门",
    "房地产": "生门 戊土",
    # 工作 / 事业
    "求职": "开门 事业 日干 时干",
    "面试": "开门 日干 时干",
    "找工作": "开门 事业 求职",
    "工作": "事业 开门 值符",
    "升职": "开门 值符 天辅 官符",
    "当官": "开门 值符 天心",
    "创业": "开门 生门 戊土",
    "领导": "值符 天心 开门",
    # 健康
    "生病": "天芮 死门 疾病",
    "看病": "天芮 疾病 死门",
    "身体健康": "天芮 疾病",
    "不舒服": "天芮 死门 疾病",
    "身体": "天芮 疾病",
    # 学业
    "考试": "天辅 景门 丁奇 文书",
    "升学": "天辅 景门 文书",
    "考证": "天辅 景门 丁奇",
    # 官司 / 纠纷
    "官司": "惊门 开门 值符 词讼",
    "打官司": "惊门 开门 词讼",
    "被告": "惊门 词讼",
    "吵架": "惊门 口舌 白虎",
    "被骗": "玄武 白虎 破财",
    "盗贼": "天蓬 玄武",
    "小偷": "天蓬 玄武",
    "被盗": "天蓬 玄武 白虎",
    # 婚姻
    "结婚": "六合 乙奇 庚金 婚姻",
    "找对象": "六合 乙奇 庚金",
    "相亲": "六合 乙奇 庚金",
    # 出行
    "出行": "开门 景门 马星",
    "旅游": "开门 九天 马星",
    "出差": "开门 马星 九天",
    "出远门": "出行 开门 景门 马星",
    "远门": "出行 开门 马星",
    "出门": "出行 开门 马星",
    # 失物
    "失物": "时干 玄武 伤门",
    "丢东西": "失物 时干 玄武 伤门",
    "东西丢了": "失物 时干 玄武 伤门",
    "丢了": "失物 时干 玄武 伤门",
    "找不到": "失物 时干 玄武 伤门",
    # 其他
    "躲灾": "太阴 杜门 九地",
    "避难": "太阴 杜门 九地 华盖",
    "贵人": "值符 天辅 六合",
    "伏吟": "戊戊 比肩 闭塞 守",
    "反吟": "对冲 反复 变动",
    "旬首": "六甲 甲子戊 甲戌己",
    "值符": "天乙之神 旬首 领袖",
    "格局": "奇仪 天盘 地盘 八十一",
    "运势": "值符 格局 生克",
    "运气": "值符 格局",
}

# 星座 / 日历模块（F/G）同义词
# 两类映射都要：
#   ① 现代口语 → 黄历古语（用户说「搬家」，黄历写「入宅、移徙」；说「开业」写「开市」）
#   ② 占星口语 → 星盘术语（「上升星座」「水逆」）
_SYN_ASTRO = {
    # 现代事 → 黄历古语（G 模块）
    "搬家": "入宅 移徙 安床",
    "乔迁": "入宅 移徙",
    "装修": "动土 修造 上梁",
    "开工": "动土 起基 兴造",
    "开业": "开市 立券 交易 纳财",
    "开张": "开市 交易",
    "签合同": "交易 立券 纳财",
    "签约": "交易 立券",
    "订婚": "纳采 嫁娶",
    "领证": "嫁娶 纳采",
    "办婚礼": "嫁娶 纳采 冠笄",
    "剪头发": "理发 剃头 整容",
    "理发": "剃头 整手足甲",
    "祭拜": "祭祀 祈福 斋醮",
    "扫墓": "祭祀 祈福 出行",
    "求医": "祈福 求嗣 沐浴",
    "买房": "纳财 交易 入宅",
    "卖房": "交易 纳财 开市",
    "投资": "纳财 开市 交易",
    "出差": "出行 赴任 移徙",
    "旅游": "出行 解除 沐浴",
    "安葬": "入殓 破土 安葬",
    "下葬": "破土 安葬 入殓",
    "竖柱": "动土 上梁 修造",
    # 占星口语（F 模块）
    "星座": "黄道十二宫 太阳星座 四象",
    "上升星座": "太阳星座 星盘 上升",
    "月亮星座": "太阳星座 星盘",
    "水逆": "水星逆行 行星",
    "桃花运": "爱情 姻缘 配对",
    "星盘": "太阳星座 守护星 宫主星",
    # 日历
    "黄历": "宜忌 通胜 择日 吉神 凶煞",
    "老黄历": "宜忌 通胜 择日",
    "今日运势": "日历 宜忌 黄历 吉神",
    "每日运势": "日历 宜忌 黄历 吉神",
    "今日": "日历 宜忌 黄历",
    "明天": "日历 宜忌 黄历",
    "吉日": "宜 黄历 择日 吉神",
    "好日子": "宜 黄历 择日 吉神",
    "冲煞": "冲 煞 生肖 方位",
    "财神方位": "财神 方位 喜神 福神",
    "吉时": "宜 时辰 值日",
    "几点好": "吉时 时辰 宜 凶时",
    "几点适合": "吉时 时辰 宜 凶时",
    "什么时候好": "吉时 时辰 宜 凶时",
    "哪时辰": "吉时 时辰 宜",
    "彭祖百忌": "彭祖 日干 日支",
}


def _mods_of(module):
    """模块/类型参数归一化：任何写法 -> list[str]，空 -> None。

    API 路径上 Java 透传的是**逗号字符串**（`"A,B,C"`），CLI 传的是 list，
    两条路必须归一到同一形态——否则 `c.module IN ('A,B,C')` 永远匹配不到，
    跨模块检索静默返回空。曾因此让 H/I/J/K 四个经典模块在混合检索里查不到。
    """
    if module is None:
        return None
    if isinstance(module, (list, tuple)):
        out = []
        for m in module:
            out.extend(_mods_of(m) or [])
        return out or None
    s = str(module).strip()
    if not s:
        return None
    return [p.strip() for p in s.split(",") if p.strip()]


def expand_query(q: str, module=None) -> str:
    """把口语问法扩展成语料用词，缓解词汇不匹配。

    三张表按检索范围启用，互不污染：
      _SYN        生活类问法（模块 A/B/C/D）
      _SYN_QIMEN  奇门口语（模块 E）
      _SYN_ASTRO  星座/黄历口语（模块 F/G）
    曾经把两套塞进一张表，结果「换工作」这种生活问法被奇门的短 chunk 抢占
    BM25 前排（BM25 有长度偏置，A 的 entry 上千字，yongshen 只有 240 字），
    A 模块结果整页消失。现在严格按 module 过滤。
    """
    if not q:
        return q
    extra = [v for k, v in _SYN.items() if k in q]
    mods = _mods_of(module)
    if mods:
        if "E" in mods:
            extra += [v for k, v in _SYN_QIMEN.items() if k in q]
        if "F" in mods or "G" in mods:
            extra += [v for k, v in _SYN_ASTRO.items() if k in q]
    return (q + " " + " ".join(extra)) if extra else q


def build_match(query: str, max_tokens: int = 60) -> str:
    """把自然语言查询转成 FTS5 MATCH 表达式。

    用 OR 而非 AND：bigram 序列天然重叠，AND 会因漏掉一个 bigram 而零召回，
    OR 则靠 BM25 排序让命中更多词条的 chunk 自然靠前。

    除 bigram 外，对连续中文段额外补**单字** token：
    正文常把词拆开（如「第1卦 乾为天」里「乾」「卦」被数字隔断），
    只靠 bigram 会零召回（实测查「乾卦」命中 0）。补单字后靠 BM25 排序，
    含完整词的 chunk 仍排在前面。
    """
    toks = []
    # 日期键优先：整串作为一个 token，避免被 unicode61 拆碎
    for dk in date_keys(query):
        if dk not in toks:
            toks.append(dk)
    for t in bigram(query).split():
        # 单字停用词直接丢；双字 bigram 若两字全是虚词（如「的了」「是在」）也丢，
        # 否则它们会命中海量正文，把有效词条的 BM25 权重冲淡。
        if len(t) == 1 and t in _STOP:
            continue
        if len(t) == 2 and t[0] in _STOP and t[1] in _STOP:
            continue
        toks.append(t)
    # 补单字：对连续中文段逐字加入（去重、去停用词）
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", query):
        for ch in seg:
            if ch not in _STOP and ch not in toks:
                toks.append(ch)
    if not toks:
        return None
    toks = toks[:max_tokens]
    return " OR ".join(f'"{t}"' for t in toks)


def day_chunk_ids(keys, db_path=DB_PATH):
    """按日期键取对应的日记录 chunk_id 列表。

    查询里出现明确日期时，日期应该是**硬约束**而不是普通关键词：
    问「2026-10-28 可以签合同吗」，答案是那一天，不是最像「签合同」的那天。
    OR + BM25 做不到这一点——「签合同」的内容词会把别的日期顶上来（实测
    查 2026-10-28 返回 2026-11-03，因为后者宜里正好有「立券、订盟」）。
    """
    if not keys:
        return []
    con = sqlite3.connect(db_path)
    try:
        ph = ",".join("?" * len(keys))
        rows = con.execute(
            f"SELECT DISTINCT c.chunk_id FROM chunks c "
            f"WHERE c.kind = 'day' AND c.meta LIKE ? "
            f"AND REPLACE(json_extract(c.meta,'$.date'),'-','') IN ({ph})",
            ["%date%"] + list(keys)).fetchall()
        return [r[0] for r in rows]
    finally:
        con.close()


def sign_chunk_ids(query, db_path=DB_PATH):
    """按占星实体名（星座 / 四象 / 模式）锁定 chunk_id。

    和日期同一个病：查询里出现「双鱼座」时，它是**限定对象**而不是待匹配的内容。
    实测「双鱼座财运怎么样」返回了天蝎座——因为「财运」被生活同义词表扩展成
    「投资/收入/理财」，而天蝎的事业描述里正好写着「金融、投资」。
    BM25 只看像不像，不看主语是不是这一条。

    三个层级的名称分别对应 F 的 sign / element / mode，按「最具体的优先」
    依次尝试：星座名 > 四象名 > 模式名。同一句里若既有星座又有四象
    （如「狮子座是火象吗」），锁定星座比锁定四象更符合提问意图。
    """
    q = query or ""
    tiers = (
        ("sign", [s for s in SIGNS if s in q]),
        ("element", [e for e in ELEMENTS if e in q]),
        ("mode", [m for m in MODES if m in q]),
    )
    plan = next(((k, v) for k, v in tiers if v), None)
    if not plan:
        return []
    kind, names = plan
    con = sqlite3.connect(db_path)
    try:
        cond = " OR ".join(["json_extract(meta,'$.name') LIKE ?"] * len(names))
        rows = con.execute(
            f"SELECT chunk_id FROM chunks WHERE module = 'F' AND kind = ? "
            f"AND ({cond})", [kind] + [n + "%" for n in names]).fetchall()
        return [r[0] for r in rows]
    finally:
        con.close()


# B 维度档位的否定语义是 BM25/向量都不擅长的部分：问「自尊心低」时
# S1-L/M/H 三个 chunk 的标题几乎一样，排序经常把 M/H 放前面。
# 这里只做一条可解释的规则重排：识别「维度 + 低/高」后把对应档位提到首位。
_B_DIM_HINTS = (
    (("自尊", "自信", "自卑"), "S1"),
    (("自我清晰", "我是谁", "自我认知"), "S2"),
    (("核心价值", "价值感", "人生意义"), "S3"),
)
_B_LOW = ("低", "差", "弱", "自卑", "不自信", "不强", "不高", "不足", "缺乏")
_B_HIGH = ("高", "强", "自信", "充足", "很行")


def _b_dimension_target(query):
    """识别「自尊心低」→ B:DIM:S1:L；识别不到返回 None。"""
    q = query or ""
    dim = next((d for words, d in _B_DIM_HINTS if any(w in q for w in words)), None)
    if not dim:
        return None
    if any(w in q for w in _B_LOW):
        level = "L"
    elif any(w in q for w in _B_HIGH):
        level = "H"
    else:
        return None
    return "B:DIM:%s:%s" % (dim, level)


def _rerank_b_dimension(query, hits):
    """B 维度否定/高低问法的规则重排；其他模块/问法原样返回。"""
    if not hits:
        return hits
    target = _b_dimension_target(query)
    if not target:
        return hits
    idx = next((i for i, h in enumerate(hits)
                if h.get("chunk_id") == target), None)
    if idx is None or idx == 0:
        return hits
    hits.insert(0, hits.pop(idx))
    for i, hit in enumerate(hits, 1):
        hit["rank"] = i
    return hits


def search(query, module=None, kind=None, grade=None, scope=None,
           top_k=5, db_path=DB_PATH, full=False, expand=True,
           hard_date=True, hard_entity=True):
    """检索。过滤器全部可选，用来做硬约束（如只要证据等级 A 的建议）。

    expand=True 时先走 expand_query() 同义词扩展（默认开）：
    算卦口语「想要求财」必须映射到「生门/戊土/值符」才能命中奇门语料，
    这一层原来只在对 agent_bridge 里手工调用，直接 search() 会漏掉，导致 CLI
    与智能体两条路径检索结果不一致。现在统一收进 search()。
    奇门同义词表仅在 module 含 E 时启用，避免抢占 A 模块排序。

    hard_date=True 时，查询里的明确日期（2026-10-28 / 2026年10月28日）
    变成硬约束，只在那几天的记录里检索。日期 key 本身已进入 build_match，
    所以被锁定的那一天至少能靠这个 token 命中，不会零召回。

    module 省略时默认 A+C（DEFAULT_MODULES），不再全库乱撞；
    需要跨模块检索时显式传 module="A,B,C,D,E,F,G,H,I,J,K"。
    """
    if module is None:
        module = DEFAULT_MODULES
    module = _mods_of(module) or list(DEFAULT_MODULES)
    kind = _mods_of(kind)
    match = build_match(expand_query(query, module) if expand else query)
    if not match:
        return []

    where = ["chunks_fts MATCH ?"]
    args = [match]
    # 日期硬约束：命中不到任何日记录时（比如别的模块、或超出语料年份）自动放弃，
    # 退化成普通关键词检索，不会让查询变空。
    _m = _mods_of(module)
    # 实体硬约束。日期与星座互斥地取——同时命中多半会让结果直接变空，
    # 两者同时出现时以日期为准（更具体、也更常见于「今天运势」这类问法）。
    dids, sids = [], []
    if hard_date and (_m is None or "G" in _m):
        dids = day_chunk_ids(date_keys(query), db_path)
    if hard_entity and (_m is None or "F" in _m) and not dids:
        sids = sign_chunk_ids(query, db_path)
    lock = dids or sids
    if lock:
        where.append(f"c.chunk_id IN ({','.join('?' * len(lock))})")
        args += lock
    if module:
        mods = module if isinstance(module, (list, tuple)) else [module]
        where.append(f"c.module IN ({','.join('?' * len(mods))})")
        args += list(mods)
    if kind:
        kinds = kind if isinstance(kind, (list, tuple)) else [kind]
        where.append(f"c.kind IN ({','.join('?' * len(kinds))})")
        args += list(kinds)
    if grade:
        where.append("json_extract(c.meta,'$.grade') = ?")
        args.append(grade)
    if scope:
        where.append("json_extract(c.meta,'$.scope') = ?")
        args.append(scope)

    sql = f"""
        SELECT c.chunk_id, c.module, c.kind, c.source, c.license, c.title,
               {'c.body' if full else 'substr(c.body, 1, 400)'} AS body,
               c.meta, c.nchars,
               bm25(chunks_fts, 10.0, 1.0) AS score
        FROM chunks_fts f
        JOIN chunks c ON c.chunk_id = f.chunk_id
        WHERE {' AND '.join(where)}
        ORDER BY score
        LIMIT ?
    """
    # 维度否定重排可能把第 3 名提到第 1 名；先多取几条，重排后再截断，
    # 否则 top_k=1/2 时目标 chunk 根本没进候选集。
    fetch_k = int(top_k)
    if "B" in module and _b_dimension_target(query):
        fetch_k += 3
    args.append(fetch_k)

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(sql, args).fetchall()
    finally:
        con.close()

    hits = []
    for i, r in enumerate(rows, 1):
        try:
            meta = json.loads(r["meta"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        hits.append({
            "rank": i,
            "chunk_id": r["chunk_id"],
            "module": r["module"],
            "kind": r["kind"],
            "title": r["title"],
            "body": r["body"],
            "meta": meta,
            "nchars": r["nchars"],
            "source": r["source"],
            "license": r["license"],
            "score": round(-r["score"], 4),  # bm25 返回负值，取反便于阅读
        })
    return _rerank_b_dimension(query, hits)[:int(top_k)]


# --------------------------------------------------------------------------
# 向量通道（BGE-small-zh-v1.5，onnxruntime 直连，见 embedding_model.py）

_EMBEDDER = None


def _embedder():
    """惰性加载嵌入器（首次调用才初始化 onnxruntime，避免 import 即慢）。

    模型文件缺失时返回 None —— search_vector 随之返回空，
    search_hybrid 自动退化为纯关键词结果，服务不会因此报错。
    """
    global _EMBEDDER
    if _EMBEDDER is None:
        if not os.path.exists(os.path.join(ROOT, ".tmp", "bge-model", "model.onnx")):
            return None
        try:
            from embedding_model import BgeEmbedder
            _EMBEDDER = BgeEmbedder()
        except Exception:
            return None
    return _EMBEDDER


_VEC_WARNED = False


def _load_embeddings(db_path):
    """读出全部向量 -> (chunk_ids, ndarray[n, dim])。

    陈旧检测：向量表条数必须与 chunks 一致。索引被重建过而向量没重算时，
    两边会失配，此时返回空并告警一次——宁可退回纯关键词，也不能返回
    指向已删除 chunk 的半截结果。
    """
    global _VEC_WARNED
    import numpy as np
    con = sqlite3.connect(db_path)
    try:
        n_chunks = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        rows = con.execute(
            "SELECT chunk_id, vec FROM chunk_embedding ORDER BY chunk_id").fetchall()
    except sqlite3.OperationalError:
        return [], np.zeros((0, 512), dtype="float32")
    finally:
        con.close()
    if len(rows) != n_chunks and not _VEC_WARNED:
        _VEC_WARNED = True
        print("[rag_search] 向量索引与 chunks 不一致（%d/%d），"
              "已降级为纯关键词；重跑 tools/embed_build.py 可修复"
              % (len(rows), n_chunks), file=sys.stderr)
    if not rows or len(rows) != n_chunks:
        return [], np.zeros((0, 512), dtype="float32")
    ids = [r[0] for r in rows]
    mat = np.frombuffer(b"".join(r[1] for r in rows),
                        dtype="float32").reshape(len(rows), -1)
    return ids, mat


def search_vector(query, module=None, top_k=5, db_path=DB_PATH):
    """向量检索：query 与全部 chunk 嵌入做余弦相似度，取 top_k。

    返回结构与 search() 一致；score 为余弦相似度。
    module 省略时与 search() 一样默认 A+C。

    模块过滤发生在**截断之前**：若先取 top_k 再过滤，被滤掉的高分项会
    浪费名额，库里明明还有合格候选却少返回几条（实测 top_k=3 只回 2 条）。
    查询里带日期时也先做日期硬约束——向量对 2026-10-21 这种 token 不敏感，
    不锁日期会返回同一天的别的年份（实测 2026-10-21 飘到 2026-04-06）。
    """
    if module is None:
        module = DEFAULT_MODULES
    import numpy as np
    emb = _embedder()
    if emb is None:
        return []
    ids, mat = _load_embeddings(db_path)
    if mat.shape[0] == 0:
        return []
    q = emb.embed_query(query)
    sims = mat @ q

    mods = _mods_of(module) or list(DEFAULT_MODULES)

    if mods:
        mod_of = _module_map(db_path)
        cand_idx = [i for i, cid in enumerate(ids)
                    if mod_of.get(cid) in mods]
        # 日期硬约束与 search() 保持一致；命不中日期时退回普通向量检索。
        lock = set(day_chunk_ids(date_keys(query), db_path)) if "G" in mods else set()
        if lock:
            locked_idx = [i for i in cand_idx if ids[i] in lock]
            if locked_idx:
                cand_idx = locked_idx
        cand = np.array(cand_idx)
        if cand.size == 0:
            return []
        cand = cand[np.argsort(-sims[cand])]
        top = cand[:int(top_k)]
    else:
        top = np.argsort(-sims)[:int(top_k)]
    picked = [ids[i] for i in top]

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        qmarks = ",".join("?" * len(picked))
        rows = {r["chunk_id"]: r for r in con.execute(
            "SELECT chunk_id, module, kind, source, license, title, body, meta, nchars "
            "FROM chunks WHERE chunk_id IN (%s)" % qmarks, picked)}
    finally:
        con.close()

    hits = []
    for i in top:
        cid = ids[i]
        r = rows.get(cid)
        if not r:
            continue
        if mods and r["module"] not in mods:
            continue
        try:
            meta = json.loads(r["meta"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        hits.append({
            "rank": len(hits) + 1, "chunk_id": cid, "module": r["module"],
            "kind": r["kind"], "title": r["title"], "body": r["body"][:400],
            "meta": meta, "nchars": r["nchars"], "source": r["source"],
            "license": r["license"], "score": round(float(sims[i]), 4),
        })
        if len(hits) >= top_k:
            break
    return hits


_MOD_MAP = {"key": None, "map": None}


def _module_map(db_path):
    """chunk_id -> module 映射，带库文件版本键（mtime+大小）缓存。

    向量表本身不带模块信息，过滤要用它；3227 行一次读出即可复用。
    版本键让并发会话重建索引后自动失效，不会拿旧模块表过滤新向量。
    """
    try:
        st = os.stat(db_path)
        key = (db_path, int(st.st_mtime), st.st_size)
    except OSError:
        return {}
    if _MOD_MAP["key"] == key:
        return _MOD_MAP["map"]
    con = sqlite3.connect(db_path)
    try:
        m = dict(con.execute("SELECT chunk_id, module FROM chunks"))
    finally:
        con.close()
    _MOD_MAP["key"] = key
    _MOD_MAP["map"] = m
    return m


def vector_status(db_path=DB_PATH):
    """向量通道状态：模型文件是否在位、向量条数是否与 chunks 对齐。

    供 /v1/health 与前端显示——向量通道退化时要看得见，
    不能只在 stderr 打一行就完事。
    """
    model_ok = os.path.exists(
        os.path.join(ROOT, ".tmp", "bge-model", "model.onnx"))
    chunks = vecs = 0
    try:
        con = sqlite3.connect(db_path)
        try:
            chunks = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            try:
                vecs = con.execute(
                    "SELECT COUNT(*) FROM chunk_embedding").fetchone()[0]
            except sqlite3.OperationalError:
                vecs = 0
        finally:
            con.close()
    except sqlite3.Error:
        chunks = vecs = 0
    return {"model": model_ok, "chunks": chunks, "vectors": vecs,
            "ready": bool(model_ok and chunks and chunks == vecs)}


def search_hybrid(query, module=None, kind=None, grade=None, scope=None,
                  top_k=5, k=60, db_path=DB_PATH):
    """混合检索：关键词通道 + 向量通道，用 RRF 融合。

    RRF: score(d) = Σ 1/(k + rank_i(d))，k=60（原论文取值）。
    两路互补：关键词通道精于词面命中，向量通道精于语义相关。
    """
    kw = search(query, module=module, kind=kind, grade=grade, scope=scope,
                top_k=top_k * 4, db_path=db_path)
    vec = search_vector(query, module=module, top_k=top_k * 4, db_path=db_path)

    scores, meta = {}, {}
    for rank, h in enumerate(kw, 1):
        cid = h["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
        meta[cid] = h
    for rank, h in enumerate(vec, 1):
        cid = h["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
        if cid not in meta:
            meta[cid] = h

    ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
    out = []
    for i, (cid, s) in enumerate(ranked, 1):
        h = dict(meta[cid])
        h["rrf"] = round(s, 4)
        h["rank"] = i
        out.append(h)
    return out


def get_by_id(chunk_id, db_path=DB_PATH):
    """按 chunk_id 精确取全文，用于命中后再展开。"""
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        r = con.execute(
            "SELECT * FROM chunks WHERE chunk_id = ?", (chunk_id,)).fetchone()
        return dict(r) if r else None
    finally:
        con.close()


def get_day(date_text, db_path=DB_PATH):
    """精确取某一天黄历（G 模块），不走 BM25 排序。

    date_text 支持 2026-10-20 / 2026/10/20 / 2026年10月20日。
    这是「今天适合做什么」类问题的主路径：日期是确定值，不该交给排序。
    调用方负责把「今天/明天」解析成具体日期。
    """
    keys = date_keys(date_text)
    if not keys:
        return None
    y, mo, d = keys[0][:4], keys[0][4:6], keys[0][6:8]
    return get_by_id(f"G:DAY:{y}-{mo}-{d}", db_path)


def day_range(dfrom=None, dto=None, full=False, db_path=DB_PATH):
    """按日期区间取 G 模块日课的**结构化字段**，供日历页整月渲染。

    与 search() 的分工：日历要的是「某一天到底写了什么」，不是「哪天最像查询词」——
    所以走 meta.date 的精确区间比较，不做 BM25 排序。用 BM25 查日历会出现
    「问 2026-10-28 返回 2026-11-03」这类日期漂移，因为排序只看词面像不像。

    full=True 时附带正文（含吉神凶煞、彭祖百忌、十二时辰吉凶）与出处，
    供单日详情使用；整月渲染别开，1095 天正文约 1MB 没必要全传。
    """
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        sql = ("SELECT chunk_id, title, body, meta, source, license FROM chunks "
               "WHERE module = 'G' AND kind = 'day'")
        args = []
        if dfrom:
            sql += " AND json_extract(meta, '$.date') >= ?"
            args.append(dfrom)
        if dto:
            sql += " AND json_extract(meta, '$.date') <= ?"
            args.append(dto)
        sql += " ORDER BY json_extract(meta, '$.date')"
        rows = con.execute(sql, args).fetchall()
    finally:
        con.close()

    fields = ("date", "week", "xingzuo", "ganzhi", "nayin", "yi", "ji", "chong",
              "sha", "cai", "xi", "fu", "tianshen", "tianshen_luck", "zhixing",
              "xiu", "xiu_luck", "jieqi", "festivals", "ji_shi", "nine_star",
              "wuhou")
    out = []
    for r in rows:
        meta = json.loads(r["meta"] or "{}")
        item = {"chunk_id": r["chunk_id"]}
        for f in fields:
            item[f] = meta.get(f)
        if full:
            item["title"] = r["title"]
            item["body"] = r["body"]
            item["source"] = r["source"]
            item["license"] = r["license"]
        out.append(item)
    return out


_URL_RE = re.compile(r"https?://[^\s<>\"'）)]+")


def source_url(body):
    """从正文里取出第一条可点击来源 URL（A 模块「出处」行、E 模块 source 等）。"""
    m = _URL_RE.search(body or "")
    if not m:
        return ""
    return m.group(0).rstrip(".,;；，。")


def build_context(hits, max_chars=6000, snippet=400):
    """把检索结果拼成喂给 LLM 的上下文块。

    每段带 [编号] 与出处署名 —— CC BY 4.0 要求保留署名，
    且算卦智能体的回答需要可溯源，不能凭空断言。

    G 日课是例外：`【吉时】/【凶时】` 在正文 300 字之后，按普通 snippet
    截断会把「今天几点搬家好」最需要的时辰数据切掉，因此日课取全文；
    A 的「出处」URL 同样在正文尾部，单独补一行，避免引用被截断。
    """
    blocks, used = [], 0
    for h in hits:
        cite = h["meta"].get("cite") or h["chunk_id"]
        head = f"[{h['rank']}] {h['title']}\n来源：{h['source']}（{h['license']}）｜引用：{cite}"
        body = h["body"]
        is_g_day = h.get("module") == "G" and h.get("kind") == "day"
        if is_g_day:
            full = get_by_id(h["chunk_id"]) or h
            body = full.get("body") or body
            url = source_url(body)
            if url and url not in head:
                head += f"\n出处：{url}"
        else:
            if h.get("module") == "A":
                full = get_by_id(h["chunk_id"]) or h
                url = source_url(full.get("body") or "")
                if url:
                    head += f"\n出处：{url}"
            # 经典原文（H/I/J/K）常有 1000+ 字，400 字 snippet 会把卦爻辞/
            # 谋攻篇切在半截；单独放宽到 1200 字，仍保留总预算。
            limit = 1_200 if h.get("module") in ("H", "I", "J", "K") else snippet
            if len(body) > limit:
                body = body[:limit] + "…"
        blk = f"{head}\n{body}"
        if used + len(blk) > max_chars:
            break
        blocks.append(blk)
        used += len(blk)
    return "\n\n---\n\n".join(blocks)


def stats(db_path=DB_PATH):
    con = sqlite3.connect(db_path)
    out = []
    for r in con.execute(
            "SELECT module, kind, COUNT(*) n, SUM(nchars) s FROM chunks GROUP BY module, kind ORDER BY module, kind"):
        out.append(f"  {r[0]} / {r[1]:<18} {r[2]:>4} 条  {r[3] or 0:>7} 字")
    total = con.execute("SELECT COUNT(*), SUM(nchars) FROM chunks").fetchone()
    out.append(f"  合计 {total[0]} 条 / {total[1]} 字")
    for r in con.execute("SELECT k, v FROM build_meta"):
        out.append(f"  {r[0]}: {r[1]}")
    con.close()
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description="HTLB RAG 检索")
    ap.add_argument("query", nargs="?", help="查询词")
    ap.add_argument("-k", "--top-k", type=int, default=5)
    ap.add_argument("--module", help="模块过滤 A–L，逗号分隔；省略默认 A,C")
    ap.add_argument("--kind", help="类型过滤，如 entry / duanyu / personality_type")
    ap.add_argument("--grade", help="证据等级 A/B/C（仅模块 A）")
    ap.add_argument("--scope", help="口径：死亡率/时间/金钱/自由（仅模块 A）")
    ap.add_argument("--hybrid", action="store_true",
                    help="混合检索：关键词 + 向量 RRF 融合")
    ap.add_argument("--vector", action="store_true", help="仅向量通道检索")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--ctx", action="store_true", help="输出可直接喂 LLM 的上下文块")
    ap.add_argument("--stats", action="store_true", help="打印索引统计")
    ap.add_argument("--full", action="store_true", help="返回正文全文而非截断")
    ap.add_argument("--no-expand", action="store_true", help="关闭同义词查询扩展")
    a = ap.parse_args()

    if a.stats:
        print(stats())
        return
    if not a.query:
        ap.error("需要提供查询词，或用 --stats")

    mods = a.module.split(",") if a.module else None
    kinds = a.kind.split(",") if a.kind else None
    if a.hybrid:
        hits = search_hybrid(a.query, module=mods, kind=kinds, grade=a.grade,
                             scope=a.scope, top_k=a.top_k)
    elif a.vector:
        hits = search_vector(a.query, module=mods, top_k=a.top_k)
    else:
        hits = search(a.query, module=mods, kind=kinds, grade=a.grade,
                      scope=a.scope, top_k=a.top_k, full=a.full,
                      expand=not a.no_expand)

    if a.json:
        print(json.dumps(hits, ensure_ascii=False, indent=2))
        return
    if a.ctx:
        print(build_context(hits, snippet=100000 if a.full else 300))
        return

    print(f"查询：{a.query}   命中 {len(hits)} 条\n")
    for h in hits:
        cite = h["meta"].get("cite") or h["chunk_id"]
        print(f"[{h['rank']}] {h['title']}   (score={h['score']}, {h['module']}/{h['kind']})")
        print(f"    来源 {h['source']} | {h['license']} | {cite}")
        body = h["body"] if a.full else h["body"][:220].replace("\n", " ")
        print(f"    {body}…")
        print()


if __name__ == "__main__":
    main()
