# -*- coding: utf-8 -*-
"""
算卦智能体 · 上下文装配层
=========================
把「确定性计算」与「语义检索」缝在一起，产出可直接喂 LLM 的 prompt 块。

数据流：
    出生时间 ──> fortune_api.paipan()  ──> 命盘（算出来的，不可篡改）
                        │
                        ├─ 格局 / 喜用神 / 强弱 ──> rag_search(C) 断语
                        │
    用户问题 ─────────────────────────────> rag_search(A) 人生策略
                                                  │
                                                  v
                                          组装上下文 + 防幻觉约束

命令行:
    python tools/agent_bridge.py 1990-05-15T14:30 --gender male --lng 116.4 -q "今年适合换工作吗"
"""
import os
import re
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fortune_api import paipan, to_text          # noqa: E402
from rag_search import search, expand_query      # noqa: E402
import wuxing_persona as WX                        # noqa: E402

# 口语问句里的时间词 / 疑问语气词会生成大量低区分度 bigram，
# 把「换工作」这类强特征词的 BM25 权重冲淡，导致召回跑偏。
_Q_NOISE = re.compile(
    r"(今年|明年|后年|去年|最近|近期|这段时间|当下|目前|现在"
    r"|请问|问一下|我想|我想要|我打算|我准备|我该怎么"
    r"|适不适合|适合|可以|能不能|要不要|该不该|值不值|会不会"
    r"|怎么样|怎么办|如何|如何是好|求解|帮我看看|看看"
    r"|吗|呢|啊|吧|呀|请问|[，。！？,.!?\s]+$)")


def clean_query(q: str) -> str:
    """把「今年适合换工作吗」洗成「换工作」。清洗后过短则回退原句。"""
    if not q:
        return q
    s = _Q_NOISE.sub("", q).strip()
    # 去掉残留的标点与孤立虚词
    s = re.sub(r"^[的地得是与有了在和就也都而及与]+", "", s).strip()
    return s if len(s) >= 2 else q

# 防幻觉约束：这几条是硬规矩，跟 md 数据集里
# FANzR-arch/Numerologist_skills、qianye-wuyu/yueyuan-bazi 的思路一致
SYSTEM_RULES = """【回答约束 — 必须遵守】
1. 命盘数据（四柱、十神、强弱、格局、喜用神、大运、流年）是程序算出来的，
   一律照用，**禁止凭记忆改任何干支、数字或神煞**。算不出来就说算不出来。
2. 引用【断语参考】时，必须带上它的来源编号，格式如「据 C·bazi-pan-skill::DUAN_YU_KU.事业.正官」。
3. 引用【人生策略】时，必须带上节条号，格式如「第19节第4条」，并说明证据等级（A/B/C）。
4. 断语与策略只是参考，不是定论。涉及医疗、法律、投资、重大人生决策的，
   明确提示用户去看专业机构或原始出处，不要替用户下结论。
5. 不作绝对化断言（「一定会」「必定破财」这类），改用倾向性表述。
6. 上下文里没有的内容，不要编。宁可说「这块数据里没有」。
"""


def _duanyu_queries(r: dict):
    """从命盘反推该去检索哪些断语。"""
    qs = []
    pat = r.get("pattern") or {}
    if isinstance(pat, dict) and pat.get("name"):
        qs.append(pat["name"])
    ys = r.get("yongshen") or {}
    if isinstance(ys, dict) and ys.get("yong"):
        y = ys["yong"]
        y = y[0] if isinstance(y, (list, tuple)) and y else y
        qs.append(f"喜用神 {y}")
    st = r.get("strength") or {}
    if isinstance(st, dict) and st.get("label"):
        qs.append(f"日主{st['label']}")
    tg = r.get("ten_gods") or {}
    for pos, v in tg.items():
        if isinstance(v, str) and v:
            qs.append(v)
            break
    return qs[:4]


