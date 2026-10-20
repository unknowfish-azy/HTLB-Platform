# -*- coding: utf-8 -*-
"""人生指南（A 模块）条目 —— 单一规范 schema 定义与转换

背景
----
同一份《高性价比人生指南》数据历史上以三套不同 schema 落盘：

  1. data/htlb_entries.json            规范源（import_book.py 产出）
       字段：entry_no/section_no/title/cost_*/plain/gain/grade/sources/note/
             ratio(收益档 大|中|小)/scope/is_dispute/extra_fields/entry_key/...
  2. datasets/normalized/A_lifeguide.json
       = 规范源 + {upstream, stats, schema, sections} 外壳，entries 与 1 完全相同
  3. HTLB-Lab/out/entries.json          早期实验产物（parse_book.py 产出）
       字段名自成一套：section/no/cost/benefit/source/money/time/will/
             level/lens/audience/cost_score/urls/xrefs/disputed/todo/id
       且 **ratio 语义与规范源冲突**：
         规范源 ratio = 收益档「收益=大|中|小」
         旧产物 ratio = 性价比档「极高|高|一般」（由 cost_score + level 推导）

本模块确立 **唯一规范** = 规范源 schema（与 htlb_entry 表、Java HtlbEntry
领域对象、rag_build.py 消费契约完全一致），并提供：

  * CANONICAL_ENTRY_FIELDS —— 规范字段清单（有序）
  * normalize_entry()      —— 把任意来源的条目收敛到规范 schema
  * derive_view()          —— 从规范条目派生「旧 Lab 视图」，供 skill 检索脚本使用
  * validate_entries()     —— 一致性校验（唯一键、枚举值、必填）

关键约定（消歧）
----------------
ratio      收益档：大 / 中 / 小          —— 来自上游成本标签 `收益=`，**不重算**
value_tier 性价比档：极高 / 高 / 一般     —— 由 cost_score + ratio 推导，**新增字段**
           （旧 Lab 视图里这个值叫 ratio，故在派生视图中改名 value_tier，
             避免与规范 ratio 混淆）
"""

from __future__ import annotations

import re

# --------------------------------------------------------------------------
# 规范字段
# --------------------------------------------------------------------------

#: 规范条目字段（有序，与 data/htlb_entries.json 一致）
CANONICAL_ENTRY_FIELDS = [
    "section_no",          # 节号 1..34
    "section_title",       # 节名
    "entry_no",            # 条号（节内编号，1 起）
    "entry_key",           # 全局稳定键 s{sec:02d}e{no:02d}
    "title",               # 条目标题
    "cost_label",          # 成本标签原文
    "cost_money",          # 成本·钱 0/少/多
    "cost_time",           # 成本·时间 少/中/多
    "cost_will",           # 成本·毅力 否/少/多
    "ratio",               # 收益档 大/中/小
    "scope",               # 口径 死亡率/时间/金钱/自由
    "audience",            # 适用人群（上游「人群=」标签，可能为空）
    "cost_text",           # 成本栏全文
    "plain",               # 说人话栏全文
    "gain",                # 收益栏全文
    "grade",               # 证据等级 A/B/C
    "sources",             # 来源栏全文
    "note",                # 备注栏全文
    "is_dispute",          # 1 = 备注以「争议」开头
    "extra_fields",        # 未映射字段 JSON
    "commit_hash",         # 上游 commit
    "synced_at",           # 同步时间
]

#: 枚举值（用于校验）—— 取自上游 book/*.md 实际标签，非推测
GRADES = ("A", "B", "C")
RATIOS = ("大", "中", "小")
SCOPES = ("死亡率", "时间", "金钱", "自由")
MONEY = ("0", "少", "多")
TIME = ("少", "中", "多")
WILL = ("否", "些", "是")

#: 性价比档（派生）
VALUE_TIERS = ("极高", "高", "一般")

#: 成本分权重（与上游 index.html 的 COST_W / ratio 算法保持一致）
_COST_W = {
    "money": {"0": 0, "少": 1, "多": 2},
    "time": {"少": 0, "中": 1, "多": 2},
    "will": {"否": 0, "些": 1, "是": 2},
}

