# -*- coding: utf-8 -*-
"""
HTLB RAG 检索接口
================
关键词通道（FTS5 + 中文 bigram + BM25）。零第三方依赖，可被智能体直接 import。

命令行:
    python tools/rag_search.py "查询词" [-k 5] [--module A]  # 模块可选 A/B/C/D [--kind entry] [--grade A]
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

ROOT = r"E:\Projects\HTLB-Platform"
DB_PATH = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")

CJK = r"\u4e00-\u9fff"
_TOKEN_CJK = re.compile(f"[{CJK}]+")
_TOKEN_ALNUM = re.compile(r"[a-z0-9]+")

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


def expand_query(q: str) -> str:
    """把口语问法扩展成语料用词，缓解词汇不匹配。"""
    if not q:
        return q
    extra = [v for k, v in _SYN.items() if k in q]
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


def search(query, module=None, kind=None, grade=None, scope=None,
           top_k=5, db_path=DB_PATH, full=False):
    """检索。过滤器全部可选，用来做硬约束（如只要证据等级 A 的建议）。"""
    match = build_match(query)
    if not match:
        return []

    where = ["chunks_fts MATCH ?"]
    args = [match]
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
               substr(c.body, 1, {'' if full else '400'}) AS body,
               c.meta, c.nchars,
               bm25(chunks_fts, 10.0, 1.0) AS score
        FROM chunks_fts f
        JOIN chunks c ON c.chunk_id = f.chunk_id
        WHERE {' AND '.join(where)}
        ORDER BY score
        LIMIT ?
    """
    args.append(int(top_k))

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
    return hits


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


def build_context(hits, max_chars=6000, snippet=300):
    """把检索结果拼成喂给 LLM 的上下文块。

    每段带 [编号] 与出处署名 —— CC BY 4.0 要求保留署名，
    且算卦智能体的回答需要可溯源，不能凭空断言。
    """
    blocks, used = [], 0
    for h in hits:
        cite = h["meta"].get("cite") or h["chunk_id"]
        head = f"[{h['rank']}] {h['title']}\n来源：{h['source']}（{h['license']}）｜引用：{cite}"
        body = h["body"]
        if len(body) > snippet:
            body = body[:snippet] + "…"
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
    ap.add_argument("--module", help="模块过滤 A/B/C/D，逗号分隔支持多个")
    ap.add_argument("--kind", help="类型过滤，如 entry / duanyu / personality_type")
    ap.add_argument("--grade", help="证据等级 A/B/C（仅模块 A）")
    ap.add_argument("--scope", help="口径：死亡率/时间/金钱/自由（仅模块 A）")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--ctx", action="store_true", help="输出可直接喂 LLM 的上下文块")
    ap.add_argument("--stats", action="store_true", help="打印索引统计")
    ap.add_argument("--full", action="store_true", help="返回正文全文而非截断")
    a = ap.parse_args()

    if a.stats:
        print(stats())
        return
    if not a.query:
        ap.error("需要提供查询词，或用 --stats")

    mods = a.module.split(",") if a.module else None
    kinds = a.kind.split(",") if a.kind else None
    hits = search(a.query, module=mods, kind=kinds, grade=a.grade,
                  scope=a.scope, top_k=a.top_k, full=a.full)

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
