# -*- coding: utf-8 -*-
"""MySQL 通道（Java /api/htlb/search）查询侧分词对照探针。

背景：README 记载「用户原样整句零结果率 87.5%」，而 RAG 四通道
（SQLite FTS5，已做 bigram + 单字补齐）零结果率为 0。两条通道不是同一套
检索引擎，本脚本只测 MySQL 通道，回答两个问题：

  1. 整句原样到底是不是零结果？根因是什么？
  2. 查询侧做 bigram 能否修掉，幅度多大？

只做 HTTP 读取，不改库、不改后端代码。
用法：python -X utf8 tools/eval/probe_mysql_channel.py
输出：data/probe_mysql_channel.json
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://localhost:8088"
CASES = os.path.join(ROOT, "data", "eval_cases_semantic.json")
OUT = os.path.join(ROOT, "data", "probe_mysql_channel.json")
CJK = r"\u4e00-\u9fff"

def stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def api_search(q, page_size=10):
    url = BASE + "/api/htlb/search?" + urllib.parse.urlencode(
        {"q": q, "pageNum": 1, "pageSize": page_size})
    req = urllib.request.Request(url, headers={"User-Agent": "htlb-probe"})
    raw = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    data = json.loads(raw)
    rows = data.get("rows") or []
    return data.get("total") or 0, [r.get("entryKey") for r in rows]

def bigram_of(text):
    """与 RAG 侧保持一致的 bigram 切分，用于模拟修复后的查询串。"""
    text = (text or "").lower()
    toks = []
    for seg in re.findall("[%s]+" % CJK, text):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(re.findall(r"[a-z0-9]+", text))
    return " ".join(toks)

def unigram_of(text):
    """逐字拆分，作为 bigram 的对照。"""
    return " ".join(re.findall("[%s]" % CJK, text or ""))

def rank_of(keys, expected):
    for i, k in enumerate(keys, 1):
        if k == expected:
            return i
    return None

def main():
    stdout_utf8()
    cases = json.load(io.open(CASES, encoding="utf-8"))
    print("语义用例 %d 条，目标 %s" % (len(cases), BASE))

    variants = ("raw", "bigram", "unigram")
    rows = []
    for idx, case in enumerate(cases, 1):
        q = case["query"]
        tokens = case.get("tokens") or q
        expected = case.get("expectedEntryKey")
        row = {"id": case.get("id"), "kind": case.get("kind"), "query": q,
               "expected": expected, "variants": {}}
        for name, text in (("raw", q), ("tokens", tokens),
                           ("bigram", bigram_of(q)), ("unigram", unigram_of(q))):
            t0 = time.perf_counter()
            try:
                total, keys = api_search(text)
                err = None
            except Exception as exc:
                total, keys, err = 0, [], "%s: %s" % (type(exc).__name__, exc)
            row["variants"][name] = {
                "q": text,
                "total": total,
                "rank": rank_of(keys, expected),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": err,
            }
        rows.append(row)
        if idx % 10 == 0 or idx == len(cases):
            print("  已跑 %d/%d" % (idx, len(cases)))

    def metrics(name):
        sub = [r["variants"][name] for r in rows]
        n = len(sub)
        zero = sum(1 for v in sub if v["total"] == 0)
        hit5 = sum(1 for v in sub if v["rank"] and v["rank"] <= 5)
        top1 = sum(1 for v in sub if v["rank"] == 1)
        mrr = sum(1.0 / v["rank"] for v in sub if v["rank"]) / n
        lat = [v["latency_ms"] for v in sub]
        return {
            "total": n,
            "zeroResultRate": round(zero / n, 4),
            "recall@5": round(hit5 / n, 4),
            "top1": round(top1 / n, 4),
            "mrr@10": round(mrr, 4),
            "avgLatencyMs": round(sum(lat) / len(lat), 1),
        }

    report = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base": BASE,
        "caseCount": len(rows),
        "metrics": {name: metrics(name)
                    for name in ("raw", "tokens", "bigram", "unigram")},
        "cases": rows,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("\nMySQL 通道对照（%s）" % BASE)
    print("  %-9s %-14s %-10s %-8s %-8s" % ("口径", "零结果率", "recall@5", "top1", "MRR"))
    for name in ("raw", "tokens", "bigram", "unigram"):
        m = report["metrics"][name]
        print("  %-9s %-14.1f%% %-10.3f %-8.3f %-8.3f"
              % (name, m["zeroResultRate"] * 100, m["recall@5"],
                 m["top1"], m["mrr@10"]))
    print("\n报告已写入: %s" % OUT)

if __name__ == "__main__":
    main()
