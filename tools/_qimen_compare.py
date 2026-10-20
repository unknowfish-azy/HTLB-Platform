# -*- coding: utf-8 -*-
"""奇门遁甲 —— Python 实现 vs 上游 qfdk/qimen 实跑逐盘比对

比对脚本：
  上游 JS : .tmp/qimen-run/compare_qimen.js  -> .tmp/qimen-run/qimen_upstream.json
  Python  : tools/qimen_api.py

用法：
    python tools/_qimen_compare.py
"""
import io
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qimen_api as Q  # noqa: E402

ROOT = r"E:\Projects\HTLB-Platform"
UP = os.path.join(ROOT, ".tmp", "qimen-run", "qimen_upstream.json")

LOG = []


def w(s=""):
    LOG.append(str(s))
    print(s, flush=True)


def main():
    upstream = json.load(io.open(UP, encoding="utf-8"))

    w("=" * 74)
    w("奇门遁甲 Python 实现 vs 上游 qfdk/qimen 实跑比对")
    w("样本 %d 盘" % len(upstream))
    w("=" * 74)

    total_cmp = 0
    total_bad = 0
    bad_pans = []

    for u in upstream:
        when = u["when"]
        y, mo, d = int(when[0:4]), int(when[5:7]), int(when[8:10])
        h, mi = int(when[11:13]), int(when[14:16])
        import datetime as dt
        p = Q.qimen_pan(dt.datetime(y, mo, d, h, mi), "时家")

        w("")
        w("-" * 74)
        w("【%s】" % when)
        w("-" * 74)

        # ---- 逐字段比对 ----
        checks = []

        def chk(name, mine, theirs, transform=None):
            a = mine
            b = theirs
            if transform:
                b = transform(b)
            checks.append((name, a, b, a == b))

        # 四柱
        chk("四柱.年", p["si_zhu"]["year"], u["siZhu"]["year"])
        chk("四柱.月", p["si_zhu"]["month"], u["siZhu"]["month"])
        chk("四柱.日", p["si_zhu"]["day"], u["siZhi"]["day"] if "siZhi" in u else u["siZhu"]["day"])
        chk("四柱.时", p["si_zhu"]["time"], u["siZhu"]["time"])

        # 节气 / 遁局
        chk("节气", p["jie_qi"], u["jieQi"])
        chk("阴阳遁", p["yin_yang"], "阳遁" if u["yinYang"] == "yang" else "阴遁")
        chk("局数", p["ju_num"], int(u["juNum"]))
        chk("三元", p["yuan"], u["yuan"])

        # 旬首
        chk("旬首六仪", p["xun_shou"], u["xunShou"])

        # 值符值使
        # 上游 pan.zhiFuGong = 转动后落宫；pan.zhiFuYuanGong = 原位宫
        chk("值符落宫", p["zhi_fu_gong_landing"], str(u["zhiFuGong"]))
        chk("值符星", p["zhi_fu_xing"], u["zhiFuXing"])
        chk("值使宫", p["zhi_shi_gong"], str(u["zhiShiGong"]))
        chk("值使门", p["zhi_shi_men"], u["zhiShiMen"])

        # 空亡 / 驿马
        chk("旬空", "".join(p["kong_wang"]), "".join(u["kongWangZhi"]))
        chk("驿马", p["ma_zhi"], u["maStar"])

        # 盘面（九宫字典）
        for g in "123456789":
            chk("地盘[%s]" % g, p["di_pan"].get(g, ""), u["diPan"].get(g, ""))
            chk("天盘[%s]" % g, p["tian_pan"].get(g, ""), u["tianPan"].get(g, ""))
            chk("九星[%s]" % g, p["jiu_xing"].get(g, ""), u["jiuXing"].get(g, ""))
            chk("八门[%s]" % g, p["ba_men"].get(g, ""), u["baMen"].get(g, ""))
            chk("八神[%s]" % g, p["ba_shen"].get(g, ""), u["baShen"].get(g, ""))
            chk("暗干[%s]" % g, p["an_gan"].get(g, ""), u["anGan"].get(g, ""))

        bad = [c for c in checks if not c[3]]
        total_cmp += len(checks)
        total_bad += len(bad)
        if bad:
            bad_pans.append(when)
            w("  ❌ %d/%d 项不一致：" % (len(bad), len(checks)))
            for name, mine, theirs, _ in bad[:20]:
                w("     %-14s Python=%-8r 上游=%r" % (name, mine, theirs))
        else:
            w("  ✅ %d 项全一致（含九宫全盘 + 暗干 + 空亡 + 驿马）" % len(checks))

        # 自校验
        probs = Q.validate_pan(p)
        if probs:
            w("  ❌ 自校验失败：%s" % probs)
            total_bad += len(probs)

    w("")
    w("=" * 74)
    w("总计：%d 项比对，%d 项不一致，%d/%d 盘完全一致" %
      (total_cmp, total_bad, len(upstream) - len(bad_pans), len(upstream)))
    if bad_pans:
        w("有差异的盘：%s" % bad_pans)
    w("=" * 74)

    io.open(os.path.join(ROOT, "tools", "_qimen_verify.log"), "w",
            encoding="utf-8").write("\n".join(LOG))
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
