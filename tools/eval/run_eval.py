# -*- coding: utf-8 -*-
"""运行 LifeBench P0 黄金检索基线。

指标：
- Recall@5 / Recall@10：期望条目是否出现在前 5 / 10 条；
- MRR@10：第一个正确结果的倒数排名；
- Top1：第一条是否就是期望条目；
- 零结果率、平均延迟。

用法：
  python -X utf8 tools/eval/run_eval.py
  python -X utf8 tools/eval/run_eval.py --limit 10
输出：data/eval_report.json
"""
import os
import argparse
import io
import json
import time
from datetime import datetime

import requests

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8088"
CASES = os.path.join(ROOT, "data", "eval_cases.json")
OUT = os.path.join(ROOT, "data", "eval_report.json")

def rank_of(rows, expected_key):
    for i, row in enumerate(rows):
        if row.get("entryKey") == expected_key:
            return i + 1
    return None

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=BASE)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--page-size", type=int, default=10)
    args = parser.parse_args()

    cases = json.load(io.open(CASES, encoding="utf-8"))
    if args.limit:
        cases = cases[:args.limit]

    results = []
    latencies = []
    zero_results = 0

    for case in cases:
        started = time.perf_counter()
        try:
            resp = requests.get(
                args.base + "/api/htlb/search",
                params={"q": case["query"], "pageNum": 1, "pageSize": args.page_size},
                timeout=20,
            )
            elapsed = (time.perf_counter() - started) * 1000
            latencies.append(elapsed)
            body = resp.json()
            rows = body.get("rows") or []
            if not rows:
                zero_results += 1
            rank = rank_of(rows, case["expectedEntryKey"])
            results.append({**case, "rank": rank, "count": len(rows), "ms": round(elapsed, 1)})
        except Exception as exc:
            latencies.append((time.perf_counter() - started) * 1000)
            results.append({**case, "rank": None, "count": 0, "error": str(exc)})

    total = len(results)
    recall5 = sum(1 for r in results if r.get("rank") and r["rank"] <= 5)
    recall10 = sum(1 for r in results if r.get("rank") and r["rank"] <= 10)
    top1 = sum(1 for r in results if r.get("rank") == 1)
    mrr = sum(1.0 / r["rank"] for r in results if r.get("rank")) / total if total else 0

    def subset(kind):
        rows = [r for r in results if r["kind"] == kind]
        if not rows:
            return {}
        return {
            "total": len(rows),
            "recall5": round(sum(1 for r in rows if r.get("rank") and r["rank"] <= 5) / len(rows), 4),
            "top1": round(sum(1 for r in rows if r.get("rank") == 1) / len(rows), 4),
        }

    report = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "base": args.base,
        "pageSize": args.page_size,
        "total": total,
        "metrics": {
            "recall@5": round(recall5 / total, 4) if total else 0,
            "recall@10": round(recall10 / total, 4) if total else 0,
            "top1": round(top1 / total, 4) if total else 0,
            "mrr@10": round(mrr, 4),
            "zeroResultRate": round(zero_results / total, 4) if total else 0,
            "avgLatencyMs": round(sum(latencies) / len(latencies), 1) if latencies else 0,
        },
        "byKind": {"title": subset("title"), "plain": subset("plain")},
        "failures": [
            {"id": r["id"], "kind": r["kind"], "query": r["query"], "expected": r["expectedEntryKey"],
             "rank": r.get("rank"), "count": r.get("count")}
            for r in results if not r.get("rank") or r["rank"] > 5
        ],
        "cases": results,
    }

    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"用例 {total} 条 → {OUT}")
    print(json.dumps(report["metrics"], ensure_ascii=False, indent=2))
    print("分类：", json.dumps(report["byKind"], ensure_ascii=False))
    if report["failures"]:
        print(f"Recall@5 未命中 {len(report['failures'])} 条，前 10 条：")
        for item in report["failures"][:10]:
            print(" ", item)

if __name__ == "__main__":
    main()
