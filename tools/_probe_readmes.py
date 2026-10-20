# -*- coding: utf-8 -*-
"""Task 88: 候选仓库 README 关键词取证 + 笔记备用路由 + 参考文章全文"""
import json, re, os, ssl
import urllib.request, urllib.parse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

def get(url, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    if headers: h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read().decode("utf-8", "replace")

# ---------- A. 笔记备用路由 ----------
print("=" * 70); print("[A] 笔记备用路由探测"); print("=" * 70)
NID = "6ad5ac65000000002a00fb29"
TOK = "ABXNrTsIV9IvXH9eOmBLHJnL99MyoLxIKrMOkbaQfnJig="
routes = [
    f"https://www.xiaohongshu.com/explore/{NID}?xsec_token={TOK}&xsec_source=pc_share",
    f"https://www.xiaohongshu.com/discovery/item/{NID}",
    f"https://www.xiaohongshu.com/explore/{NID}",
]
for u in routes:
    try:
        st, html = get(u)
        has_detail = ("noteDetailMap" in html) or ('"noteId"' in html) or ("imageList" in html)
        m = re.search(r"<title>(.*?)</title>", html, re.S)
        print(f"  {st} len={len(html):>7} detail={has_detail} | {u[:70]}")
        print(f"       title={ (m.group(1)[:80] if m else '-') }")
        if has_detail:
            dump = r"E:\Projects\HTLB-Platform\.tmp\xhs_detail.html"
            os.makedirs(os.path.dirname(dump), exist_ok=True)
            open(dump, "w", encoding="utf-8").write(html)
            print("       *** SAVED ->", dump)
            i = html.find("noteDetailMap")
            print(html[max(0,i-200): i+3000])
    except Exception as e:
        print(f"  FAIL {u[:70]} {repr(e)}")

# ---------- B. 候选仓库 README 关键词 ----------
print(); print("=" * 70); print("[B] 候选仓库 README 关键词取证"); print("=" * 70)
REPOS = [
    "FANzR-arch/Numerologist_skills", "kentang2017/kinqimen", "qfdk/qimen",
    "perfhelf/bigfishmarquis-qimen", "rli228/qimen-dunjia", "3metaJun/3meta",
    "weig19364/Dunjia_Physics", "Taogram/taobi", "hxd0818/qimen-dunjia",
    "ml8s/liki", "oceanjustinlin/qimen", "deminzhang/qimen-go",
    "masterai-top/Bazi-Ziwei-Qimen-Dunjia-Divination-System-Source-Code",
    "Sudo-Biao/Chinese-Metaphysics-Platform", "ChesterRa/mingpan",
    "weizeW/mingli-skills", "qianmiao888/qimendunjia", "banderzhm/ZhouYiLab",
    "gaoxt/zhouwenwang", "hhszzzz/taibu",
]
KW = ["概率", "概率分布", "空间概率", "贝叶斯", "Bayes", "bayes", "分布",
      "probabilit", "Probabilit", "statistic", "统计", "机器学习",
      "machine learning", "向量", "vector", "特征", "熵", "entropy",
      "蒙特卡洛", "Monte", "马尔可夫", "Markov"]
for repo in REPOS:
    try:
        st, meta = get(f"https://api.github.com/repos/{repo}",
                       headers={"Accept": "application/vnd.github+json"})
        d = json.loads(meta)
        br = d.get("default_branch") or "main"
        stars = d.get("stargazers_count"); lic = (d.get("license") or {}).get("spdx_id")
        created = (d.get("created_at") or "")[:10]; pushed = (d.get("pushed_at") or "")[:10]
    except Exception as e:
        print(f"[!] {repo} meta FAIL {e}"); continue
    body = ""
    for nm in ["README.md", "README_CN.md", "readme.md", "README.zh-CN.md", "README.MD"]:
        try:
            st, body = get(f"https://raw.githubusercontent.com/{repo}/{br}/{nm}")
            if st == 200: break
        except Exception: pass
        body = ""
    if not body:
        print(f"  {repo:<62} ★{stars:<6} (no README)"); continue
    hits = {k: body.count(k) for k in KW if body.count(k) > 0}
    print(f"  {repo:<62} ★{stars:<6} {lic or '-':<12} 建:{created} 推:{pushed} len={len(body)}")
    if hits:
        print(f"       KW: {hits}")
        for k in ["概率分布", "空间概率", "贝叶斯", "概率"]:
            for m in re.finditer(re.escape(k), body):
                s = max(0, m.start() - 110); e = min(len(body), m.end() + 130)
                print(f"       ...{body[s:e]}...".replace("\n", " "))
                break
    else:
        print("       KW: (无命中)")

# ---------- C. 参考文章全文 ----------
print(); print("=" * 70); print("[C] 参考文章：贝叶斯/高维特征 原文取证"); print("=" * 70)
for u in ["https://kwkr.cn/news/144482.html",
          "https://blog.csdn.net/haipaiqimeng/article/details/163774455"]:
    try:
        st, html = get(u)
        txt = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = re.sub(r"&[a-z#0-9]+;", " ", txt)
        txt = re.sub(r"\s+", " ", txt).strip()
        print(f"\n--- {u}  HTTP {st}  len={len(txt)}")
        print(txt[:2600])
    except Exception as e:
        print(f"[!] {u} {repr(e)}")
