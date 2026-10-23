# -*- coding: utf-8 -*-
"""
构建 datasets/normalized/E_qimen.json —— 奇门遁甲知识模块（RAG 的 E 类）。

数据来源（两处，均已本地化）：
  S1  MartingKing/AAAI  app/src/main/assets/{aaa,bamen,bashen,jiuxing}.txt
      → 81 奇仪格局 / 八门详解 / 八神详解 / 九星详解（解释充分，适合做正文）
  S2  dglijin-oss/chinese-metaphysics-skills  qimen-pan-skill/references/奇门基础知识.md
      → 概述 / 阴阳遁规则 / 用神速查 / 吉凶格局 / 断卦要点（速查表，适合做命中）
  S3  datasets/normalized/luopan_model.json
      → 九宫底盘（洛书/五行/地支）/ 十二长生表 / 八门九星生克表 / 排盘参数

分类（kind）：
  concept 概念 / dun_rule 阴阳遁 / palace 九宫 / star 九星 / gate 八门 / spirit 八神
  geju 奇仪格局(81) / yongshen 用神速查 / duangua 断卦要点 / zhangsheng 十二长生
  shengke 生克 / algorithm 排盘算法
"""
import os, re, json, glob

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

AAAI = r"E:\Projects\AAAI_qimen\app\src\main\assets"
QM_SKILL = os.path.join(ROOT, "datasets", "raw", "chinese-metaphysics-skills", "qimen-pan-skill")
OUT = os.path.join(ROOT, "datasets", "normalized", "E_qimen.json")

def parse_entries(path):
    """解析 #名#正文 格式；同行内嵌的 #xxx# 保留在正文里。"""
    out = []
    cur = None
    for line in open(path, encoding="utf-8", errors="replace").read().splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            m = re.match(r"#([^#]+)#(.*)$", line)
            if m:
                cur = {"name": m.group(1).strip(), "body": m.group(2).strip()}
                out.append(cur)
                continue
        if cur is not None:
            cur["body"] = (cur["body"] + "\n" + line).strip()
    return [e for e in out if e["body"]]

def parse_md_tables(text):
    """抽取 markdown 表格为 [{header:[...], rows:[[...]]}]"""
    tables, cur = [], []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            cur.append(cells)
        else:
            if len(cur) >= 2:
                tables.append({"header": cur[0], "rows": cur[2:]})
            cur = []
    if len(cur) >= 2:
        tables.append({"header": cur[0], "rows": cur[2:]})
    return tables

def md_sections(text):
    """按 ## 标题切段"""
    secs, cur_name, cur = {}, "", []
    for line in text.splitlines():
        if line.startswith("## "):
            if cur_name:
                secs[cur_name] = "\n".join(cur).strip()
            cur_name, cur = line[3:].strip(), []
        else:
            cur.append(line)
    if cur_name:
        secs[cur_name] = "\n".join(cur).strip()
    return secs

# ---------------------------------------------------------------- S1 assets
geju, gates, spirits, stars = [], [], [], []
for e in parse_entries(os.path.join(AAAI, "aaa.txt")):
    nm = e["name"]
    if len(nm) == 2:
        geju.append({"key": nm, "tianpan": nm[0], "dipan": nm[1],
                     "name": "", "body": e["body"]})
# 从正文里抽出格局名（“叫XXX”“名为XXX”“谓XXX”）
for g in geju:
    m = re.search(r"[“\"]([\u4e00-\u9fff]{2,7})[”\"]", g["body"])
    if not m:
        m = re.search(r"(?:叫|名为|名叫|谓|称为)([\u4e00-\u9fff]{2,7})", g["body"])
    g["name"] = m.group(1) if m else g["key"]

for e in parse_entries(os.path.join(AAAI, "bamen.txt")):
    gates.append({"name": e["name"], "body": e["body"]})
for e in parse_entries(os.path.join(AAAI, "bashen.txt")):
    spirits.append({"name": e["name"], "body": e["body"]})
for e in parse_entries(os.path.join(AAAI, "jiuxing.txt")):
    stars.append({"name": e["name"], "body": e["body"]})

# ---------------------------------------------------------------- S2 基础知识
md_path = os.path.join(QM_SKILL, "references", "奇门基础知识.md")
md_text = open(md_path, encoding="utf-8", errors="replace").read() if os.path.exists(md_path) else ""
secs = md_sections(md_text)
tables = parse_md_tables(md_text)