#: 旧 Lab 视图 -> 规范字段 映射（用于反向兼容导入）
_LEGACY_ALIASES = {
    "section": "section_no",
    "section_name": "section_title",
    "no": "entry_no",
    "id": "entry_key",
    "cost": "cost_text",
    "benefit": "gain",
    "source": "sources",
    "money": "cost_money",
    "time": "cost_time",
    "will": "cost_will",
    "level": "ratio",
    "lens": "scope",
    "disputed": "is_dispute",
}


def entry_key(section_no, entry_no) -> str:
    """全局稳定键：s{sec:02d}e{no:02d}（节内编号会重复，必须带节号）"""
    return "s%02de%02d" % (int(section_no), int(entry_no))


def cost_score(cost_money, cost_time, cost_will) -> int:
    """成本分 0..6：钱 + 时间 + 毅力"""
    w = _COST_W
    return (w["money"].get(cost_money or "", 0)
            + w["time"].get(cost_time or "", 0)
            + w["will"].get(cost_will or "", 0))


def value_tier(ratio, score) -> str:
    """性价比档 极高/高/一般（由收益档 + 成本分推导，与上游算法一致）"""
    if ratio == "大" and score == 0:
        return "极高"
    if (ratio == "大" and score <= 2) or (ratio == "中" and score == 0):
        return "高"
    return "一般"


def _blank(v):
    return "" if v is None else v


def normalize_entry(raw: dict, section_no=None, section_title=None,
                    commit_hash="", synced_at="") -> dict:
    """把任意来源的条目收敛到规范 schema。

    兼容两种历史来源：
      * 规范源（已有 section_no/entry_no/...）
      * 旧 Lab 视图（section/no/cost/benefit/source/money/... 且 ratio=性价比档）

    消歧规则：旧 Lab 视图的 ratio 值若落在 {极高,高,一般} 中，判定为
    **性价比档**，改写入 value_tier；其 ratio 字段还原为收益档（由 level 推导）。
    """
    e = dict(raw)

    # 旧视图字段名 -> 规范字段名
    for legacy, canonical in _LEGACY_ALIASES.items():
        if legacy in e and canonical not in e:
            e[canonical] = e[legacy]

    # ratio 消歧
    ratio = _blank(e.get("ratio"))
    if ratio in VALUE_TIERS:
        # 旧视图：ratio 实为性价比档
        e["value_tier"] = ratio
        ratio = _blank(e.get("level")) if e.get("level") in RATIOS else ""
    e["ratio"] = ratio

    # 数值化
    if e.get("is_dispute") is True:
        e["is_dispute"] = 1
    elif e.get("is_dispute") is False:
        e["is_dispute"] = 0
    else:
        e["is_dispute"] = 1 if _blank(e.get("note")).startswith("争议") else 0

    # 补齐标识
    if section_no is not None:
        e["section_no"] = int(section_no)
    if section_title is not None:
        e["section_title"] = section_title
    e["section_no"] = int(e.get("section_no") or 0)
    e["entry_no"] = int(e.get("entry_no") or 0)
    e["entry_key"] = e.get("entry_key") or entry_key(e["section_no"], e["entry_no"])

    # 派生字段
    score = cost_score(e.get("cost_money"), e.get("cost_time"), e.get("cost_will"))
    e["cost_score"] = score
    e["value_tier"] = e.get("value_tier") or value_tier(e.get("ratio"), score)

    if commit_hash:
        e["commit_hash"] = commit_hash
    if synced_at:
        e["synced_at"] = synced_at

    # 补齐所有规范字段（缺失置空串，保证 key 集合一致）
    for f in CANONICAL_ENTRY_FIELDS:
        e.setdefault(f, "")
    return e


