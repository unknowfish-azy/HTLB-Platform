# -*- coding: utf-8 -*-
"""
HTLB RAG 索引构建器
==================
把 datasets/normalized/*.json 的 A–L 十二个模块切成检索单元，写入
SQLite + FTS5（中文 bigram）；末尾调用 embed_build 重算向量，并补写溯源元数据。

设计要点
--------
1. 关键词通道零第三方依赖：只用标准库 sqlite3 / json / re；向量通道由
   embed_build 另行处理，模型缺失时自动退化为纯关键词检索。
2. 中文分词用 bigram：把「高性价比人生」切成「高性 性价 价比 比人 人生」，
   配合 FTS5 的 unicode61 分词器，无需 jieba 也能召回。
3. 每个 chunk 带 module / kind / meta，检索时可按证据等级、成本口径等硬过滤。
4. 每个 chunk 带 source + license，CC BY 4.0 要求署名，答案生成时必须带上。

用法:
    python tools/rag_build.py
"""
import os
import re
import json
import sqlite3
import sys

ROOT = r"E:\Projects\HTLB-Platform"
NORM = os.path.join(ROOT, "datasets", "normalized")
OUT_DIR = os.path.join(ROOT, "datasets", "rag")
DB_PATH = os.path.join(OUT_DIR, "htlb_rag.sqlite")
# 齐民要术是唯一直接从原始 txt 切块的模块（不经过 datasets/normalized/*.json）
QIMIN_TXT = os.path.join(ROOT, "datasets", "qimin-yaoshu", "qimin-yaoshu.txt")

# ---------------------------------------------------------------- 工具函数

CJK = r"\u4e00-\u9fff"
_TOKEN_CJK = re.compile(f"[{CJK}]+")
_TOKEN_ALNUM = re.compile(r"[a-z0-9]+")


def bigram(text: str) -> str:
    """中文 bigram + 英数单词，输出空格分隔的 token 串。"""
    if not text:
        return ""
    t = text.lower()
    toks = []
    for seg in _TOKEN_CJK.findall(t):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(_TOKEN_ALNUM.findall(t))
    return " ".join(toks)


def clean(s) -> str:
    if s is None:
        return ""
    if isinstance(s, (list, dict)):
        s = json.dumps(s, ensure_ascii=False)
    return re.sub(r"\s+", " ", str(s)).strip()


# ---------------------------------------------------------------- 通用叶子展开

def flatten(obj, prefix="", depth=0, maxdepth=8):
    """把任意嵌套的常量表展开成 (label, value_text) 叶子列表。"""
    out = []
    if depth > maxdepth:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.extend(flatten(v, f"{prefix}.{k}" if prefix else str(k), depth + 1, maxdepth))
    elif isinstance(obj, (list, tuple)):
        if all(not isinstance(x, (dict, list, tuple)) for x in obj):
            out.append((prefix or "值", "、".join(str(x) for x in obj)))
        else:
            for i, v in enumerate(obj):
                out.extend(flatten(v, f"{prefix}[{i}]", depth + 1, maxdepth))
    else:
        out.append((prefix or "值", str(obj)))
    return out


def group_leaves(leaves, max_items=8, max_chars=700):
    """把叶子列表分组打包成多个 chunk 的 (labels, body_lines)。"""
    groups, cur_labels, cur_lines, cur_len = [], [], [], 0
    for lb, val in leaves:
        line = f"{lb}：{val}" if lb else val
        cur_labels.append(lb)
        cur_lines.append(line)
        cur_len += len(line)
        if len(cur_lines) >= max_items or cur_len >= max_chars:
            groups.append((list(cur_labels), "\n".join(cur_lines)))
            cur_labels, cur_lines, cur_len = [], [], 0
    if cur_lines:
        groups.append((cur_labels, "\n".join(cur_lines)))
    return groups


# ---------------------------------------------------------------- 各模块切分

def build_A(data):
    """人生哲学 / 高性价比人生指南：34 节 intro + 765 条建议。"""
    chunks = []
    sec_title = {s["section_no"]: s.get("title", "") for s in data.get("sections", [])}

    for s in data.get("sections", []):
        intro = clean(s.get("intro", ""))
        if intro:
            chunks.append({
                "chunk_id": f"A:SEC:{s['section_no']:02d}",
                "module": "A", "kind": "section",
                "source": "HowToLiveBetter",
                "license": "CC BY 4.0",
                "title": f"第{s['section_no']}节 {s.get('title','')}",
                "body": intro,
                "meta": {"section_no": s["section_no"], "entry_count": s.get("entry_count", 0),
                         "file": s.get("file_name", "")},
            })

    for e in data.get("entries", []):
        parts = [
            f"【建议】{clean(e.get('title',''))}",
            f"说什么：{clean(e.get('plain',''))}",
        ]
        if e.get("gain"):
            parts.append(f"有什么用：{clean(e['gain'])}")
        if e.get("cost_text"):
            parts.append(f"要付什么：{clean(e['cost_text'])}")
        if e.get("note"):
            parts.append(f"补充：{clean(e['note'])}")
        if e.get("sources"):
            parts.append(f"出处：{clean(e['sources'])}")
        # 注意：entry_no 是【节内编号】（34 节里 33 节都从 1 起编），
        # 全局唯一键是 (section_no, entry_no)。上游引用语义同样是「第 X 节第 Y 条」。
        sec_no = e.get("section_no")
        en = int(e.get("entry_no", 0))
        sec_name = e.get("section_title") or sec_title.get(sec_no, "")
        chunks.append({
            "chunk_id": f"A:E:{int(sec_no):02d}-{en:03d}",
            "module": "A", "kind": "entry",
            "source": "HowToLiveBetter",
            "license": "CC BY 4.0",
            "title": f"第{sec_no}节·{sec_name} — 第{en}条 {clean(e.get('title',''))}",
            "body": "\n".join(p for p in parts if not p.endswith("：")),
            "meta": {
                "entry_no": en, "section_no": sec_no,
                "section_title": sec_name,
                "cite": f"第{sec_no}节第{en}条",
                "grade": e.get("grade"), "scope": e.get("scope"),
                "ratio": e.get("ratio"), "cost_money": e.get("cost_money"),
                "cost_time": e.get("cost_time"), "cost_will": e.get("cost_will"),
            },
        })
    return chunks


