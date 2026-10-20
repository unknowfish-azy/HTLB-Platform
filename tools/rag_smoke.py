# -*- coding: utf-8 -*-
"""RAG 检索冒烟测试：跨三模块跑一批真实问法，检查召回质量。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rag_search import search

CASES = [
    # (查询, 过滤, 期望命中的关键词)
    ("系安全带后排要不要系",        {"module": "A"}, ["安全带"]),
    ("想跳槽又怕社保断掉",          {"module": "A"}, None),
    ("预算不多怎么吃得健康",        {"module": "A", "grade": "A"}, None),
    ("正官格是什么意思",            {"module": "C"}, ["正官"]),
    ("日主木弱喜用神怎么取",        {"module": "C"}, None),
    ("命里有桃花代表什么",          {"module": "C"}, None),
    ("CTRL 人格是什么样的",         {"module": "B"}, ["CTRL"]),
    ("自尊心低容易自我否定",        {"module": "B"}, None),
    ("大运流年怎么排",              {"module": "C"}, None),
    ("被裁员了怎么办",              {"module": "A"}, None),
]

def main():
    out = []
    ok = 0
    for q, flt, expect in CASES:
        hits = search(q, top_k=3, **flt)
        out.append("=" * 74)
        out.append(f"查询: {q}    过滤: {flt or '无'}")
        if not hits:
            out.append("  !! 零召回")
            continue
        for h in hits:
            cite = h["meta"].get("cite") or h["chunk_id"]
            out.append(f"  [{h['rank']}] {h['title'][:56]}  score={h['score']}")
            out.append(f"      {h['body'][:110].replace(chr(10),' ')}…")
        # 断言
        if expect:
            blob = " ".join(h["title"] + h["body"] for h in hits[:2])
            good = any(k in blob for k in expect)
            out.append(f"  >> 期望含 {expect}: {'PASS' if good else 'FAIL'}")
            ok += 1 if good else 0
        else:
            ok += 1
    out.append("=" * 74)
    out.append(f"通过 {ok} / {len(CASES)}")
    print("\n".join(out))

if __name__ == "__main__":
    main()
