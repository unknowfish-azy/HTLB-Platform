# -*- coding: utf-8 -*-
"""
HTLB-Platform 知识库导入脚本

把 HowToLiveBetter 仓库（唯一数据源）的 book/*.md 解析为：
  data/htlb_sections.json
  data/htlb_entries.json
  data/sync_meta.json
  data/htlb_import.sql

再用 MySQL 客户端导入 htlb_platform 库（--load 时）。

用法：
  python tools/import_book.py                    # 解析 + 生成
  python tools/import_book.py --load             # 解析 + 生成 + 导库
  python tools/import_book.py --repo <其他路径> --load --password xxx
"""
import argparse
import json
import os
import re
import subprocess
import sys
import datetime

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_REPO = r"E:\Projects\HowToLiveBetter"
DATA_DIR = os.path.join(PROJECT, "data")
MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"

FIELD_RE = re.compile(r"^- ([^：:]{1,12})[：:]\s?(.*)$")
HEADING_RE = re.compile(r"^# (\d+)\. (.*)$")
ENTRY_RE = re.compile(r"^### (\d+)\. (.*)$")
LABEL_RE = re.compile(r"^<!--\s*(.*?)\s*-->$")

KNOWN_FIELDS = {
    "成本": "cost_text",
    "说人话": "plain",
    "收益": "gain",
    "证据等级": "grade",
    "来源": "sources",
    "备注": "note",
}

DB = "htlb_platform"


def esc(s: str) -> str:
    if s is None:
        return ""
    return (
        s.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace('"', '\\"')
        .replace("\r\n", "\n")
        .replace("\n", "\\n")
    )


def git_commit(repo: str) -> str:
    try:
        return (
            subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=repo,
                capture_output=True,
                text=True,
            ).stdout.strip()
            or "unknown"
        )
    except Exception:
        return "unknown"


def parse_entry_block(lines):
    """解析一个条目的行块（含 ### 标题行与成本标签注释行）。"""
    m = ENTRY_RE.match(lines[0])
    if not m:
        return None
    entry_no = int(m.group(1))
    title = m.group(2).strip()

    fields = {}      # 中文名 -> text
    order = []
    extra = {}
    label_raw = ""

    for line in lines[1:]:
        lm = LABEL_RE.match(line.strip())
        if lm:
            label_raw = lm.group(1)
            continue
        fm = FIELD_RE.match(line)
        if fm:
            name, val = fm.group(1).strip(), fm.group(2).strip()
            if name in fields:
                fields[name] += "\n" + val
            else:
                fields[name] = val
                order.append(name)
        elif line.strip() and fields:
            # 续行接到最近一个字段
            last = order[-1] if order else None
            if last:
                joiner = "" if fields[last].endswith(" ") else " "
                fields[last] = fields[last] + joiner + line.strip()

    cost_label = label_raw
    cost_money = cost_time = cost_will = ratio = scope = audience = ""
    if label_raw:
        for kv in label_raw.split():
            if "=" in kv:
                k, v = kv.split("=", 1)
                if k == "钱":
                    cost_money = v
                elif k == "时间":
                    cost_time = v
                elif k == "毅力":
                    cost_will = v
                elif k == "收益":
                    ratio = v
                elif k == "口径":
                    scope = v
                elif k == "人群":
                    audience = v

    unknown = {k: fields[k] for k in order if k not in KNOWN_FIELDS}

    grade_raw = fields.get("证据等级", "").strip()
    gm = re.match(r"^([ABC])", grade_raw)
    grade = gm.group(1) if gm else "C"

    return {
        "entry_no": entry_no,
        "title": title,
        "cost_label": cost_label,
        "cost_money": cost_money,
        "cost_time": cost_time,
        "cost_will": cost_will,
        "ratio": ratio,
        "scope": scope,
        "audience": audience,
        "cost_text": fields.get("成本", ""),
        "plain": fields.get("说人话", ""),
        "gain": fields.get("收益", ""),
        "grade": grade,
        "sources": fields.get("来源", ""),
        "note": fields.get("备注", ""),
        "is_dispute": 1 if fields.get("备注", "").startswith("争议") else 0,
        "extra_fields": unknown or None,
    }


def parse_book(repo: str):
    book_dir = os.path.join(repo, "book")
    if not os.path.isdir(book_dir):
        raise SystemExit("找不到 book 目录: %s" % book_dir)

    commit = git_commit(repo)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sections, entries = [], []
    for fn in sorted(os.listdir(book_dir)):
        if not fn.endswith(".md"):
            continue
        sec_no = int(fn.split("-")[0])
        sec_title = fn.split("-", 1)[1][:-3]
        text = open(os.path.join(book_dir, fn), encoding="utf-8").read()
        text = text.replace("\r\n", "\n")

        # 节标题以正文标题行为准（与文件名一致）
        hm = HEADING_RE.match(text.lstrip().split("\n")[0])
        if hm:
            sec_title = hm.group(2).strip()

        lines = text.split("\n")
        # 节导语：标题行后到第一个条目/分组标记之间
        intro_lines = []
        for line in lines[1:]:
            if ENTRY_RE.match(line) or line.startswith("<!--"):
                break
            if line.startswith("[←") or line.startswith("[←"):
                continue
            intro_lines.append(line)
        intro = "\n".join(intro_lines).strip()

        # 切条目块
        blocks, cur = [], None
        for line in lines:
            if ENTRY_RE.match(line):
                if cur:
                    blocks.append(cur)
                cur = [line]
            elif cur is not None:
                cur.append(line)
        if cur:
            blocks.append(cur)

        sec_entries = []
        for b in blocks:
            e = parse_entry_block(b)
            if e is None:
                continue
            e["section_no"] = sec_no
            e["section_title"] = sec_title
            e["entry_key"] = "s%02de%02d" % (sec_no, e["entry_no"])
            e["commit_hash"] = commit
            e["synced_at"] = now
            sec_entries.append(e)

        sections.append(
            {
                "section_no": sec_no,
                "title": sec_title,
                "intro": intro,
                "file_name": "book/" + fn,
                "entry_count": len(sec_entries),
                "commit_hash": commit,
                "synced_at": now,
            }
        )
        entries.extend(sec_entries)

    meta = {
        "repo": repo,
        "commit": commit,
        "synced_at": now,
        "sections": len(sections),
        "entries": len(entries),
        "grades": {
            g: sum(1 for e in entries if e["grade"] == g)
            for g in ("A", "B", "C")
        },
        "dispute": sum(1 for e in entries if e["is_dispute"]),
    }
    return sections, entries, meta


