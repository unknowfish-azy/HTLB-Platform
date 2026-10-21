# -*- coding: utf-8 -*-
"""检索通道对照评测：keyword / vector / hybrid / agent。

目的不是再做一个「标题命中率」烟测，而是把当前 RAG 的四条路径放在同一批
用户问法上比较：

- keyword: FTS5 + bigram + BM25，当前聊天入口的默认通道；
- vector:  BGE-small-zh-v1.5 + 全库余弦相似度；
- hybrid:  keyword 与 vector 的 RRF 融合；
- agent:   mini_agent._gather() 的最终 8 条引用（含路由、日期/章节精确命中）。

数据：
- A 模块直接复用 data/eval_cases_semantic.json 的 48 条人工语义用例；
- 跨模块用例在 tools/eval/cases_retrieval_cross.json。

评测只做读取，不改库、不改默认检索路径，不需要 Java 后端或 LLM。
向量模型缺失时 vector 会返回空，脚本仍会输出完整对照，不会伪报成功。

用法：
  python -X utf8 tools/eval/run_retrieval_modes.py
  python -X utf8 tools/eval/run_retrieval_modes.py --with-agent
  python -X utf8 tools/eval/run_retrieval_modes.py --limit 10 --with-agent
  python -X utf8 tools/eval/run_retrieval_modes.py --today 2026-10-21

输出：data/eval_retrieval_modes.json
"""
import argparse
import datetime
import io
import json
import os
import re
import statistics
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))

A_CASES = os.path.join(ROOT, "data", "eval_cases_semantic.json")
CROSS_CASES = os.path.join(ROOT, "tools", "eval", "cases_retrieval_cross.json")
OUT = os.path.join(ROOT, "data", "eval_retrieval_modes.json")
DB_PATH = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")
DEFAULT_TODAY = "2026-10-21"
MODULES = tuple("ABCDEFGHIJK")


def _stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def load_cases():
    """读取 A 语义集和跨模块集，统一成同一结构。"""
    with io.open(A_CASES, encoding="utf-8") as f:
        a_rows = json.load(f)
    with io.open(CROSS_CASES, encoding="utf-8") as f:
        cross_rows = json.load(f)

    cases = []
    for row in a_rows:
        m = re.fullmatch(r"s(\d+)e(\d+)", row.get("expectedEntryKey") or "")
        if not m:
            raise ValueError("无法解析 A 用例 entryKey: %r" % row.get("expectedEntryKey"))
        cases.append({
            "id": "A-" + row["id"],
            "module": "A",
            "kind": row.get("kind") or "",
            "query": row["query"],
            "expected": "A:E:%02d-%03d" % (int(m.group(1)), int(m.group(2))),
            "note": row.get("note") or "data/eval_cases_semantic.json",
            "source": "semantic",
        })

    for row in cross_rows:
        item = dict(row)
        item["source"] = "cross"
        cases.append(item)

    seen = set()
    for item in cases:
        if item["id"] in seen:
            raise ValueError("重复用例 id: %s" % item["id"])
        seen.add(item["id"])
        if item["module"] not in MODULES:
            raise ValueError("非法模块 %r（用例 %s）" % (item["module"], item["id"]))
        if not item.get("query") or not item.get("expected"):
            raise ValueError("用例 %s 缺 query/expected" % item["id"])
    return cases


def expected_ids(item):
    """返回所有可接受答案；多义实体（龙/穴/砂/水）用 expectedAny 扩展。"""
    out = [item["expected"]]
    for cid in item.get("expectedAny") or []:
        if cid not in out:
            out.append(cid)
    return out


def validate_expected(cases):
    """确认期望 chunk 存在，且模块与用例一致；防止评测集自己写错。"""
    import sqlite3
    con = sqlite3.connect(DB_PATH)
    try:
        for item in cases:
            for cid in expected_ids(item):
                row = con.execute(
                    "SELECT module FROM chunks WHERE chunk_id = ?",
                    (cid,)).fetchone()
                if not row:
                    raise ValueError("用例 %s 的期望 chunk 不存在: %s"
                                     % (item["id"], cid))
                if row[0] != item["module"]:
                    raise ValueError("用例 %s 期望模块 %s 与 chunk 模块 %s 不一致"
                                     % (item["id"], item["module"], row[0]))
    finally:
        con.close()


def fixed_today(day_text):
    """把 rag_search 的 date.today() 固定到评测日，保证「今天/下周五」可复现。"""
    import rag_search
    day = datetime.date.fromisoformat(day_text)

    class FixedDate(datetime.date):
        @classmethod
        def today(cls):
            return cls(day.year, day.month, day.day)

    rag_search.date = FixedDate
    return day