def build_B(data):
    """人格测试 SBTI：25 标准人格 + 2 特殊 + 15 维度×3 档 + 32 题。"""
    chunks = []

    for t in data.get("types_standard", []) + data.get("types_special", []):
        code = t.get("code", "")
        body = "\n".join(x for x in [
            f"人格代号：{code}",
            f"维度图谱：{clean(t.get('pattern',''))}",
            f"一句话：{clean(t.get('intro',''))}",
            f"完整解读：{clean(t.get('desc',''))}",
            f"触发条件：{clean(t.get('trigger',''))}" if t.get("trigger") else "",
        ] if x)
        chunks.append({
            "chunk_id": f"B:TYPE:{code}",
            "module": "B", "kind": "personality_type",
            "source": "SBTI(pingfanfan)",
            "license": "MIT",
            "title": f"SBTI 人格 {code} · {clean(t.get('cn',''))}",
            "body": body,
            "meta": {"code": code, "cn": t.get("cn", ""), "pattern": t.get("pattern", ""),
                     "special": bool(t.get("trigger"))},
        })

    for dim_key, dim in data.get("dimensions", {}).items():
        for lvl, txt in (dim.get("levels") or {}).items():
            chunks.append({
                "chunk_id": f"B:DIM:{dim_key}:{lvl}",
                "module": "B", "kind": "dimension_level",
                "source": "SBTI(pingfanfan)",
                "license": "MIT",
                "title": f"{dim.get('name','')} · {dim.get('model','')} · {lvl} 档",
                "body": f"维度：{dim.get('name','')}（{dim.get('model','')}）\n{lvl} 档表现：{clean(txt)}",
                "meta": {"dim": dim_key, "level": lvl, "model": dim.get("model", ""),
                         "dim_name": dim.get("name", "")},
            })

    qs = data.get("questions", {})
    for group in ("main", "special"):
        for q in qs.get(group, []):
            opts = q.get("options") or []
            opt_txt = "\n".join(
                f"  选项{o.get('value', i)}：{clean(o.get('text',''))}"
                for i, o in enumerate(opts)
            )
            body = f"题目：{clean(q.get('text',''))}\n{opt_txt}"
            if q.get("behavior"):
                body += f"\n规则：{clean(q['behavior'])}"
            chunks.append({
                "chunk_id": f"B:Q:{q.get('id','')}",
                "module": "B", "kind": "question",
                "source": "SBTI(pingfanfan)",
                "license": "MIT",
                "title": f"SBTI 题目 {q.get('id','')}（维度 {q.get('dim','—')}）",
                "body": body,
                "meta": {"qid": q.get("id"), "dim": q.get("dim", ""),
                         "group": group, "special": bool(q.get("special"))},
            })

    # 评分算法说明 —— 算卦智能体要知道这套分是怎么算出来的
    algo = data.get("algorithm", {})
    cfg = data.get("config", {})
    if algo:
        body = "\n".join(f"{k}：{clean(v)}" for k, v in sorted(algo.items()))
        body += "\n\n计分配置：\n" + json.dumps(cfg.get("scoring", {}), ensure_ascii=False)
        chunks.append({
            "chunk_id": "B:ALGO:001",
            "module": "B", "kind": "algorithm",
            "source": "SBTI(pingfanfan)",
            "license": "MIT",
            "title": "SBTI 评分算法（维度求和 → L/M/H → 曼哈顿距离匹配人格）",
            "body": body,
            "meta": {"max_distance": (cfg.get("scoring") or {}).get("maxDistance"),
                     "fallback": (cfg.get("scoring") or {}).get("fallbackThreshold")},
        })
    return chunks


def build_C(data):
    """八字常量表：断语库按类别拆，小常量表打包，能力清单单列。"""
    chunks = []

    # 能力清单
    caps = data.get("capabilities", {})
    if caps:
        body = "\n".join(f"{k}：{clean(v)}" for k, v in caps.items())
        chunks.append({
            "chunk_id": "C:CAP:001",
            "module": "C", "kind": "capability",
            "source": "tianji / chinese-metaphysics-skills / tianzhi-core",
            "license": "MIT（tianji / tianzhi-core / bazi-pan-skill）",
            "title": "八字能力清单（排盘 / 十神 / 格局 / 喜用神 / 大运流年）",
            "body": body,
            "meta": {"table_count": (data.get("stats") or {}).get("tables")},
        })

    tables = data.get("tables", {})
    for tkey, tval in tables.items():
        project, _, const = tkey.partition("::")
        leaves = flatten(tval, const or tkey)
        if not leaves:
            continue
        # chunk_id 必须用完整 tkey：不同仓库可能有同名常量表（如 SHI_SHEN），
        # 只用 const 会生成重复 ID。
        tid = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", tkey).strip("_")
        # 断语库：一条叶子一个 chunk，保证检索粒度细
        is_duanyu = "DUAN_YU" in const
        if is_duanyu:
            for i, (lb, val) in enumerate(leaves):
                chunks.append({
                    "chunk_id": f"C:TBL:{tid}:{i:03d}",
                    "module": "C", "kind": "duanyu",
                    "source": project,
                    "license": "MIT（tianji / tianzhi-core / bazi-pan-skill）",
                    "title": f"八字断语 · {lb}",
                    "body": f"{lb}：{val}",
                    "meta": {"table": tkey, "const": const, "key": lb, "project": project},
                })
        else:
            for gi, (labels, body) in enumerate(group_leaves(leaves)):
                chunks.append({
                    "chunk_id": f"C:TBL:{tid}:{gi:02d}",
                    "module": "C", "kind": "const_table",
                    "source": project,
                    "license": "MIT（tianji / tianzhi-core / bazi-pan-skill）",
                    "title": f"八字常量表 · {const or tkey}" + (f"（第{gi+1}段）" if gi else ""),
                    "body": body,
                    "meta": {"table": tkey, "const": const, "project": project,
                             "keys": labels[:12]},
                })
    return chunks


