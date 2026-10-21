# -*- coding: utf-8 -*-
"""
第 1 步补充：修正组织名 + 翻页补齐被 per_page=100 截断的头部组织。
- Tencent-BlueKing -> TencentBlueKing ; TencentAlloyTeam -> AlloyTeam
- 补 polarismesh（腾讯 Polaris 已迁出 Tencent org）、TencentYoutuResearch
- Tencent / bytedance / facebookresearch / google / microsoft 取 page=2
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


UA = {"User-Agent": "htlb-harvest", "Accept": "application/vnd.github+json"}


def get_json(url, retries=3):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", "replace")[:200]
            except Exception:  # noqa
                pass
            if e.code in (403, 429):
                log("  ! rate-limited, sleep 25s")
                time.sleep(25)
                continue
            log("  ! HTTP %s %s | %s" % (e.code, e.reason, body))
            return e.code, None
        except Exception as e:  # noqa
            log("  ! EXC %r" % (e,))
            time.sleep(5)
    return None, None


# 组织名修正 + 补齐
QUERIES = [
    ("Tencent", "TencentBlueKing", 20),
    ("Tencent", "AlloyTeam", 20),
    ("Tencent", "polarismesh", 50),
    ("Tencent", "TencentYoutuResearch", 20),
]
# 翻页补齐（同名查询的第 2 页）
PAGES = [
    ("Tencent", "org:Tencent stars:>200", 2),
    ("ByteDance", "org:bytedance stars:>300", 2),
]

all_items = {}
raw_path = os.path.join(RAW, "bigtech_raw.json")
with open(raw_path, encoding="utf-8") as f:
    raw = json.load(f)
for r in raw["repos"]:
    all_items[r["full_name"]] = r
log("loaded existing=%d" % len(all_items))

KEEP = ["full_name", "html_url", "description", "stargazers_count", "language",
        "license", "forks_count", "open_issues_count", "created_at",
        "updated_at", "pushed_at", "topics", "archived", "disabled",
        "default_branch", "size", "homepage", "visibility"]
stats = []

def collect(q, page, group):
    url = ("https://api.github.com/search/repositories?q=%s&sort=stars"
           "&order=desc&per_page=100&page=%d" % (urllib.parse.quote(q), page))
    log("[q] %s  page=%d" % (q, page))
    st, data = get_json(url)
    if not data or "items" not in data:
        stats.append({"group": group, "q": q, "page": page, "total": None,
                      "got": 0, "http": st})
        return
    items = data["items"]
    new = 0
    for it in items:
        fn = it.get("full_name")
        if fn in all_items:
            continue
        rec = {}
        for k in KEEP:
            rec[k] = it.get(k)
        rec["owner_login"] = (it.get("owner") or {}).get("login")
        lic = it.get("license") or {}
        rec["license_spdx"] = lic.get("spdx_id")
        rec["license_key"] = lic.get("key")
        rec["license_name"] = lic.get("name")
        rec["_group"] = group
        rec["_queries"] = [q + (" #p%d" % page if page > 1 else "")]
        all_items[fn] = rec
        new += 1
    stats.append({"group": group, "q": q, "page": page,
                  "total": data.get("total_count"), "got": len(items),
                  "new": new, "http": st})
    log("   total=%s got=%d new=%d cum=%d"
        % (data.get("total_count"), len(items), new, len(all_items)))


log("START %s" % time.strftime("%Y-%m-%d %H:%M:%S"))
for group, org, ms in QUERIES:
    collect("org:%s stars:>%d" % (org, ms), 1, group)
    time.sleep(8)
for group, q, pg in PAGES:
    collect(q, pg, group)
    time.sleep(8)

slim = sorted(all_items.values(),
              key=lambda r: -(r.get("stargazers_count") or 0))
raw["queries"].extend(stats)
raw["count"] = len(slim)
raw["repos"] = slim
raw["collected_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
with open(raw_path, "w", encoding="utf-8") as f:
    json.dump(raw, f, ensure_ascii=False, indent=1)
log("DONE total=%d" % len(slim))

with open(os.path.join(BASE, "log_02_supp.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