def rank_of(hits, expected, key="chunk_id"):
    targets = set(expected) if isinstance(expected, (list, tuple, set)) else {expected}
    for i, hit in enumerate(hits, 1):
        if hit.get(key) in targets:
            return i
    return None


def p95(values):
    if not values:
        return 0.0
    vals = sorted(values)
    idx = max(0, min(len(vals) - 1, int(round(0.95 * (len(vals) - 1)))))
    return vals[idx]


def summarize(rows, mode, cutoff):
    """rows 每项必须含 rank 与 latency_ms；rank=None 计为未命中。"""
    total = len(rows)
    ranks = [r.get("rank") for r in rows]
    lat = [r.get("latency_ms", 0.0) for r in rows]
    errors = [r for r in rows if r.get("error")]
    hit5 = sum(1 for r in ranks if r is not None and r <= 5)
    hit_cut = sum(1 for r in ranks if r is not None and r <= cutoff)
    top1 = sum(1 for r in ranks if r == 1)
    mrr = sum((1.0 / r) for r in ranks if r is not None and r <= cutoff) / total if total else 0.0
    return {
        "total": total,
        "cutoff": cutoff,
        "recall@5": round(hit5 / total, 4) if total else 0.0,
        ("hit@%d" % cutoff): round(hit_cut / total, 4) if total else 0.0,
        "top1": round(top1 / total, 4) if total else 0.0,
        ("mrr@%d" % cutoff): round(mrr, 4),
        "zeroResultRate": round(
            sum(1 for r in rows if r.get("hit_count") == 0) / total, 4
        ) if total else 0.0,
        "avgLatencyMs": round(statistics.mean(lat), 2) if lat else 0.0,
        "p95LatencyMs": round(p95(lat), 2),
        "errors": len(errors),
    }


def by_module(rows, mode, cutoff):
    out = {}
    for mod in MODULES:
        subset = [r for r in rows if r.get("module") == mod]
        if subset:
            out[mod] = summarize(subset, mode, cutoff)
    return out


def run_channel(fn, query, module, top_k, expected):
    start = time.perf_counter()
    error = None
    hits = []
    try:
        hits = fn(query, module=module, top_k=top_k)
    except Exception as exc:  # 保留失败，不把异常算成命中
        error = "%s: %s" % (type(exc).__name__, exc)
    elapsed = (time.perf_counter() - start) * 1000.0
    rank = rank_of(hits, expected)
    return {
        "rank": rank,
        "hit_count": len(hits),
        "latency_ms": round(elapsed, 2),
        "top5": [h.get("chunk_id") for h in hits[:5]],
        "error": error,
    }


def run_agent(engine, query, expected):
    start = time.perf_counter()
    error = None
    evidence = []
    try:
        _pan, _qimen, _chart, evidence, _wuxing = engine._gather(query, {})
    except Exception as exc:
        error = "%s: %s" % (type(exc).__name__, exc)
    elapsed = (time.perf_counter() - start) * 1000.0
    rank = rank_of(evidence, expected, key="id")
    return {
        "rank": rank,
        "hit_count": len(evidence),
        "latency_ms": round(elapsed, 2),
        "top5": [h.get("id") for h in evidence[:5]],
        "error": error,
    }


