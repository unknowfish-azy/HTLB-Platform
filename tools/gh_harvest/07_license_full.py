# -*- coding: utf-8 -*-
"""取 4 个关键腾讯项目的完整 LICENSE 正文，确认条款家族。"""
import base64
import json
import os
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
UA = {"User-Agent": "htlb-harvest", "Accept": "application/vnd.github+json"}
TARGETS = ["Tencent/WeKnora", "Tencent/spring-cloud-tencent",
           "Tencent/wwsearch", "TencentBlueKing/bk-sops"]
out = {}
log = []
for fn in TARGETS:
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/%s/license" % fn, headers=UA)
        with urllib.request.urlopen(req, timeout=40) as r:
            d = json.loads(r.read().decode("utf-8"))
        txt = base64.b64decode(d.get("content") or "").decode("utf-8", "replace")
        out[fn] = {"spdx": (d.get("license") or {}).get("spdx_id"),
                   "text": txt}
        log.append("=" * 80)
        log.append("### %s" % fn)
        log.append(txt[:2600])
    except Exception as e:  # noqa
        log.append("### %s FAIL %r" % (fn, e))
    time.sleep(1.3)

with open(os.path.join(RAW, "license_full.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
with open(os.path.join(BASE, "log_07_license_full.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(log) + "\n")
print("done")
