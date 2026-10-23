# -*- coding: utf-8 -*-
"""
向量索引构建 —— 为 RAG 库的全部 chunk 生成 BGE-small-zh-v1.5 嵌入
=================================================================

与关键词通道（FTS5 bigram + BM25）并列，构成混合检索的两半。

产出：`chunk_embedding(chunk_id TEXT PRIMARY KEY, vec BLOB)` 表，
向量以 float32 小端字节存 BLOB（512 维 × 4 字节 = 2048 B/条）。

**必须在每次 rag_build 重建索引后重跑**（rag_build.py 已自动调用）——
重建会 DROP 整库，向量表随之消失，不重算则检索静默退回纯关键词。

用法：
    python tools/embed_build.py          # 独立重算
    python tools/rag_build.py            # 含重建索引 + 自动重算向量
"""
import os
import sqlite3
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(ROOT, "tools"))
from embedding_model import BgeEmbedder  # noqa: E402

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")

def rebuild(db_path=DB, batch_size=32, verbose=True):
    """重算全部 chunk 的嵌入并写入 chunk_embedding 表，返回条数。

    与并发构建共存：其它会话可能正在跑 rag_build 或正在响应检索查询，
    SQLite 会出现短暂写锁。busy_timeout 放大到 30 秒，仍失败则重试一次——
    向量写不进去不会报错给用户，只会让检索静默退化成纯关键词。
    """
    last = None
    for attempt in (1, 2):
        try:
            return _rebuild_once(db_path, batch_size, verbose)
        except sqlite3.OperationalError as e:
            last = e
            if verbose:
                print("  向量写入被占用（第 %d 次）: %s" % (attempt, e))
            time.sleep(3)
    raise last

def _rebuild_once(db_path, batch_size, verbose):
    t0 = time.time()
    con = sqlite3.connect(db_path, timeout=30)
    con.execute("PRAGMA busy_timeout=30000")
    rows = con.execute(
        "SELECT chunk_id, title, body FROM chunks ORDER BY chunk_id").fetchall()
    if not rows:
        con.close()
        raise RuntimeError("chunks 表为空，先跑 rag_build")

    emb = BgeEmbedder()
    texts = ["%s\n%s" % ((t or ""), (b or "")) for _, t, b in rows]

    vecs = []
    for i in range(0, len(texts), batch_size):
        vecs.append(emb.embed(texts[i:i + batch_size]))
        if verbose and (i // batch_size) % 8 == 0:
            print("  已嵌入 %d/%d" % (min(i + batch_size, len(texts)), len(texts)))
    mat = np.concatenate(vecs, axis=0)

    # 整段写入放进单个事务：中断时要么保留旧向量表、要么得到完整新表，
    # 不会留下半截（半截 = 检索时静默退化成纯关键词）。
    with con:
        con.execute("DROP TABLE IF EXISTS chunk_embedding")
        con.execute("CREATE TABLE chunk_embedding ("
                    "chunk_id TEXT PRIMARY KEY, vec BLOB)")
        con.executemany("INSERT INTO chunk_embedding VALUES (?, ?)",
                        [(cid, mat[i].tobytes())
                         for i, (cid, _, _) in enumerate(rows)])
        con.execute("INSERT OR REPLACE INTO build_meta (k,v) "
                    "VALUES ('embedding','bge-small-zh-v1.5')")
        con.execute("INSERT OR REPLACE INTO build_meta (k,v) "
                    "VALUES ('embedding_dim','512')")
        con.execute("INSERT OR REPLACE INTO build_meta (k,v) "
                    "VALUES ('embedding_rows',?)", (len(rows),))
    total = con.execute("SELECT COUNT(*) FROM chunk_embedding").fetchone()[0]
    con.close()
    if verbose:
        print("向量写入 %d 条，耗时 %.1fs（库体积 %.1f MB）"
              % (total, time.time() - t0,
                 os.path.getsize(db_path) / 1024 / 1024))
    return total

def main():
    if not os.path.exists(DB):
        print("索引不存在，先跑 tools/rag_build.py")
        return 1
    rebuild(DB)
    return 0

if __name__ == "__main__":
    sys.exit(main())
