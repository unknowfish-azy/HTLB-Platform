# -*- coding: utf-8 -*-
"""人工语义评测集（LifeBench 语义版）。

与 data/eval_cases.json（标题/正文自动构造的检索烟测基线）互补，
本评测的三类用例全部人工撰写：

- semantic  语义改写：口语整句，不含条目标题原文，测检索的意图理解；
- number    数字一致性：查询向条目求一个关键数值，人工标注
            expectedNumbers —— 期望条目的 title/plain/gain 中必须出现
            这些数字（接入 RAG 答案后即数字对账基线）；
- citation  引用完整性：条目必须登记 >= minSources 个来源，来源
            可达（最近检查 2xx）或已登记均计入，可选 expectDomain。

双口径查询（本评测的核心发现之一）：
- 检索端把整句当单个 token 匹配，空格才是分词边界；
- 因此每例同时发送 query（用户原样整句，体验口径）与
  tokens（人工拆分的关键词，能力口径），并报告两者的差距。

用法：
  python -X utf8 tools/eval/run_eval_semantic.py
  python -X utf8 tools/eval/run_eval_semantic.py --kind number
输出：data/eval_report_semantic.json

注意：后端仅绑定 IPv6 通配地址时，必须用 localhost 而非 127.0.0.1。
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

DEFAULT_BASE = "http://localhost:8088"
CASES = os.path.join(ROOT, "data", "eval_cases_semantic.json")
OUT = os.path.join(ROOT, "data", "eval_report_semantic.json")

def text_has_number(text, num):
    pattern = "(?<![\\d.])" + str(num).replace(".", r"\.") + "(?![\\d.])"
    import re
    return bool(re.search(pattern, text))

def rank_of(rows, expected_key):
    for i, row in enumerate(rows):
        if row.get("entryKey") == expected_key:
            return i + 1
    return None

def do_search(base, query, page_size, expected_key):
    resp = requests.get(base + "/api/htlb/search",
                        params={"q": query, "pageNum": 1, "pageSize": page_size},
                        timeout=20)
    rows = resp.json().get("rows") or []
    return rank_of(rows, expected_key), len(rows)

def summarise(rows):
    n = len(rows) or 1
    return {
        "total": len(rows),
        "recall@5": round(sum(1 for r in rows if (r.get("rank") or 99) <= 5) / n, 4),
        "recall@10": round(sum(1 for r in rows if (r.get("rank") or 99) <= 10) / n, 4),
        "top1": round(sum(1 for r in rows if r.get("rank") == 1) / n, 4),
        "mrr@10": round(sum(1.0 / r["rank"] for r in rows if r.get("rank")) / n, 4),
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--kind", default="", help="semantic/number/citation，留空全部")
    parser.add_argument("--page-size", type=int, default=10)
    args = parser.parse_args()

    cases = json.load(io.open(CASES, encoding="utf-8"))
    if args.kind:
        cases = [c for c in cases if c["kind"] == args.kind]

    results, latencies = [], []

    for case in cases:
        top = time.perf_counter()
        result = dict(case)
        try:
            raw_rank, raw_count = do_search(args.base, case["query"], args.page_size,
                                            case["expectedEntryKey"])
            tok_rank, tok_count = do_search(args.base, case.get("tokens") or case["query"],
                                            args.page_size, case["expectedEntryKey"])
            latencies.append((time.perf_counter() - top) * 1000)
            result.update({
                "rawRank": raw_rank, "rawCount": raw_count,        # 用户原样整句
                "rank": tok_rank, "count": tok_count,              # 关键词拆分口径
            })
        except Exception as exc:
            latencies.append((time.perf_counter() - top) * 1000)
            result.update({"rank": None, "rawRank": None, "error": str(exc)})

        if case["kind"] == "number" and "error" not in result:
            try:
                detail = requests.get(args.base + "/api/htlb/entries/key/"
                                      + case["expectedEntryKey"], timeout=10).json().get("data") or {}
                text = " ".join(str(detail.get(k) or "") for k in ("title", "plain", "gain"))
                found = [n for n in case.get("expectedNumbers", []) if text_has_number(text, n)]
                result["numbersFound"] = found
                result["numbersMissing"] = [n for n in case.get("expectedNumbers", []) if n not in found]
            except Exception as exc:
                result["numbersMissing"] = case.get("expectedNumbers", [])
                result["numbersError"] = str(exc)

        if case["kind"] == "citation" and "error" not in result:
            try:
                srcs = requests.get(args.base + "/api/htlb/entries/"
                                    + case["expectedEntryKey"] + "/sources",
                                    timeout=10).json().get("data") or []
                result["sourceCount"] = len(srcs)
                result["sourceReachable"] = any(
                    (s.get("lastHttpStatus") or 0) and s.get("lastHttpStatus") < 400 for s in srcs)
                expect = case.get("expectDomain")
                result["domainHit"] = (any(s.get("domain") == expect for s in srcs)
                                       if expect else None)
            except Exception as exc:
                result["sourceCount"] = 0
                result["citationError"] = str(exc)

        results.append(result)

    total = len(results)
    tokens_metrics = summarise(results)
    raw_metrics = summarise([{**r, "rank": r.get("rawRank")} for r in results])

    by_kind = {}
    for kind in ("semantic", "number", "citation"):
        rows = [r for r in results if r["kind"] == kind]
        if rows:
            by_kind[kind] = {"tokens口径": summarise(rows),
                             "raw口径": summarise([{**r, "rank": r.get("rawRank")} for r in rows])}

    number_rows = [r for r in results if r["kind"] == "number"]
    number_metrics = {}
    if number_rows:
        n = len(number_rows)
        ok = sum(1 for r in number_rows if not r.get("numbersMissing"))
        number_metrics = {
            "total": n,
            "numberIntegrityRate": round(ok / n, 4),
            "jointPassRate": round(sum(1 for r in number_rows
                                       if (r.get("rank") or 99) <= 10 and not r.get("numbersMissing")) / n, 4),
        }

    citation_rows = [r for r in results if r["kind"] == "citation"]
    citation_metrics = {}
    if citation_rows:
        n = len(citation_rows)
        domain_cases = [r for r in citation_rows if r.get("domainHit") is not None]
        citation_metrics = {
            "total": n,
            "coverageRate": round(sum(1 for r in citation_rows
                                      if r.get("sourceCount", 0) >= r.get("minSources", 1)) / n, 4),
            "reachableRate": round(sum(1 for r in citation_rows if r.get("sourceReachable")) / n, 4),
            "expectDomainHitRate": (round(sum(1 for r in domain_cases if r.get("domainHit"))
                                          / len(domain_cases), 4) if domain_cases else None),
        }

    failures = [
        {"id": r["id"], "kind": r["kind"], "query": r["query"], "tokens": r.get("tokens"),
         "expected": r["expectedEntryKey"], "rawRank": r.get("rawRank"), "rank": r.get("rank")}
        for r in results if not r.get("rank") or r["rank"] > 5
    ]

    report = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "base": args.base,
        "pageSize": args.page_size,
        "total": total,
        "metrics": {
            "tokens口径": {**tokens_metrics,
                           "avgLatencyMs": round(sum(latencies) / len(latencies), 1) if latencies else 0},
            "raw口径": raw_metrics,
            "说明": "rank 系列 = tokens 检索口径；rawRank = 用户整句原样口径。"
                    "两者的差距来自检索端按空格分词、无中文分词器。",
        },
        "byKind": by_kind,
        "numberCheck": number_metrics,
        "citationCheck": citation_metrics,
        "failures": failures,
        "cases": results,
    }

    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"人工语义用例 {total} 条 → {OUT}")
    print("tokens口径:", json.dumps(tokens_metrics, ensure_ascii=False))
    print("raw口径:", json.dumps(raw_metrics, ensure_ascii=False))
    print("numberCheck:", json.dumps(number_metrics, ensure_ascii=False))
    print("citationCheck:", json.dumps(citation_metrics, ensure_ascii=False))
    if failures:
        print(f"tokens 口径 Recall@5 未命中 {len(failures)} 条：")
        for item in failures:
            print("  ", item["id"], item["tokens"], "→ rank", item["rank"])

if __name__ == "__main__":
    main()