def enrich_entries(entries, sections=None, commit_hash="", synced_at="") -> list:
    """把 import_book.parse_book() 的原始条目收敛为规范条目。

    这是**唯一的收敛入口** —— import_book.py 与 unify_lifeguide.py 都调用它，
    避免两个生产者互相覆盖导致字段漂移。
    """
    sec_by_no = {}
    for s in (sections or []):
        sec_by_no[s.get("section_no")] = s
    out = []
    for e in entries:
        sec = sec_by_no.get(e.get("section_no"))
        c = normalize_entry(
            e,
            section_no=e.get("section_no"),
            section_title=e.get("section_title") or (sec or {}).get("title"),
            commit_hash=e.get("commit_hash", commit_hash),
            synced_at=e.get("synced_at", synced_at),
        )
        c["urls"] = extract_urls(c.get("sources"))
        c["xrefs"] = extract_xrefs(c.get("note"))
        c["todo"] = is_todo(c.get("note"))
        out.append(c)
    return out


def derive_view(entry: dict) -> dict:
    """从规范条目派生「旧 Lab 视图」（供 life-scene-cv-advisor skill 检索）。

    保留旧字段名以便 skill 端零改动可用；**唯一改名**：
      旧 ratio(性价比档) -> value_tier，规范 ratio(收益档) 保持 ratio。
    """
    e = entry
    return {
        "section": e.get("section_no"),
        "section_name": e.get("section_title"),
        "no": e.get("entry_no"),
        "id": e.get("entry_key"),
        "title": e.get("title"),
        "cost": e.get("cost_text"),
        "plain": e.get("plain"),
        "benefit": e.get("gain"),
        "grade": e.get("grade"),
        "source": e.get("sources"),
        "note": e.get("note"),
        "money": e.get("cost_money"),
        "time": e.get("cost_time"),
        "will": e.get("cost_will"),
        "level": e.get("ratio"),
        "lens": e.get("scope"),
        "ratio": e.get("value_tier"),
        "value_tier": e.get("value_tier"),
        "cost_score": e.get("cost_score"),
        "is_dispute": e.get("is_dispute"),
        "disputed": bool(e.get("is_dispute")),
    }


def validate_entries(entries) -> list:
    """一致性校验，返回问题列表（空列表 = 通过）"""
    problems = []
    seen_key = {}
    for i, e in enumerate(entries):
        k = e.get("entry_key")
        if not k:
            problems.append("#%d 缺 entry_key" % i)
            continue
        if k in seen_key:
            problems.append("entry_key 重复：%s (#%d 与 #%d)" % (k, seen_key[k], i))
        seen_key[k] = i
        if not e.get("section_no"):
            problems.append("%s 缺 section_no" % k)
        if not e.get("title"):
            problems.append("%s 缺 title" % k)
        g = e.get("grade")
        if g and g not in GRADES:
            problems.append("%s grade 非法：%r" % (k, g))
        r = e.get("ratio")
        if r and r not in RATIOS:
            problems.append("%s ratio 非法：%r" % (k, r))
        s = e.get("scope")
        if s and s not in SCOPES:
            problems.append("%s scope 非法：%r" % (k, s))
    return problems


# --------------------------------------------------------------------------
# 旧 Lab 产物的字段补充项（urls / xrefs / todo / audience）
# 这些字段在规范源里没有，但 skill 的 --audience 过滤与待核实标记需要
# --------------------------------------------------------------------------

URL_RE = re.compile(r"https?://[^\s<>\"'）)】]+")
XREF_RE = re.compile(r"第\s*(\d+)\s*节第\s*(\d+)\s*条|第\s*(\d+)\s*条")


def extract_urls(sources: str) -> list:
    """从来源栏提取 URL 列表"""
    return URL_RE.findall(sources or "")


def extract_xrefs(note: str) -> list:
    """从备注栏提取交叉引用「第X节第Y条」"""
    out = []
    for a, b, c in XREF_RE.findall(note or ""):
        out.append("%s-%s" % (a, b) if a else "1-%s" % c)
    return out


def is_todo(note: str) -> bool:
    """备注含「待核实」/TODO 标记"""
    n = note or ""
    return ("待核实" in n) or ("TODO" in n)
