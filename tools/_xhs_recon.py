# -*- coding: utf-8 -*-
"""Task 88: 小红书笔记取证 + GitHub 溯源（REA 模式 / 仅公开内容）"""
import json, re, sys, os
import urllib.request, urllib.parse, ssl

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def get(url, headers=None, timeout=30):
    h = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "replace")


print("=" * 70)
print("[A] 小红书分享页取证")
print("=" * 70)

URL = ("https://www.xiaohongshu.com/discovery/item/6ad5ac65000000002a00fb29"
       "?source=webshare&xhsshare=pc_web"
       "&xsec_token=ABXNrTsIV9IvXH9eOmBLHJnL99MyoLxIKrMOkbaQfnJig="
       "&xsec_source=pc_share")
try:
    st, html = get(URL)
    print("HTTP", st, "len", len(html))
except Exception as e:
    print("FETCH FAIL:", repr(e))
    html = ""

if html:
    dump = r"E:\Projects\HTLB-Platform\.tmp\xhs.html"
    os.makedirs(os.path.dirname(dump), exist_ok=True)
    open(dump, "w", encoding="utf-8").write(html)
    print("saved ->", dump)

    # 标题 / meta
    for pat, name in [(r"<title>(.*?)</title>", "title"),
                      (r'<meta name="description" content="(.*?)"', "meta_desc"),
                      (r'<meta name="og:title" content="(.*?)"', "og:title"),
                      (r'<meta property="og:title" content="(.*?)"', "og:title2"),
                      (r'<meta name="keywords" content="(.*?)"', "keywords")]:
        m = re.search(pat, html, re.S | re.I)
        if m:
            print(f"  {name}: {m.group(1)[:300]}")

    # SSR initial state
    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*", html)
    print("  __INITIAL_STATE__ present:", bool(m))
    if m:
        blob = html[m.end():]
        # 去尾
        end = blob.find("</script>")
        if end > 0:
            blob = blob[:end]
        print("  state blob len:", len(blob))
        # 抓关键 key
        for key in ["noteDetailMap", "title", "desc", "type", "user",
                    "interactInfo", "imageList", "time", "lastUpdateTime"]:
            idxs = [mm.start() for mm in re.finditer(re.escape(key), blob)][:3]
            print(f"    key '{key}': {len(idxs)} hit(s)")
        # 打印前 3000 字符
        print("  ---- state head ----")
        print(blob[:3000])
        print("  ---- state tail ----")
        print(blob[-1500:])

print()
print("=" * 70)
print("[B] GitHub 仓库搜索")
print("=" * 70)

QUERIES = [
    "qimen dunjia",
    "奇门遁甲",
    "qimen",
    "qimen in:name",
    "dunjia",
    "qimen dunjia in:name,description",
]
for q in QUERIES:
    url = ("https://api.github.com/search/repositories?sort=stars&per_page=20&q="
           + urllib.parse.quote(q))
    try:
        st, body = get(url, headers={"Accept": "application/vnd.github+json"})
        d = json.loads(body)
        if "items" not in d:
            print(f"[!] q={q!r} -> {str(d)[:200]}")
            continue
        print(f"\n### q={q!r}  total={d.get('total_count')}")
        for r in d["items"][:20]:
            lang = r.get("language") or "-"
            desc = (r.get("description") or "").replace("\n", " ")[:90]
            print(f"  {r['stargazers_count']:>6} * | {lang:<10} | {r['full_name']:<42} | {desc}")
            print(f"         {r['html_url']}")
    except Exception as e:
        print(f"[!] q={q!r} FAIL {repr(e)}")
