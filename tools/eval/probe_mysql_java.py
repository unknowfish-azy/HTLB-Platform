# -*- coding: utf-8 -*-
"""用生产代码 CjkTokenizer 的真实输出验证改造上线后的效果。

前几轮探针用 Python 复刻的 bigram 逻辑打 API，与 Java 生产代码是否逐字一致
并未验证。本脚本闭环这一点：

  1. 调真实 CjkTokenizer.toMatchQuery() 生成 48 条查询的 MATCH 串；
  2. 与 Python 复刻串逐条比对（不一致则报出，证明复刻错误）；
  3. 用 Java 的串打真实 API，得到改造上线后的真实指标。

依赖：tools/eval/jtoken/out 已由 javac 编译；依赖 JDK 21 运行 java。
用法：python -X utf8 tools/eval/probe_mysql_java.py
输出：data/probe_mysql_java.json
"""
import io
import json
import os
import re
import subprocess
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
OUT = os.path.join(ROOT, "data", "probe_mysql_java.json")
JOUT = os.path.join(ROOT, "tools", "eval", "jtoken", "out")
TOK_FILE = os.path.join(ROOT, "tools", "eval", "jtoken", "java_tokens.txt")
JAVA = r"C:\Users\33908\scoop\apps\openjdk21\current\bin\java.exe"
CJK = r"\u4e00-\u9fff"

def stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def java_tokenize(queries):
    """调用生产代码分词，返回与输入等长的串列表。"""
    proc = subprocess.run(
        [JAVA, "-Dfile.encoding=UTF-8", "-cp", JOUT, "TokenizeMain", TOK_FILE],
        input="\n".join(queries).encode("utf-8"),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError("java 失败: %s" % proc.stderr.decode("utf-8", "replace"))
    with io.open(TOK_FILE, encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f]

def py_bigram(text):
    """Python 复刻版，用于与 Java 输出比对。"""
    text = (text or "").lower()
    toks = []
    for seg in re.findall("[%s]+" % CJK, text):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(re.findall(r"[a-z0-9]+", text))
    return " ".join(toks)

def api_search(q, page_size=10):
    url = BASE + "/api/htlb/search?" + urllib.parse.urlencode(
        {"q": q, "pageNum": 1, "pageSize": page_size})
    req = urllib.request.Request(url, headers={"User-Agent": "htlb-probe"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode(
        "utf-8", "replace"))
    rows = data.get("rows") or []
    return data.get("total") or 0, [r.get("entryKey") for r in rows]

def rank_of(keys, expected):
    for i, k in enumerate(keys, 1):
        if k == expected:
            return i
    return None

def metrics(sub, n):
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

def main():
    stdout_utf8()
    cases = json.load(io.open(CASES, encoding="utf-8"))
    queries = [c["query"] for c in cases]
    java_tokens = java_tokenize(queries)
    if len(java_tokens) != len(queries):
        raise SystemExit("Java 输出行数 %d != 用例数 %d"
                         % (len(java_tokens), len(queries)))

    diffs = []
    for c, jt in zip(cases, java_tokens):
        pt = py_bigram(c["query"])
        if jt != pt:
            diffs.append({"id": c.get("id"), "query": c["query"],
                          "java": jt, "python": pt})
    print("Java 与 Python 复刻串不一致: %d 条" % len(diffs))
    for d in diffs[:5]:
        print("   %s\n     java  : %s\n     python: %s" % (d["query"], d["java"], d["python"]))

    rows = []
    for idx, (case, jt) in enumerate(zip(cases, java_tokens), 1):
        expected = case.get("expectedEntryKey")
        t0 = time.perf_counter()
        total, keys = api_search(jt)
        rows.append({
            "id": case.get("id"), "kind": case.get("kind"),
            "query": case["query"], "expected": expected,
            "matchQuery": jt, "total": total,
            "rank": rank_of(keys, expected),
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        })
        if idx % 12 == 0 or idx == len(cases):
            print("  已跑 %d/%d" % (idx, len(cases)))

    report = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base": BASE,
        "caseCount": len(rows),
        "tokenizer": "com.htlb.knowledge.util.CjkTokenizer.toMatchQuery (生产代码，JDK 21 实测)",
        "javaPythonDiffCount": len(diffs),
        "javaPythonDiffs": diffs,
        "metrics": metrics(rows, len(rows)),
        "cases": rows,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    m = report["metrics"]
    print("\n改造后（CjkTokenizer 真实输出）指标")
    print("  零结果率 %.1f%%  recall@5 %.3f  top1 %.3f  MRR %.3f  平均 %.1fms"
          % (m["zeroResultRate"] * 100, m["recall@5"], m["top1"],
             m["mrr@10"], m["avgLatencyMs"]))
    print("  对照 raw 整句（改造前）：零结果率 87.5%  recall@5 0.083  top1 0.042")
    print("\n报告已写入: %s" % OUT)

if __name__ == "__main__":
    main()
