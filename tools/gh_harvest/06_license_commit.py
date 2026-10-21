# -*- coding: utf-8 -*-
"""
第 4 步补强：
(a) 解析 10 个 NOASSERTION 仓库的真实协议（/repos/{o}/{r}/license，含 base64 正文头部）
(b) 取 Top10 推荐项的 HEAD commit 作为数据版本证据
输出 raw/license_commit.json + log_06_lc.txt
"""
import base64
import json
import os
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


UA = {"User-Agent": "htlb-harvest", "Accept": "application/vnd.github+json"}


def api(url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=40) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:  # noqa
        return None, None


with open(os.path.join(RAW, "verified.json"), encoding="utf-8") as f:
    V = json.load(f)["picks"]

NOASSERT = [fn for fn, v in V.items()
            if v.get("_ok") and v.get("license_spdx") == "NOASSERTION"]
log("待解析协议的仓库：%d" % len(NOASSERT))

out = {"licenses": {}, "commits": {}}

# ---- (a) 协议解析 ----
log("\n=== (a) NOASSERTION 协议解析 ===")
for fn in NOASSERT:
    st, d = api("https://api.github.com/repos/%s/license" % fn)
    if st == 200 and d:
        spdx = ((d.get("license") or {}).get("spdx_id"))
        key = ((d.get("license") or {}).get("key"))
        name = ((d.get("license") or {}).get("name"))
        head = ""
        try:
            head = base64.b64decode(d.get("content") or "").decode(
                "utf-8", "replace")[:220].replace("\n", " ")
        except Exception:  # noqa
            pass
        out["licenses"][fn] = {"http": 200, "spdx": spdx, "key": key,
                               "name": name, "path": d.get("path"),
                               "head": head}
        log("  %-40s -> %-14s (%s)" % (fn, spdx, d.get("path")))
        log("       %s" % head[:150])
    else:
        # 回退：列根目录找 LICENSE 文件
        st2, d2 = api("https://api.github.com/repos/%s/contents/" % fn)
        names = []
        if st2 == 200 and isinstance(d2, list):
            names = [x.get("name") for x in d2
                     if (x.get("name") or "").upper().startswith(
                         ("LICENSE", "COPYING", "LICENCE"))]
        out["licenses"][fn] = {"http": st, "spdx": None,
                               "root_license_files": names}
        log("  %-40s -> /license HTTP=%s  根目录协议文件=%s"
            % (fn, st, names or "无"))
    time.sleep(1.2)

# ---- (b) commit 证据 ----
TOP10 = ["Tencent/WeKnora", "Tencent/tdesign-vue-next",
         "alibaba/spring-ai-alibaba", "alibaba/zvec", "baidu/lac",
         "PaddlePaddle/PaddleNLP", "antvis/G6",
         "apache/shardingsphere-elasticjob", "microsoft/playwright-python",
         "microsoft/markitdown"]
log("\n=== (b) Top10 HEAD commit 证据 ===")
for fn in TOP10:
    br = (V.get(fn) or {}).get("default_branch") or "main"
    st, d = api("https://api.github.com/repos/%s/commits/%s" % (fn, br))
    if st == 200 and d:
        sha = d.get("sha")
        cm = (d.get("commit") or {})
        out["commits"][fn] = {
            "sha": sha, "branch": br,
            "date": (cm.get("committer") or {}).get("date"),
            "message": (cm.get("message") or "").split("\n")[0][:120]}
        log("  %-38s %s  %s  %s" % (fn, br, (sha or "")[:12],
                                    ((cm.get("committer") or {}).get("date") or "")[:10]))
    else:
        out["commits"][fn] = {"http": st}
        log("  %-38s HTTP=%s FAIL" % (fn, st))
    time.sleep(1.2)

with open(os.path.join(RAW, "license_commit.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

st, rl = api("https://api.github.com/rate_limit")
log("\ncore quota remaining = %s"
    % (rl or {}).get("resources", {}).get("core", {}).get("remaining"))

with open(os.path.join(BASE, "log_06_lc.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
