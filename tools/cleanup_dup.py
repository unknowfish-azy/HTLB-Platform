# -*- coding: utf-8 -*-
"""确认正式副本完好后，清理工作区根目录的重复克隆（tianji/ baipan/）"""
import os, shutil, json

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw")
out = []
def w(s=""): out.append(str(s))

def count(d):
    n = 0
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != ".git"]
        n += len(files)
    return n

# 1) 确认正式副本存在且非空
canon = {"tianji": os.path.join(RAW, "tianji"),
         "chinese-metaphysics-skills": os.path.join(RAW, "chinese-metaphysics-skills")}
dup = {"tianji": os.path.join(ROOT, "tianji"),
       "baipan": os.path.join(ROOT, "baipan")}

ok = True
for k, d in canon.items():
    n = count(d) if os.path.isdir(d) else -1
    w("正式副本 %-28s files=%s" % (k, n))
    if n < 10:
        ok = False
        w("  !! 正式副本异常，禁止清理")

w("")
if not ok:
    w("[ABORT] 正式副本不完整，未做任何删除")
else:
    for k, d in dup.items():
        if os.path.isdir(d):
            n = count(d)
            w("重复目录 %-10s files=%d  -> %s" % (k, n, d))
            shutil.rmtree(d, ignore_errors=True)
            w("  删除后存在？%s" % os.path.isdir(d))
        else:
            w("重复目录 %-10s 不存在，跳过" % k)

w("")
w("清理后 datasets/raw 内容：")
for name in sorted(os.listdir(RAW)):
    d = os.path.join(RAW, name)
    if os.path.isdir(d):
        w("  %-32s files=%d" % (name, count(d)))

w("")
w("工作区根目录残留检查：")
for name in ("tianji", "baipan"):
    w("  %-10s exists=%s" % (name, os.path.isdir(os.path.join(ROOT, name))))

open(os.path.join(ROOT, "tools", "_cleanup.log"), "w", encoding="utf-8").write("\n".join(out))
print("ok")
