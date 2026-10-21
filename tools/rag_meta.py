# -*- coding: utf-8 -*-
"""
RAG 索引溯源元数据
==================
把「这批 chunk 是用哪份清单、哪个构建器、哪个 commit 生成的」写进
``build_meta``。只增删键值，不改 chunks / chunks_fts / chunk_embedding，
所以可以在现有库上安全补写，也可以在 ``rag_build.py`` 全量重建后自动执行。

用法:
    python tools/rag_meta.py
    python tools/rag_meta.py --db datasets/rag/htlb_rag.sqlite --print
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")
SCHEMA_VERSION = "1"


def _sha256_file(path):
    if not os.path.exists(path):
        return ""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _sha256_corpus(con):
    """按 chunk_id 排序哈希「可检索正文」，不把绝对路径/构建时间算进去。"""
    h = hashlib.sha256()
    for cid, module, kind, title, body in con.execute(
            "SELECT chunk_id, module, kind, title, body FROM chunks ORDER BY chunk_id"):
        h.update(("\x1f".join((cid or "", module or "", kind or "",
                               title or "", body or "")) + "\x1e").encode("utf-8"))
    return h.hexdigest()


def _git_commit(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=5, check=False)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _table_exists(con, name):
    return con.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
    ).fetchone() is not None


def collect(db_path=DB_PATH, root=ROOT):
    manifest = os.path.join(root, "datasets", "MANIFEST.json")
    builder = os.path.join(root, "tools", "rag_build.py")
    con = sqlite3.connect(db_path)
    try:
        module_counts = dict(con.execute(
            "SELECT module, COUNT(*) FROM chunks GROUP BY module ORDER BY module"))
        meta = {
            "schema_version": SCHEMA_VERSION,
            "modules": ",".join(module_counts),
            "module_counts": json.dumps(module_counts, ensure_ascii=False,
                                        sort_keys=True),
            "chunks": str(sum(module_counts.values())),
            "tokenizer": "bigram + unicode61",
            "db_path": os.path.abspath(db_path),
            "source_manifest": os.path.relpath(manifest, root),
            "source_manifest_sha256": _sha256_file(manifest),
            "corpus_sha256": _sha256_corpus(con),
            "builder": os.path.relpath(builder, root),
            "builder_sha256": _sha256_file(builder),
            "python_version": platform.python_version(),
            "sqlite_version": sqlite3.sqlite_version,
        }
        commit = _git_commit(root)
        if commit:
            meta["git_commit"] = commit
        if _table_exists(con, "chunk_embedding"):
            meta["embedding_rows"] = str(con.execute(
                "SELECT COUNT(*) FROM chunk_embedding").fetchone()[0])
        # 保留已有 built_at / embedding / embedding_dim；只在缺失时补时间。
        keys = {k for (k,) in con.execute("SELECT k FROM build_meta")}
        if "built_at" not in keys:
            meta["built_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return meta
    finally:
        con.close()


def write(db_path=DB_PATH, root=ROOT, verbose=False):
    meta = collect(db_path, root)
    con = sqlite3.connect(db_path, timeout=30)
    try:
        with con:
            con.executemany(
                "INSERT OR REPLACE INTO build_meta (k, v) VALUES (?, ?)",
                sorted(meta.items()))
    finally:
        con.close()
    if verbose:
        for k, v in sorted(meta.items()):
            print(f"{k}: {v}")
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description="补写 RAG build_meta 溯源信息")
    ap.add_argument("--db", default=DB_PATH)
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--print", action="store_true", dest="show",
                    help="写入后打印全部元数据")
    args = ap.parse_args(argv)
    if not os.path.exists(args.db):
        print(f"找不到数据库: {args.db}", file=sys.stderr)
        return 1
    write(args.db, args.root, verbose=args.show)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
