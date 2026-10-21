# -*- coding: utf-8 -*-
"""第二轮：补测首页 sections、需匿名头的接口、stock/qimen/mini/radar，以及 C 模块存量。"""
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5177"
ANON = {"X-Anon-Id": "anon-audit-0001"}
ANON2 = {"X-Anon-Id": "anon-audit-0001", "Content-Type": "application/json"}


def req(url, headers=None, method="GET", body=None, timeout=60):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    r = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        resp = urllib.request.urlopen(r, timeout=timeout)
        return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:
        return "ERR", str(e)[:80]


def show(label, s, b, limit=90):
    try:
        d = json.loads(b)
        code = d.get("code")
        msg = d.get("msg")
        data = d.get("data") if isinstance(d, dict) else d
        if code not in (0, 200, None):
            info = "业务码%s %s" % (code, str(msg)[:60])
        elif isinstance(data, list):
            info = "列表 %d 条" % len(data)
        elif isinstance(data, dict):
            n = ""
            for k in ("hits", "days", "rows", "items", "list", "sections", "rules"):
                if k in data and isinstance(data[k], list):
                    n = " %s=%d" % (k, len(data[k]))
                    break
            info = "obj(%d key)%s" % (len(data), n)
        elif data is None:
            info = "空"
        else:
            info = str(data)[:50]
    except Exception:
        info = "非JSON " + b[:60]
    print("  %-14s HTTP %-4s %s" % (label, s, info[:limit]))


def main():
    print("=" * 78)
    print("首页 / 条目（sections / entries）")
    print("=" * 78)
    s, b = req(BASE + "/api/htlb/sections")
    show("sections", s, b)
    s, b = req(BASE + "/api/htlb/search?" + urllib.parse.urlencode({"q": "押金"}))
    show("search 押金", s, b)
    s, b = req(BASE + "/api/htlb/stats")
    show("stats", s, b)

    print()
    print("=" * 78)
    print("带 X-Anon-Id 的决策/算账")
    print("=" * 78)
    s, b = req(BASE + "/api/htlb/decisions", headers=ANON)
    show("decisions", s, b)
    s, b = req(BASE + "/api/htlb/calc/rules", headers=ANON)
    show("calc/rules", s, b)

    print()
    print("=" * 78)
    print("各模块存量（topK=1 探 module 是否有货）")
    print("=" * 78)
    for m in "ABCDEFGHIJK":
        s, b = req(BASE + "/api/htlb/rag/search?" + urllib.parse.urlencode({"q": "的", "module": m, "topK": 5}))
        try:
            n = len((json.loads(b).get("data") or {}).get("hits") or [])
        except Exception:
            n = "?"
        print("  模块 %s  hits=%s" % (m, n))

    print()
    print("=" * 78)
    print("stock / qimen / mini / radar / bazi / wuxing 状态类接口")
    print("=" * 78)
    for label, p in [
        ("stock/status", "/api/htlb/stock/status"),
        ("qimen/status", "/api/htlb/qimen/status"),
        ("mini/status", "/api/htlb/mini/status"),
        ("radar/sources", "/api/htlb/radar/sources"),
        ("bazi/status", "/api/htlb/bazi/status"),
        ("wuxing/status", "/api/htlb/wuxing/status"),
        ("rag/status", "/api/htlb/rag/status"),
        ("bazi/cities", "/api/htlb/bazi/cities"),
    ]:
        s, b = req(BASE + p, timeout=40)
        show(label, s, b, 80)

    print()
    print("=" * 78)
    print("股票：自选报价（真实接口）")
    print("=" * 78)
    s, b = req(BASE + "/api/htlb/stock/quote?" + urllib.parse.urlencode({"code": "600519"}), timeout=40)
    show("quote 600519", s, b)
    s, b = req(BASE + "/api/htlb/stock/news", timeout=40)
    show("news", s, b)

    print()
    print("=" * 78)
    print("奇门排盘（真算）")
    print("=" * 78)
    s, b = req(BASE + "/api/htlb/qimen/pan?" + urllib.parse.urlencode({"time": "2026-10-21T10:00"}), timeout=40)
    show("qimen/pan", s, b)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