def gen_sql(sections, entries):
    out = []
    out.append("-- generated by tools/import_book.py, do not edit")
    out.append("set names utf8mb4;")
    out.append("delete from htlb_entry;")
    out.append("delete from htlb_section;")
    for s in sections:
        out.append(
            "insert into htlb_section (section_no, title, intro, file_name, entry_count, commit_hash, synced_at) "
            "values (%d, '%s', '%s', '%s', %d, '%s', now());"
            % (s["section_no"], esc(s["title"]), esc(s["intro"]), esc(s["file_name"]),
               s["entry_count"], esc(s["commit_hash"]))
        )
    for e in entries:
        out.append(
            "insert into htlb_entry (section_no, section_title, entry_no, entry_key, title, cost_label, "
            "cost_money, cost_time, cost_will, ratio, scope, audience, cost_text, plain, gain, grade, sources, note, "
            "is_dispute, extra_fields, commit_hash, synced_at) values (\n"
            "  %d, '%s', %d, '%s', '%s', '%s',\n"
            "  '%s', '%s', '%s', '%s', '%s', '%s',\n"
            "  '%s', '%s', '%s', '%s', '%s', '%s',\n"
            "  %d, '%s', '%s', now());"
            % (
                e["section_no"], esc(e["section_title"]), e["entry_no"], e["entry_key"],
                esc(e["title"]), esc(e["cost_label"]),
                esc(e["cost_money"]), esc(e["cost_time"]), esc(e["cost_will"]),
                esc(e["ratio"]), esc(e["scope"]), esc(e.get("audience", "")),
                esc(e["cost_text"]), esc(e["plain"]), esc(e["gain"]), esc(e["grade"]),
                esc(e["sources"]), esc(e["note"]),
                e["is_dispute"],
                esc(json.dumps(e["extra_fields"], ensure_ascii=False)) if e["extra_fields"] else "",
                esc(e["commit_hash"]),
            )
        )
    out.append("-- done")
    return "\n".join(out)


def load_sql(sql_path, password):
    if not os.path.exists(MYSQL):
        raise SystemExit("找不到 mysql 客户端: %s" % MYSQL)
    with open(sql_path, "rb") as f:
        proc = subprocess.run(
            [MYSQL, "-uroot", "-p" + password, "--default-character-set=utf8mb4", DB],
            stdin=f,
            capture_output=True,
            text=True,
        )
    if proc.returncode != 0:
        raise SystemExit("导入失败:\n%s" % proc.stderr[:4000])
    err = proc.stderr.strip()
    if err and "insecure" not in err:
        print("mysql warn:", err[:500])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=DEFAULT_REPO)
    ap.add_argument("--load", action="store_true")
    ap.add_argument("--password", default="password")
    args = ap.parse_args()

    os.makedirs(DATA_DIR, exist_ok=True)
    sections, entries, meta = parse_book(args.repo if os.path.isdir(args.repo) else DEFAULT_REPO)

    # 收敛到规范 schema（唯一收敛入口，与 tools/unify_lifeguide.py 共用）
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import lifeguide_schema as LS
        entries = LS.enrich_entries(entries, sections,
                                    commit_hash=meta.get("commit", ""),
                                    synced_at=meta.get("synced_at", ""))
        problems = LS.validate_entries(entries)
        if problems:
            print("规范校验未通过（%d 项），中止：" % len(problems), file=sys.stderr)
            for p in problems[:10]:
                print("  - " + p, file=sys.stderr)
            return 1
        print("规范校验通过：%d 条，entry_key 唯一 / 枚举合法" % len(entries))
    except ImportError:
        print("[WARN] 未找到 lifeguide_schema.py，写入原始条目（派生字段缺失）", file=sys.stderr)

    json.dump(sections, open(os.path.join(DATA_DIR, "htlb_sections.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump(entries, open(os.path.join(DATA_DIR, "htlb_entries.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump(meta, open(os.path.join(DATA_DIR, "sync_meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    sql = gen_sql(sections, entries)
    sql_path = os.path.join(DATA_DIR, "htlb_import.sql")
    open(sql_path, "w", encoding="utf-8", newline="\n").write(sql)

    print(json.dumps(meta, ensure_ascii=False))
    print("data/htlb_import.sql written:", sql_path)

    if args.load:
        load_sql(sql_path, args.password)
        print("loaded into", DB)


if __name__ == "__main__":
    main()
