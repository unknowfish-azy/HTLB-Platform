# -*- coding: utf-8 -*-
"""人生指南数据 —— 统一 schema 归一与三份副本收敛

背景：同一份《高性价比人生指南》历史上以三套 schema 落盘（见 lifeguide_schema.py 文档）。
本脚本把三者收敛为：

  规范源（唯一真值）  data/htlb_entries.json
      └ 由 tools/import_book.py 从上游 book/*.md 重新解析产出（字段含全部规范字段）

  派生视图            datasets/normalized/A_lifeguide.json
      └ = 规范源 + {upstream, stats, schema, sections} 外壳；entries 与规范源同构
      └ 被 tools/rag_build.py 消费（chunk meta 取 section_no/entry_no/grade/scope/ratio）

  兼容视图            E:\\Projects\\HTLB-Lab\\out\\entries.json + entries.csv
      └ 由规范源派生，保留旧字段名供 life-scene-cv-advisor skill 使用
      └ 唯一改名：旧 ratio(性价比档) -> value_tier，消除与规范 ratio 的语义冲突

用法:
    python tools/unify_lifeguide.py            # 全流程
    python tools/unify_lifeguide.py --check    # 只校验，不写盘
"""
import argparse
import csv
import io
import json
import os
import subprocess
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lifeguide_schema as LS  # noqa: E402

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA = os.path.join(ROOT, "data")
NORM = os.path.join(ROOT, "datasets", "normalized")
LAB = r"E:\Projects\HTLB-Lab"
LAB_OUT = os.path.join(LAB, "out")
UPSTREAM_REPO = r"E:\Projects\HowToLiveBetter"
UPSTREAM_URL = "https://github.com/eternity4719/HowToLiveBetter"

LOG = []

def w(s=""):
    LOG.append(str(s))
    print(str(s), flush=True)

def git_head(repo):
    try:
        p = subprocess.run("git rev-parse HEAD", cwd=repo, capture_output=True,
                           text=True, shell=True, encoding="utf-8", errors="replace")
        return p.stdout.strip() or "n/a"
    except Exception:
        return "n/a"

def git_time(repo):
    try:
        p = subprocess.run("git log -1 --format=%cI", cwd=repo, capture_output=True,
                           text=True, shell=True, encoding="utf-8", errors="replace")
        return p.stdout.strip() or "n/a"
    except Exception:
        return "n/a"

# --------------------------------------------------------------------------
def build_canonical():
    """重新解析上游 book/*.md，产出规范条目（唯一真值）"""
    sys.path.insert(0, ROOT)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import import_book  # noqa: E402  复用已验证的解析器

    sections, entries, meta = import_book.parse_book(UPSTREAM_REPO)
    w("  [parse] 上游解析：%d 节 / %d 条，commit %s" %
      (len(sections), len(entries), meta["commit"][:12]))

    # 用规范 schema 收敛（唯一收敛入口，与 tools/import_book.py 共用）
    canonical = LS.enrich_entries(entries, sections,
                                   commit_hash=meta.get("commit", ""),
                                   synced_at=meta.get("synced_at", ""))
    return sections, canonical, meta

