# -*- coding: utf-8 -*-
"""
HTLB 经典典籍归一化
================
把 datasets/raw/classics/ 的爬取原文归一成四个模块 JSON，供 rag_build.py 建库：

  H_yijing.json    易经：64 卦（卦辞/爻辞/彖/象/文言）+ 繫辭/說卦/序卦/雜卦 + 八卦速查
  I_daodejing.json 道德经：王弼本 81 章正文（剥王弼注）
  J_sunzi.json     孙子兵法：13 篇
  K_zhanguoce.json 战国策：33 卷全文（维基文库士礼居本）+ 30 篇精读（GitHub jingdian）

繁转简：OpenCC 字典（TSPhrases 词组优先 + TSCharacters 单字取首选），
卦名保护表防止「乾→干」这类在易经语境下的错误转换。

用法:
    python tools/norm_classics.py
"""
import os
import re
import json

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw", "classics")
NORM = os.path.join(ROOT, "datasets", "normalized")

CRAWLED_AT = "2026-10-21"

# ---------------------------------------------------------------- 繁转简

# 卦名/易学术语保护：这些词在易经语境里不能按常规字表转换（乾→干 等）
_PROTECT = {
    "乾": "乾",        # 卦名 qián，非「干湿」义
    "羣": "群", "覩": "睹", "歎": "叹", "彶": "及",
}

