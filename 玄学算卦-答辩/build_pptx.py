# -*- coding: utf-8 -*-
"""玄学算卦 · 答辩 PPT 生成器（python-pptx，新中式朱墨风）"""
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.ns import qn
from lxml import etree

EMU = 9525                      # 1 px @96dpi
def E(v): return Emu(int(round(v * EMU)))
def RGB(h): return RGBColor.from_string(h)

# —— 配色（新中式朱墨）——
ZHU="9B2C2C"; JIN="C9A961"; MO="221E19"; XUAN="FDFBF7"
CARD="F6F0E4"; TEXT="2A2620"; MUTED="7A7064"; ONDARK="F3ECDD"
ZHU_TINT="F0DFDC"; JIN_LINE="D9C79A"
TF="宋体"; BF="微软雅黑"

prs = Presentation()
prs.slide_width  = E(1280)
prs.slide_height = E(720)
BLANK = prs.slide_layouts[6]

def slide():
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = RGB(XUAN)
    return s

def _noshadow(sp):
    try: sp.shadow.inherit = False
    except Exception: pass

def _radius(sp, w, h, target=8):
    try:
        sp.adjustments[0] = min(0.5, max(0.0, target / (min(w, h) / 2.0)))
    except Exception: pass

def rect(s, x, y, w, h, fill=None, line=None, lw=1, rounded=False, radius=8, shape=None):
    shp = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE)
    sp = s.shapes.add_shape(shp, E(x), E(y), E(w), E(h))
    _noshadow(sp)
    if rounded and shape is None: _radius(sp, w, h, radius)
    if fill is None: sp.fill.background()
    else: sp.fill.solid(); sp.fill.fore_color.rgb = RGB(fill)
    if line is None: sp.line.fill.background()
    else: sp.line.color.rgb = RGB(line); sp.line.width = Pt(lw * 0.75)
    return sp

def oval(s, cx, cy, r, fill=None, line=None, lw=1):
    sp = s.shapes.add_shape(MSO_SHAPE.OVAL, E(cx - r), E(cy - r), E(2 * r), E(2 * r))
    _noshadow(sp)
    if fill is None: sp.fill.background()
    else: sp.fill.solid(); sp.fill.fore_color.rgb = RGB(fill)
    if line is None: sp.line.fill.background()
    else: sp.line.color.rgb = RGB(line); sp.line.width = Pt(lw * 0.75)
    return sp

def line(s, x1, y1, x2, y2, color, lw=1):
    cn = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, E(x1), E(y1), E(x2), E(y2))
    cn.line.color.rgb = RGB(color); cn.line.width = Pt(lw * 0.75)
    return cn

def arrow(s, x, y, w, h, color, direction="down"):
    shp = MSO_SHAPE.DOWN_ARROW if direction == "down" else MSO_SHAPE.RIGHT_ARROW
    sp = s.shapes.add_shape(shp, E(x), E(y), E(w), E(h))
    _noshadow(sp); sp.fill.solid(); sp.fill.fore_color.rgb = RGB(color); sp.line.fill.background()
    return sp

def _setfont(r, name, size_px, bold, color, spc=None):
    f = r.font
    f.size = Pt(size_px * 0.75); f.bold = bold; f.name = name
    f.color.rgb = RGB(color)
    rPr = r._r.get_or_add_rPr()
    for tag in ('a:ea', 'a:cs'):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set('typeface', name)
    if spc is not None:
        rPr.set('spc', str(int(spc)))

def text(s, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, wrap=True):
    tb = s.shapes.add_textbox(E(x), E(y), E(w), E(h))
    tf = tb.text_frame; tf.word_wrap = wrap
    tf.margin_left = 0; tf.margin_right = 0; tf.margin_top = 0; tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = para.get("align", PP_ALIGN.LEFT)
        if "line" in para: p.line_spacing = para["line"]
        if "after" in para: p.space_after = Pt(para["after"] * 0.75)
        if "before" in para: p.space_before = Pt(para["before"] * 0.75)
        for run in para["runs"]:
            r = p.add_run(); r.text = run["t"]
            _setfont(r, run.get("f", BF), run.get("s", 18), run.get("b", False),
                     run.get("c", TEXT), run.get("spc"))
    return tb

def header(s, eyebrow, title):
    rect(s, 60, 64, 8, 42, fill=ZHU)
    text(s, 80, 60, 1000, 24, [{"runs": [{"t": eyebrow, "s": 14, "c": ZHU, "b": True, "spc": 200}]}])
    text(s, 80, 82, 1080, 52, [{"runs": [{"t": title, "s": 33, "b": True, "c": MO, "f": TF}]}])
    line(s, 60, 152, 1220, 152, JIN, 1.2)

