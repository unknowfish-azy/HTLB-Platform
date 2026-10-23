# -*- coding: utf-8 -*-
"""
HTLB 经典典籍爬取器
================
抓取四部经典原文，落到 datasets/raw/classics/，供 norm_classics.py 归一化：

  H 易经（周易）   zh.wikisource.org 周易 + 64 卦子页 + 十翼
  I 道德经         zh.wikisource.org 道德經 (王弼本)
  J 孙子兵法       zh.wikisource.org 孫子兵法（13 篇单页全文）
  K 战国策         zh.wikisource.org 戰國策 (士禮居叢書本) 33 卷全文
                   + GitHub biechuyangwang/jingdian 30 篇精读（原文/译文/导读）

另附 OpenCC 繁转简字典（TSCharacters/TSPhrases，Apache-2.0），供归一化用。

礼貌爬取：维基文库 1.2s 间隔，429/503 指数退避；GitHub raw 0.3s 间隔。
幂等：已存在的文件默认跳过，--refresh 强制重抓。

用法:
    python tools/classics_crawl.py             # 全量（缺的抓，有的跳）
    python tools/classics_crawl.py --refresh   # 全部重抓
    python tools/classics_crawl.py --only zhanguoce
"""
import os
import re
import json
import time
import argparse
import urllib.request
import urllib.parse
import urllib.error

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw", "classics")

WIKI_API = "https://zh.wikisource.org/w/api.php"
UA = "htlb-classics-crawler/1.0 (local research corpus)"
WIKI_DELAY = 1.2          # 维基文库请求间隔（秒）
GITHUB_DELAY = 0.3

# 六十四卦标准卦序（上经三十 + 下经三十四），文件名用；实际卦序以卦页内容「第X卦」为准
HEXAGRAMS_64 = ["乾", "坤", "屯", "蒙", "需", "讼", "师", "比", "小畜", "履", "泰", "否",
                "同人", "大有", "谦", "豫", "随", "蛊", "临", "观", "噬嗑", "贲", "剥", "复",
                "无妄", "大畜", "颐", "大过", "坎", "离",
                "咸", "恒", "遁", "大壮", "晋", "明夷", "家人", "睽", "蹇", "解",
                "损", "益", "夬", "姤", "萃", "升", "困", "井", "革", "鼎",
                "震", "艮", "渐", "归妹", "丰", "旅", "巽", "兑", "涣", "节",
                "中孚", "小过", "既济", "未济"]
# 十翼在周易主页的子页名（繁体）
WINGS = ["彖", "大象", "小象", "文言", "說卦", "繫辭上", "繫辭下", "序卦", "雜卦"]

# 战国策 GitHub 精读仓库
JINGDIAN_REPO = "biechuyangwang/jingdian"
JINGDIAN_DIR = "战国策"
JINGDIAN_BRANCH = "main"

def fetch(url, binary=False, retries=5):
    """带指数退避的 GET。429/5xx 退避 8/20/50s。"""
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            data = urllib.request.urlopen(req, timeout=40).read()
            return data if binary else data.decode("utf-8")
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 503) or 500 <= e.code < 600:
                wait = (8, 20, 50, 90)[min(i, 3)]
                print(f"    HTTP {e.code}，退避 {wait}s（第 {i+1}/{retries} 次）")
                time.sleep(wait)
                continue
            raise
        except urllib.error.URLError as e:
            last = e
            time.sleep(5)
    raise last

def wiki_wikitext(page):
    """维基文库页面 wikitext。"""
    q = urllib.parse.urlencode({
        "action": "parse", "page": page, "prop": "wikitext",
        "format": "json", "formatversion": "2", "redirects": "1"})
    d = json.loads(fetch(f"{WIKI_API}?{q}"))
    if "parse" not in d:
        raise RuntimeError(f"页面不存在或解析失败: {page} ({d.get('error',{}).get('info')})")
    return d["parse"]["wikitext"]