def build_D(data):
    """五行卦象（倪海厦天纪体系）：十四主星 / 十二宫位 / 六十四卦 / 地理五要。

    粒度：一星/一宫/一卦/一要 一个 chunk，保证检索粒度细、可单条引用。
    """
    chunks = []
    src = "nihaixia (jangviktor-web)"
    lic = "MulanPSL-2.0（README 声明；仓库内无 LICENSE 文件，需核实）"

    # 能力清单
    caps = data.get("capabilities", {})
    if caps:
        body = "\n".join(f"{k}：{clean(v)}" for k, v in caps.items())
        chunks.append({
            "chunk_id": "D:CAP:001", "module": "D", "kind": "capability",
            "source": src, "license": lic,
            "title": "五行卦象能力清单（五行配星 / 六十四卦 / 阳宅 / 地理五要）",
            "body": body,
            "meta": {"upstream": data["upstream"]["repo"],
                     "commit": data["upstream"]["commit"]},
        })

    # 十四主星
    stars = (data.get("tables") or {}).get("十四主星", {})
    for i, (name, v) in enumerate(stars.items(), 1):
        chunks.append({
            "chunk_id": "D:STAR:%02d" % i, "module": "D", "kind": "wuxing_star",
            "source": src, "license": lic,
            "title": "十四主星 · %s（五行：%s）" % (name, v.get("五行", "")),
            "body": "紫微斗数十四主星：%s。五行属%s。特性：%s。" % (
                name, v.get("五行", ""), v.get("特性", "")),
            "meta": {"name": name, "wuxing": v.get("五行", ""),
                     "feature": v.get("特性", "")},
        })

    # 十二宫位
    palaces = (data.get("tables") or {}).get("十二宫位", {})
    for i, (name, v) in enumerate(palaces.items(), 1):
        chunks.append({
            "chunk_id": "D:PALACE:%02d" % i, "module": "D", "kind": "palace",
            "source": src, "license": lic,
            "title": "十二宫位 · %s" % name,
            "body": "紫微斗数十二宫位：%s。主管：%s。" % (name, v.get("主管", "")),
            "meta": {"name": name, "governs": v.get("主管", "")},
        })

    # 六十四卦
    for h in data.get("hexagrams", []):
        no = int(h.get("no", 0))
        name = h.get("name", "")
        alias = h.get("alias", "")
        chunks.append({
            "chunk_id": "D:GUA:%02d" % no, "module": "D", "kind": "hexagram",
            "source": src, "license": lic,
            "title": "第%d卦 %s（%s）" % (no, name, alias),
            "body": "易经第%d卦 %s，卦象 %s，又称 %s。倪师人间道人事应用：%s。" % (
                no, name, h.get("symbol", ""), alias, h.get("usage", "")),
            "meta": {"no": no, "name": name, "alias": alias,
                     "symbol": h.get("symbol", ""), "usage": h.get("usage", "")},
        })

    # 地理五要
    geomancy = (data.get("tables") or {}).get("地理五要", {})
    for i, (name, v) in enumerate(geomancy.items(), 1):
        chunks.append({
            "chunk_id": "D:GEO:%02d" % i, "module": "D", "kind": "geomancy",
            "source": src, "license": lic,
            "title": "地理五要 · %s" % name,
            "body": "天纪·地脉道地理五要：%s——%s。" % (name, v),
            "meta": {"name": name, "desc": v},
        })

    # 专题段落
    for i, (title, body) in enumerate((data.get("notes") or {}).items(), 1):
        b = clean(body)
        if not b:
            continue
        chunks.append({
            "chunk_id": "D:NOTE:%02d" % i, "module": "D", "kind": "note",
            "source": src, "license": lic,
            "title": title,
            "body": b,
            "meta": {"topic": title},
        })
    return chunks