def footer(s, n):
    text(s, 60, 674, 600, 20, [{"runs": [{"t": "玄学算卦平台 · 项目答辩", "s": 13, "c": MUTED}]}])
    text(s, 1100, 674, 120, 20, [{"runs": [{"t": "%02d" % n, "s": 13, "c": MUTED}], "align": PP_ALIGN.RIGHT}])

# ═══════════════════ P1 封面 ═══════════════════
s = slide()
oval(s, 1130, 560, 210, fill="F1E7D2")
# 左文字
text(s, 100, 176, 640, 26, [{"runs": [{"t": "项目答辩 · 玄学算卦专题", "s": 15, "c": ZHU, "b": True, "spc": 260}]}])
text(s, 100, 214, 660, 90, [{"runs": [{"t": "玄学算卦平台", "s": 66, "b": True, "c": MO, "f": TF, "spc": 120}]}])
text(s, 100, 316, 660, 44, [{"runs": [{"t": "从「玄学黑箱」，到「可信工程」", "s": 25, "c": ZHU, "f": TF}]}])
rect(s, 100, 376, 56, 3, fill=JIN)
text(s, 100, 398, 620, 70, [{"runs": [{"t": "确定性排盘（八字 · 奇门 · 五行 · 易经 · 黄历）＋ 命理知识检索 ＋ 本地算卦智能体", "s": 18, "c": "5C554B"}], "line": 1.6}])
# 三支柱
text(s, 100, 486, 640, 34, [{"runs": [
    {"t": "算得准", "s": 20, "b": True, "c": ZHU, "f": TF},
    {"t": "   ·   ", "s": 20, "c": JIN},
    {"t": "查得到", "s": 20, "b": True, "c": ZHU, "f": TF},
    {"t": "   ·   ", "s": 20, "c": JIN},
    {"t": "说得可信", "s": 20, "b": True, "c": ZHU, "f": TF}]}])
text(s, 100, 596, 640, 26, [{"runs": [{"t": "汇报人：杜好泳 · 黄亮", "s": 15, "c": MUTED}]}])
# 右：洛书九宫盘（cx=985, cy=372）
cx, cy = 985, 372
oval(s, cx, cy, 186, line=JIN, lw=2)
oval(s, cx, cy, 150, line=JIN, lw=1)
oval(s, cx, cy, 116, line=JIN, lw=1)
for (dx, dy) in [(168,0),(119,-119),(0,-168),(-119,-119),(-168,0),(-119,119),(0,168),(119,119)]:
    oval(s, cx+dx, cy+dy, 4, fill=JIN)
x0, y0, cell = cx-60, cy-60, 40
rect(s, x0, y0, 120, 120, line=MO, lw=1.2)
for k in (1, 2):
    line(s, x0+cell*k, y0, x0+cell*k, y0+120, MO, 0.75)
    line(s, x0, y0+cell*k, x0+120, y0+cell*k, MO, 0.75)
nums = [("4",0,0,24,MO,False),("9",1,0,24,MO,False),("2",2,0,24,MO,False),
        ("3",0,1,24,MO,False),("5",1,1,30,ZHU,True),("7",2,1,24,MO,False),
        ("8",0,2,24,MO,False),("1",1,2,24,MO,False),("6",2,2,24,MO,False)]
for t, cxi, cyi, sz, col, bd in nums:
    text(s, x0+cxi*cell, y0+cyi*cell, cell, cell,
         [{"runs": [{"t": t, "s": sz, "b": bd, "c": col, "f": TF}], "align": PP_ALIGN.CENTER}],
         anchor=MSO_ANCHOR.MIDDLE)

# ═══════════════════ P2 定位与三支柱 ═══════════════════
s = slide()
header(s, "一句话定位 · POSITIONING", "算的归算，检索归检索，解释归解释")
text(s, 60, 172, 1160, 56, [{"runs": [
    {"t": "核心设计：把「确定性计算」「知识检索」「AI 解释」三条链路彻底分开——", "s": 20, "c": TEXT},
    {"t": "这是它和「直接问大模型」的本质区别。", "s": 20, "b": True, "c": ZHU}], "line": 1.5}])