# 概述
overview = secs.get("一、奇门遁甲概述", "")
# 八门/九星/八神速查表（取 md 里的紧凑表）
quick = {"gate": [], "star": [], "spirit": []}
for t in tables:
    h = "".join(t["header"])
    if "门名" in h and "吉凶" in h:
        quick["gate"] = [dict(zip(t["header"], r)) for r in t["rows"]]
    elif "星名" in h and "吉凶" in h:
        quick["star"] = [dict(zip(t["header"], r)) for r in t["rows"]]
    elif "神名" in h and "吉凶" in h:
        quick["spirit"] = [dict(zip(t["header"], r)) for r in t["rows"]]
    elif "所问事项" in h:
        quick["yongshen"] = [dict(zip(t["header"], r)) for r in t["rows"]]
# 阴阳遁规则表
dun_rules = []
for t in tables:
    h = "".join(t["header"])
    if "节气" in h and "局数" in h:
        for r in t["rows"]:
            dun_rules.append(dict(zip(t["header"], r)))
# 吉凶格局表
geju_special = []
for t in tables:
    h = "".join(t["header"])
    if "格局名" in h:
        for r in t["rows"]:
            geju_special.append(dict(zip(t["header"], r)))
# 断卦要点
duangua = [re.sub(r"^\d+[\.、]\s*", "", l).strip()
           for l in secs.get("八、断卦要点", "").splitlines()
           if re.match(r"^\d+[\.、]", l.strip())]

# ---------------------------------------------------------------- S3 罗盘模型
LM = json.load(open(os.path.join(ROOT, "datasets", "normalized", "luopan_model.json"),
                    encoding="utf-8"))
sp = LM["spatial_core"]
palaces = []
for i, p in enumerate(sp["palaces"]):
    palaces.append({
        "name": p, "luoshu": sp["luoshu_numbers"][i], "wuxing": sp["palace_wuxing"][i],
        "dizhi": sp["palace_dizhi"][i] or "（中宫寄宫）", "direction": sp["directions"][i],
    })

# 排盘算法步骤（来自 1:1 移植源码的结论，写成可读步骤）
algorithm = [
    {"step": 1, "name": "求四柱", "text": "由公历时刻用 lunar-python 求年/月/日/时四柱干支。"},
    {"step": 2, "name": "定节气与阴阳遁", "text": "以节气定阴阳遁：冬至后至芒种为阳遁，夏至后至大雪为阴遁。判据是当前时刻是否落在当年夏至与冬至之间。"},
    {"step": 3, "name": "定三元", "text": "三元分上元、中元、下元，各主五日，共十五日一个节气。本库复现的作者实现以日柱六十甲子序号除以五查表定三元。"},
    {"step": 4, "name": "定局数", "text": "按节气三元定局表取局数，共十八遁局（阳遁一至九、阴遁九至一）。"},
    {"step": 5, "name": "排地盘三奇六仪", "text": "阳遁自局数宫起顺布戊己庚辛壬癸丁丙乙；阴遁自局数宫起逆布。甲隐于六仪之下，中五宫寄于坤二宫。"},
    {"step": 6, "name": "定时旬与旬首", "text": "时柱定旬，得六甲旬首所带之仪（甲子戊、甲戌己、甲申庚、甲午辛、甲辰壬、甲寅癸）。"},
    {"step": 7, "name": "定值符值使", "text": "值符星取旬首落宫原位九星；值使门取旬首落宫原位八门。"},
    {"step": 8, "name": "转天盘", "text": "时干落宫决定转动量，天盘九星与三奇六仪同量旋转；时干为甲时以当旬之仪代替。"},
    {"step": 9, "name": "排八门人盘", "text": "值使门自旬首宫起，依阴阳遁顺逆数至时辰宫，余门依休生伤杜景死惊开之序布开。"},
    {"step": 10, "name": "排八神神盘", "text": "值符起于旬首宫，阳遁顺行、阴遁逆行布值符腾蛇太阴六合白虎玄武九地九天。"},
]

