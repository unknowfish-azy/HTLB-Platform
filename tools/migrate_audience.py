# -*- coding: utf-8 -*-
"""给 htlb_entry 增加 audience 列（统一 schema 落地）

用法：
    python tools/migrate_audience.py --dry-run
    python tools/migrate_audience.py
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DB = dict(host="127.0.0.1", port=3306, user="root", password="password",
          database="htlb_platform", charset="utf8mb4")

DDL = ("ALTER TABLE htlb_entry "
       "ADD COLUMN audience varchar(255) default '' "
       "COMMENT '适用人群（上游「人群=」标签，可能为空）' AFTER scope")

SQL_UPD = ("UPDATE htlb_entry SET audience=%s WHERE entry_key=%s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    import pymysql
    import lifeguide_schema as LS

    conn = pymysql.connect(**DB)
    cur = conn.cursor()

    cur.execute("show columns from htlb_entry like 'audience'")
    if cur.fetchone():
        print("audience 列已存在，跳过 DDL")
    else:
        if a.dry_run:
            print("[DRY] " + DDL)
        else:
            cur.execute(DDL)
            conn.commit()
            print("[OK] 已增加 audience 列")

    # 回填：从规范源读取 audience
    import json
    import io
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    entries = json.load(io.open(os.path.join(root, "data", "htlb_entries.json"), encoding="utf-8"))

    problems = LS.validate_entries(entries)
    if problems:
        print("规范源校验未通过，中止：%s" % problems[:5])
        return 1

    n = 0
    for e in entries:
        aud = e.get("audience", "")
        if not aud:
            continue
        if a.dry_run:
            n += 1
            continue
        cur.execute(SQL_UPD, (aud, e["entry_key"]))
        n += cur.rowcount
    if a.dry_run:
        print("[DRY] 将回填 %d 条 audience" % n)
        conn.close()
        return 0

    conn.commit()
    print("[OK] 已回填 %d 条 audience" % n)

    cur.execute("select count(*) from htlb_entry where audience <> ''")
    print("库中 audience 非空：%d 条" % cur.fetchone()[0])
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
