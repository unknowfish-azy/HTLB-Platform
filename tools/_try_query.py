# -*- coding: utf-8 -*-
"""对比：单次扩展查询 vs 多路窄查询融合，看谁召回更干净。"""
import sys, os
sys.path.insert(0, r"E:\Projects\HTLB-Platform\tools")
import rag_search as RS
from agent_bridge import clean_query

CASES = [
    "今年适合换工作吗",
    "财运怎么样",
    "感情一直不顺怎么办",
    "健康上要特别注意什么",
    "该不该买房",
    "被裁员了怎么办",
]


def current(q):
    c = clean_query(q)
    return RS.search(RS.expand_query(c), module="A", top_k=5)


def fused(q):
    c = clean_query(q)
    expanded = RS.expand_query(c)
    # 分成多路窄查询：原关键词 + 每个同义词单独一路
    parts = [c] + [t for t in expanded.split() if len(t) >= 2]
    parts = list(dict.fromkeys(parts))[:6]
    merged = {}
    for p in parts:
        for h in RS.search(p, module="A", top_k=5):
            key = h["chunk_id"]
            prev = merged.get(key)
            if prev is None or h["score"] > prev["score"]:
                merged[key] = dict(h, via=p)
    hits = sorted(merged.values(), key=lambda h: -h["score"])
    return hits[:5]


for q in CASES:
    print("=" * 72)
    print("QUERY:", q, " -> clean:", repr(clean_query(q)))
    print("-- 单次扩展查询 --")
    for h in current(q):
        print("   %7.2f  %s" % (h["score"], h["title"][:52]))
    print("-- 多路融合 --")
    for h in fused(q):
        print("   %7.2f  [%s] %s" % (h["score"], h["via"], h["title"][:52]))
