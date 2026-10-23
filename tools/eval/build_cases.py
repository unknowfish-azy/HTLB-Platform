# -*- coding: utf-8 -*-
"""生成 LifeBench P0 的 100 条黄金检索用例。

策略：
- 每个小节 2 条“标题型”查询（用户直接搜条目标题）；
- 前 32 个小节各 1 条“说人话型”查询（取 plain 的第一句），测试非标题命中；
- 期望命中稳定键 entryKey，用于 Recall@5 / MRR 基线。

用法：python -X utf8 tools/eval/build_cases.py
输出：data/eval_cases.json
"""
import os
import io
import json
import re
from collections import defaultdict

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ENTRIES = os.path.join(ROOT, "data", "htlb_entries.json")
OUT = os.path.join(ROOT, "data", "eval_cases.json")

def clean(text):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text.strip("。；;，, ")

def title_query(title):
    return clean(title)

def plain_query(plain):
    text = clean(plain)
    if not text:
        return ""
    first = re.split(r"[。！？!?]", text)[0]
    if len(first) < 10:
        first = text
    return first[:80]

def main():
    data = json.load(io.open(ENTRIES, encoding="utf-8"))
    by_section = defaultdict(list)
    for item in data:
        by_section[int(item["section_no"])].append(item)

    grade_rank = {"A": 0, "B": 1, "C": 2}
    for sec in by_section:
        by_section[sec].sort(key=lambda x: (grade_rank.get(x.get("grade"), 9), x.get("entry_no", 0)))

    cases = []
    used = set()

    # 68 条标题型
    for sec in range(1, 35):
        picks = 0
        for item in by_section.get(sec, []):
            key = item["entry_key"]
            q = title_query(item.get("title"))
            if not q or q in used:
                continue
            used.add(q)
            cases.append({
                "id": f"T{len(cases)+1:03d}",
                "kind": "title",
                "query": q,
                "sectionNo": sec,
                "expectedEntryKey": key,
                "expectedGrade": item.get("grade"),
            })
            picks += 1
            if picks >= 2:
                break

    # 32 条说人话型，优先选没被标题用例覆盖的条目
    plain_count = 0
    for sec in range(1, 33):
        title_keys = {c["expectedEntryKey"] for c in cases if c["sectionNo"] == sec}
        for item in by_section.get(sec, []):
            if item["entry_key"] in title_keys:
                continue
            q = plain_query(item.get("plain"))
            if len(q) < 8 or q in used:
                continue
            used.add(q)
            cases.append({
                "id": f"P{plain_count+1:03d}",
                "kind": "plain",
                "query": q,
                "sectionNo": sec,
                "expectedEntryKey": item["entry_key"],
                "expectedGrade": item.get("grade"),
            })
            plain_count += 1
            break

    # 若不足 100，从剩余条目补标题查询
    if len(cases) < 100:
        for item in data:
            key = item["entry_key"]
            if any(c["expectedEntryKey"] == key for c in cases):
                continue
            q = title_query(item.get("title"))
            if not q or q in used:
                continue
            used.add(q)
            cases.append({
                "id": f"X{len(cases)+1:03d}",
                "kind": "title",
                "query": q,
                "sectionNo": int(item["section_no"]),
                "expectedEntryKey": key,
                "expectedGrade": item.get("grade"),
            })
            if len(cases) >= 100:
                break

    cases = cases[:100]
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(cases, f, ensure_ascii=False, indent=2)
    print(f"写入 {len(cases)} 条用例 → {OUT}")
    print(f"标题型 {sum(1 for c in cases if c['kind']=='title')} 条，说人话型 {sum(1 for c in cases if c['kind']=='plain')} 条")
    print(f"覆盖小节 {len({c['sectionNo'] for c in cases})} 个")

if __name__ == "__main__":
    main()
