import sqlite3, os
DB = r"E:\Projects\HTLB-Platform\datasets\rag\htlb_rag.sqlite"
out = open(r"E:\Projects\HTLB-Platform\tools\_probe_rag.log", "w", encoding="utf-8")
def w(s=""):
    print(s); out.write(s + "\n")

con = sqlite3.connect(DB)
cur = con.cursor()
w("tables:")
for (name,) in cur.execute("select name from sqlite_master where type='table' order by name"):
    cnt = cur.execute("select count(*) from `%s`" % name).fetchone()[0]
    w("  %-24s rows=%d" % (name, cnt))
    cols = cur.execute("PRAGMA table_info(`%s`)" % name).fetchall()
    for c in cols:
        w("      %-22s %s" % (c[1], c[2]))
    sm = cur.execute("select sql from sqlite_master where type='table' and name=?", (name,)).fetchone()[0]
    w("      SQL: " + " ".join(sm.split())[:600])
    try:
        rows = cur.execute("select * from `%s` limit 2" % name).fetchall()
        for r in rows:
            for c, v in zip(cols, r):
                sv = str(v)
                if len(sv) > 300:
                    sv = sv[:300] + "..."
                w("        %-20s = %s" % (c[1], sv))
            w("        ---")
    except Exception as e:
        w("      ERR " + str(e))
    w()
con.close()
out.close()