def load_t2s():
    d = os.path.join(RAW, "opencc")
    phrases, chars = {}, {}
    with open(os.path.join(d, "TSPhrases.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if "\t" not in line:
                continue
            t, s = line.split("\t", 1)
            phrases[t] = s.split(" ")[0]
    with open(os.path.join(d, "TSCharacters.txt"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if "\t" not in line:
                continue
            t, s = line.split("\t", 1)
            chars[t] = s.split(" ")[0]
    chars.update(_PROTECT)
    maxp = max((len(k) for k in phrases), default=1)
    return phrases, chars, maxp

_PHR, _CHR, _MAXP = load_t2s()

def t2s(text: str) -> str:
    """贪心最长匹配：词组表优先，单字表兜底。"""
    out, i, n = [], 0, len(text)
    while i < n:
        for L in range(min(_MAXP, n - i), 1, -1):
            seg = text[i:i + L]
            if seg in _PHR:
                out.append(_PHR[seg])
                i += L
                break
        else:
            ch = text[i]
            out.append(_CHR.get(ch, ch))
            i += 1
    return "".join(out)

# ---------------------------------------------------------------- wikitext 清洗

def clean_wikitext(wt: str) -> str:
    """wikitext → 纯文本（去模板/标记，保留换行结构）。"""
    t = wt
    t = re.sub(r"<ref[^>]*>.*?</ref>", "", t, flags=re.S | re.I)   # 引注连内容（含校勘注）
    t = re.sub(r"<ref\s*/?\s*>", "", t, flags=re.I)                # 自闭合/无体 <ref>
    # 模板迭代剥离：-{...}- 标记与嵌套 {{}} 须多轮交替才剥得净
    for _ in range(8):
        prev = t
        t = re.sub(r"-\{T\|[^}]*\}-", "", t)            # 标题转换标记
        t = re.sub(r"-\{([^{}]*)\}-", r"\1", t)         # -{乾}- → 乾
        t = re.sub(r"\{\{[^{}]*\}\}", "", t)            # 模板（含 {{*|校注}}、{{footer}}）
        if t == prev:
            break
    t = re.sub(r"\[\[(?:File|Image):[^\]]*\]\]", "", t, flags=re.I)
    t = re.sub(r"\[\[(?:[^\]|]*/)?([^\]|#]+)(?:\|[^\]]*)?\]\]", r"\1", t)  # 链接取显示名
    t = re.sub(r"<[^>\n]+>", "", t)                        # HTML 标签
    t = re.sub(r"'{2,}", "", t)                            # 粗斜体
    t = re.sub(r"[{}]+", "", t)                            # 残余孤立花括号
    lines = []
    for ln in t.splitlines():
        ln = re.sub(r"^[*#:;]+", "", ln).strip()           # 列表/缩进/定义标记
        if not ln or ln.startswith(("Category:", "[[Category", "footer")):
            continue
        lines.append(ln)
    return "\n".join(lines)

def cn2num(s: str) -> int:
    """中文数字 一..九十九 → int。"""
    digit = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
             "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    if s in digit:
        return digit[s]
    if "十" in s:
        a, _, b = s.partition("十")
        return (digit.get(a, 1) * 10) + (digit.get(b, 0) if b else 0)
    raise ValueError(f"无法解析中文数字: {s}")

def jload(path):
    with open(path, encoding="utf-8") as f:
        return f.read()

# ---------------------------------------------------------------- H 易经

# 六十四卦标准卦序（上经三十 + 下经三十四），以内容里的「第X卦」标记为准
HEX64 = ["乾", "坤", "屯", "蒙", "需", "讼", "师", "比", "小畜", "履", "泰", "否",
         "同人", "大有", "谦", "豫", "随", "蛊", "临", "观", "噬嗑", "贲", "剥", "复",
         "无妄", "大畜", "颐", "大过", "坎", "离",
         "咸", "恒", "遁", "大壮", "晋", "明夷", "家人", "睽", "蹇", "解",
         "损", "益", "夬", "姤", "萃", "升", "困", "井", "革", "鼎",
         "震", "艮", "渐", "归妹", "丰", "旅", "巽", "兑", "涣", "节",
         "中孚", "小过", "既济", "未济"]

# 八卦速查（公共领域通识整理，便于「离卦代表什么」这类问法直接命中）
TRIGRAMS = [
    {"name": "乾", "symbol": "☰", "nature": "天", "de": "健", "family": "父", "body": "首", "animal": "马"},
    {"name": "坤", "symbol": "☷", "nature": "地", "de": "顺", "family": "母", "body": "腹", "animal": "牛"},
    {"name": "震", "symbol": "☳", "nature": "雷", "de": "动", "family": "长男", "body": "足", "animal": "龙"},
    {"name": "巽", "symbol": "☴", "nature": "风", "de": "入", "family": "长女", "body": "股", "animal": "鸡"},
    {"name": "坎", "symbol": "☵", "nature": "水", "de": "陷", "family": "中男", "body": "耳", "animal": "豕"},
    {"name": "离", "symbol": "☲", "nature": "火", "de": "丽", "family": "中女", "body": "目", "animal": "雉"},
    {"name": "艮", "symbol": "☶", "nature": "山", "de": "止", "family": "少男", "body": "手", "animal": "狗"},
    {"name": "兑", "symbol": "☱", "nature": "泽", "de": "悦", "family": "少女", "body": "口", "animal": "羊"},
]

WING_KEEP = {"繫辭上", "繫辭下", "說卦", "序卦", "雜卦"}   # 卦页里没有的部分，彖/象/文言已在卦内

def _line_clean(ln: str) -> str:
    """行级清理：span/粗斜体/转换标记/列表前缀。"""
    ln = re.sub(r"<[^>\n]+>", "", ln)
    ln = re.sub(r"\{\{另\|([^|}]+)[^}]*\}\}", r"\1", ln)   # 异文模板取正选
    ln = re.sub(r"\{\{[^{}]*\}\}", "", ln)                  # 其余模板（校注等）
    ln = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", ln)  # 链接取显示名
    ln = re.sub(r"'+", "", ln)
    ln = re.sub(r"-\{([^{}]*)\}-", r"\1", ln)
    ln = re.sub(r"^[*#:;]+", "", ln).strip()
    return ln

def parse_hexagram(wt: str, no: int, name: str):
    """解析单个卦页 wikitext → 结构化卦对象。"""
    t = wt
    # 分区：易经（卦辞+爻辞）/ 彖 / 象 / 文言
    def sect(start_marks, end_marks):
        """取 start_marks 之后到 end_marks 之前的正文行。"""
        lines = t.splitlines()
        grab, out = False, []
        for ln in lines:
            if any(m in ln for m in start_marks) and not grab:
                grab = True
                continue
            if grab and any(m in ln for m in end_marks):
                break
            if grab:
                out.append(_line_clean(ln))
        return [x for x in out if x]

    jing = sect(["'''易經：'''"], ["'''彖", "'''象", "'''文言"])
    tuan = sect(["'''彖曰：'''"], ["'''象", "'''文言", "{{header2"])
    xiang = sect(["'''象曰：'''"], ["'''彖", "'''文言", "{{header2"])
    wenyan = sect(["'''文言曰：'''"], ["{{header2", "[[Category"])

    # 卦画结构行：File 行之后 「乾下乾上」
    m = re.search(r"\]\]\s*-?\{?([乾坤震巽坎離艮兌])\}?-?下-?\{?([乾坤震巽坎離艮兌])\}?-?上", t)
    structure = f"{t2s(m.group(1))}下{t2s(m.group(2))}上" if m else ""

    # 经文第一行 = 卦辞（可能含「X：」前缀），其余行 = 爻辞
    # 爻位：初九/初六、九二~九五/六二~六五、上九/上六、用九/用六；分隔符有冒号也有逗号
    guaci, yaoci = "", []
    for ln in jing:
        yao = re.match(r"^(初[九六]|[九六][二三四五]|上[九六]|用[九六])[：:，]", ln)
        if yao:
            yaoci.append(ln)
        elif not guaci:
            guaci = re.sub(r"^[^：:]{1,4}[：:]", "", ln)

    full = "" if not structure else name  # full_name 在外面按上下卦组合
    return {
        "no": no, "name": name, "structure": structure,
        "guaci": t2s(guaci),
        "yaoci": [t2s(x) for x in yaoci],
        "tuan": t2s("\n".join(tuan)),
        "daxiang": t2s(xiang[0]) if xiang else "",
        "xiaoxiang": [t2s(x) for x in xiang[1:]],
        "wenyan": t2s("\n".join(wenyan)),
    }

def split_long(text, limit=1400):
    """长段落按句号切段聚合，单段不超过 limit 字（繫辭用）。"""
    paras, cur, cur_len = [], [], 0
    for p in text.split("\n"):
        if cur_len + len(p) > limit and cur:
            paras.append("\n".join(cur))
            cur, cur_len = [], 0
        cur.append(p)
        cur_len += len(p)
    if cur:
        paras.append("\n".join(cur))
    return paras

def norm_yijing():
    d = os.path.join(RAW, "yijing")
    files = sorted(f for f in os.listdir(d) if f.startswith("gua_") and f.endswith(".txt"))
    hexes = []
    seen_nos = []
    for fn in files:
        wt = jload(os.path.join(d, fn))
        # 卦序以页面内容里的「第X卦」标记为准（主页链接顺序不可靠）
        m = re.search(r"第([一二三四五六七八九十]+)卦", wt)
        if not m:
            print(f"  !! {fn} 无「第X卦」标记，跳过")
            continue
        no = cn2num(m.group(1))
        if not (1 <= no <= 64):
            print(f"  !! {fn} 卦序越界: {no}")
            continue
        seen_nos.append(no)
        h = parse_hexagram(wt, no, HEX64[no - 1])
        if not h["guaci"] and not h["yaoci"]:
            print(f"  !! 第{no}卦 {HEX64[no-1]} 经文解析为空，文件 {fn}")
        hexes.append(h)

    missing = [i for i in range(1, 65) if i not in seen_nos]
    if missing:
        print(f"  !! 缺失卦序: {missing}")
    hexes.sort(key=lambda x: x["no"])

    wings = []
    wdir = os.path.join(d)
    for fn in sorted(os.listdir(wdir)):
        if not fn.startswith("wing_"):
            continue
        name = fn[5:-4]
        if name not in WING_KEEP:
            continue
        body = clean_wikitext(jload(os.path.join(wdir, fn)))
        body = t2s(body)
        body = re.sub(r"^周易\s*第[^\n]*卦?\s*", "", body)
        # 剥内部小节标题行（==第一章== 等），clean_wikitext 不处理行级 = 标记
        body = re.sub(r"^\s*=+\s*[^=\n]{1,30}?\s*=+\s*$", "", body, flags=re.M)
        for j, seg in enumerate(split_long(body), 1):
            wings.append({"name": name, "part": j, "body": seg.strip()})

    return {
        "upstream": {"repo": "zh.wikisource.org/周易（含 64 卦子页与十翼）", "crawled": CRAWLED_AT},
        "license": "原文公共领域（先秦经典）；文本录入自中文维基文库（CC BY-SA 4.0 录入版）",
        "trigrams": TRIGRAMS,
        "hexagrams": hexes,
        "wings": wings,
        "usage": {
            "how_to_use": "占得一卦后：卦辞断全卦大势，爻辞对应动爻断具体处境，"
                          "彖传释卦名卦义，大象传（君子以…）给出修身行事方向，"
                          "小象传逐爻补充。问吉凶先看本卦卦辞与动爻爻辞。",
            "boundary": "易经是占筮与哲理文本，卦爻辞为断象依据；"
                        "人生策略层面的解读另有模块 A，人事应用另有模块 D（倪海厦人间道），三者互补不互替。",
        },
    }

# ---------------------------------------------------------------- I 道德经

def norm_daodejing():
    wt = jload(os.path.join(RAW, "daodejing", "wangbi.txt"))
    wt = re.sub(r"<ref[^>]*>.*?</ref>", "", wt, flags=re.S | re.I)   # 引注连内容
    pian = None
    chapters = []
    cur_no, cur_lines = None, []

    def flush():
        if cur_no is not None:
            chapters.append({"no": cur_no, "pian": pian,
                             "text": t2s("\n".join(cur_lines))})

    for ln in wt.splitlines():
        m1 = re.match(r"^=老子《道德經》(上|下)篇=", ln)
        if m1:
            pian = m1.group(1) + "篇"
            continue
        m2 = re.match(r"^==([一二三四五六七八九十]+)章==$", ln.strip())
        if m2:
            flush()
            cur_no, cur_lines = cn2num(m2.group(1)), []
            continue
        # 非章标题（如「==老子道經音義==」「=注釋=」「=跋=」）→ 结束当前章，
        # 否则书后附录/音义/注释会被并进第八十一章
        if cur_no is not None and re.match(r"^=+[^=\n]+=+\s*$", ln.strip()):
            flush()
            cur_no, cur_lines = None, []
            continue
        if cur_no is None:
            continue
        for _ in range(4):                       # 迭代剥 {{*|...}}（内含 -{}- 标记时一轮剥不掉）
            prev = ln
            ln = re.sub(r"-\{T\|[^}]*\}-", "", ln)
            ln = re.sub(r"-\{([^{}]*)\}-", r"\1", ln)
            ln = re.sub(r"\{\{[^{}]*\}\}", "", ln)
            if ln == prev:
                break
        ln = re.sub(r"^[*:;#]+", "", ln).strip()
        if not ln or ln.startswith(("華亭", "晉", "武寧", "Category:", "<")):
            continue
        cur_lines.append(ln)
    flush()

    nos = [c["no"] for c in chapters]
    if nos != list(range(1, 82)):
        print(f"  !! 道德经章节不完整: {len(nos)} 章，缺 {[i for i in range(1,82) if i not in nos][:10]}")

    return {
        "upstream": {"repo": "zh.wikisource.org/道德經 (王弼本)", "crawled": CRAWLED_AT},
        "license": "原文公共领域（先秦经典）；据王弼本录入，正文不含王弼注",
        "chapters": chapters,
        "usage": {
            "how_to_use": "按章引用时标注「道德经·第N章」。上篇（1-37 章）多言道体，下篇（38-81 章）多言德治与处世。",
            "boundary": "道德经为哲学经典，引用时贴合原文章句，避免断章取义；不做占断用途。",
        },
    }

# ---------------------------------------------------------------- J 孙子兵法

def norm_sunzi():
    wt = jload(os.path.join(RAW, "sunzi", "bingfa.txt"))
    wt = re.sub(r"<ref[^>]*>.*?</ref>", "", wt, flags=re.S | re.I)
    chapters, cur_name, cur_lines = [], None, []

    def flush():
        if cur_name:
            chapters.append({"no": 0, "name": t2s(cur_name),
                             "text": t2s("\n".join(cur_lines))})

    for ln in wt.splitlines():
        m = re.match(r"^==\s*(.+?)第([一二三四五六七八九十]+)\s*==\s*$", ln.strip())
        if m:
            flush()
            cur_name, cur_lines = m.group(1).strip(), []
            continue
        # 非篇名的「==…==」标题（如十三篇后的「== 答话 ==」问答附录）
        # → 结束当前篇，避免附录/注释混入正文
        if cur_name is not None and re.match(r"^==+[^=\n]+==+\s*$", ln.strip()):
            flush()
            cur_name, cur_lines = None, []
            continue
        if cur_name is None:
            continue
        for _ in range(4):
            prev = ln
            ln = re.sub(r"-\{T\|[^}]*\}-", "", ln)
            ln = re.sub(r"-\{([^{}]*)\}-", r"\1", ln)
            ln = re.sub(r"\{\{[^{}]*\}\}", "", ln)
            if ln == prev:
                break
        ln = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", ln)
        ln = re.sub(r"^[*#:;]+", "", ln).strip()
        if not ln or ln.startswith(("Category:", "按︰", "按:")):
            continue
        cur_lines.append(ln)
    flush()
    for i, c in enumerate(chapters, 1):
        c["no"] = i

    if len(chapters) != 13:
        print(f"  !! 孙子兵法篇数 {len(chapters)} != 13")

    return {
        "upstream": {"repo": "zh.wikisource.org/孫子兵法", "crawled": CRAWLED_AT},
        "license": "原文公共领域（先秦经典）",
        "chapters": chapters,
        "usage": {
            "how_to_use": "十三篇按主题引用：始计/作战/谋攻/军形/兵势/虚实/军争/九变/行军/地形/九地/火攻/用间。"
                          "引用时标注「孙子兵法·N·篇名」。",
            "boundary": "兵法讲竞争与博弈策略，用于决策类比，不用于占断吉凶。",
        },
    }

# ---------------------------------------------------------------- K 战国策

# 卷文件名：士礼居本 33 卷（東周/西周/秦/齊/楚/趙/魏/韓/燕/宋衛/中山 + 册次）
_GUO_VOL = re.compile(r"^vol_(東周|西周|秦|齊|楚|趙|魏|韓|燕|宋衛|中山)(?:-([一二三四五六]))?\.txt$")

def norm_zhanguoce():
    d = os.path.join(RAW, "zhanguoce")
    vols, selected = [], []
    junk_sections = {"斠勘", "註釋", "注释", "注釋", "音義", "音义", "札記", "札记"}

    # 1) 维基文库士礼居本：按 ==篇名== 切成篇
    for fn in sorted(os.listdir(d)):
        m = _GUO_VOL.match(fn)
        if not m:
            continue
        text = clean_wikitext(jload(os.path.join(d, fn)))
        parts = re.split(r"^==\s*(.+?)\s*==\s*$", text, flags=re.M)
        pieces = []
        for i in range(1, len(parts) - 1, 2):
            # 「===篇名===」被上面的正则连 = 一起捕获，须剥净
            title = parts[i].strip().strip("=").strip()
            body = parts[i + 1].strip()
            # 标题后的校勘注：［校一］…/〔校一〕…（<ref> 内的已随引注剔除）
            title = re.split(r"[〔［【]", title)[0].strip()
            if len(body) < 20:
                continue
            if title in junk_sections:      # 书末斠勘/註釋/音義等附录段，非正文篇
                continue
            pieces.append({"title": t2s(title), "text": t2s(re.sub(r"\n{2,}", "\n", body))})
        if not pieces and len(text) > 200:      # 无篇名标记的卷整卷保留
            pieces = [{"title": "", "text": t2s(text)}]
        if pieces:
            vols.append({"vol": t2s(m.group(1)) + (m.group(2) or ""),
                         "n_pieces": len(pieces), "pieces": pieces})

    # 国别索引页（如「趙」）在有册次卷（趙一~趙四）时剔除，避免重复
    numbered = {v["vol"] for v in vols if v["vol"][-1] in "一二三四五六七八九十"}
    bare_dups = {v["vol"] for v in vols
                 if v["vol"] and v["vol"][-1] not in "一二三四五六七八九十"
                 and any(n.startswith(v["vol"]) and n != v["vol"] for n in numbered)}
    if bare_dups:
        vols = [v for v in vols if v["vol"] not in bare_dups]
        print(f"  剔除国别索引卷: {sorted(bare_dups)}")

    # 卷序按通行本（卷一東周 … 卷十一中山），而非文件名字典序
    guo_order = {"东周": 1, "西周": 2, "秦": 3, "齐": 4, "楚": 5, "赵": 6,
                 "魏": 7, "韩": 8, "燕": 9, "宋卫": 10, "中山": 11}
    ce_num = {c: i for i, c in enumerate("一二三四五六七八九十", 1)}

    def _vol_key(v):
        mm = re.match(r"(.+?)([一二三四五六])?$", v["vol"])
        return (guo_order.get(mm.group(1), 99), ce_num.get(mm.group(2) or "一", 1))

    vols.sort(key=_vol_key)

    n_pieces = sum(v["n_pieces"] for v in vols)
    if len(vols) != 33:
        print(f"  !! 战国策卷数 {len(vols)} != 33")
    if n_pieces < 400:
        print(f"  !! 战国策篇数偏少: {n_pieces}（通行本约 497 篇）")

    # 2) jingdian 精读篇（原文/译文/导读）
    jd = os.path.join(d, "jingdian")
    if os.path.isdir(jd):
        for guo_dir in sorted(os.listdir(jd)):
            gdir = os.path.join(jd, guo_dir)
            if not os.path.isdir(gdir):
                continue
            for fn in sorted(os.listdir(gdir)):
                if not fn.endswith(".md"):
                    continue
                md = jload(os.path.join(gdir, fn))
                mh = re.search(r"原书卷次[：:]\s*([^｜\n]+)", md)
                title_m = re.match(r"#\s*\d*\s*(.+)", md)
                daodu_m = re.search(r"##\s*一、导读\s*\n(.+?)(?=\n##|\Z)", md, re.S)
                paras = re.findall(r"\*\*【原文】\*\*\s*\n(.+?)(?=\n\*\*【|$)", md, re.S)
                selected.append({
                    "guo": t2s(guo_dir.split("-", 1)[-1]),
                    "juan": t2s(mh.group(1).strip()) if mh else "",
                    "title": t2s(title_m.group(1).strip()) if title_m else fn[:-3],
                    "daodu": t2s(re.sub(r"\s+", " ", daodu_m.group(1).strip())) if daodu_m else "",
                    "paras": [t2s(re.sub(r"\s+", "", p.strip())) for p in paras],
                })

    if not vols and not selected:
        print("  !! 战国策两部分数据均为空")

    return {
        "upstream": {"repo": "zh.wikisource.org/戰國策 (士禮居叢書本) + GitHub biechuyangwang/jingdian 精读",
                     "crawled": CRAWLED_AT},
        "license": "原文公共领域（西汉刘向编）；精读篇导读为 jingdian 仓库作者撰述（仓库未声明许可证，仅本地研究用）",
        "vols": vols,
        "n_pieces": n_pieces,
        "selected": selected,
        "usage": {
            "how_to_use": "战国策是纵横家说辞与策士谋略的实录。按国别（西周/东周/秦/齐/楚/赵/魏/韩/燕/宋卫/中山）"
                          "与篇名引用；精读篇另附导读提示其策略要点。",
            "boundary": "策士说辞多有夸张与立场偏向，引用时注意这是游说修辞而非史实陈述。",
        },
    }

# ---------------------------------------------------------------- 主流程

def main():
    os.makedirs(NORM, exist_ok=True)
    for name, fn, outfile in [
        ("H 易经", norm_yijing, "H_yijing.json"),
        ("I 道德经", norm_daodejing, "I_daodejing.json"),
        ("J 孙子兵法", norm_sunzi, "J_sunzi.json"),
        ("K 战国策", norm_zhanguoce, "K_zhanguoce.json"),
    ]:
        print(f"== {name} ==")
        data = fn()
        p = os.path.join(NORM, outfile)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        n = len(data.get("hexagrams", [])) or len(data.get("chapters", [])) or \
            len(data.get("vols", [])) or len(data.get("selected", []))
        print(f"  写入 {p}  主体条目 {n}  ({os.path.getsize(p)/1024:.1f} KB)")

if __name__ == "__main__":
    main()