def wiki_wikitext_batch(pages, batch=40):
    """批量取多页 wikitext（action=query&prop=revisions），大幅降低请求数。

    返回 {页面名: wikitext}；抓不到的页面不出现在结果里。
    """
    out = {}
    for i in range(0, len(pages), batch):
        chunk = pages[i:i + batch]
        q = urllib.parse.urlencode({
            "action": "query", "titles": "|".join(chunk),
            "prop": "revisions", "rvprop": "content", "rvslots": "main",
            "format": "json", "formatversion": "2", "redirects": "1"})
        d = json.loads(fetch(f"{WIKI_API}?{q}"))
        for pg in d.get("query", {}).get("pages", []):
            if "missing" in pg:
                print(f"    !! 页面缺失: {pg.get('title')}")
                continue
            revs = pg.get("revisions") or []
            if not revs:
                print(f"    !! 无版本内容: {pg.get('title')}")
                continue
            out[pg["title"]] = revs[0]["slots"]["main"]["content"] or ""
        time.sleep(WIKI_DELAY)
    return out

def save(path, text, refresh=False):
    if os.path.exists(path) and not refresh:
        print(f"  跳过（已存在）{os.path.relpath(path, RAW)}")
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"  已保存 {os.path.relpath(path, RAW)}  ({len(text)} 字)")
    return True

def opencc_dicts():
    """确保 OpenCC 字典在本地（爬取器职责之一）。"""
    d = os.path.join(RAW, "opencc")
    ok = all(os.path.exists(os.path.join(d, fn)) for fn in ("TSCharacters.txt", "TSPhrases.txt"))
    if not ok:
        os.makedirs(d, exist_ok=True)
        for fn in ("TSCharacters.txt", "TSPhrases.txt"):
            url = f"https://raw.githubusercontent.com/BYVoid/OpenCC/master/data/dictionary/{fn}"
            data = fetch(url, binary=True)
            with open(os.path.join(d, fn), "wb") as f:
                f.write(data)
            print(f"  已下载 {fn} ({len(data)} bytes)")
    else:
        print("  OpenCC 字典已就位")

# ---------------------------------------------------------------- H 易经

def crawl_yijing(refresh=False):
    out = os.path.join(RAW, "yijing")
    os.makedirs(out, exist_ok=True)
    main = wiki_wikitext("周易")
    save(os.path.join(out, "_main.txt"), main, refresh)

    # 主页正文里的卦子页链接（保序去重）：[[/乾|乾]]
    links = []
    for m in re.finditer(r"\[\[/([^\]|#{}]+)(?:\|[^\]]*)?\]\]", main):
        name = m.group(1).strip()
        if name not in links:
            links.append(name)
    gua_pages = [x for x in links if x not in WINGS]
    wing_pages = [x for x in links if x in WINGS]
    print(f"  主页发现卦页 {len(gua_pages)} 个，十翼页 {len(wing_pages)} 个")

    # 批量抓取（每请求 40 页，降低被限流概率）
    want = [f"周易/{p}" for p in gua_pages] + [f"周易/{w}" for w in wing_pages]
    got = wiki_wikitext_batch(want)

    def pick(prefix, name):
        for full, wt in got.items():
            if full == f"{prefix}/{name}" or full.split("/")[-1] == name:
                return wt
        return None

    # 卦页按主页出现顺序与标准卦序对齐
    if len(gua_pages) != 64:
        print(f"  !! 卦页数量 {len(gua_pages)} != 64，仍按抓到的处理")
    for i, page in enumerate(gua_pages, 1):
        expect = HEXAGRAMS_64[i - 1] if i <= 64 else "?"
        wt = pick("周易", page)
        if wt is None:
            print(f"  !! 卦页未抓到: 周易/{page}")
            continue
        save(os.path.join(out, f"gua_{i:02d}_{expect}.txt"), wt, refresh)

    for w in wing_pages:
        wt = pick("周易", w)
        if wt is None:
            print(f"  !! 十翼页未抓到: 周易/{w}")
            continue
        save(os.path.join(out, f"wing_{w}.txt"), wt, refresh)
    return len(gua_pages), len(wing_pages)

# ---------------------------------------------------------------- I 道德经

def crawl_daodejing(refresh=False):
    out = os.path.join(RAW, "daodejing")
    os.makedirs(out, exist_ok=True)
    t = wiki_wikitext("道德經 (王弼本)")
    save(os.path.join(out, "wangbi.txt"), t, refresh)
    return len(t)

# ---------------------------------------------------------------- J 孙子兵法

def crawl_sunzi(refresh=False):
    out = os.path.join(RAW, "sunzi")
    os.makedirs(out, exist_ok=True)
    t = wiki_wikitext("孫子兵法")
    save(os.path.join(out, "bingfa.txt"), t, refresh)
    return len(t)

