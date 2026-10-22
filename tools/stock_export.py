#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stock_export.py — 导出自学习带标签数据集（decision ⋈ outcome）。

供外部训练/复盘使用：把 SQLite 决策库中已标注的决策连表导出为
JSONL（默认 datasets/stock_agent/labeled.jsonl），可选 CSV。

用法：
    python tools/stock_export.py                # JSONL 到默认路径
    python tools/stock_export.py --csv          # 同时输出同名 .csv
    python tools/stock_export.py --out X.jsonl  # 自定义 JSONL 路径
    python tools/stock_export.py --include-na   # 包含 label=na 的决策
    python tools/stock_export.py --unfilled     # 也导出未回填的决策（label=None）

纯标准库；只读数据库，不触发任何抓取。
"""

import argparse
import csv
import json
import os
import sqlite3
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import stock_memory  # noqa: E402  复用 DB_PATH / DECISIONS_JSONL 的路径解析

DEFAULT_OUT = os.path.join(_ROOT, "datasets", "stock_agent", "labeled.jsonl")

FIELDS = ["run_id", "code", "name", "ts", "trade_date", "price", "index_pct",
          "quant_score", "weight_adj", "tags", "signals", "llm_score",
          "llm_verdict", "strategy_ver", "ret_1d", "ret_3d", "ret_5d",
          "bench_ret_5d", "excess_5d", "max_dd_5d", "label"]


def export(out_jsonl=DEFAULT_OUT, want_csv=False, include_na=False,
           unfilled=False):
    conn = sqlite3.connect("file:%s?mode=ro" % stock_memory.DB_PATH, uri=True)
    conn.row_factory = sqlite3.Row
    sql = ("SELECT d.run_id, d.code, d.name, d.ts, d.trade_date, d.price,"
           " d.index_pct, d.quant_score, d.weight_adj, d.tags, d.signals,"
           " d.llm_score, d.llm_verdict, d.strategy_ver,"
           " o.ret_1d, o.ret_3d, o.ret_5d, o.bench_ret_5d, o.excess_5d,"
           " o.max_dd_5d, o.label"
           " FROM decision d LEFT JOIN outcome o ON o.decision_id = d.id")
    conds = []
    if not include_na:
        conds.append("(o.label IS NULL OR o.label != 'na')")
    if not unfilled:
        conds.append("o.label IS NOT NULL")
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY d.id"

    n = 0
    labels = {}
    os.makedirs(os.path.dirname(os.path.abspath(out_jsonl)), exist_ok=True)
    rows = conn.execute(sql).fetchall()
    with open(out_jsonl, "w", encoding="utf-8") as f:
        for r in rows:
            rec = {k: r[k] for k in FIELDS}
            for k in ("tags", "signals"):
                try:
                    rec[k] = json.loads(rec[k] or "[]")
                except ValueError:
                    rec[k] = []
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            n += 1
            labels[rec["label"]] = labels.get(rec["label"], 0) + 1

    csv_path = None
    if want_csv:
        csv_path = os.path.splitext(out_jsonl)[0] + ".csv"
        with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
            wtr = csv.DictWriter(f, fieldnames=FIELDS)
            wtr.writeheader()
            for r in rows:
                rec = {k: r[k] for k in FIELDS}
                wtr.writerow(rec)

    return {"out": out_jsonl, "csv": csv_path, "rows": n, "labels": labels}


def main():
    ap = argparse.ArgumentParser(description="导出自学习带标签数据集")
    ap.add_argument("--out", default=DEFAULT_OUT, help="JSONL 输出路径")
    ap.add_argument("--csv", action="store_true", help="同时输出 CSV")
    ap.add_argument("--include-na", action="store_true",
                    help="包含 label=na 的决策")
    ap.add_argument("--unfilled", action="store_true",
                    help="也导出尚未回填的决策（label 为 null）")
    args = ap.parse_args()
    res = export(args.out, want_csv=args.csv, include_na=args.include_na,
                 unfilled=args.unfilled)
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
