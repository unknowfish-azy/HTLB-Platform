# -*- coding: utf-8 -*-
"""
第 4 步：实跑校验（确定性槽位 V1-V5）
V1 样本可达性：core API 逐仓 200 且 full_name 与预期一致
V2 协议可判定：license.spdx_id 非空比例；NOASSERTION / 空值单独标红
V3 活跃度：pushed_at 距今天数 + archived 标记
V4 归属校验：owner.login 属于大厂白名单
V5 能力域映射完整性：11 个能力域每域至少 1 个精选项
输出 raw/verified.json + log_05_verify.txt
"""
import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


UA = {"User-Agent": "htlb-harvest", "Accept": "application/vnd.github+json"}


def api(url, retries=1):
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception:  # noqa
            time.sleep(3)
    return None, None


# 限流自检
st, rl = api("https://api.github.com/rate_limit")
rem = (rl or {}).get("resources", {}).get("core", {}).get("remaining", 0)
log("core quota remaining = %s" % rem)

# ---- 精选清单（full_name -> 能力域）----
PICKS = {
    # 腾讯系
    "Tencent/WeKnora": "A3-知识库与RAG",
    "Tencent/tdesign-vue-next": "A2-前端UI",
    "Tencent/tdesign": "A2-前端UI",
    "Tencent/tdesign-miniprogram": "A2-前端UI",
    "Tencent/spring-cloud-tencent": "A1-后端与服务治理",
    "Tencent/weui": "A2-前端UI",
    "Tencent/secguide": "A4-安全",
    "Tencent/matrix": "A5-可观测",
    "Tencent/AI-Infra-Guard": "A4-安全",
    "Tencent/wwsearch": "A3-知识库与RAG",
    "Tencent/BqLog": "A5-可观测",
    "Tencent/CodeAnalysis": "A5-可观测",
    "TencentBlueKing/bk-sops": "A6-调度与工作流",
    "polarismesh/polaris": "A1-后端与服务治理",
    # 同级大厂
    "baidu/lac": "B1-中文NLP与分词",
    "PaddlePaddle/PaddleNLP": "B1-中文NLP与分词",
    "alibaba/spring-ai-alibaba": "B5-Java后端增强",
    "alibaba/zvec": "B3-向量检索",
    "facebookresearch/faiss": "B3-向量检索",
    "apache/echarts": "B2-可视化",
    "antvis/G6": "B2-可视化",
    "antvis/X6": "B2-可视化",
    "antvis/mcp-server-chart": "B2-可视化",
    "apache/shardingsphere-elasticjob": "B4-调度与爬虫",
    "microsoft/playwright-python": "B4-调度与爬虫",
    "microsoft/markitdown": "B7-Agent与LLM工程",
    "baidu/amis": "B6-低代码与表单",
    "alibaba/formily": "B6-低代码与表单",
    "apache/casbin": "B8-安全与鉴权",
    "alibaba/canal": "B9-数据库与存储",
    "apache/skywalking": "B10-可观测",
    "alibaba/druid": "B5-Java后端增强",
}

BIGTECH = {"Tencent", "TencentCloud", "TencentARC", "TencentBlueKing",
           "TarsCloud", "AlloyTeam", "polarismesh", "TencentYoutuResearch",
           "TencentCloudBase", "alibaba", "alibaba-fusion", "antvis", "baidu",
           "PaddlePaddle", "bytedance", "Meituan-Dianping", "jd-opensource",
           "huaweicloud", "mindspore-ai", "NetEase", "XiaoMi", "bilibili",
           "apache", "facebookresearch", "google", "microsoft"}