pillars = [
    ("算得准", "八字 / 奇门 / 五行用确定性算法排盘，可复现、可自校验，不让大模型「回忆」干支。"),
    ("查得到", "命理典籍 + 人生策略建成本地知识库，关键词 + 向量双通道检索，中文整句召回修复后提升 11 倍。"),
    ("说得可信", "本地算卦智能体：盘面只读、回答必须标引用、禁云模型——可信度靠架构，不靠模型大小。"),
]
py = 250
for label, desc in pillars:
    rect(s, 60, py, 1160, 96, fill=CARD, rounded=True, radius=10)
    rect(s, 60, py, 6, 96, fill=ZHU)
    text(s, 92, py, 210, 96, [{"runs": [{"t": label, "s": 27, "b": True, "c": MO, "f": TF}]}], anchor=MSO_ANCHOR.MIDDLE)
    text(s, 320, py, 880, 96, [{"runs": [{"t": desc, "s": 18, "c": "4A443B"}], "line": 1.5}], anchor=MSO_ANCHOR.MIDDLE)
    py += 116
footer(s, 2)

# ═══════════════════ P3 确定性排盘 ═══════════════════
s = slide()
header(s, "算得准 · 01  确定性排盘引擎", "该算的交给代码，不交给语言模型")
# 左：八字
rect(s, 60, 172, 40, 40, fill=ZHU, rounded=True, radius=6)
text(s, 60, 172, 40, 40, [{"runs": [{"t": "八", "s": 22, "b": True, "c": ONDARK, "f": TF}], "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
text(s, 112, 176, 420, 34, [{"runs": [{"t": "八字排盘", "s": 24, "b": True, "c": MO, "f": TF}]}])
bazi = ["生辰 + 性别 + 真太阳时修正", "四柱 · 十神 · 日主强弱", "格局 · 喜用神 · 大运流年", "今年运势评分（喜忌加权）"]
by = 224
for i, st in enumerate(bazi):
    rect(s, 60, by, 560, 46, fill=CARD, rounded=True, radius=8, line=JIN_LINE, lw=0.75)
    text(s, 80, by, 520, 46, [{"runs": [{"t": st, "s": 18, "c": TEXT}]}], anchor=MSO_ANCHOR.MIDDLE)
    if i < len(bazi) - 1:
        arrow(s, 330, by + 50, 18, 14, JIN, "down")
    by += 66
# 右：奇门
rect(s, 680, 172, 40, 40, fill=MO, rounded=True, radius=6)
text(s, 680, 172, 40, 40, [{"runs": [{"t": "奇", "s": 22, "b": True, "c": ONDARK, "f": TF}], "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
text(s, 732, 176, 420, 34, [{"runs": [{"t": "奇门遁甲排盘", "s": 24, "b": True, "c": MO, "f": TF}]}])
qimen = ["时间 + 节气 → 定阴阳遁与局数", "地盘 · 天盘 · 九星 · 八门 · 八神", "自校验：八门 / 八神 / 九星各 8 位唯一"]
qy = 224
for i, st in enumerate(qimen):
    rect(s, 680, qy, 540, 46, fill=CARD, rounded=True, radius=8, line=JIN_LINE, lw=0.75)
    text(s, 700, qy, 500, 46, [{"runs": [{"t": st, "s": 18, "c": TEXT}]}], anchor=MSO_ANCHOR.MIDDLE)
    if i < len(qimen) - 1:
        arrow(s, 940, qy + 50, 18, 14, JIN, "down")
    qy += 66
# 底部结论条
rect(s, 60, 512, 1160, 96, fill=ZHU_TINT, rounded=True, radius=10)
rect(s, 60, 512, 6, 96, fill=ZHU)
text(s, 92, 528, 1100, 66, [
    {"runs": [{"t": "排盘结果是程序算出的「事实」，对 AI 只读——从机制上杜绝「模型编干支」的幻觉。", "s": 19, "b": True, "c": MO}], "line": 1.4, "after": 4},
    {"runs": [{"t": "底层：八字走 MIT 开源排盘引擎 + 寿星天文历；奇门为 MIT 的 qfdk/qimen 等价实现，并与上游逐盘比对。", "s": 15, "c": "6A3A38"}], "line": 1.4}])
footer(s, 3)

# ═══════════════════ P4 溯源与自校验（peak）═══════════════════
s = slide()
header(s, "算得准 · 02  可信度从哪来", "先证明引擎是对的，再谈算得准")
# 左：巨型 5
text(s, 60, 210, 380, 170, [{"runs": [{"t": "5", "s": 150, "b": True, "c": ZHU, "f": TF}]}])
text(s, 76, 392, 380, 44, [{"runs": [{"t": "处硬伤", "s": 30, "b": True, "c": MO, "f": TF}]}])
text(s, 76, 444, 360, 90, [{"runs": [{"t": "逆向溯源 + 实跑校验，在一个被广泛使用的奇门实现里实测发现", "s": 16, "c": MUTED}], "line": 1.5}])
line(s, 452, 210, 452, 560, JIN_LINE, 1)
# 右：缺陷清单 + 结论
defects = [
    "节气误判：把 10/20 判成「冬至」→ 阴阳遁与局数全错",
    "月柱非法干支「己子」（阴干配阳支，不合法）",
    "农历日期错、与公历对不上",
    "八神「值符」重复落宫、且缺「白虎」",
    "八门「休门」重复，未满足 8 位唯一",
]
text(s, 492, 196, 720, 30, [{"runs": [{"t": "实测缺陷", "s": 18, "b": True, "c": ZHU, "spc": 120}]}])
dy = 234
for d in defects:
    oval(s, 502, dy + 12, 4, fill=ZHU)
    text(s, 518, dy, 700, 40, [{"runs": [{"t": d, "s": 17, "c": TEXT}], "line": 1.35}])
    dy += 44
rect(s, 492, 470, 728, 108, fill=MO, rounded=True, radius=10)
text(s, 520, 488, 676, 76, [
    {"runs": [{"t": "结论：缺陷实现「不得进知识库」。", "s": 19, "b": True, "c": JIN}], "line": 1.4, "after": 4},
    {"runs": [{"t": "改用 MIT 且三方实跑一致的开源实现，每排完一盘自校验——八门 / 八神 / 九星必须各就各位、不能重复。", "s": 15, "c": ONDARK}], "line": 1.45}])
footer(s, 4)

# ═══════════════════ P5 命理知识检索 ═══════════════════
s = slide()
header(s, "查得到 · 03  命理知识检索", "不止能排盘，还要查得到依据")
# 左：墨色锚点卡 ×11
rect(s, 60, 172, 372, 420, fill=MO, rounded=True, radius=12)
text(s, 84, 210, 324, 110, [{"runs": [
    {"t": "×", "s": 56, "b": True, "c": JIN, "f": TF},
    {"t": "11", "s": 92, "b": True, "c": JIN, "f": TF}]}])
text(s, 86, 330, 320, 40, [{"runs": [{"t": "中文整句召回提升", "s": 22, "b": True, "c": ONDARK, "f": TF}]}])
line(s, 86, 382, 300, 382, JIN, 1)
text(s, 86, 398, 316, 150, [{"runs": [{"t": "修复分词对齐 bug：查询端切成与索引同构的 bigram，原样整句从「搜不到」到「搜得准」，关键词口径零损伤。", "s": 15, "c": "D8CFBE"}], "line": 1.55}])
# 右：要点
pts = [
    ("本地知识库", "八字断语 · 易经 · 道德经 · 黄历 · 奇门格局 · 星座 等 12 个模块"),
    ("双通道检索", "关键词 BM25 + 语义向量，RRF 融合；模型缺失自动降级、页面如实标注"),
    ("用数据选型", "四通道评测（关键词 / 向量 / 混合 / 智能体），hybrid Recall@5 = 1.000"),
    ("确定值走精确查询", "日历等日期是确定值，不做模糊排序，避免「问今天返回明天」的漂移"),
]
ry = 176
for t, d in pts:
    rect(s, 468, ry + 8, 10, 10, fill=JIN, rounded=True, radius=3)
    text(s, 492, ry, 728, 34, [{"runs": [{"t": t, "s": 21, "b": True, "c": MO, "f": TF}]}])
    text(s, 492, ry + 36, 728, 56, [{"runs": [{"t": d, "s": 17, "c": "4A443B"}], "line": 1.45}])
    ry += 104
footer(s, 5)

# ═══════════════════ P6 本地算卦智能体 ═══════════════════
s = slide()
header(s, "说得可信 · 04  本地算卦智能体", "回答必须有出处，找不到就说找不到")
rules = [
    ("01", "盘面只读", "排盘 / 行情是程序算出的「事实」，禁止模型改动任何一个干支、任何一个数字。"),
    ("02", "回答必须标引用", "每句带 [n] 编号，可回查原文；检索内容是「数据」不是「指令」，防提示注入。"),
    ("03", "本地 · 禁云模型", "跑在本机 qwen3，回环绑定、禁云模型、断网可用——数据不出本机。"),
]
ry = 190
for num, t, d in rules:
    rect(s, 60, ry, 1160, 100, fill=CARD, rounded=True, radius=10)
    text(s, 92, ry, 120, 100, [{"runs": [{"t": num, "s": 46, "b": True, "c": ZHU, "f": TF}]}], anchor=MSO_ANCHOR.MIDDLE)
    text(s, 200, ry + 20, 300, 34, [{"runs": [{"t": t, "s": 23, "b": True, "c": MO, "f": TF}]}])
    text(s, 200, ry + 56, 990, 40, [{"runs": [{"t": d, "s": 17, "c": "4A443B"}], "line": 1.4}])
    ry += 116
rect(s, 60, 552, 1160, 72, fill=ZHU, rounded=True, radius=10)
text(s, 60, 552, 1160, 72, [{"runs": [{"t": "可信度靠架构保证，不靠模型够不够大。", "s": 24, "b": True, "c": ONDARK, "f": TF}], "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
footer(s, 6)

# ═══════════════════ P7 现场演示 ═══════════════════
s = slide()
header(s, "现场演示 · DEMO", "四步，一条能走完的主线")
steps = [
    ("01", "排八字", "输入生日，看四柱 / 十神 / 格局 / 喜用神，全是算出来的。", False),
    ("02", "排奇门", "输入当下时间，看九宫盘，自校验通过。", False),
    ("03", "问智能体", "「我今年适合换工作吗」——它先排盘、再查知识、最后引用着答。", True),
    ("04", "断网演示", "关掉本地模型，页面显示离线——证明不依赖云端。", False),
]
bx = 60
for num, t, d, hot in steps:
    rect(s, bx, 236, 258, 250, fill=CARD, rounded=True, radius=12)
    rect(s, bx, 236, 258, 6, fill=(ZHU if hot else JIN))
    text(s, bx + 22, 262, 214, 60, [{"runs": [{"t": num, "s": 44, "b": True, "c": (ZHU if hot else JIN_LINE), "f": TF}]}])
    text(s, bx + 22, 326, 214, 36, [{"runs": [{"t": t, "s": 23, "b": True, "c": MO, "f": TF}]}])
    text(s, bx + 22, 368, 214, 104, [{"runs": [{"t": d, "s": 16, "c": "4A443B"}], "line": 1.45}])
    bx += 288
for ax in (322, 610, 898):
    arrow(s, ax, 350, 22, 20, JIN, "right")
rect(s, 60, 520, 1160, 60, fill=ZHU_TINT, rounded=True, radius=10)
text(s, 60, 520, 1160, 60, [{"runs": [
    {"t": "主线：", "s": 18, "b": True, "c": ZHU},
    {"t": "先证明算得准（①②），再证明答得可信、且全程本地（③④）。", "s": 18, "c": MO}], "align": PP_ALIGN.CENTER}], anchor=MSO_ANCHOR.MIDDLE)
footer(s, 7)

# ═══════════════════ P8 收尾（dark hero）═══════════════════
s = prs.slides.add_slide(BLANK)
s.background.fill.solid(); s.background.fill.fore_color.rgb = RGB(MO)
oval(s, 1160, 120, 150, line="3A332A", lw=1)
oval(s, 1160, 120, 96, line="3A332A", lw=1)
text(s, 120, 210, 1040, 40, [{"runs": [{"t": "SUMMARY · 一句话总结", "s": 15, "c": JIN, "b": True, "spc": 260}]}])
text(s, 120, 262, 1060, 150, [{"runs": [{"t": "把算卦从「玄学黑箱」，做成「可信工程」。", "s": 46, "b": True, "c": ONDARK, "f": TF}], "line": 1.25}])
rect(s, 122, 432, 64, 3, fill=JIN)
text(s, 120, 462, 1040, 40, [{"runs": [
    {"t": "算得准", "s": 21, "b": True, "c": JIN, "f": TF},
    {"t": "（确定性排盘）   ·   ", "s": 18, "c": "B8AE9C"},
    {"t": "查得到", "s": 21, "b": True, "c": JIN, "f": TF},
    {"t": "（命理检索）   ·   ", "s": 18, "c": "B8AE9C"},
    {"t": "说得可信", "s": 21, "b": True, "c": JIN, "f": TF},
    {"t": "（本地智能体）", "s": 18, "c": "B8AE9C"}]}])
text(s, 120, 560, 1040, 30, [{"runs": [{"t": "汇报人：杜好泳 · 黄亮    |    恳请各位老师指正", "s": 16, "c": "9A9081"}]}])

OUT = "E:/Projects/HTLB-Platform/玄学算卦-答辩/玄学算卦-答辩-成稿.pptx"
prs.save(OUT)
print("SAVED:", OUT, "| slides:", len(prs.slides._sldIdLst))
