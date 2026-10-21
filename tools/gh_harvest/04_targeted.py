# -*- coding: utf-8 -*-
"""
第 2 步（修正）：精确术语检索候选池
- 关键词打分太松，改为按 HTLB 实际需要的精确术语在 1196 池内检索
- 噪声黑名单：教学仓库/awesome/论文代码/CTF 等
- 输出 log_04_targeted.txt
"""
import json
import os
import re
from collections import OrderedDict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(BASE, "raw")
LOG = []


def log(s):
    LOG.append(s)
    print(s, flush=True)


with open(os.path.join(RAW, "bigtech_raw.json"), encoding="utf-8") as f:
    raw = json.load(f)
repos = raw["repos"]

NOISE = re.compile(
    r"beginners|awesome|curriculum|lessons|roadmap|interview|tutorial|"
    r"\[cvpr|\[iccv|\[eccv|\[neurips|\[iclr|\[acl|\[aaai|\[icml|\[ijcai|"
    r"\[cvpr|\[siggraph|\[wacv|\[acm|\[icra|\[ijcv|\[naacl|\[emnlp|"
    r"official (implementation|code)|codes for|code for|code release|"
    r"paper|benchmark.*harness|ctf|kaggle|leetcode|book|notes",
    re.I)


def hay(r):
    return ("%s %s %s" % (r.get("full_name", ""), r.get("description") or "",
                          " ".join(r.get("topics") or [])))


TARGETS = OrderedDict([
    ("T1 中文分词/NLP", ["lac", "分词", "paddlenlp", "word-segmentation",
                       "chinese-nlp", "ernie", "natural-language-processing",
                       "\bnlp\b", "tokenizer", "text-classification",
                       "information-extraction", "knowledge-graph", "kbqa"]),
    ("T2 向量与检索", ["faiss", "zvec", "vector database", "vector-database",
                    "vector search", "embedding", "\brag\b", "retrieval",
                    "bm25", "full-text", "fulltext", "hybrid search",
                    "similarity search", "ann", "hnsw", "rerank"]),
    ("T3 Java/后端框架", ["spring-cloud", "spring-boot", "spring-ai", "mybatis",
                       "arthas", "nacos", "sentinel", "\bdubbo\b", "\btars\b",
                       "polaris", "shardingsphere", "easyexcel", "p3c",
                       "druid", "jvm", "konajdk", "tencentkona", "guava",
                       "netty", "rpc"]),
    ("T4 前端UI/低代码", ["tdesign", "\bvue", "weui", "\bamis\b", "lowcode",
                      "lesscode", "bkui", "antd", "element-plus",
                      "mini-program", "小程序", "design-system",
                      "ui component", "component library", "formily",
                      "unified-design"]),
    ("T5 可视化/图形", ["echarts", "\bantv\b", "\bg2\b", "\bg6\b", "\bx6\b",
                    "\bl7\b", "superset", "chart", "graph-visualization",
                    "diagram", "dashboard", "svg", "canvas"]),
    ("T6 调度与工作流", ["dolphinscheduler", "airflow", "elasticjob", "quartz",
                    "xxl-job", "workflow", "bkflow", "bamboo-engine",
                    "scheduler", "cron", "dag", "orchestration"]),
    ("T7 爬虫与采集", ["crawler", "crawl", "spider", "puppeteer", "playwright",
                    "scrapy", "webmagic", "collector", "抓取", "采集"]),
    ("T8 安全与鉴权", ["secguide", "openrasp", "elkeid", "casbin", "\bsm2\b",
                    "\bsm4\b", "国密", "rbac", "permission", "authentication",
                    "oauth", "\bjwt\b", "secret", "red team", "rasp"]),
    ("T9 可观测与质量", ["skywalking", "prometheus", "grafana", "tracing",
                    "apm", "observability", "monitoring", "logging",
                    "playwright", "googletest", "fuzz", "code-review"]),
    ("T10 Agent/LLM 工程", ["\bagentscope\b", "autogen", "semantic-kernel",
                        "agent-framework", "spring-ai", "deer-flow",
                        "graphrag", "markitdown", "weknora", "mcp",
                        "agent runtime", "harness", "skill"]),
    ("T11 数据库/存储", ["\bdoris\b", "leveldb", "wcdb", "mmkv", "canal",
                     "connection pool", "binlog", "olap", "cache-store",
                     "key-value", "kvstore", "\bmysql\b"]),
])

for title, terms in TARGETS.items():
    pats = [(t, re.compile(t, re.I)) for t in terms]
    rows = []
    for r in repos:
        h = hay(r)
        if NOISE.search(h):
            continue
        hit = [t for t, p in pats if p.search(h)]
        if hit:
            rows.append((r, hit))
    rows.sort(key=lambda x: -(x[0].get("stargazers_count") or 0))
    log("\n" + "=" * 100)
    log("%s  命中 %d 条（已剔除教学/awesome/论文代码噪声）" % (title, len(rows)))
    log("=" * 100)
    for r, hit in rows[:30]:
        log("  %-46s ★%-7d %-13s %-12s %-11s arch=%-5s | %s" % (
            r["full_name"], r.get("stargazers_count") or 0,
            r.get("language") or "-", r.get("license_spdx") or "-",
            (r.get("pushed_at") or "")[:10], "Y" if r.get("archived") else "N",
            "|".join(hit[:4])))
        log("      %s" % ((r.get("description") or "")[:150]))

with open(os.path.join(BASE, "log_04_targeted.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG) + "\n")