def build_E(data):
    """奇门遁甲：概念 / 阴阳遁 / 九宫 / 九星 / 八门 / 八神 / 81奇仪格局 / 用神 / 断卦 / 长生 / 生克 / 排盘算法。

    粒度设计（与 A/B/C/D 一致的取舍）：
      - 一条一义的（九星、八门、八神、81 格局、用神、长生）→ 一个对象一个 chunk，保证可单条引用；
      - 成体系的（排盘十步、生克表、状态空间）→ 整段一个 chunk，检索时按主题命中。
    """
    chunks = []
    up = data.get("upstream", {})
    src_assets = up.get("assets", {}).get("repo", "MartingKing/AAAI")
    src_basics = up.get("basics", {}).get("repo", "chinese-metaphysics-skills")
    lic = "上游未见 LICENSE 文件，需核实；仅本地学习研究用"
    lic2 = "见上游 LICENSE"

    def add(cid, kind, source, license_, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "E", "kind": kind, "source": source,
                       "license": license_, "title": title, "body": body, "meta": meta})

    # ---- 0 能力清单 ----
    add("E:CAP:001", "capability", src_assets, lic,
        "奇门遁甲知识模块能力清单",
        "覆盖：基础概念 10 条 / 阴阳遁节气局数表 8 组 / 九宫底盘 9 宫 / 九星详解 9 条 / "
        "八门详解 8 条 / 八神详解 8 条 / 奇仪格局 81 格 / 特殊格局 8 条 / 用神速查 11 条 / "
        "断卦要点 4 条 / 十二长生表 / 八门九星生克表 / 排盘算法 10 步 / 节气天文引擎说明。",
        {"modules": "E", "geju_count": len(data.get("geju", []))})

    # ---- 1 概念 ----
    for i, c in enumerate(data.get("concepts", []), 1):
        add(f"E:CONCEPT:{i:02d}", "concept", src_basics, lic2,
            f"奇门概念 · {c['name']}", f"{c['name']}：{c['text']}",
            {"name": c["name"]})

    # ---- 2 阴阳遁规则 ----
    for i, r in enumerate(data.get("dun_rules", []), 1):
        body = "；".join(f"{k}：{v}" for k, v in r.items())
        add(f"E:DUN:{i:02d}", "dun_rule", src_basics, lic2,
            f"阴阳遁定局 · {r.get('节气','')}", body, {"jieqi": r.get("节气", ""), "row": r})

    # ---- 3 九宫底盘 ----
    for i, p in enumerate(data.get("palaces", []), 1):
        add(f"E:PALACE:{i:02d}", "palace", src_assets, lic,
            f"九宫 · {p['name']}宫（洛书{p['luoshu']}）",
            f"{p['name']}宫居{p['direction']}，洛书数 {p['luoshu']}，五行属{p['wuxing']}，"
            f"地盘地支 {p['dizhi']}。",
            {"name": p["name"], "luoshu": p["luoshu"], "wuxing": p["wuxing"],
             "dizhi": p["dizhi"], "direction": p["direction"]})

    ms = data.get("magic_square", {})
    if ms:
        add("E:MAGIC:001", "palace", src_assets, lic,
            "洛书九宫 = 三阶幻方（魔数恒为 15）",
            "九宫数字阵 4 9 2 / 3 5 7 / 8 1 6，行和、列和、对角和均为 15。"
            "九宫飞泊数序：1坎 2坤 3震 4巽 5中 6乾 7兑 8艮 9离。"
            "中五宫无独立方位，寄于坤二宫。",
            {"numbers": ms.get("numbers"), "constant": ms.get("constant")})

    # ---- 4 九星（详解 + 速查表合并）----
    quick_star = {q.get("星名", ""): q for q in (data.get("quick_tables", {}).get("star") or [])}
    for i, s in enumerate(data.get("stars", []), 1):
        nm = s["name"].replace("星", "")
        q = quick_star.get(nm, {})
        body = s["body"]
        if q:
            body += (f"\n速查：{nm}星，吉凶 {q.get('吉凶','')}，五行 {q.get('五行','')}，"
                     f"主事 {q.get('主事','')}。")
        add(f"E:STAR:{i:02d}", "star", src_assets, lic,
            f"九星 · {s['name']}", body,
            {"name": nm, "full": s["name"], "jixiong": q.get("吉凶", ""),
             "wuxing": q.get("五行", ""), "zhushi": q.get("主事", "")})

    # ---- 5 八门（详解 + 速查表合并）----
    quick_gate = {q.get("门名", ""): q for q in (data.get("quick_tables", {}).get("gate") or [])}
    for i, g in enumerate(data.get("gates", []), 1):
        q = quick_gate.get(g["name"], {})
        body = g["body"]
        if q:
            body += (f"\n速查：{g['name']}，吉凶 {q.get('吉凶','')}，五行 {q.get('五行','')}，"
                     f"主事 {q.get('主事','')}。")
        add(f"E:GATE:{i:02d}", "gate", src_assets, lic,
            f"八门 · {g['name']}", body,
            {"name": g["name"], "jixiong": q.get("吉凶", ""),
             "wuxing": q.get("五行", ""), "zhushi": q.get("主事", "")})

    # ---- 6 八神（详解 + 速查表合并，兼容 螣蛇/腾蛇 两种写法）----
    quick_spirit = {}
    for q in (data.get("quick_tables", {}).get("spirit") or []):
        quick_spirit[q.get("神名", "").replace("腾", "螣")] = q
    for i, s in enumerate(data.get("spirits", []), 1):
        q = quick_spirit.get(s["name"], {})
        body = s["body"]
        if q:
            body += (f"\n速查：{s['name']}，吉凶 {q.get('吉凶','')}，"
                     f"主事 {q.get('主事','')}。")
        add(f"E:SPIRIT:{i:02d}", "spirit", src_assets, lic,
            f"八神 · {s['name']}", body,
            {"name": s["name"], "jixiong": q.get("吉凶", ""),
             "zhushi": q.get("主事", "")})

    # ---- 7 奇仪格局 81 格（一条一格，检索粒度最细）----
    for g in data.get("geju", []):
        add(f"E:GEJU:{g['key']}", "geju", src_assets, lic,
            f"奇仪格局 · {g['key']}（天盘{g['tianpan']}加地盘{g['dipan']}）→ {g['name']}",
            f"{g['tianpan']}加{g['dipan']}，名为「{g['name']}」。{g['body']}",
            {"key": g["key"], "name": g["name"], "tianpan": g["tianpan"],
             "dipan": g["dipan"]})

    # ---- 8 特殊格局（涉及值使/三奇得使，不在 81 格内）----
    for i, g in enumerate(data.get("geju_special", []), 1):
        nm = g.get("格局名", "")
        if not nm:
            continue
        body = "；".join(f"{k}：{v}" for k, v in g.items())
        add(f"E:GEJU:S{i:02d}", "geju_special", src_basics, lic2,
            f"特殊格局 · {nm}", body, {"name": nm, "row": g})

    # ---- 9 用神速查 ----
    for i, y in enumerate(data.get("quick_tables", {}).get("yongshen", []), 1):
        q = y.get("所问事项", "")
        if not q:
            continue
        body = "；".join(f"{k}：{v}" for k, v in y.items())
        add(f"E:YONGSHEN:{i:02d}", "yongshen", src_basics, lic2,
            f"用神速查 · {q}", body, {"ask": q, "row": y})

    # ---- 10 断卦要点 ----
    for i, d in enumerate(data.get("duangua", []), 1):
        add(f"E:DUANGUA:{i:02d}", "duangua", src_basics, lic2,
            f"断卦要点 · 第{i}步", d, {"order": i})

    # ---- 11 十二长生（按天干，一干一 chunk）----
    zs = data.get("zhangsheng_table", {})
    for i, gan in enumerate("甲乙丙丁戊己庚辛壬癸", 1):
        row = zs.get(gan, {})
        if not row:
            continue
        body = "、".join(f"{z}{row[z]}" for z in "子丑寅卯辰巳午未申酉戌亥" if z in row)
        add(f"E:ZHANGSHENG:{gan}", "zhangsheng", src_assets, lic,
            f"十二长生 · {gan}干", f"{gan}干长生运程：{body}。",
            {"gan": gan, "table": row})

    # ---- 12 生克表 ----
    sk = data.get("shengke", {})
    if sk.get("bamen"):
        body = "\n".join(
            f"{w}季：" + "、".join(f"{m}={v}" for m, v in r.items())
            for w, r in sk["bamen"].items())
        add("E:SHENGKE:GATE", "shengke", src_assets, lic,
            "八门生克表（五行季令 × 八门 → 旺相休囚死）", body, {"type": "bamen"})
    if sk.get("jiuxing"):
        body = "\n".join(
            f"{w}行：" + "、".join(f"{m}={v}" for m, v in r.items())
            for w, r in sk["jiuxing"].items())
        add("E:SHENGKE:STAR", "shengke", src_assets, lic,
            "九星生克表（宫位五行 × 九星 → 废旺囚休相）", body, {"type": "jiuxing"})

    # ---- 13 排盘算法 10 步 ----
    algo = data.get("algorithm", [])
    if algo:
        body = "\n".join(f"第{a['step']}步 {a['name']}：{a['text']}" for a in algo)
        add("E:ALGO:001", "algorithm", src_assets, lic,
            "奇门遁甲排盘算法（十步，已按源码复现）", body,
            {"steps": len(algo), "verified": "2021-03-04 阳遁9局 / 2019-11-13 阴遁9局 两例实拍校验通过"})

    # ---- 14 状态空间 ----
    ss = data.get("state_space", {})
    if ss:
        body = "\n".join(f"{k}：{v}" for k, v in ss.items())
        add("E:STATE:001", "state_space", src_assets, lic,
            "奇门遁甲状态空间与压缩链", body, ss)

    # ---- 15 节气天文引擎 ----
    je = data.get("jieqi_engine", {})
    if je:
        body = "\n".join(f"{k}：{v}" for k, v in je.items() if k != "jieqi_24")
        body += "\n二十四节气：" + "、".join(je.get("jieqi_24", []))
        add("E:JIEQI:001", "jieqi_engine", src_assets, lic,
            "节气天文计算引擎（VSOP87 + ELP-2000 + 岁差章动光行差）", body, je)

    return chunks


