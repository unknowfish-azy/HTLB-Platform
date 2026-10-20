# -*- coding: utf-8 -*-
"""批量验证：算卦高频问法 → 人生策略召回质量（只看标题与证据等级）。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_bridge import build_agent_context

QS = [
    "今年适合换工作吗",
    "我什么时候能结婚",
    "身体最近要注意什么",
    "财运怎么样",
    "要不要自己创业",
    "家里老人身体不好怎么照顾",
    "想减肥但总是失败",
]

out = []
for q in QS:
    _pan, ctx = build_agent_context("1990-05-15 14:30", gender="male",
                                    lng=116.4, question=q)
    sec = ctx.split("## 三、人生策略")
    out.append("=" * 72)
    out.append(f"问：{q}")
    if len(sec) < 2:
        out.append("  (无人生策略段)")
        continue
    body = sec[1].split("## 四、请回答")[0]
    for line in body.split("\n"):
        line = line.strip()
        if line.startswith("- ["):
            out.append("  " + line[:110])
print("\n".join(out))
