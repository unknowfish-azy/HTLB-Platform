# -*- coding: utf-8 -*-
"""探测抓取环境：gh CLI 可用性、GitHub API 配额、桌面路径。"""
import json
import os
import subprocess
import sys
import urllib.request

LOG = []
PY = sys.executable


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, shell=True,
                       encoding="utf-8", errors="replace", timeout=180)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def probe(name, cmd):
    rc, out, err = run(cmd)
    LOG.append("### %s\n$ %s\nrc=%s\nSTDOUT:\n%s\nSTDERR:\n%s\n" % (
        name, cmd, rc, out[:2000], err[:2000]))
    return rc, out, err


# 1) gh CLI
probe("gh-where", "where gh")
rc, out, err = probe("gh-auth-status", "gh auth status")
GH_OK = (rc == 0)

# 2) 未认证 API 配额
def api(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "htlb-harvest",
                      "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except Exception as e:  # noqa
        LOG.append("API FAIL %s -> %r\n" % (url, e))
        return None, None


st, data = api("https://api.github.com/rate_limit")
if data:
    core = data.get("resources", {}).get("core", {})
    search = data.get("resources", {}).get("search", {})
    LOG.append("### rate-limit\ncore=%s\nsearch=%s\n" % (
        json.dumps(core), json.dumps(search)))
    LIMIT = core.get("remaining", 0)
    SLIMIT = search.get("remaining", 0)
else:
    LIMIT, SLIMIT = -1, -1

# 3) 桌面路径
desktop = os.path.join(os.path.expanduser("~"), "Desktop")
LOG.append("### desktop\npath=%s exists=%s\n" % (desktop, os.path.isdir(desktop)))
try:
    LOG.append("listdir=%s\n" % json.dumps(os.listdir(desktop)[:40], ensure_ascii=False))
except Exception as e:  # noqa
    LOG.append("listdir FAIL %r\n" % (e,))

LOG.append("### summary\ngh_ok=%s core_remaining=%s search_remaining=%s desktop=%s\n"
           % (GH_OK, LIMIT, SLIMIT, desktop))

os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "log_00_probe.txt"),
          "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
print("done")
