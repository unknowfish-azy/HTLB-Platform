# -*- coding: utf-8 -*-
"""奇门遁甲 —— 端到端验收（Java 后端 8088 -> Python 5100 -> 盘面）

用法：
    python tools/_qimen_e2e.py
"""
import io
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

BACK = "http://127.0.0.1:8088/api/htlb/qimen"
PY = "http://127.0.0.1:5100"

LOG = []


def w(s=""):
    LOG.append(str(s))
    print(s, flush=True)


def get(url):
    try:
        r = urllib.request.urlopen(url, timeout=25)
        return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def post(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def main():
    w("=" * 74)
    w("奇门遁甲端到端验收")
    w("=" * 74)

    fails = []

    # 1. 服务在线
    w("\n[1] 服务健康检查")
    s, d = get(BACK + "/status")
    w("  后端 /status -> %s %s" % (s, d.get("msg")))
    if d.get("msg") != "online":
        fails.append("后端未识别到奇门本地服务")
    s, d = get(PY + "/v1/health")
    w("  Python /v1/health -> %s %s" % (s, d))

    # 2. GET 排盘
    w("\n[2] GET /pan 排盘")
    s, d = get(BACK + "/pan?when=" + urllib.parse.quote("2026-10-20T16:00")
               + "&method=" + urllib.parse.quote("时家"))
    w("  HTTP %s code=%s" % (s, d.get("code")))
    if d.get("code") != 0:
        fails.append("GET 排盘失败：%s" % d.get("msg"))
    pan = d.get("data") or {}
    w("  四柱 %s %s %s %s" % (pan.get("si_zhu", {}).get("year"),
                              pan.get("si_zhu", {}).get("month"),
                              pan.get("si_zhu", {}).get("day"),
                              pan.get("si_zhu", {}).get("time")))
    w("  节气 %s | 遁局 %s | 旬首 %s" % (pan.get("jie_qi"), pan.get("ju_full"),
                                         pan.get("xun_shou")))
    w("  值符 %s | 值使 %s | 宫数 %d" % (pan.get("zhi_fu_xing"),
                                        pan.get("zhi_shi_men"),
                                        len(pan.get("gongs", []))))
    # 与 lunar-python 基准真值比对（报告 §4 目标值）
    if pan.get("ju_full", "").startswith("阴遁6局"):
        w("  ✅ 遁局 == 阴遁6局（与 lunar-python 基准真值一致）")
    else:
        fails.append("遁局不是阴遁6局：%s" % pan.get("ju_full"))
    if pan.get("jie_qi") == "寒露":
        w("  ✅ 节气 == 寒露")
    else:
        fails.append("节气不是寒露：%s" % pan.get("jie_qi"))

    # 3. POST 排盘
    w("\n[3] POST /pan-post 排盘")
    s, d = post(BACK + "/pan-post", {"when": "2026-10-20T20:00", "method": "时家"})
    w("  HTTP %s code=%s" % (s, d.get("code")))
    if d.get("code") != 0:
        fails.append("POST 排盘失败：%s" % d.get("msg"))
    else:
        w("  遁局 %s" % (d.get("data") or {}).get("ju_full"))

    # 4. 四种排盘方法
    w("\n[4] 四种排盘方法")
    for m in ("时家", "日家", "月家", "年家"):
        s, d = get(BACK + "/pan?when=2026-10-20T16:00&method=" + urllib.parse.quote(m))
        if d.get("code") == 0:
            p = d["data"]
            w("  %-3s -> %s | 值符 %s | 值使 %s" % (
                m, p["ju_full"], p["zhi_fu_xing"], p["zhi_shi_men"]))
        else:
            w("  %-3s -> ❌ %s" % (m, d.get("msg")))
            fails.append("%s 排盘失败" % m)

    # 5. 错误处理
    w("\n[5] 错误处理")
    s, d = get(BACK + "/pan")
    w("  缺参数 -> HTTP %s code=%s msg=%s" % (s, d.get("code"), d.get("msg")))
    if d.get("code") != 400:
        fails.append("缺参数应返回 400，实际 %s" % d.get("code"))
    s, d = get(BACK + "/pan?when=abc")
    w("  非法时间 -> HTTP %s code=%s" % (s, d.get("code")))
    if d.get("code") != 400:
        fails.append("非法时间应返回 400，实际 %s" % d.get("code"))

    # 6. 与 Python 直连结果一致性
    w("\n[6] 后端代理结果 == Python 直连结果")
    s1, d1 = get(BACK + "/pan?when=2026-10-20T16:00")
    s2, d2 = post(PY + "/v1/pan", {"when": "2026-10-20T16:00", "method": "时家"})
    a, b = d1.get("data"), d2
    keys = ("si_zhu", "jie_qi", "ju_num", "ju_full", "xun_shou", "di_pan",
            "tian_pan", "jiu_xing", "ba_men", "ba_shen", "an_gan",
            "zhi_fu_xing", "zhi_shi_men", "kong_wang", "ma_zhi")
    same = all(a.get(k) == b.get(k) for k in keys if k in a and k in b)
    w("  比对 %d 个关键字段 -> %s" % (len(keys), "✅ 全一致" if same else "❌ 有差异"))
    if not same:
        for k in keys:
            if a.get(k) != b.get(k):
                w("    差异 %s: %r vs %r" % (k, a.get(k), b.get(k)))
        fails.append("后端与 Python 直连结果不一致")

    # 7. 与既有知识库接口共存
    w("\n[7] 与既有接口共存")
    s, d = get("http://127.0.0.1:8088/api/htlb/stats")
    w("  /api/htlb/stats -> HTTP %s code=%s" % (s, d.get("code")))
    if d.get("code") != 0:
        fails.append("既有 /api/htlb/stats 受影响")

    w("")
    w("=" * 74)
    if fails:
        w("❌ 验收失败（%d 项）：" % len(fails))
        for f in fails:
            w("   - " + f)
    else:
        w("✅ 端到端验收全部通过")
    w("=" * 74)

    io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "_qimen_e2e.log"), "w", encoding="utf-8").write("\n".join(LOG))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