def build_F(data):
    """星座：12 星座一条一义 + 四象/模式总览 + 用法。

    日期区间来自 lunar-python 天文计算验证（`Solar.getXingZuo()` 逐日扫描），
    性格描述为传统占星学通说，两者在 JSON 里分开存放，引用时不混淆。
    """
    chunks = []
    up = data.get("upstream", {})
    src = "lunar-python(6tail) + 传统占星学通说"
    lic = "lunar-python MIT；性格描述为公共领域占星学知识整理"

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "F", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    # 能力清单
    add("F:CAP:001", "capability", "星座知识模块能力清单",
        "覆盖：12 星座完整画像（日期区间/四象/模式/守护星/宫主星/优缺点/爱情/事业/配对/身体对应）"
        "+ 四象总览 4 条 + 三种模式总览 3 条。"
        "日期区间由程序逐日天文计算验证，非手写。",
        {"signs": len(data.get("constellations", []))})

    # 12 星座
    for c in data.get("constellations", []):
        body = "\n".join(x for x in [
            f"星座：{c['name']}（{c['en']}）",
            f"日期区间：{c['date_range']}",
            f"分类：{c['element']} · {c['mode']}型 · {c['polar']}性 · 守护星 {'、'.join(c['rulers'])} · 对应 {c['house']}",
            f"关键词：{c['keywords']}",
            f"优点：{c['strengths']}",
            f"缺点：{c['weaknesses']}",
            f"爱情：{c['love']}",
            f"事业：{c['career']}",
            f"最佳配对：{c['best']}；需要经营：{c['challenge']}",
            f"身体对应：{c['body']}",
            f"相处建议：{c['advice']}",
        ] if x)
        add(f"F:SIGN:{c['name']}", "sign", f"星座 · {c['name']}（{c['date_range']}）",
            body, {"name": c["name"], "en": c["en"], "element": c["element"],
                   "mode": c["mode"], "rulers": c["rulers"],
                   "date_range": c["date_range"], "days": c.get("days"),
                   "verified": c.get("date_range_verified")})

    # 四象 / 模式总览
    for i, e in enumerate(data.get("elements", []), 1):
        add(f"F:ELEMENT:{i}", "element", f"四象 · {e['name']}",
            f"{e['name']}：{e['trait']}\n相处建议：{e['advice']}",
            {"name": e["name"], "type": "element"})
    for i, m in enumerate(data.get("modes", []), 1):
        add(f"F:MODE:{i}", "mode", f"模式 · {m['name']}",
            f"{m['name']}：{m['trait']}\n相处建议：{m['advice']}",
            {"name": m["name"], "type": "mode"})

    # 用法与边界
    u = data.get("usage", {})
    if u:
        add("F:USAGE:001", "usage", "星座模块的用法与边界",
            f"用法：{u.get('note','')}\n{u.get('how_to_read_daily','')}",
            u)
    return chunks


def _hours_line(d):
    """把十二时辰压成两行（吉时 / 凶时），便于「几点做」直接读到答案。

    一天一个 chunk，时辰信息不单独成 chunk——那样会凭空多出 1095×13 条，
    而「今天几点搬家好」这种问题本身就是先锁定当天再看时辰，
    放进同一条里既省空间又能让 LLM 一次拿到完整上下文。
    """
    hours = d.get("hours") or []
    if not hours:
        return "【时辰】（无）"
    j, x = [], []
    for h in hours:
        seg = (f"{h['ganzhi']}({h['time']}){h['tianshen']}"
               f"宜{'、'.join(h.get('yi') or []) or '—'}"
               f"忌{'、'.join(h.get('ji') or []) or '—'}")
        (j if h.get("luck") == "吉" else x).append(seg)
    out = [f"【吉时】{'；'.join(j) or '无'}"]
    if x:
        out.append(f"【凶时】{'；'.join(x)}")
    return "\n".join(out)


def build_G(data):
    """日历每日走势：一年 365 天，一天一个 chunk（黄历宜忌/冲煞/方位/宿/值日/彭祖）。

    全部字段由 lunar-python 逐日实算，可复现、可校验。
    一天一 chunk 是为了「今天适合做什么」这类问法能精确命中单日。
    """
    chunks = []
    up = data.get("upstream", {})
    src = up.get("repo", "lunar-python")
    lic = up.get("license", "MIT")
    years = data.get("years")
    if not years:                       # 兼容旧语料的单年写法
        years = [data.get("year")]
    yspan = str(years[0]) if len(years) == 1 else f"{years[0]}-{years[-1]}"
    year = years[0]

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "G", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    add("G:CAP:001", "capability", f"日历每日走势能力清单（{yspan} 年）",
        f"覆盖 {len(data.get('days', []))} 天，每日含：星期、星座、农历、干支、纳音、生肖、"
        "宜、忌、冲煞、财神/喜神/福神/阳贵/阴贵方位、太岁、胎神、吉神、凶煞、天神吉凶、"
        "值日、二十八宿及宿运、彭祖百忌、禄、节气、节日。全部由 lunar-python 实算。",
        {"years": years, "span": yspan, "days": len(data.get("days", [])),
         "fields": "星期/星座/农历/干支/纳音/宜/忌/冲煞/方位/吉神/凶煞/天神/值日/宿/彭祖/节气/节日"})

    for d in data.get("days", []):
        yi = "、".join(d.get("yi") or []) or "（无）"
        ji = "、".join(d.get("ji") or []) or "（无）"
        # 日期键：把 2026-10-20 规范成 20261020 单独成行。
        # unicode61 会把「2026-10-20」拆成 2026/10/20 三个 token，
        # 导致查任一天都命中全部 365 天（实测查 2026-10-20 返回 2026-12-25）。
        # 加一个无分隔符日期键后，查询端也用同一格式即可精确命中。
        date_key = d["date"].replace("-", "")
        lines = [
            f"日期键：{date_key}",
            f"{d['date']} {d['week']} · {d['xingzuo']}座",
            f"农历 {d['lunar']} · {d['ganzhi']} · 纳音 {d['nayin']} · 生肖 {d['shengxiao']}",
            f"【宜】{yi}",
            f"【忌】{ji}",
            f"【冲煞】冲 {d['chong']} · 煞 {d['sha']}",
            f"【方位】财神 {d['cai']} · 喜神 {d['xi']} · 福神 {d['fu']} · "
            f"阳贵 {d['yanggui']} · 阴贵 {d['yingui']}",
            f"【太岁】{d['taishen']}　【胎神】{d['taishen_pos']}",
            f"【吉神】{'、'.join(d.get('jishen') or []) or '无'}",
            f"【凶煞】{'、'.join(d.get('xiongsha') or []) or '无'}",
            f"【天神】{d['tianshen']}（{d['tianshen_luck']}）　【值日】{d['zhixing']}",
            f"【二十八宿】{d['xiu']}宿（{d['xiu_luck']}）",
            f"【彭祖百忌】{'；'.join(d.get('pengzu') or [])}",
            f"【禄】{d.get('lu','')}",
            # 十二时辰：择日的最后一步落在「几点做」，没有这段答不了
            # 「今天几点搬家好」。吉凶各列一行，每行带上该辰宜忌，
            # 让 LLM 能直接挑出「既当日宜、又吉时宜」的时段。
            _hours_line(d),
            f"【日九星】{d.get('nine_star','')}　【物候】{d.get('wuhou','')}"
            f"　【月相】{d.get('yuexiang','')}",
        ]
        if d.get("jieqi"):
            lines.append(f"【节气】{d['jieqi']}")
        fest = d.get("festivals") or []
        if fest:
            lines.append(f"【节日】{'、'.join(fest)}")
        body = "\n".join(lines)
        # 标题带宜忌关键词，便于「今天适合搬家吗」直接命中；
        # 日期键同时进标题（FTS 权重 10）和正文（权重 1），
        # 否则查询里的内容词会把正确日期挤下去（实测查 2026-10-28 返回 2026-11-03）。
        add(f"G:DAY:{d['date']}", "day",
            f"日历 {d['date']}（{date_key}）{d['week']} · 宜{yi[:14]} · 忌{ji[:14]}",
            body, {"date": d["date"], "week": d["week"], "xingzuo": d["xingzuo"],
                   "ganzhi": d["ganzhi"], "nayin": d["nayin"],
                   "yi": d.get("yi"), "ji": d.get("ji"),
                   "chong": d["chong"], "sha": d["sha"],
                   "cai": d["cai"], "xi": d["xi"], "fu": d["fu"],
                   "tianshen": d["tianshen"], "tianshen_luck": d["tianshen_luck"],
                   "zhixing": d["zhixing"], "xiu": d["xiu"], "xiu_luck": d["xiu_luck"],
                   "jieqi": d.get("jieqi"), "festivals": fest,
                   "year": int(d["date"][:4]),
                   # 吉时地支列表：上层可直接取用，不必再解析正文
                   "ji_shi": [h["ganzhi"][-1] for h in (d.get("hours") or [])
                              if h.get("luck") == "吉"],
                   "nine_star": d.get("nine_star"), "wuhou": d.get("wuhou")})

    # 黄历概念
    for i, c in enumerate(data.get("concepts", []), 1):
        add(f"G:CONCEPT:{i:02d}", "concept", f"黄历概念 · {c['name']}",
            f"{c['name']}：{c['text']}", {"name": c["name"]})

    # 用法与边界
    u = data.get("usage", {})
    if u:
        # priority 必须进正文：当日忌 vs 吉时宜 打架时怎么裁决，
        # LLM 不知道这条就会读出相反的建议（参见 README 4.3）。
        add("G:USAGE:001", "usage", "日历模块的用法与边界",
            f"用法：{u.get('how_to_use','')}\n"
            f"优先级：{u.get('priority','')}\n"
            f"边界：{u.get('boundary','')}", u)
    return chunks


