# -*- coding: utf-8 -*-
"""MySQL 通道改造 v3：短语锚点能否把精度追回人工拆词水平。

v2 结论：
  A 全量 bigram        零结果 0%  recall@5 0.938  top1 0.562  MRR 0.737
  B bigram+虚词过滤    完全等同 A（虚词过滤在 boolean mode OR 下无效）
  C bigram+同义词      recall@5 0.958  top1 0.583  MRR 0.761
  D 人工 tokens bigram recall@5 0.979  top1 0.771  MRR 0.867（上界）

滑窗 bigram 的固有噪声是「我想 / 想知 / 道怎」这类非词片段参与 OR，
把无关条目抬进前排。MySQL boolean mode 支持短语（双引号）并给予更高
相关性权重，理论上可让「含完整原句片段」的条目自然靠前。本轮验证：

  B  bigram（v2 基线，重复测一次保证同场可比）
  E  bigram + 原句短语锚点（"整句" OR 各 bigram）
  F  仅短语锚点（"整句"，验证短语单独是否可行）
  G  bigram + 同义词 + 短语锚点（v2 的 C 再加锚点）

只做 HTTP 读取，不改库、不改后端代码。
用法：python -X utf8 tools/eval/probe_mysql_v3.py
输出：data/probe_mysql_v3.json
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
OUT = os.path.join(ROOT, "data", "probe_mysql_v3.json")
CJK = r"\u4e00-\u9fff"
_STOP = set("的了是在有和就不也都而要会能对着与及吗呢吧啊哦很太最更")

def stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def api_search(q, page_size=10):
    url = BASE + "/api/htlb/search?" + urllib.parse.urlencode(
        {"q": q, "pageNum": 1, "pageSize": page_size})
    req = urllib.request.Request(url, headers={"User-Agent": "htlb-probe"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode(
        "utf-8", "replace"))
    rows = data.get("rows") or []
    return data.get("total") or 0, [r.get("entryKey") for r in rows]

def _bigrams(text):
    text = (text or "").lower()
    toks = []
    for seg in re.findall("[%s]+" % CJK, text):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(re.findall(r"[a-z0-9]+", text))
    return toks

def _filtered(text):
    out = []
    for t in _bigrams(text):
        if len(t) == 1 and t in _STOP:
            continue
        if len(t) == 2 and t[0] in _STOP and t[1] in _STOP:
            continue
        if t not in out:
            out.append(t)
    return out

def _syn_text(q):
    """复用 v2 的同义词表；此处只取生活类高频，保持与 v2 一致。"""
    sys.path.insert(0, os.path.join(ROOT, "tools", "eval"))
    try:
        from probe_mysql_v2 import _SYN
    except Exception:
        return q
    extra = [v for k, v in _SYN.items() if k in q]
    return (q + " " + " ".join(extra)) if extra else q

def build_b(q):
    return " ".join(_filtered(q))

def build_e(q):
    """bigram + 原句短语锚点。整句作短语，给予更高相关性权重。"""
    toks = _filtered(q)
    seg = " ".join(re.findall("[%s]+" % CJK, q))
    head = '"%s"' % seg if seg else ""
    parts = ([head] if head else []) + toks
    return " ".join(parts)

def build_f(q):
    seg = " ".join(re.findall("[%s]+" % CJK, q))
    return '"%s"' % seg if seg else ""

def build_g(q):
    toks = _filtered(_syn_text(q))
    seg = " ".join(re.findall("[%s]+" % CJK, q))
    head = '"%s"' % seg if seg else ""
    parts = ([head] if head else []) + toks
    return " ".join(parts)

def rank_of(keys, expected):
    for i, k in enumerate(keys, 1):
        if k == expected:
            return i
    return None

PLANS = (
    ("B_bigram", build_b),
    ("E_bigram_phrase", build_e),
    ("F_phrase_only", build_f),
    ("G_bigram_syn_phrase", build_g),
)

def main():
    stdout_utf8()
    cases = json.load(io.open(CASES, encoding="utf-8"))
    print("语义用例 %d 条，目标 %s" % (len(cases), BASE))

    rows = []
    for idx, case in enumerate(cases, 1):
        q = case["query"]
        expected = case.get("expectedEntryKey")
        row = {"id": case.get("id"), "kind": case.get("kind"), "query": q,
               "expected": expected, "variants": {}}
        for name, fn in PLANS:
            text = fn(q)
            t0 = time.perf_counter()
            try:
                total, keys = api_search(text) if text else (0, [])
                err = None
            except Exception as exc:
                total, keys, err = 0, [], "%s: %s" % (type(exc).__name__, exc)
            row["variants"][name] = {
                "q": text, "total": total,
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
        "metrics": {name: metrics(name) for name, _ in PLANS},
        "cases": rows,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("\nMySQL 通道短语锚点横评")
    print("  %-22s %-10s %-10s %-8s %-8s %-8s"
          % ("方案", "零结果率", "recall@5", "top1", "MRR", "延迟ms"))
    for name, _ in PLANS:
        m = report["metrics"][name]
        print("  %-22s %-10.1f%% %-10.3f %-8.3f %-8.3f %-8.1f"
              % (name, m["zeroResultRate"] * 100, m["recall@5"],
                 m["top1"], m["mrr@10"], m["avgLatencyMs"]))
    print("\n报告已写入: %s" % OUT)

if __name__ == "__main__":
    main()
