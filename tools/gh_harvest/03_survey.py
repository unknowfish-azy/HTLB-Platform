# -*- coding: utf-8 -*-
"""
第 2 步：勘察
- 打印组织/语言/协议/活跃度分布
- 按 HTLB-Platform 的 11 个能力域关键词打分，产出候选清单
- 输出 survey.json + log_03_survey.txt
"""
import json
import os
import re
from collections import Counter, defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


with open(os.path.join(RAW, "bigtech_raw.json"), encoding="utf-8") as f:
    raw = json.load(f)
repos = raw["repos"]
log("勘察：collected_at=%s total=%d" % (raw.get("collected_at"), len(repos)))

# ---------- 分布 ----------
def dist(title, keyfn, topn=15):
    c = Counter(keyfn(r) for r in repos)
    log("\n--- %s（前 %d）---" % (title, topn))
    for k, v in c.most_common(topn):
        log("  %-28s %d" % (k, v))
    return c

orgs = dist("组织分布", lambda r: r.get("owner_login") or "?")
langs = dist("语言分布", lambda r: r.get("language") or "未标注")
lics = dist("许可证分布", lambda r: r.get("license_spdx") or "未标注")

# 活跃度：pushed_at 年份
def year(r):
    p = r.get("pushed_at") or ""
    return p[:4] or "?"
yrs = Counter(year(r) for r in repos)
log("\n--- 最近推送年份 ---")
for k in sorted(yrs, reverse=True):
    log("  %s  %d" % (k, yrs[k]))

arch = sum(1 for r in repos if r.get("archived"))
log("\narchived=%d / %d" % (arch, len(repos)))

# ---------- 能力域打分 ----------
# HTLB-Platform 11 个能力域（对号入座 README 现状与已知限制）
MODULES = {
    "M1-后端框架与微服务": ["spring", "microservice", "rpc", "mesh", "registry",
                       "config-center", "gateway", "java", "jvm", "jdk", "jre",
                       "mybatis", "orm", "dubbo", "tars", "polaris", "nacos",
                       "sentinel", "seata", "grpc", "netty", "boot"],
    "M2-前端UI与组件库": ["vue", "react", "component", "ui-kit", "design-system",
                     "tdesign", "antd", "element", "taro", "mini-program",
                     "wechat", "weixin", "小程序", "frontend", "web-component",
                     "css", "h5", "uni-app", "mobile"],
    "M3-数据可视化": ["chart", "graph", "visualization", "visual", "echarts",
                   "g2", "g6", "antv", "canvas", "svg", "dashboard", "bi",
                   "plot", "diagram", "draw", "render", "graphic"],
    "M4-中文NLP与分词": ["nlp", "分词", "segmentation", "word-segment", "tokeniz",
                    "tokeniz", "lac", "自然语言", "pos-tagging", "ner",
                    "chinese", "中文", "text-classification", "corpus",
                    "embedding", "语义", "semantic", "ocr", "speech", "asr"],
    "M5-检索与向量": ["search", "vector", "embedding", "ann", "faiss",
                  "retrieval", "index", "similarity", "recall", "rank",
                  "rag", "bm25", "fulltext", "full-text", "lucene",
                  "elasticsearch", "milvus", "hnsw"],
    "M6-爬虫与调度": ["crawler", "crawl", "spider", "schedule", "scheduler",
                   "job", "cron", "quartz", "workflow", "dag", "elastic-job",
                   "task", "pipeline", "collector", "采集", "monitor-job"],
    "M7-数据库与存储": ["database", "mysql", "sql", "storage", "cache", "kv",
                    "redis", "kvstore", "warehouse", "olap", "oltp", "tdsql",
                    "sharding", "cdc", "binlog", "tsdb"],
    "M8-安全与鉴权": ["security", "auth", "authentication", "jwt", "crypto",
                   "encryption", "sm2", "sm3", "sm4", "国密", "ssl", "tls",
                   "secret", "kms", "vault", "permission", "rbac", "oauth"],
    "M9-可观测与质量": ["monitor", "observability", "tracing", "trace", "metrics",
                    "logging", "log", "apm", "prometheus", "grafana", "test",
                    "testing", "quality", "ci", "cd", "devops", "ops",
                    "cmdb", "alert", "chaos"],
    "M10-AI与Agent": ["agent", "llm", "gpt", "large-language", "model",
                    "inference", "training", "deep-learning", "machine-learning",
                    "ai", "prompt", "dialogue", "chatbot", "rag", "diffusion",
                    "transformer", "recommend", "rl"],
    "M11-基础工具库": ["util", "utils", "sdk", "library", "common", "tool",
                   "json", "http", "serializ", "cache", "thread", "pool",
                   "logger", "cli", "kit", "helper"],
}


def hay(r):
    d = (r.get("description") or "")
    n = (r.get("full_name") or "")
    t = " ".join(r.get("topics") or [])
    return ("%s %s %s" % (n, d, t)).lower()


scored = []
for r in repos:
    h = hay(r)
    hits = {}
    for m, kws in MODULES.items():
        k = [w for w in kws if w in h]
        if k:
            hits[m] = k
    if hits:
        scored.append((r, hits))

log("\n--- 命中任一能力域的仓库数：%d / %d ---" % (len(scored), len(repos)))
cnt = Counter()
for r, h in scored:
    for m in h:
        cnt[m] += 1
log("\n--- 各能力域命中数 ---")
for m in MODULES:
    log("  %-22s %d" % (m, cnt.get(m, 0)))

# 每域按星标输出 Top 20 候选，供人工精选
cand = defaultdict(list)
for r, h in scored:
    for m in h:
        cand[m].append(r)
for m in MODULES:
    rs = sorted(cand.get(m, []), key=lambda x: -(x.get("stargazers_count") or 0))[:22]
    log("\n===== %s  Top%d =====" % (m, len(rs)))
    for x in rs:
        log("  %-52s ★%-7d %-14s %-12s pushed=%s | %s" % (
            x["full_name"], x.get("stargazers_count") or 0,
            x.get("language") or "-", x.get("license_spdx") or "-",
            (x.get("pushed_at") or "")[:10],
            (x.get("description") or "")[:70]))

# 腾讯系单独列一份（用户首要关注）
tx = [r for r in repos if (r.get("owner_login") or "") in (
    "Tencent", "TencentCloud", "TencentARC", "TencentBlueKing", "TarsCloud",
    "AlloyTeam", "polarismesh", "TencentYoutuResearch", "TencentCloudBase")]
log("\n===== 腾讯系仓库全量（%d），按星标 =====" % len(tx))
for r in sorted(tx, key=lambda x: -(x.get("stargazers_count") or 0)):
    log("  %-50s ★%-7d %-14s %-12s %s" % (
        r["full_name"], r.get("stargazers_count") or 0,
        r.get("language") or "-", r.get("license_spdx") or "-",
        (r.get("description") or "")[:64]))

with open(os.path.join(BASE, "survey.json"), "w", encoding="utf-8") as f:
    json.dump({"orgs": dict(orgs.most_common()), "langs": dict(langs.most_common()),
               "licenses": dict(lics.most_common()), "years": dict(yrs),
               "module_hits": dict(cnt)}, f, ensure_ascii=False, indent=1)

with open(os.path.join(BASE, "log_03_survey.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