def build_H(data):
    """易经（周易）：64 卦经传 + 十翼（繫辭/說卦/序卦/雜卦）+ 八卦速查。

    粒度：一卦一个 chunk（卦辞/爻辞/彖/象/文言合在一起，占断时要连读）；
    繫辭等通论按段切；八卦一条一义。
    数据来自维基文库（公共领域原文），归一化见 tools/norm_classics.py。
    """
    chunks = []
    src = data.get("upstream", {}).get("repo", "zh.wikisource.org/周易")
    lic = data.get("license", "原文公共领域；录入自中文维基文库")

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "H", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    add("H:CAP:001", "capability", "易经知识模块能力清单",
        "覆盖：64 卦完整经传（卦辞 / 爻辞 / 彖传 / 大象小象 / 乾坤文言）+ "
        "繫辭上下 / 說卦 / 序卦 / 雜卦 + 八卦基础速查。"
        "占断用法：卦辞断大势，动爻爻辞断具体处境，大象传给行事方向。",
        {"hexagrams": len(data.get("hexagrams", [])),
         "wings": len(data.get("wings", []))})

    for g in data.get("trigrams", []):
        add(f"H:TRIGRAM:{g['name']}", "trigram", f"八卦 · {g['name']}（{g['symbol']}）",
            f"八卦{g['name']}卦{g['symbol']}：象{g['nature']}，卦德为{g['de']}。"
            f"人伦属{g['family']}，身体对应{g['body']}，取象为{g['animal']}。",
            {"name": g["name"], "nature": g["nature"], "de": g["de"]})

    for h in data.get("hexagrams", []):
        lines = [f"易经第{h['no']}卦 {h['name']}" + (f"（{h['structure']}）" if h.get("structure") else "")]
        if h.get("guaci"):
            lines.append(f"【卦辞】{h['name']}：{h['guaci']}")
        if h.get("yaoci"):
            lines.append("【爻辞】" + " ".join(h["yaoci"]))
        if h.get("tuan"):
            lines.append(f"【彖曰】{h['tuan']}")
        if h.get("daxiang"):
            lines.append(f"【大象】{h['daxiang']}")
        if h.get("xiaoxiang"):
            lines.append("【小象】" + " ".join(h["xiaoxiang"]))
        if h.get("wenyan"):
            lines.append(f"【文言】{h['wenyan']}")
        add(f"H:GUA:{h['no']:02d}", "hexagram",
            f"易经 第{h['no']}卦 {h['name']}" + (f"（{h['structure']}）" if h.get("structure") else ""),
            "\n".join(lines),
            {"no": h["no"], "name": h["name"], "structure": h.get("structure", "")})

    for w in data.get("wings", []):
        part = f"（第{w['part']}段）" if w.get("part", 1) > 1 else ""
        add(f"H:WING:{w['name']}:{w.get('part', 1)}", "wing",
            f"易经·{w['name']}{part}", w["body"], {"wing": w["name"], "part": w.get("part", 1)})

    u = data.get("usage", {})
    if u:
        add("H:USAGE:001", "usage", "易经模块的用法与边界",
            f"用法：{u.get('how_to_use','')}\n边界：{u.get('boundary','')}", u)
    return chunks


def build_I(data):
    """道德经：王弼本 81 章正文，一章一个 chunk。"""
    chunks = []
    src = data.get("upstream", {}).get("repo", "zh.wikisource.org/道德經 (王弼本)")
    lic = data.get("license", "原文公共领域；据王弼本录入")

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "I", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    n_up = sum(1 for c in data.get("chapters", []) if c.get("pian") == "上篇")
    add("I:CAP:001", "capability", "道德经知识模块能力清单",
        f"覆盖：王弼本 81 章正文（上篇 {n_up} 章多言道体，下篇 {81 - n_up} 章多言德治处世），"
        "正文不含王弼注。引用格式「道德经·第N章」。",
        {"chapters": len(data.get("chapters", []))})

    for c in data.get("chapters", []):
        add(f"I:CH:{c['no']:02d}", "chapter",
            f"道德经 第{c['no']}章（{c.get('pian', '')}）",
            f"道德经·第{c['no']}章\n{c['text']}",
            {"no": c["no"], "pian": c.get("pian", "")})

    u = data.get("usage", {})
    if u:
        add("I:USAGE:001", "usage", "道德经模块的用法与边界",
            f"用法：{u.get('how_to_use','')}\n边界：{u.get('boundary','')}", u)
    return chunks


def build_J(data):
    """孙子兵法：13 篇，一篇一个 chunk。"""
    chunks = []
    src = data.get("upstream", {}).get("repo", "zh.wikisource.org/孫子兵法")
    lic = data.get("license", "原文公共领域")

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "J", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    names = "、".join(c.get("name", "") for c in data.get("chapters", []))
    add("J:CAP:001", "capability", "孙子兵法知识模块能力清单",
        f"覆盖：十三篇全文（{names}）。用于竞争、博弈、策略类比；引用格式「孙子兵法·N·篇名」。",
        {"chapters": len(data.get("chapters", []))})

    cn = "一二三四五六七八九十"
    for c in data.get("chapters", []):
        no = c["no"]
        no_cn = cn[no - 1] if no <= 10 else ("十" + cn[no - 11] if no < 20 else str(no))
        add(f"J:CH:{no:02d}", "chapter",
            f"孙子兵法·{no_cn}·{c.get('name','')}",
            f"孙子兵法第{no}篇 {c.get('name','')}\n{c['text']}",
            {"no": no, "name": c.get("name", "")})

    u = data.get("usage", {})
    if u:
        add("J:USAGE:001", "usage", "孙子兵法模块的用法与边界",
            f"用法：{u.get('how_to_use','')}\n边界：{u.get('boundary','')}", u)
    return chunks


