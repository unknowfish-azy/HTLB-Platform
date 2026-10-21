# -*- coding: utf-8 -*-
"""
第 1 步：抓取（大厂组织维度扫描）
- 未认证 GitHub API：search 10 次/分钟，串行限速 7s；core 60 次/小时，本脚本不用。
- 只用 /search/repositories，单次 per_page=100，按 stars 降序。
- 结果落 raw/bigtech_raw.json，日志落 log_01_crawl.txt。
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
os.makedirs(RAW, exist_ok=True)
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


UA = {"User-Agent": "htlb-harvest", "Accept": "application/vnd.github+json"}


def get_json(url, retries=2):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:300]
            except Exception:  # noqa
                pass
            log("  ! HTTP %s %s | %s" % (e.code, e.reason, body))
            if e.code in (403, 429):  # 限流，退避
                time.sleep(20)
                continue
            return e.code, None
        except Exception as e:  # noqa
            log("  ! EXC %r" % (e,))
            time.sleep(5)
            if attempt == retries:
                return None, None
    return None, None


# ---- 大厂组织扫描清单（Tencent 系优先，其余为同级大厂）----
QUERIES = [
    # (分组, 组织, 星标下限)
    ("Tencent", "Tencent", 200),
    ("Tencent", "TencentCloud", 50),
    ("Tencent", "TencentARC", 50),
    ("Tencent", "Tencent-BlueKing", 30),
    ("Tencent", "TarsCloud", 30),
    ("Tencent", "TencentAlloyTeam", 30),
    ("Tencent", "TencentCloudBase", 30),
    ("Alibaba", "alibaba", 2000),
    ("Alibaba", "antvis", 300),
    ("Alibaba", "alibaba-fusion", 100),
    ("Baidu", "baidu", 500),
    ("Baidu", "PaddlePaddle", 300),
    ("ByteDance", "bytedance", 300),
    ("Meituan", "Meituan-Dianping", 100),
    ("JD", "jd-opensource", 50),
    ("Huawei", "huaweicloud", 30),
    ("Huawei", "mindspore-ai", 50),
    ("NetEase", "NetEase", 100),
    ("Xiaomi", "XiaoMi", 50),
    ("Bilibili", "bilibili", 200),
    ("Apache", "apache", 8000),
    ("Meta", "facebookresearch", 1000),
    ("Google", "google", 3000),
    ("Microsoft", "microsoft", 3000),
]

all_items = {}      # full_name -> item
query_stats = []    # 查询式统计

log("START %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
log("queries=%d" % len(QUERIES))

for idx, (group, org, minstars) in enumerate(QUERIES, 1):
    q = "org:%s stars:>%d" % (org, minstars)
    url = ("https://api.github.com/search/repositories?q=%s"
           "&sort=stars&order=desc&per_page=100"
           % urllib.parse.quote(q))
    log("[%02d/%02d] %s" % (idx, len(QUERIES), q))
    st, data = get_json(url)
    if not data or "items" not in data:
        query_stats.append({"group": group, "org": org, "q": q,
                            "total": None, "got": 0, "http": st})
        time.sleep(7)
        continue
    total = data.get("total_count")
    items = data.get("items", [])
    got = len(items)
    for it in items:
        fn = it.get("full_name")
        if fn in all_items:
            all_items[fn]["_queries"].append(q)
            continue
        it["_group"] = group
        it["_queries"] = [q]
        all_items[fn] = it
    query_stats.append({"group": group, "org": org, "q": q,
                        "total": total, "got": got, "http": st})
    log("   total=%s got=%d cum_unique=%d" % (total, got, len(all_items)))
    if idx < len(QUERIES):
        time.sleep(7)

log("DONE unique=%d" % len(all_items))

# ---- 落盘 raw（只留需要的字段，减小体积）----
KEEP = ["full_name", "html_url", "description", "stargazers_count", "language",
        "license", "forks_count", "open_issues_count", "created_at",
        "updated_at", "pushed_at", "topics", "archived", "disabled",
        "default_branch", "size", "homepage", "visibility", "_group", "_queries"]

slim = []
for fn, it in all_items.items():
    rec = {}
    for k in KEEP:
        rec[k] = it.get(k)
    rec["owner_login"] = (it.get("owner") or {}).get("login")
    lic = it.get("license") or {}
    rec["license_spdx"] = lic.get("spdx_id")
    rec["license_key"] = lic.get("key")
    rec["license_name"] = lic.get("name")
    slim.append(rec)

slim.sort(key=lambda r: (-(r.get("stargazers_count") or 0)))

with open(os.path.join(RAW, "bigtech_raw.json"), "w", encoding="utf-8") as f:
    json.dump({"collected_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "queries": query_stats,
               "count": len(slim),
               "repos": slim}, f, ensure_ascii=False, indent=1)

log("WROTE raw/bigtech_raw.json count=%d" % len(slim))

with open(os.path.join(BASE, "log_01_crawl.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
