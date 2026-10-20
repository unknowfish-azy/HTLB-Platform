# -*- coding: utf-8 -*-
"""
HTLB RAG 索引构建器
==================
把 datasets/normalized/*.json 三个模块切成检索单元，写入 SQLite + FTS5（中文 bigram）。

设计要点
--------
1. 零第三方依赖：只用标准库 sqlite3 / json / re。模型下载、向量库选型后面再加，
   关键词通道本来就是混合检索的一半，先建好不浪费。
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
            "license": "各上游开源协议",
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
                    "license": "各上游开源协议",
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
                    "license": "各上游开源协议",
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
    ]

    all_chunks = []
    for mod, fn, builder, desc in loaders:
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
    print("\n".join(log))


if __name__ == "__main__":
    main()