def build_K(data):
    """战国策：33 卷按篇切分（士礼居本约 497 篇）+ 30 篇精读（GitHub jingdian，含导读）。

    一篇一 chunk；超长篇按句切段。精读篇原文与导读分开标注。
    """
    chunks = []
    src = data.get("upstream", {}).get("repo", "zh.wikisource.org/戰國策 + jingdian")
    lic = data.get("license", "原文公共领域（西汉刘向编）；精读导读仅本地研究用")

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "K", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    guos = "、".join(v["vol"] for v in data.get("vols", []))
    add("K:CAP:001", "capability", "战国策知识模块能力清单",
        f"覆盖：33 卷 {data.get('n_pieces')} 篇原文（{guos}）"
        f"+ 精读 {len(data.get('selected', []))} 篇（含导读）。"
        "策士说辞与谋略实录，用于策略与说服类比。引用格式「战国策·卷名·篇名」。",
        {"vols": len(data.get("vols", [])), "pieces": data.get("n_pieces", 0),
         "selected": len(data.get("selected", []))})

    for v in data.get("vols", []):
        for i, p in enumerate(v.get("pieces", []), 1):
            title = p.get("title") or f"第{i}篇"
            text = p["text"]
            for j, seg in enumerate(_split_para(text, 1400), 1):
                tag = f"（第{j}段）" if j > 1 else ""
                add(f"K:PIAN:{v['vol']}:{i:02d}:{j}", "piece",
                    f"战国策·{v['vol']}·{title}{tag}", seg,
                    {"vol": v["vol"], "title": title, "part": j})

    for s in data.get("selected", []):
        body = f"战国策·{s.get('guo','')}" + (f"（{s['juan']}）" if s.get("juan") else "") + \
               f"\n【原文】{''.join(s.get('paras', []))}"
        if s.get("daodu"):
            body += f"\n【导读】{s['daodu']}"
        add(f"K:SEL:{s.get('guo','')}:{s.get('title','')[:12]}", "selected",
            f"战国策精读·{s.get('guo','')}·{s.get('title','')}", body,
            {"guo": s.get("guo", ""), "juan": s.get("juan", ""), "title": s.get("title", "")})

    u = data.get("usage", {})
    if u:
        add("K:USAGE:001", "usage", "战国策模块的用法与边界",
            f"用法：{u.get('how_to_use','')}\n边界：{u.get('boundary','')}", u)
    return chunks


def _split_para(text, limit=1400):
    """长文按句末标点切段聚合，每段 ≤ limit 字。"""
    import re as _re
    segs = [s for s in _re.split(r"(?<=[。！？；\n])", text) if s.strip()]
    out, cur, n = [], "", 0
    for s in segs:
        if n + len(s) > limit and cur:
            out.append(cur.strip())
            cur, n = "", 0
        cur += s
        n += len(s)
    if cur.strip():
        out.append(cur.strip())
    return out


def build_L(data):
    """齐民要术（北魏·贾思勰）：10 卷 92 篇 + 卷首序/杂说。

    数据源 datasets/qimin-yaoshu/qimin-yaoshu.txt（殆知阁 daizhigev20 纯文本），
    以「●卷X」分卷、「●篇名」分篇。单篇可能数千字，按句末标点切到 ≤900 字，
    保证检索命中后引用的是具体段落，而不是整篇塞进上下文。
    原文为北魏农法，只作引证材料，不得当作现代农技规范或产量承诺。
    """
    chunks = []
    src = "齐民要术（北魏·贾思勰，殆知阁古代文献 daizhigev20 录入）"
    lic = "原文公共领域；录入自殆知阁 daizhigev20"

    def add(cid, kind, title, body, meta):
        chunks.append({"chunk_id": cid, "module": "L", "kind": kind, "source": src,
                       "license": lic, "title": title, "body": body, "meta": meta})

    if not os.path.exists(QIMIN_TXT):
        add("L:CAP:001", "capability", "齐民要术知识模块能力清单",
            "数据文件缺失：datasets/qimin-yaoshu/qimin-yaoshu.txt", {"missing": True})
        return chunks

    with open(QIMIN_TXT, "r", encoding="utf-8-sig") as f:
        lines = [ln.strip() for ln in f.read().splitlines()]

    # 解析成 [{volume, title, lines}]：卷名在遇到「●卷X」时切换，序/杂说归卷首
    pieces, vol, cur = [], "卷首", None
    for ln in lines:
        if not ln or ln.startswith("齐民要术"):
            continue
        if ln.startswith("●"):
            t = ln[1:].strip()
            if re.fullmatch(r"卷[一二三四五六七八九十]+", t):
                # 换卷前必须收尾上一卷末篇，否则每卷会丢一篇（实测少 10 篇）
                if cur:
                    pieces.append(cur)
                vol = t
                cur = None
            else:
                if cur:
                    pieces.append(cur)
                cur = {"volume": vol, "title": t, "lines": []}
        elif cur is not None:
            cur["lines"].append(ln)
    if cur:
        pieces.append(cur)

    n_piece = 0
    for idx, p in enumerate(pieces, 1):
        body = "\n".join(p["lines"]).strip()
        if not body:
            continue
        is_pre = p["title"] in ("序", "杂说")
        if not is_pre:
            n_piece += 1
        head = (f"齐民要术·{p['volume']}·{p['title']}" if p["volume"] != "卷首"
                else f"齐民要术·{p['title']}")
        parts = _split_para(body, 900)
        for j, seg in enumerate(parts, 1):
            # 序与杂说都属卷首，用各自篇序号区分，避免 PRE:01 撞车
            cid = "L:%s:%02d" % (f"PRE{idx:02d}" if is_pre else f"P{n_piece:03d}", j)
            title = head + (f"（{j}/{len(parts)}）" if len(parts) > 1 else "")
            add(cid, "preface" if is_pre else "piece", title, seg,
                {"volume": p["volume"], "title": p["title"],
                 "piece_no": 0 if is_pre else n_piece, "part": j})

    add("L:CAP:001", "capability", "齐民要术知识模块能力清单",
        f"覆盖：北魏贾思勰《齐民要术》全本 10 卷 {n_piece} 篇（含卷首序、杂说），"
        "内容为北方旱作农法：耕田、收种、谷物豆麻、蔬果、林木嫁接、蚕桑、"
        "畜牧、酿造（酒/醋/酱/豉）、食品加工与储藏。引用格式「齐民要术·卷X·篇名」。",
        {"volumes": 10, "pieces": n_piece})

    add("L:USAGE:001", "usage", "齐民要术模块的用法与边界",
        "用法：回答种植/养殖/酿造/储藏类问题时，先引原文再解释，标明卷与篇名。\n"
        "边界：原书是北魏时期北方旱作经验，作物品种、工具与气候已变，"
        "只能作为传统农法参照，不得直接当作现代种植规范、产量或收益承诺。",
        {"era": "北魏", "region": "北方旱作"})
    return chunks


