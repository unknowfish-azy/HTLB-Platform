import sqlite3
DB = r"E:\Projects\HTLB-Platform\datasets\rag\htlb_rag.sqlite"
out = open(r"E:\Projects\HTLB-Platform\tools\_probe_rag2.log", "w", encoding="utf-8")
def w(s=""):
    print(s); out.write(s + "\n")

con = sqlite3.connect(DB)
cur = con.cursor()
w("sqlite_master:")
for row in cur.execute("select type,name,tbl_name,sql from sqlite_master order by type,name"):
    w("  [%-6s] %-28s tbl=%s" % (row[0], row[1], row[2]))
    if row[3]:
        w("      SQL: " + " ".join(row[3].split()[:40])[:500])
w()
w("page_size=%s pages=%s" % tuple(cur.execute("pragma page_size").fetchone() + cur.execute("pragma page_count").fetchone()))
w()
for t in ["build_meta"]:
    for r in cur.execute("select * from build_meta"):
        w("build_meta: %r" % (r,))
w()
import os
w("db size=%d bytes" % os.path.getsize(DB))
w("freelist_count=%s" % cur.execute("pragma freelist_count").fetchone()[0])
con.close()
out.close()