def main():
    _stdout_utf8()
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=DEFAULT_TODAY,
                        help="固定评测日期，默认 %s" % DEFAULT_TODAY)
    parser.add_argument("--top-k", type=int, default=10,
                        help="每条通道取回条数，默认 10")
    parser.add_argument("--limit", type=int, default=0,
                        help="只跑前 N 条，便于冒烟")
    parser.add_argument("--with-agent", action="store_true",
                        help="同时跑 mini_agent._gather() 的最终引用")
    parser.add_argument("--modes", default="keyword,vector,hybrid",
                        help="逗号分隔，默认 keyword,vector,hybrid")
    parser.add_argument("--out", default=OUT)
    args = parser.parse_args()

    cases = load_cases()
    if args.limit:
        cases = cases[:args.limit]
    validate_expected(cases)
    fixed_today(args.today)

    import rag_search as rs

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    allowed = {"keyword", "vector", "hybrid"}
    bad = [m for m in modes if m not in allowed]
    if bad:
        raise SystemExit("未知通道: %s（可选 %s）" % (",".join(bad), ",".join(sorted(allowed))))

    # 预热：模型加载、FTS 连接初始化都不应计入单条延迟。
    try:
        rs.search("热身", module="A", top_k=1)
        if "vector" in modes or "hybrid" in modes:
            rs.search_vector("热身", module="A", top_k=1)
        if "hybrid" in modes:
            rs.search_hybrid("热身", module="A", top_k=1)
    except Exception as exc:
        print("[warn] 预热失败（继续评测）: %s" % exc, file=sys.stderr)

    engine = None
    if args.with_agent:
        import mini_agent
        engine = mini_agent.MiniEngine(db_path=DB_PATH)
        try:
            engine._gather("系安全带", {})
        except Exception as exc:
            print("[warn] agent 预热失败（继续评测）: %s" % exc, file=sys.stderr)

    started = datetime.datetime.now().isoformat(timespec="seconds")
    print("评测用例: %d 条；今天固定为 %s；top_k=%d"
          % (len(cases), args.today, args.top_k))
    print("模块分布:", {m: sum(1 for c in cases if c["module"] == m)
                         for m in MODULES if any(c["module"] == m for c in cases)})

    details = []
    for idx, case in enumerate(cases, 1):
        targets = expected_ids(case)
        row = {
            "id": case["id"],
            "module": case["module"],
            "kind": case.get("kind"),
            "query": case["query"],
            "expected": case["expected"],
            "expectedAny": case.get("expectedAny") or [],
            "note": case.get("note", ""),
            "results": {},
        }
        if "keyword" in modes:
            row["results"]["keyword"] = run_channel(
                rs.search, case["query"], case["module"], args.top_k,
                targets)
        if "vector" in modes:
            row["results"]["vector"] = run_channel(
                rs.search_vector, case["query"], case["module"], args.top_k,
                targets)
        if "hybrid" in modes:
            row["results"]["hybrid"] = run_channel(
                rs.search_hybrid, case["query"], case["module"], args.top_k,
                targets)
        if engine is not None:
            row["results"]["agent"] = run_agent(
                engine, case["query"], targets)
        details.append(row)
        if idx % 10 == 0 or idx == len(cases):
            print("  已跑 %d/%d" % (idx, len(cases)))

    report = {
        "generatedAt": started,
        "today": args.today,
        "topK": args.top_k,
        "database": DB_PATH,
        "caseCount": len(cases),
        "moduleCounts": {m: sum(1 for c in cases if c["module"] == m)
                          for m in MODULES},
        "notes": [
            "keyword/vector/hybrid 只按 module 过滤，不把 kind/grade 作为先知条件。",
            "agent 使用 mini_agent._gather() 的真实路由与 8 条引用上限；日期固定为 today 参数。",
            "rank=None 计为未命中；zeroResultRate 只统计该通道完全没有返回的用例。",
        ],
        "metrics": {},
        "byModule": {},
        "failures": [],
        "cases": details,
    }

    cutoffs = {"keyword": args.top_k, "vector": args.top_k,
               "hybrid": args.top_k, "agent": 8}
    for mode in [m for m in ("keyword", "vector", "hybrid", "agent")
                 if any(m in r["results"] for r in details)]:
        rows = []
        for item in details:
            res = item["results"].get(mode)
            if res is None:
                continue
            rows.append({
                "module": item["module"],
                "rank": res["rank"],
                "latency_ms": res["latency_ms"],
                "hit_count": res["hit_count"],
                "error": res.get("error"),
            })
        report["metrics"][mode] = summarize(rows, mode, cutoffs[mode])
        report["byModule"][mode] = by_module(rows, mode, cutoffs[mode])

    for item in details:
        for mode, res in item["results"].items():
            cutoff = cutoffs[mode]
            if res.get("error") or res.get("rank") is None or res["rank"] > cutoff:
                report["failures"].append({
                    "id": item["id"],
                    "module": item["module"],
                    "query": item["query"],
                    "expected": item["expected"],
                    "expectedAny": item.get("expectedAny") or [],
                    "mode": mode,
                    "rank": res.get("rank"),
                    "cutoff": cutoff,
                    "top5": res.get("top5"),
                    "error": res.get("error"),
                })

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with io.open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("\n通道总览")
    for mode, met in report["metrics"].items():
        print("  %-8s n=%d  recall@5=%.3f  hit@%d=%.3f  top1=%.3f  MRR=%.3f  "
              "avg=%.1fms  p95=%.1fms  zero=%.1f%%  err=%d"
              % (mode, met["total"], met["recall@5"], met["cutoff"],
                 met["hit@%d" % met["cutoff"]], met["top1"],
                 met["mrr@%d" % met["cutoff"]], met["avgLatencyMs"],
                 met["p95LatencyMs"], met["zeroResultRate"] * 100,
                 met["errors"]))
    print("\n分模块 top1（keyword / vector / hybrid / agent）")
    for mod in MODULES:
        vals = []
        for mode in ("keyword", "vector", "hybrid", "agent"):
            met = report["byModule"].get(mode, {}).get(mod)
            vals.append("%.2f" % met["top1"] if met else "-")
        print("  %s: %s" % (mod, " / ".join(vals)))
    print("\n失败明细: %d 条" % len(report["failures"]))
    print("报告已写入: %s" % args.out)


if __name__ == "__main__":
    main()