verified = {}
log("\n=== V1 逐仓核验（%d 条）===" % len(PICKS))
for i, (fn, mod) in enumerate(PICKS.items(), 1):
    st, d = api("https://api.github.com/repos/%s" % fn)
    if st != 200 or not d:
        log("  [%02d] %-42s HTTP=%s  FAIL" % (i, fn, st))
        verified[fn] = {"_ok": False, "_http": st, "_module": mod}
        time.sleep(1.2)
        continue
    ok = (d.get("full_name") == fn)
    lic = (d.get("license") or {})
    verified[fn] = {
        "_ok": ok, "_http": st, "_module": mod,
        "full_name": d.get("full_name"),
        "owner": (d.get("owner") or {}).get("login"),
        "html_url": d.get("html_url"),
        "description": d.get("description"),
        "homepage": d.get("homepage"),
        "stargazers_count": d.get("stargazers_count"),
        "forks_count": d.get("forks_count"),
        "open_issues_count": d.get("open_issues_count"),
        "language": d.get("language"),
        "license_spdx": lic.get("spdx_id"),
        "license_key": lic.get("key"),
        "license_name": lic.get("name"),
        "topics": d.get("topics"),
        "archived": d.get("archived"),
        "created_at": d.get("created_at"),
        "pushed_at": d.get("pushed_at"),
        "default_branch": d.get("default_branch"),
        "size_kb": d.get("size"),
    }
    log("  [%02d] %-42s ★%-7d %-14s %-12s ok=%s" % (
        i, fn, d.get("stargazers_count") or 0, d.get("language") or "-",
        lic.get("spdx_id") or "无", ok))
    time.sleep(1.2)

# ---- V2 协议可判定 ----
log("\n=== V2 协议可判定 ===")
tot = len([v for v in verified.values() if v.get("_ok")])
named = [v for v in verified.values()
         if v.get("_ok") and v.get("license_spdx")
         and v["license_spdx"] != "NOASSERTION"]
noassert = [v for v in verified.values()
            if v.get("_ok") and v.get("license_spdx") == "NOASSERTION"]
none = [v for v in verified.values() if v.get("_ok") and not v.get("license_spdx")]
log("  明确协议 %d / %d" % (len(named), tot))
log("  NOASSERTION（需人工核对仓库内 LICENSE）%d：" % len(noassert))
for v in noassert:
    log("     - %s" % v["full_name"])
log("  空值 %d：%s" % (len(none), [v.get("full_name") for v in none]))

GPL = {"GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0"}
gpl = [v for v in verified.values() if v.get("license_spdx") in GPL]
log("  ⚠️ GPL 系（与本项目 MIT 声明不兼容）%d：%s"
    % (len(gpl), [v["full_name"] for v in gpl]))

# ---- V3 活跃度 ----
log("\n=== V3 活跃度（距采集日天数）===")
now = datetime.now(timezone.utc)
for fn, v in sorted(verified.items(), key=lambda x: x[1].get("pushed_at") or ""):
    if not v.get("_ok"):
        continue
    p = v.get("pushed_at") or ""
    try:
        dt = datetime.strptime(p, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        days = (now - dt).days
    except Exception:  # noqa
        days = -1
    v["_days_since_push"] = days
    log("  %-42s %-11s %5d 天前%s" % (
        fn, p[:10], days, "  [已归档]" if v.get("archived") else ""))

# ---- V4 归属校验 ----
log("\n=== V4 大厂归属校验 ===")
bad = [fn for fn, v in verified.items()
       if v.get("_ok") and v.get("owner") not in BIGTECH]
log("  非白名单归属：%s" % (bad or "无（全部通过）"))

# ---- V5 能力域完整性 ----
log("\n=== V5 能力域映射完整性 ===")
mods = {}
for fn, v in verified.items():
    if v.get("_ok"):
        mods.setdefault(v["_module"], []).append(fn)
for m in sorted(mods):
    log("  %-20s %d 项" % (m, len(mods[m])))
log("  覆盖能力域 %d 个" % len(mods))

with open(os.path.join(RAW, "verified.json"), "w", encoding="utf-8") as f:
    json.dump({"verified_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
               "picks": verified}, f, ensure_ascii=False, indent=1)

# 剩余配额
st, rl = api("https://api.github.com/rate_limit")
log("\ncore quota remaining after verify = %s"
    % (rl or {}).get("resources", {}).get("core", {}).get("remaining"))

with open(os.path.join(BASE, "log_05_verify.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
