# -*- coding: utf-8 -*-
"""
htlb-console 全站端到端巡检
===========================
对每个页面：
  1. 路由可达（经 5177 dev server，SPA 返回 200 即算通）
  2. 该页面依赖的 /api 接口真实调用，判断「有没有真数据」

只做只读探测，不改任何文件。
"""
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:5177"
PAGES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "htlb-console", "src", "pages")

PAT = re.compile(r"""(?:api|requestApi|postApi)\(\s*[`'"](\/api\/[^`'"\s]+)""")


def get(url, timeout=30):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:
        return "ERR", str(e)[:80]


def main():
    files = sorted(f for f in os.listdir(PAGES_DIR) if f.endswith(".tsx"))
    print("=" * 78)
    print("页面依赖接口清单")
    print("=" * 78)
    deps = {}
    for f in files:
        src = io.open(os.path.join(PAGES_DIR, f), encoding="utf-8", errors="replace").read()
        paths = sorted(set(PAT.findall(src)))
        deps[f[:-4]] = paths
        print("  %-18s %s" % (f[:-4], ", ".join(p.replace("/api/htlb/", "") for p in paths) or "(无 /api 调用)"))

    print()
    print("=" * 78)
    print("路由可达性（经 5177）")
    print("=" * 78)
    routes = [
        "/", "/decisions", "/calc", "/radar", "/qimen", "/chat", "/book", "/classics",
        "/rag", "/bazi", "/personality", "/zodiac", "/calendar", "/wuxing",
        "/stock/watch", "/stock/tech", "/stock/ai", "/stock/news", "/stock/data", "/divination",
    ]
    for r in routes:
        s, b = get(BASE + r)
        print("  %-16s %s" % (r, "OK" if s == 200 else "FAIL %s" % s))

    print()
    print("=" * 78)
    print("核心接口实调（判断有没有真数据）")
    print("=" * 78)
    cases = [
        ("首页检索", "/api/htlb/search", {"q": "押金"}),
        ("人生指南 A", "/api/htlb/rag/search", {"q": "押金", "module": "A", "topK": 3}),
        ("古籍 H", "/api/htlb/rag/search", {"q": "乾卦", "module": "H", "topK": 3}),
        ("古籍 I", "/api/htlb/rag/search", {"q": "上善若水", "module": "I", "topK": 3}),
        ("古籍 J", "/api/htlb/rag/search", {"q": "知彼知己", "module": "J", "topK": 3}),
        ("古籍 K", "/api/htlb/rag/search", {"q": "邹忌", "module": "K", "topK": 3}),
        ("星座 F", "/api/htlb/rag/search", {"q": "双鱼座", "module": "F", "topK": 3}),
        ("人格 B", "/api/htlb/rag/search", {"q": "自尊心", "module": "B", "topK": 3}),
        ("八字 C", "/api/htlb/rag/search", {"q": "日主", "module": "C", "topK": 3}),
        ("五行 D", "/api/htlb/rag/search", {"q": "五行", "module": "D", "topK": 3}),
        ("奇门 E", "/api/htlb/rag/search", {"q": "开门", "module": "E", "topK": 3}),
        ("日历日课", "/api/htlb/rag/days", {"from": "2026-10-01", "to": "2026-10-31"}),
        ("八字排盘", "/api/htlb/bazi/paipan", {"birth": "1990-05-15T14:30", "gender": "male"}),
        ("五行人格", "/api/htlb/wuxing/persona", {"birth": "1990-05-15T14:30", "gender": "male"}),
        ("决策列表", "/api/htlb/decisions", {}),
        ("算账规则", "/api/htlb/calc/rules", {}),
    ]
    for label, path, params in cases:
        url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
        s, b = get(url)
        verdict = "?"
        detail = ""
        try:
            d = json.loads(b)
            data = d.get("data") if isinstance(d, dict) else d
            code = d.get("code") if isinstance(d, dict) else None
            if code not in (0, 200, None):
                verdict = "业务码 %s" % code
                detail = str(d.get("msg"))[:50]
            elif isinstance(data, list):
                verdict = "OK %d 条" % len(data)
            elif isinstance(data, dict):
                for k in ("hits", "days", "rows", "items", "list"):
                    if k in data and isinstance(data[k], list):
                        verdict = "OK %s=%d" % (k, len(data[k]))
                        break
                else:
                    verdict = "OK obj(%d key)" % len(data)
            elif data is None:
                verdict = "空"
            else:
                verdict = "OK"
        except Exception:
            verdict = "非JSON"
            detail = b[:50]
        print("  %-10s %-34s HTTP %-4s %-14s %s" % (label, path.replace("/api/htlb/", ""), s, verdict, detail))

    return 0


if __name__ == "__main__":
    sys.exit(main())
