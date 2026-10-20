# -*- coding: utf-8 -*-
"""奇门遁甲上游仓库溯源落地 —— 把报告 §2.2 溯源到的候选仓库克隆到 E 盘 raw 目录

来源：88-奇门遁甲-逆向溯源报告.md §2.2 / §6 (_upstream.py)
目标：E:\\Projects\\HTLB-Platform\\datasets\\raw\\<owner>-<repo>
"""
import os
import shutil
import subprocess
import time

RAW = r"E:\Projects\HTLB-Platform\datasets\raw"
LOG = []


def log(s):
    LOG.append(str(s))
    print(str(s), flush=True)


def run(cmd, cwd=None, timeout=600):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", shell=True, timeout=timeout)
    out = (p.stdout or "").strip()
    err = (p.stderr or "").strip()
    if out:
        log("  | " + out.replace("\n", "\n  | ")[:1200])
    if err:
        log("  ! " + err.replace("\n", "\n  ! ")[:1200])
    return p.returncode, out


def clone(dirname, url):
    dest = os.path.join(RAW, dirname)
    if os.path.isdir(os.path.join(dest, ".git")):
        log("[SKIP] %s 已存在，执行 pull" % dirname)
        run("git pull --ff-only", cwd=dest)
        return dest, True
    if os.path.isdir(dest):
        shutil.rmtree(dest, ignore_errors=True)
    log("[CLONE] %s  <-  %s" % (dirname, url))
    rc, _ = run('git clone --depth 1 "%s" "%s"' % (url, dest), timeout=900)
    if rc != 0:
        log("  [FAIL] %s 克隆失败 rc=%d" % (dirname, rc))
        return dest, False
    log("  [OK] %s" % dirname)
    return dest, True


def stats(dest):
    if not os.path.isdir(dest):
        return 0, 0.0, ""
    cnt = 0
    size = 0.0
    for root, dirs, files in os.walk(dest):
        dirs[:] = [d for d in dirs if d != ".git"]
        for f in files:
            cnt += 1
            try:
                size += os.path.getsize(os.path.join(root, f))
            except Exception:
                pass
    commit = ""
    rc, out = run("git rev-parse HEAD", cwd=dest, timeout=60)
    if rc == 0:
        commit = out.strip()
    rc2, out2 = run("git log -1 --format=%ad --date=short", cwd=dest, timeout=60)
    return cnt, size / 1024.0, commit + "|" + out2.strip()


REPOS = [
    ("qfdk-qimen", "https://github.com/qfdk/qimen.git",
     "qfdk/qimen", "MIT", "奇门遁甲在线排盘(转盘) - 报告推荐落地方案"),
    ("kentang2017-kinqimen", "https://github.com/kentang2017/kinqimen.git",
     "kentang2017/kinqimen", "None(未声明)", "日家/拆补置闰时家/刻家 - 算法覆盖最全"),
    ("FANzR-arch-Numerologist_skills", "https://github.com/FANzR-arch/Numerologist_skills.git",
     "FANzR-arch/Numerologist_skills", "None(未声明)", "防 LLM 幻觉框架，含奇门/紫微"),
    ("oceanjustinlin-qimen", "https://github.com/oceanjustinlin/qimen.git",
     "oceanjustinlin/qimen", "MIT", "基于AI的奇门遁甲起局/局势分析/可视化"),
    ("dglijin-oss-qimen-dunjia", "https://github.com/dglijin-oss/qimen-dunjia.git",
     "dglijin-oss/qimen-dunjia", "MIT", "同作者奇门遁甲独立仓库"),
]

os.makedirs(RAW, exist_ok=True)
log("=" * 78)
log("奇门遁甲上游仓库落地  RAW=%s" % RAW)
log("=" * 78)

results = []
for dirname, url, full, lic, note in REPOS:
    log("\n[%s] %s" % (dirname, url))
    dest, ok = clone(dirname, url)
    if not ok:
        results.append({"dir": dirname, "upstream": full, "url": url, "ok": False,
                        "license": lic, "note": note})
        continue
    cnt, size, meta = stats(dest)
    commit, _, date = meta.partition("|")
    log("  files=%d size=%.1fKB commit=%s date=%s" % (cnt, size, commit[:12], date))
    results.append({"dir": dirname, "upstream": full, "url": url, "ok": True,
                    "license": lic, "note": note, "files": cnt,
                    "size_kb": round(size, 1), "commit": commit, "date": date})

# 已有的 chinese-metaphysics-skills 增量同步并记录 commit
log("\n[EXISTING] chinese-metaphysics-skills 增量 pull")
existing = os.path.join(RAW, "chinese-metaphysics-skills")
if os.path.isdir(os.path.join(existing, ".git")):
    run("git pull --ff-only", cwd=existing)
    cnt, size, meta = stats(existing)
    commit, _, date = meta.partition("|")
    log("  files=%d size=%.1fKB commit=%s date=%s" % (cnt, size, commit[:12], date))
    results.append({"dir": "chinese-metaphysics-skills",
                    "upstream": "dglijin-oss/chinese-metaphysics-skills",
                    "url": "https://github.com/dglijin-oss/chinese-metaphysics-skills.git",
                    "ok": True, "license": "None(未声明)",
                    "note": "本地已有：报告实测其 qimen_pan_v2.py 节气/干支有缺陷",
                    "files": cnt, "size_kb": round(size, 1),
                    "commit": commit, "date": date})

log("\n" + "=" * 78)
log("汇总")
log("=" * 78)
for r in results:
    log("  %-32s %-46s ok=%s commit=%s" %
        (r["dir"], r["upstream"], r["ok"], r.get("commit", "")[:12]))

with open(r"E:\Projects\HTLB-Platform\tools\_fetch_qimen_upstream.log", "w", encoding="utf-8") as f:
    f.write("\n".join(LOG))
print("[LOGGED]")
