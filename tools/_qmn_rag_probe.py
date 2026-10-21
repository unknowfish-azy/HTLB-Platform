import sqlite3, os

DB = r"E:\Projects\HTLB-Platform\datasets\rag\htlb_rag.sqlite"
print("exists:", os.path.exists(DB), "size MB:", round(os.path.getsize(DB) / 1048576, 2) if os.path.exists(DB) else 0)

con = sqlite3.connect(DB)
cur = con.cursor()
cur.execute("select name from sqlite_master where type='table'")
print("tables:", cur.fetchall())

print("\n=== chunks by module ===")
for r in cur.execute("select module, count(*) from chunks group by module order by module"):
    print(r)

print("\n=== by module/kind ===")
for r in cur.execute("select module, kind, count(*) from chunks group by module, kind order by module, kind"):
    print(r)

print("\n=== unknown module sample ===")
for r in cur.execute("select chunk_id, module, kind, substr(title,1,50) from chunks where module not in ('A','B','C','D','E','F','G') limit 20"):
    print(r)
con.close()
