# -*- coding: utf-8 -*-
"""查清 A_lifeguide.json 里 entries 的编号规则：entry_no 是否全局唯一、section_no 是否齐全。"""
import json, os
from collections import Counter, defaultdict

P = r"E:\Projects\HTLB-Platform\datasets\normalized\A_lifeguide.json"
d = json.load(open(P, "r", encoding="utf-8"))
entries = d["entries"]

out = []
out.append(f"entries 总数: {len(entries)}")
out.append(f"entry 字段: {list(entries[0].keys())}")

nos = [e.get("entry_no") for e in entries]
c = Counter(nos)
out.append(f"entry_no 去重后: {len(c)} 个；出现>1次的: {sum(1 for v in c.values() if v>1)} 个")
out.append(f"entry_no 取值范围: {min(nos)} ~ {max(nos)}")

# 是否每节内从 1 重新编号？
by_sec = defaultdict(list)
for e in entries:
    by_sec[e.get("section_no")].append(e.get("entry_no"))

out.append("")
out.append("=== 各节 entry_no 起止（判断是否节内重编号）===")
restart = 0
for sec in sorted(k for k in by_sec if k is not None):
    lst = by_sec[sec]
    out.append(f"  第{sec:>2}节: {len(lst):>3} 条  entry_no {min(lst)}~{max(lst)}")
    if min(lst) == 1 and sec != 1:
        restart += 1
out.append(f"")
out.append(f"从 1 重新起编的节数: {restart} / {len(by_sec)}")

sec_missing = sum(1 for e in entries if e.get("section_no") is None)
out.append(f"section_no 缺失条数: {sec_missing}")

# (section_no, entry_no) 组合是否唯一
combo = Counter((e.get("section_no"), e.get("entry_no")) for e in entries)
out.append(f"(section_no, entry_no) 组合数: {len(combo)}；重复组合: {sum(1 for v in combo.values() if v>1)}")

# 抽样看节内是否连续
out.append("")
out.append("=== 抽样：第10节 前5条的 (entry_no, section_no) ===")
for e in [x for x in entries if x.get("section_no") == 10][:5]:
    out.append(f"  entry_no={e.get('entry_no')}  section_no={e.get('section_no')}  title={e.get('title')}")

print("\n".join(out))