def build_agent_context(birth, gender="male", lng=None, city=None,
                        question=None, topk_dy=4, topk_life=5,
                        topk_gua=3, grade=None, lang="zh"):
    """装配完整上下文。返回 (命盘文本, 上下文字符串)。"""
    r = paipan(birth, gender=gender, longitude=lng, city=city)
    pan_text = to_text(r, verbose=True)

    blocks = [SYSTEM_RULES, "", "## 一、命盘（程序计算，不可篡改）", "", pan_text]

    # ---- 断语参考（C 模块）
    dy_hits, seen = [], set()
    for q in _duanyu_queries(r):
        for h in search(q, module="C", top_k=topk_dy):
            if h["chunk_id"] in seen:
                continue
            seen.add(h["chunk_id"])
            dy_hits.append(h)
    if dy_hits:
        lines = ["", "## 二、断语参考（检索所得，引用时必须标注来源）", ""]
        for h in dy_hits[:topk_dy * 2]:
            cite = h["meta"].get("table") or h["chunk_id"]
            lines.append(f"- [{cite}] {h['body'][:200]}")
        blocks.extend(lines)

    # ---- 人生策略（A 模块）
    if question:
        cq = expand_query(clean_query(question))
        life, seen_l = [], set()

        def _collect(q):
            if not q:
                return
            for h in search(q, module="A", grade=grade, top_k=topk_life):
                if h["chunk_id"] in seen_l:
                    continue
                seen_l.add(h["chunk_id"])
                life.append(h)

        _collect(cq)
        # 原查询只在召回不足时才兜底 —— 带着时间词/语气词去检索会引入噪声
        # （例如「工作室」被「工作」误伤，于是医美那条被翻出来）。
        if len(life) < topk_life and cq != question:
            _collect(question)
        # 证据等级高的优先：同等问题下 A 级证据比 C 级更该被引用
        _g = {"A": 0, "B": 1, "C": 2}
        life.sort(key=lambda h: (_g.get(h["meta"].get("grade"), 3), -h["score"]))
        life = life[:topk_life]
        if life:
            lines = ["", "## 三、人生策略（循证，引用时必须标注节条号与证据等级）", ""]
            for h in life:
                m = h["meta"]
                cite = m.get("cite") or h["chunk_id"]
                # 节导语没有证据等级/口径；建议条目一定有，分开渲染避免输出「?」
                if m.get("grade"):
                    tag = (f"{cite}｜证据{m['grade']}｜口径{m.get('scope','—')}"
                           f"｜性价比{m.get('ratio','—')}")
                else:
                    tag = f"{h['title']}（章节导语）"
                lines.append(f"- [{tag}] {h['title'].split('—')[-1].strip()}")
                lines.append(f"    {h['body'][:300]}")
                if m.get("sources"):
                    lines.append(f"    出处：{str(m['sources'])[:120]}")
            blocks.extend(lines)

    # ---- 五行卦象参照（D 模块，倪师《天纪》观点）
    if question:
        dq = clean_query(question)
        gua, seen_g = [], set()
        for h in search(dq, module="D", top_k=topk_gua):
            if h["chunk_id"] in seen_g:
                continue
            seen_g.add(h["chunk_id"])
            gua.append(h)
        if gua:
            lines = ["", "## 四、五行卦象参照（倪师《天纪》观点，非客观事实）", "",
                     "以下为传统术数的人事参照，仅供文化对照，不得当作事实或决策依据：", ""]
            for h in gua[:topk_gua]:
                lines.append(f"- [{h['chunk_id']}] {h['title']}")
                lines.append(f"    {h['body'][:200]}")
            blocks.extend(lines)

    # ---- 五行人格（日主五行 -> 十四主星，复用已排好的命盘）
    try:
        wx = WX.persona_from_paipan(r)
        if wx.get("day_master_wuxing"):
            lines = ["", "## 五、五行人格（日主五行推导，非心理测评）", "",
                     "以下由日主五行推导，属传统术数文化参照，不可作诊断依据：", ""]
            lines.append("- 日主：%s（五行：%s）｜强弱：%s" % (
                wx["day_master"], wx["day_master_wuxing"], wx["strength_label"]))
            ys = wx["yongshen"]
            lines.append("- 喜用神：用 %s　喜 %s　忌 %s（%s）" % (
                ys.get("yong"), ys.get("xi"), ys.get("ji"), ys.get("method")))
            lines.append("- 五行分布：%s%s" % (
                " ".join("%s%d" % (w, wx["wuxing_count"][w])
                         for w in ("木", "火", "土", "金", "水")),
                ("｜缺 " + "、".join(wx["missing_wuxing"])) if wx["missing_wuxing"] else ""))
            lines.append("- 对应主星（五行属 %s）：%s" % (
                wx["day_master_wuxing"],
                "；".join("%s——%s" % (s["name"], s["feature"]) for s in wx["matched_stars"])))
            lines.append("- 意象：%s" % wx["image"])
            lines.append("- 建议：%s" % wx["hint"])
            blocks.extend(lines)
    except Exception:
        # 五行人格推导失败不影响其他段落
        pass

    blocks.extend(["", "## 六、请回答", "",
                   f"用户问题：{question or '（未提出具体问题，请给出命盘解读）'}", "",
                   "要求：先复述命盘关键结论，再结合断语、五行人格与人生策略作答；"
                   "五行卦象与五行人格属传统术数文化参照，须明确标注、不得当作事实；"
                   "每一条判断都要能追溯到上面的编号。"])
    return pan_text, "\n".join(blocks)


def main():
    ap = argparse.ArgumentParser(description="算卦智能体上下文装配")
    ap.add_argument("birth", help="出生时间，如 1990-05-15T14:30")
    ap.add_argument("--gender", default="male")
    ap.add_argument("--lng", type=float)
    ap.add_argument("--city")
    ap.add_argument("-q", "--question", help="用户问题")
    ap.add_argument("--grade", choices=["A", "B", "C"], help="只要该证据等级的人生策略")
    ap.add_argument("--pan-only", action="store_true", help="只输出命盘，不做检索")
    a = ap.parse_args()

    if a.pan_only:
        print(to_text(paipan(a.birth, gender=a.gender, longitude=a.lng, city=a.city),
                      verbose=True))
        return
    _pan, ctx = build_agent_context(a.birth, gender=a.gender, lng=a.lng,
                                    city=a.city, question=a.question, grade=a.grade)
    print(ctx)


if __name__ == "__main__":
    main()