def write_canonical(sections, entries, meta):
    os.makedirs(DATA, exist_ok=True)
    p = os.path.join(DATA, "htlb_entries.json")
    json.dump(entries, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    w("  [OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))

    p = os.path.join(DATA, "htlb_sections.json")
    json.dump(sections, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    w("  [OK] %s" % p)

    p = os.path.join(DATA, "sync_meta.json")
    json.dump(meta, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    w("  [OK] %s" % p)

def write_normalized(sections, entries):
    """派生视图 2：datasets/normalized/A_lifeguide.json"""
    os.makedirs(NORM, exist_ok=True)
    grade_cnt, scope_cnt, ratio_cnt, tier_cnt = {}, {}, {}, {}
    for e in entries:
        grade_cnt[e.get("grade", "?")] = grade_cnt.get(e.get("grade", "?"), 0) + 1
        scope_cnt[e.get("scope", "?")] = scope_cnt.get(e.get("scope", "?"), 0) + 1
        ratio_cnt[e.get("ratio", "?")] = ratio_cnt.get(e.get("ratio", "?"), 0) + 1
        tier_cnt[e.get("value_tier", "?")] = tier_cnt.get(e.get("value_tier", "?"), 0) + 1
    dispute = sum(1 for e in entries if e.get("is_dispute"))

    A = {
        "module": "A",
        "name": "高性价比人生指南（人生优化算法）",
        "upstream": {
            "repo": UPSTREAM_URL,
            "license": "正文 CC BY 4.0（代码见 LICENSE-CODE）",
            "local_repo": UPSTREAM_REPO,
            "commit": git_head(UPSTREAM_REPO),
            "commit_time": git_time(UPSTREAM_REPO),
        },
        "stats": {
            "sections": len(sections), "entries": len(entries),
            "by_grade": grade_cnt, "by_scope": scope_cnt, "by_ratio": ratio_cnt,
            "by_value_tier": tier_cnt,
            "disputed": dispute,
        },
        "schema": {
            "entry": LS.CANONICAL_ENTRY_FIELDS,
            "section": list(sections[0].keys()) if sections else [],
            "derived": ["value_tier", "cost_score", "audience", "urls", "xrefs", "todo"],
        },
        "sections": sections,
        "entries": entries,
    }
    p = os.path.join(NORM, "A_lifeguide.json")
    json.dump(A, io.open(p, "w", encoding="utf-8"), ensure_ascii=False)
    w("  [OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))
    w("       grades=%s" % grade_cnt)
    w("       ratio(收益档)=%s" % ratio_cnt)
    w("       value_tier(性价比档)=%s" % tier_cnt)
    return A

def write_lab_view(entries):
    """派生视图 3：HTLB-Lab/out/entries.json + entries.csv"""
    os.makedirs(LAB_OUT, exist_ok=True)
    views = [LS.derive_view(e) for e in entries]
    for v, e in zip(views, entries):
        v["audience"] = e.get("audience", "")
        v["urls"] = e.get("urls", [])
        v["xrefs"] = e.get("xrefs", [])
        v["todo"] = e.get("todo", False)

    p = os.path.join(LAB_OUT, "entries.json")
    json.dump(views, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    w("  [OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))

    cols = ["id", "section", "section_name", "no", "title", "money", "time", "will",
            "level", "ratio", "value_tier", "cost_score", "lens", "audience", "grade",
            "plain", "cost", "benefit", "source", "note", "is_dispute", "disputed",
            "todo", "urls", "xrefs"]
    p = os.path.join(LAB_OUT, "entries.csv")
    with io.open(p, "w", encoding="utf-8-sig", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        wr.writeheader()
        for v in views:
            row = dict(v)
            row["urls"] = " | ".join(v.get("urls") or [])
            row["xrefs"] = " | ".join(v.get("xrefs") or [])
            wr.writerow(row)
    w("  [OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))
    return views

def write_sql(sections, entries):
    """重生成 data/htlb_import.sql（与规范源一致）"""
    import import_book  # noqa: E402
    sql = import_book.gen_sql(sections, entries)
    p = os.path.join(DATA, "htlb_import.sql")
    io.open(p, "w", encoding="utf-8", newline="\n").write(sql)
    w("  [OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))

# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验，不写盘")
    a = ap.parse_args()

    w("=" * 74)
    w("人生指南数据统一 —— %s" % ("校验模式" if a.check else "写入模式"))
    w("=" * 74)

    w("\n[1] 从上游重建规范源")
    sections, entries, meta = build_canonical()

    w("\n[2] 规范校验")
    problems = LS.validate_entries(entries)
    if problems:
        w("  ❌ %d 项问题：" % len(problems))
        for p in problems[:20]:
            w("     - " + p)
    else:
        w("  ✅ 通过：entry_key 唯一 / 枚举值合法 / 必填齐全（共 %d 条）" % len(entries))

    # 三方一致性核对（与库内对比）
    w("\n[3] 与数据库 htlb_entry 核对")
    try:
        import pymysql
        conn = pymysql.connect(host="127.0.0.1", port=3306, user="root",
                               password="password", database="htlb_platform",
                               charset="utf8mb4")
        cur = conn.cursor()
        cur.execute("select entry_key, grade, ratio, scope, is_dispute from htlb_entry")
        db = {r[0]: r for r in cur.fetchall()}
        conn.close()
        w("  库内条目 %d 条，规范源 %d 条" % (len(db), len(entries)))
        missing = [e["entry_key"] for e in entries if e["entry_key"] not in db]
        diff = []
        for e in entries:
            row = db.get(e["entry_key"])
            if not row:
                continue
            if row[1] != e.get("grade") or row[2] != e.get("ratio") \
                    or row[3] != e.get("scope") or int(row[4]) != int(e.get("is_dispute") or 0):
                diff.append(e["entry_key"])
        w("  库中缺失 %d 个；字段不一致 %d 个" % (len(missing), len(diff)))
        if missing[:5]:
            w("    缺失样例: %s" % missing[:5])
        if diff[:5]:
            w("    不一致样例: %s" % diff[:5])
        w("  → 字段一致" if not missing and not diff else "  → 需重导库（python tools/import_book.py --load）")
    except Exception as e:
        w("  [WARN] 数据库不可达，跳过核对：%r" % (e,))

    if a.check:
        w("\n[CHECK] 未写盘")
        io.open(os.path.join(ROOT, "tools", "_unify_lifeguide.log"), "w",
                encoding="utf-8").write("\n".join(LOG))
        return 1 if problems else 0

    w("\n[4] 写规范源 data/")
    write_canonical(sections, entries, meta)

    w("\n[5] 写派生视图 datasets/normalized/")
    write_normalized(sections, entries)

    w("\n[6] 写派生视图 HTLB-Lab/out/")
    write_lab_view(entries)

    w("\n[7] 重生成 data/htlb_import.sql")
    write_sql(sections, entries)

    w("\n" + "=" * 74)
    w("统一完成")
    w("=" * 74)
    io.open(os.path.join(ROOT, "tools", "_unify_lifeguide.log"), "w",
            encoding="utf-8").write("\n".join(LOG))
    return 1 if problems else 0

if __name__ == "__main__":
    main()