# ---------------------------------------------------------------- K 战国策

def crawl_zhanguoce(refresh=False):
    out = os.path.join(RAW, "zhanguoce")
    os.makedirs(out, exist_ok=True)
    n_sel = 0

    # 1) 维基文库士礼居本：先抓索引页，发现卷子页
    idx = wiki_wikitext("戰國策 (士禮居叢書本)")
    save(os.path.join(out, "_index.txt"), idx, refresh)
    subs = []
    for m in re.finditer(r"\[\[/([^\]|#{}]+)(?:\|[^\]]*)?\]\]", idx):
        name = m.group(1).strip()
        if name not in subs:
            subs.append(name)
    # 排除序/目录类页面
    vol_pages = [s for s in subs if not re.search(r"序$|錄$|札記$|考證$|目录$|目錄$", s)]
    print(f"  士礼居本卷页 {len(vol_pages)} 个: {vol_pages[:40]}")
    vols = {}
    want = [f"戰國策 (士禮居叢書本)/{p}" for p in vol_pages]
    got = wiki_wikitext_batch(want)

    def pick(page):
        # 响应标题带书名前缀，统一剥掉再比（含嵌套子页 秦/一）
        for full, t in got.items():
            key = full.split(")/", 1)[-1]
            if key == page:
                return t
        return None

    for page in vol_pages:
        wt = pick(page)
        if wt is None:
            print(f"  !! 卷页未抓到: {page}")
            continue
        vols[page] = len(wt)
        save(os.path.join(out, f"vol_{page.replace('/', '-')}.txt"), wt, refresh)
    # 卷正文长度记录（归一化前先看哪些卷是空的，判断士礼居本是否可用）
    with open(os.path.join(out, "_vol_lengths.json"), "w", encoding="utf-8") as f:
        json.dump(vols, f, ensure_ascii=False, indent=1)
    short = [k for k, v in vols.items() if v < 500]
    if short:
        print(f"  !! 警告：{len(short)} 个卷页正文过短（可能是扫描页未录入）: {short}")

    # 2) GitHub jingdian 精读篇（原文/译文/导读）
    def gh_ls(path):
        q = urllib.parse.quote(path)
        url = f"https://api.github.com/repos/{JINGDIAN_REPO}/contents/{q}"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        return json.loads(fetch(url))

    for d in gh_ls(JINGDIAN_DIR):
        if d["type"] != "dir" or d["name"].startswith("00-"):
            continue
        for f in gh_ls(d["path"]):
            if not f["name"].endswith(".md"):
                continue
            raw_url = f"https://raw.githubusercontent.com/{JINGDIAN_REPO}/{JINGDIAN_BRANCH}/" \
                      + urllib.parse.quote(f["path"])
            text = fetch(raw_url)
            rel = os.path.join("jingdian", d["name"], f["name"])
            if save(os.path.join(out, rel), text, refresh):
                n_sel += 1
            time.sleep(GITHUB_DELAY)
    return len(vols), n_sel

# ---------------------------------------------------------------- 主流程

def main():
    ap = argparse.ArgumentParser(description="HTLB 经典典籍爬取器")
    ap.add_argument("--refresh", action="store_true", help="已存在的文件也重新抓取")
    ap.add_argument("--only", choices=["yijing", "daodejing", "sunzi", "zhanguoce"],
                    help="只抓某一部")
    a = ap.parse_args()

    print("== OpenCC 繁简字典 ==")
    opencc_dicts()

    jobs = []
    if a.only in (None, "yijing"):
        jobs.append(("H 易经（周易 64 卦 + 十翼）", crawl_yijing))
    if a.only in (None, "daodejing"):
        jobs.append(("I 道德经（王弼本）", crawl_daodejing))
    if a.only in (None, "sunzi"):
        jobs.append(("J 孙子兵法", crawl_sunzi))
    if a.only in (None, "zhanguoce"):
        jobs.append(("K 战国策（士礼居本 + jingdian 精读）", crawl_zhanguoce))

    for name, fn in jobs:
        print(f"\n== {name} ==")
        try:
            print(f"  完成：{fn(a.refresh)}")
        except Exception as e:
            print(f"  !! 失败：{type(e).__name__}: {e}")

    print("\n爬取结束，原文目录:", RAW)

if __name__ == "__main__":
    main()