# ---------------------------------------------------------------- 建库

SCHEMA = """
DROP TABLE IF EXISTS chunks;
DROP TABLE IF EXISTS chunks_fts;
DROP TABLE IF EXISTS build_meta;

CREATE TABLE chunks (
    id        INTEGER PRIMARY KEY,
    chunk_id  TEXT UNIQUE,
    module    TEXT,
    kind      TEXT,
    source    TEXT,
    license   TEXT,
    title     TEXT,
    body      TEXT,
    meta      TEXT,
    nchars    INTEGER
);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
    chunk_id UNINDEXED,
    title_bigram,
    body_bigram,
    tokenize = 'unicode61'
);

CREATE TABLE build_meta (
    k TEXT PRIMARY KEY,
    v TEXT
);
"""


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    log = []

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    con = sqlite3.connect(DB_PATH)
    log.append(f"SQLite 版本: {sqlite3.sqlite_version}")

    loaders = [
        ("A", "A_lifeguide.json", build_A, "人生哲学 / 高性价比人生指南"),
        ("B", "B_sbti.json", build_B, "SBTI 赛博人格测试"),
        ("C", "C_bazi.json", build_C, "八字命理常量表"),
        ("D", "D_wuxing_gua.json", build_D, "五行卦象（倪海厦天纪体系）"),
        ("E", "E_qimen.json", build_E, "奇门遁甲（奇仪格局 / 九星八门八神 / 排盘算法）"),
        ("F", "F_xingzuo.json", build_F, "星座（12 星座画像 / 四象 / 模式）"),
        ("G", "G_calendar.json", build_G, "日历每日走势（黄历宜忌 / 冲煞 / 吉方 / 二十八宿）"),
        ("H", "H_yijing.json", build_H, "易经（64 卦经传 / 十翼 / 八卦速查）"),
        ("I", "I_daodejing.json", build_I, "道德经（王弼本 81 章）"),
        ("J", "J_sunzi.json", build_J, "孙子兵法（十三篇）"),
        ("K", "K_zhanguoce.json", build_K, "战国策（33 卷全文 + 精读篇）"),
        ("L", None, build_L, "齐民要术（10 卷 92 篇 + 序/杂说）"),
    ]

    all_chunks = []
    for mod, fn, builder, desc in loaders:
        if fn is None:
            cs = builder({})
        else:
            p = os.path.join(NORM, fn)
            if not os.path.exists(p):
                log.append(f"!! 缺少 {fn}")
                continue
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            cs = builder(data)
        all_chunks.extend(cs)
        by_kind = {}
        for c in cs:
            by_kind[c["kind"]] = by_kind.get(c["kind"], 0) + 1
        log.append(f"模块 {mod} {desc}: {len(cs)} chunks  {by_kind}")

    # 去重保险：任何来源的 chunk_id 撞车都在这里兜住，避免整库构建失败
    seen, dup_log = {}, []
    for c in all_chunks:
        cid = c["chunk_id"]
        if cid in seen:
            seen[cid] += 1
            new_cid = f"{cid}#{seen[cid]}"
            dup_log.append(f"{cid} -> {new_cid}")
            c["chunk_id"] = new_cid
        else:
            seen[cid] = 0
    if dup_log:
        log.append(f"!! chunk_id 去重 {len(dup_log)} 处：")
        log.extend(f"   {d}" for d in dup_log[:10])
        if len(dup_log) > 10:
            log.append(f"   ... 共 {len(dup_log)} 处")

    con.executescript(SCHEMA)

    rows = []
    fts_rows = []
    for c in all_chunks:
        cid = c["chunk_id"]
        title = clean(c["title"])
        body = clean(c["body"])
        if not body:
            continue
        rows.append((cid, c["module"], c["kind"], c["source"], c["license"],
                     title, body, json.dumps(c["meta"], ensure_ascii=False), len(body)))
        fts_rows.append((cid, bigram(title), bigram(body)))

    con.executemany(
        "INSERT INTO chunks (chunk_id, module, kind, source, license, title, body, meta, nchars)"
        " VALUES (?,?,?,?,?,?,?,?,?)", rows)
    con.executemany(
        "INSERT INTO chunks_fts (chunk_id, title_bigram, body_bigram) VALUES (?,?,?)", fts_rows)
    con.executemany("INSERT INTO build_meta (k,v) VALUES (?,?)", [
        ("built_at", __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ("chunks", str(len(rows))),
        ("tokenizer", "bigram + unicode61"),
        ("db_path", DB_PATH),
    ])
    con.commit()

    # 体积
    size_kb = os.path.getsize(DB_PATH) / 1024
    log.append("")
    log.append(f"写入 {len(rows)} 个 chunk -> {DB_PATH}  ({size_kb:.1f} KB)")
    log.append("")
    log.append("=== 各模块 chunk 分布 ===")
    for r in con.execute("SELECT module, kind, COUNT(*), SUM(nchars) FROM chunks GROUP BY module, kind ORDER BY module, kind"):
        log.append(f"  {r[0]} / {r[1]:<18} {r[2]:>4} 条  {r[3] or 0:>7} 字")

    con.close()

    # 向量通道：SCHEMA 重建会 DROP 整库，向量表随之消失，必须同步重算，
    # 否则检索会静默退化成纯关键词（用户看不出差别但召回变差）。
    log.append("")
    try:
        import embed_build
        n = embed_build.rebuild(db_path=DB_PATH, verbose=False)
        log.append(f"向量索引: {n} 条嵌入（bge-small-zh-v1.5 / CLS 池化 / 512 维）")
        log.append(f"索引总大小 {os.path.getsize(DB_PATH)/1024/1024:.1f} MB（含向量）")
    except Exception as e:
        log.append(f"!! 向量索引未生成（关键词通道不受影响）: "
                   f"{type(e).__name__}: {e}")

    # 溯源元数据：清单/构建器/corpus 的哈希与 git commit，方便回答
    # 「这份索引到底对应哪版语料」。只写 build_meta，不影响检索。
    try:
        import rag_meta
        m = rag_meta.write(DB_PATH, ROOT, verbose=False)
        log.append(f"溯源元数据: corpus_sha256={m['corpus_sha256'][:12]}… "
                   f"manifest_sha256={m['source_manifest_sha256'][:12]}… "
                   f"git={m.get('git_commit', 'n/a')[:12]}")
    except Exception as e:
        log.append(f"!! 溯源元数据未写入（不影响检索）: "
                   f"{type(e).__name__}: {e}")

    print("\n".join(log))


if __name__ == "__main__":
    main()