data = {
    "module": "E",
    "name": "奇门遁甲",
    "upstream": {
        "assets": {"repo": "https://github.com/MartingKing/AAAI", "local": r"E:\Projects\AAAI_qimen",
                   "path": "app/src/main/assets", "files": ["aaa.txt", "bamen.txt", "bashen.txt", "jiuxing.txt"],
                   "license": "仓库未见 LICENSE 文件，需向上游核实；仅本地学习研究用"},
        "basics": {"repo": "https://github.com/dglijin-oss/chinese-metaphysics-skills",
                   "path": "qimen-pan-skill/references/奇门基础知识.md",
                   "license": "见上游 LICENSE"},
        "model": {"path": "datasets/normalized/luopan_model.json",
                  "derived_from": "MartingKing/AAAI + MartingKing/xuanxueapp 源码逆向"},
    },
    "concepts": [
        {"name": "三式之首", "text": "奇门遁甲是中国古代最高层次的预测学，与太乙神数、大六壬并称“三式”，为三式之首。"},
        {"name": "三奇", "text": "三奇指乙、丙、丁，为日奇、月奇、星奇，是奇门遁甲中最为吉利的三干。"},
        {"name": "六仪", "text": "六仪指戊、己、庚、辛、壬、癸。遁甲即把甲木隐于六仪之下，故有甲子戊、甲戌己、甲申庚、甲午辛、甲辰壬、甲寅癸六旬之首。"},
        {"name": "八门", "text": "八门为休、生、伤、杜、景、死、惊、开，代表人盘，主人事。"},
        {"name": "九星", "text": "九星为天蓬、天芮、天冲、天辅、天禽、天心、天柱、天任、天英，代表天盘，主天时。"},
        {"name": "八神", "text": "八神为值符、腾蛇、太阴、六合、白虎、玄武、九地、九天，代表神盘，主暗助与阻碍。"},
        {"name": "阴阳遁", "text": "冬至后阳气生为阳遁，局数顺布；夏至后阴气生为阴遁，局数逆布。共十八遁局。"},
        {"name": "伏吟", "text": "天盘干与地盘干同位（如戊加戊）名为伏吟，主凡事不利、道路闭塞，以守为好。"},
        {"name": "反吟", "text": "天盘干落于地盘干之对冲宫名为反吟，主事有反复、变动不居。"},
        {"name": "值符值使", "text": "值符为天盘值班九星，值使为人盘值班八门，二者由时柱所落之旬决定，是断局先看的两个要素。"},
    ],
    "dun_rules": dun_rules,
    "palaces": palaces,
    "magic_square": {"numbers": sp["luoshu_numbers"], "constant": 15,
                     "check": sp["magic_square_check"]},
    "stars": stars, "gates": gates, "spirits": spirits,
    "quick_tables": quick,
    "geju": geju,
    "geju_special": geju_special,
    "duangua": duangua,
    "zhangsheng": LM["zhangsheng_12"],
    "zhangsheng_table": LM["zhangsheng_table"],
    "shengke": {"bamen": LM["bamen_shengke"], "jiuxing": LM["jiuxing_shengke"]},
    "state_space": LM["derived_params"],
    "algorithm": algorithm,
    "jieqi_engine": LM["jieqi_engine"],
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("[OK]", OUT, os.path.getsize(OUT), "bytes")
print(f"  concepts      {len(data['concepts']):>4}")
print(f"  dun_rules     {len(data['dun_rules']):>4}")
print(f"  palaces       {len(data['palaces']):>4}")
print(f"  stars         {len(data['stars']):>4}  {[s['name'] for s in data['stars']]}")
print(f"  gates         {len(data['gates']):>4}  {[g['name'] for g in data['gates']]}")
print(f"  spirits       {len(data['spirits']):>4}  {[s['name'] for s in data['spirits']]}")
print(f"  geju(81)      {len(data['geju']):>4}")
print(f"  geju_special  {len(data['geju_special']):>4}")
print(f"  quick_gate    {len(quick.get('gate', [])):>4}")
print(f"  quick_star    {len(quick.get('star', [])):>4}")
print(f"  quick_spirit  {len(quick.get('spirit', [])):>4}")
print(f"  yongshen      {len(quick.get('yongshen', [])):>4}")
print(f"  duangua       {len(data['duangua']):>4}")
print(f"  algorithm     {len(data['algorithm']):>4}")
print("\n格局名抽取抽查:")
for g in data["geju"][:8]:
    print(f"  {g['key']} → {g['name']}  | {g['body'][:40]}")
