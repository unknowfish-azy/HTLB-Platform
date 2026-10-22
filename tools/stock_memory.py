#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stock_memory.py — 选股 Agent 的自学习记忆库（阶段一「方案A核心」）。

调研文档（HTLB Agent....txt）方案A落地：不引入任何模型与新依赖，
只用标准库 sqlite3 建「记忆 + 决策 + 回填 + 反思」四层闭环：

    record_run           每轮选股落盘时，把每只 pick 的决策上下文写进
                         decision 表 + decisions.jsonl（永不修剪）；
    backfill_outcomes    T+1/3/5 交易日后用 fetch_kline（复用 stock_server）
                         回填真实收益与超额，打 win/loss/flat 标签；
    write_reflections    按 tag 统计胜率产出反思，幂等重算 tag_weight；
    tag_weights          quant_score 打分时读取权重做保守反哺（封顶 ±2），
                         strategy_version 随权重内容变化，清零即回退。

数据落点：
    datasets/stock_memory/memory.sqlite    记忆库（WAL 模式）
    datasets/stock_agent/decisions.jsonl   决策流水（一行一条，外部训练用）

线程模型：模块级单连接 + RLock 串行写；stock_server 的后台线程
（每小时回填 / 每 7 天反思 / 每轮 run 后补回填）与本模块对接。
"""

import hashlib
import json
import os
import re
import sqlite3
import sys
import threading
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

MEMORY_DIR = os.environ.get(
    "HTLB_STOCK_MEMORY_DIR", os.path.join(_ROOT, "datasets", "stock_memory"))
DB_PATH = os.path.join(MEMORY_DIR, "memory.sqlite")
DECISIONS_JSONL = os.environ.get(
    "HTLB_STOCK_DECISIONS_JSONL",
    os.path.join(_ROOT, "datasets", "stock_agent", "decisions.jsonl"))

BENCH_CODE = "sh000001"   # 上证指数：超额收益基准
BACKFILL_DAYS = 30        # 只回填近 N 个自然日内的决策
LABEL_WIN = "win"         # 5 日超额 > +3%
LABEL_LOSS = "loss"       # 5 日超额 < -1%
LABEL_FLAT = "flat"
LABEL_NA = "na"           # 拉不到行情（退市/长期停牌），排除出统计

# 保守反哺参数（调研文档确认）：低胜率 tag 降权封顶 -2，高胜率加权封顶 +2
REFLECT_MIN_N = 10        # tag 样本量下限（原始笔数）
REFLECT_STRICT_N = 15     # 更强权重要求的样本量
WEIGHT_STRONG = 2
WEIGHT_MILD = 1
# 胜率判定相对整体基线的偏移幅度（P1 改动）：牛市里基线 70% 时，55% 的
# 烂 tag 用绝对阈值反而被加权；只有显著偏离基线才动权重
MARGIN_MILD = 0.10        # 偏离基线 ±10pt → ±1
MARGIN_STRONG = 0.20      # 偏离基线 ±20pt 且 n≥15 → ±2
HALF_LIFE_DAYS = 30       # 概念漂移防护：样本统计权重按 30 天半衰期衰减

# 自动回滚闸门（P3）：带权重版本已标注样本 ≥20 且胜率低于 v1-base
# 同期胜率 10pt 以上 → 清零回退基线，防止加权策略持续劣化无人发现
AUTO_ROLLBACK_MIN_N = 20
AUTO_ROLLBACK_MARGIN = 0.10

# 自适应标签阈值（自学习 2.0）：win/loss 阈值不再写死 ±3%/-1%，而是取
# 近 LABEL_WIN_N=100 笔已标注超额收益的 70%/30% 分位数；样本 <30 笔回退常数。
# 牛市整体超额上移时 win 线自动抬高，熊市自动降低，标签始终「相对市场」。
LABEL_QUANTILE_N = 100    # 参与分位统计的最近已标注笔数
LABEL_MIN_N = 30          # 分位数生效的最低样本量
FALLBACK_WIN_TH = 0.03
FALLBACK_LOSS_TH = -0.01

# LLM 评分自校准：llm_score 与 excess_5d 的 Pearson 相关性 → 排序可靠性因子
# factor = clamp(1 + r, 0.5, 1.5)；r≈0 完全中性（LLM 分不参与排名）
LLM_CALIB_MIN_N = 20

_lock = threading.RLock()
_conn = None
_inited = False
last_note = None          # 最近一次异常摘要，learning_status 里透出，排障用

# 近似 rag_build.bigram：中文 bigram + 英数单词（FTS5 检索预处理）
_CJK = "\u4e00-\u9fff"
_TOKEN_CJK = re.compile("[%s]+" % _CJK)
_TOKEN_ALNUM = re.compile(r"[a-z0-9]+")


def _bigram(text):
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


# ====================================================================== 连接
def _connect():
    global _conn
    if _conn is None:
        os.makedirs(MEMORY_DIR, exist_ok=True)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        _conn = conn
    return _conn


def init_db():
    """建表（幂等）。"""
    global _inited
    with _lock:
        conn = _connect()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memory (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              layer TEXT NOT NULL,          -- short / mid / long / reflection
              code TEXT,                    -- 个股代码；NULL=市场级
              kind TEXT NOT NULL,           -- fact / event / lesson / regime
              text TEXT NOT NULL,
              importance REAL DEFAULT 0.5,
              recency REAL DEFAULT 0,       -- 写入时的 epoch，读时按年龄衰减
              access_cnt INTEGER DEFAULT 0,
              created_at TEXT,
              source_run TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_memory_code ON memory(code, layer);

            CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
              tokens, code, content='', tokenize='unicode61'
            );

            CREATE TABLE IF NOT EXISTS decision (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              run_id TEXT NOT NULL,
              code TEXT NOT NULL,
              name TEXT,
              ts TEXT,                      -- 决策时间 finished_at
              trade_date TEXT,              -- T0 交易日（YYYY-MM-DD，取指标 last_date）
              price REAL,
              index_pct REAL,               -- 决策时上证涨跌幅
              quant_score REAL,
              weight_adj REAL DEFAULT 0,    -- 本轮反哺实际加减分
              tags TEXT,                    -- JSON 数组
              signals TEXT,                 -- JSON 数组
              llm_score REAL,
              llm_verdict TEXT,
              llm_raw TEXT,
              strategy_ver TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_decision_code ON decision(code);
            CREATE INDEX IF NOT EXISTS idx_decision_run ON decision(run_id);

            CREATE TABLE IF NOT EXISTS outcome (
              decision_id INTEGER PRIMARY KEY REFERENCES decision(id),
              code TEXT, trade_date TEXT,
              ret_1d REAL, ret_3d REAL, ret_5d REAL,
              bench_ret_5d REAL, excess_5d REAL, max_dd_5d REAL,
              label TEXT,                   -- win / loss / flat / na
              filled_at TEXT
            );

            CREATE TABLE IF NOT EXISTS reflection (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              ts TEXT, scope TEXT, statement TEXT,
              evidence TEXT,                -- JSON：命中的 decision ids 摘要
              hit INTEGER DEFAULT 0, miss INTEGER DEFAULT 0,
              weight REAL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS tag_weight (
              tag TEXT PRIMARY KEY,
              weight REAL DEFAULT 0,
              updated_at TEXT
            );

            -- prompt 自进化（自学习 2.0）：反思产出的评估指令文本，版本化可回滚
            CREATE TABLE IF NOT EXISTS prompt_evo (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              ver TEXT NOT NULL,            -- 文本哈希前 8 位
              text TEXT NOT NULL,           -- 注入 LLM 的评估指令（≤400 字）
              evidence TEXT,                -- JSON：来源 reflection 摘要
              active INTEGER DEFAULT 1,     -- 只有最新一条为 1
              created_at TEXT
            );
            """)
        _inited = True


def _ensure():
    if not _inited:
        init_db()


def _note(err):
    global last_note
    last_note = str(err)[:200]


# ====================================================================== 记忆
def remember(text, layer="mid", kind="fact", code=None, importance=0.5,
             source_run=None):
    """写一条记忆。layer: short/mid/long/reflection；kind: fact/event/lesson/regime。"""
    _ensure()
    text = (text or "").strip()
    if not text:
        return 0
    with _lock:
        conn = _connect()
        cur = conn.execute(
            "INSERT INTO memory(layer, code, kind, text, importance, recency,"
            " created_at, source_run) VALUES(?,?,?,?,?,?,?,?)",
            (layer, code, kind, text[:500], float(importance), time.time(),
             time.strftime("%Y-%m-%d %H:%M:%S"), source_run))
        # contentless FTS 表的 'delete' 命令要求重放与写入完全一致的原值，
        # 因此 bigram 的输入必须与落库文本同源（同取 text[:500]）
        conn.execute("INSERT INTO memory_fts(rowid, tokens, code) VALUES(?,?,?)",
                     (cur.lastrowid, _bigram(text[:500]), code or ""))
        conn.commit()
        return cur.lastrowid


def retrieve(code=None, k=3, query=None):
    """取与个股相关的记忆/反思文本，供 LLM prompt 注入。

    query 提供时走 memory_fts（FTS5 bigram MATCH）做关键词召回，按 bm25
    排序补在 code 精确结果之后；去重后整体仍封顶 k 条记忆 + 2 条反思。
    """
    _ensure()
    out = []
    with _lock:
        conn = _connect()
        rows = conn.execute(
            "SELECT text FROM memory WHERE code = ? OR code IS NULL "
            "ORDER BY (code = ?) DESC, importance DESC, id DESC LIMIT ?",
            (code, code, max(1, k))).fetchall()
        out.extend(r["text"] for r in rows)
        if query:
            # contentless FTS 表列不可回读，须 join memory 取正文并过滤 code；
            # bigram 词组用 OR 连接做宽松召回，bm25 越小越相关
            toks = [t for t in _bigram(query).split() if t]
            if toks:
                match = " OR ".join(toks)
                try:
                    for r in conn.execute(
                            "SELECT m.text FROM memory_fts f "
                            "JOIN memory m ON m.id = f.rowid "
                            "WHERE memory_fts MATCH ? "
                            "AND (m.code = ? OR m.code IS NULL) "
                            "ORDER BY bm25(memory_fts) LIMIT ?",
                            (match, code, max(1, k) * 2)).fetchall():
                        if r["text"] not in out:
                            out.append(r["text"])
                        if len(out) >= k:
                            break
                except sqlite3.Error as e:  # MATCH 语法异常不阻断主召回
                    _note(e)
        # 最近的降权反思作为教训提示（最多 2 条）
        for r in conn.execute(
                "SELECT statement FROM reflection WHERE weight < 0 "
                "ORDER BY id DESC LIMIT 2").fetchall():
            out.append(r["statement"])
    return out


# ====================================================================== 淘汰
def prune_memory(max_age_days=90, layer="short"):
    """淘汰过期的短期记忆（默认 short 层 >90 天），同步清 FTS 行。

    short 层是每轮 run 的市场级事实流水，价值随时间快速衰减；mid/long/
    reflection 层不动。返回删除条数。
    """
    _ensure()
    cutoff = time.time() - max_age_days * 86400
    with _lock:
        conn = _connect()
        rows = conn.execute(
            "SELECT id, text, code FROM memory WHERE layer = ? AND recency < ?",
            (layer, cutoff)).fetchall()
        if not rows:
            return 0
        # contentless FTS 表不支持 DELETE，须用 'delete' 命令重放原值
        for r in rows:
            conn.execute(
                "INSERT INTO memory_fts(memory_fts, rowid, tokens, code)"
                " VALUES('delete', ?, ?, ?)",
                (r["id"], _bigram(r["text"] or ""), r["code"] or ""))
        conn.executemany("DELETE FROM memory WHERE id = ?",
                         [(r["id"],) for r in rows])
        conn.commit()
    return len(rows)


# ====================================================================== 标签阈值
def _quantile(sorted_vals, q):
    """线性插值分位数（纯标准库）：q ∈ [0,1]，sorted_vals 非空。"""
    if not sorted_vals:
        return None
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = q * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def label_thresholds():
    """当前生效的 (win_th, loss_th, n, source)。

    近 LABEL_QUANTILE_N 笔已标注超额收益 ≥LABEL_MIN_N 笔时，取 70%/30% 分位；
    否则回退常数 (0.03, -0.01)。每次现算（百行级查询，微秒级），无状态。
    """
    _ensure()
    with _lock:
        conn = _connect()
        vals = [r["excess_5d"] for r in conn.execute(
            "SELECT o.excess_5d FROM decision d "
            "JOIN outcome o ON o.decision_id = d.id "
            "WHERE o.label IN ('win','loss','flat') AND o.excess_5d IS NOT NULL "
            "ORDER BY d.id DESC LIMIT ?", (LABEL_QUANTILE_N,)).fetchall()]
    if len(vals) < LABEL_MIN_N:
        return (FALLBACK_WIN_TH, FALLBACK_LOSS_TH, len(vals), "fallback")
    vals.sort()
    return (_quantile(vals, 0.70), _quantile(vals, 0.30), len(vals), "quantile")


def _classify(excess, th):
    """按 (win_th, loss_th) 给超额收益打标签。"""
    win_th, loss_th = th[0], th[1]
    if excess is None:
        return LABEL_FLAT
    if excess > win_th:
        return LABEL_WIN
    if excess < loss_th:
        return LABEL_LOSS
    return LABEL_FLAT


# ====================================================================== 决策留痕
def record_run(result, strategy_ver):
    """选股 Agent 每轮落盘后调用：写 decision 表 + decisions.jsonl + 一条市场级记忆。

    result 即 _agent_run_once 的返回结构（picks/market/finished_at...）。
    幂等：同一 (run_id, code) 不会重复入库。
    """
    _ensure()
    picks = result.get("picks") or []
    if not picks:
        return {"recorded": 0, "skipped": 0}
    run_id = str(result.get("run_id") or time.strftime("%Y%m%d_%H%M%S"))
    ts = result.get("finished_at") or time.strftime("%Y-%m-%d %H:%M:%S")

    # 上证当日涨跌幅（找不到就取第一个指数）
    index_pct = None
    for m in (result.get("market") or []):
        if "上证" in str(m.get("name") or ""):
            index_pct = m.get("change_pct")
            break
    if index_pct is None and result.get("market"):
        index_pct = result["market"][0].get("change_pct")

    recorded = skipped = 0
    dup_codes = set()
    with _lock:
        conn = _connect()
        for p in picks:
            code = p.get("code")
            if not code:
                continue
            trade_date = p.get("last_date") or ts[:10]
            # 幂等键是 (trade_date, code) 而非 (run_id, code)：调度每 30 分钟
            # 一轮，同一天 Top10 高度重叠，若按 run 去重会让同一只票同一天
            # 产生多条 decision，回填后 tag 统计的样本量虚高一个数量级
            dup = conn.execute(
                "SELECT 1 FROM decision WHERE trade_date = ? AND code = ?",
                (trade_date, code)).fetchone()
            if dup:
                skipped += 1
                dup_codes.add(code)
                continue
            llm = p.get("llm") or {}
            conn.execute(
                "INSERT INTO decision(run_id, code, name, ts, trade_date, price,"
                " index_pct, quant_score, weight_adj, tags, signals, llm_score,"
                " llm_verdict, llm_raw, strategy_ver) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (run_id, code, p.get("name"), ts, trade_date,
                 p.get("price"), index_pct,
                 p.get("quant_score"), p.get("weight_adj") or 0,
                 json.dumps(p.get("tags") or [], ensure_ascii=False),
                 json.dumps(p.get("signals") or [], ensure_ascii=False),
                 llm.get("score"), llm.get("conclusion"),
                 p.get("llm_error") or llm.get("report"), strategy_ver))
            recorded += 1
        conn.commit()

        # decisions.jsonl：一行一条，外部训练数据集用（不回读、不修剪）
        try:
            os.makedirs(os.path.dirname(DECISIONS_JSONL), exist_ok=True)
            with open(DECISIONS_JSONL, "a", encoding="utf-8") as f:
                for p in picks:
                    if not p.get("code") or p.get("code") in dup_codes:
                        continue
                    llm = p.get("llm") or {}
                    f.write(json.dumps({
                        "run_id": run_id, "ts": ts,
                        "trigger": result.get("trigger"),
                        "code": p.get("code"), "name": p.get("name"),
                        "price": p.get("price"),
                        "trade_date": p.get("last_date") or ts[:10],
                        "index_pct": index_pct,
                        "quant_score": p.get("quant_score"),
                        "weight_adj": p.get("weight_adj") or 0,
                        "tags": p.get("tags") or [],
                        "signals": p.get("signals") or [],
                        "llm_score": llm.get("score"),
                        "llm_verdict": llm.get("conclusion"),
                        "strategy_ver": strategy_ver,
                    }, ensure_ascii=False) + "\n")
        except OSError as e:
            _note(e)

        # 一条市场级事实（short 层，供 retrieve 注入与 regime 统计）
        dup_fact = conn.execute(
            "SELECT 1 FROM memory WHERE source_run = ? LIMIT 1", (run_id,)).fetchone()
        if not dup_fact:
            top3 = "、".join(str(p.get("name") or "?") for p in picks[:3])
            ip = ("上证 %+.2f%%" % index_pct) if isinstance(index_pct, (int, float)) else "上证未知"
            remember("%s 触发 %s：初筛 %s 只 → Top3 %s；%s"
                     % (run_id, result.get("trigger") or "manual",
                        result.get("screened") or len(picks), top3, ip),
                     layer="short", kind="event", source_run=run_id)
    return {"recorded": recorded, "skipped": skipped}


# ====================================================================== 收益回填
def _t_plus(rows, t0_date, n):
    """在日 K 序列里定位 T0（date==t0，否则取其前最近一天），返回 T+n 的行。

    找不到 T0 或未来不足 n 根 → None（停牌/未成熟，等下轮）。
    """
    idx = None
    for i, r in enumerate(rows):
        if r.get("date") == t0_date:
            idx = i
            break
    if idx is None:  # T0 当日停牌：取其前最近一日为基准
        prev = [i for i, r in enumerate(rows) if r.get("date") < t0_date]
        if not prev:
            return None
        idx = prev[-1]
    if idx + n >= len(rows):
        return None
    return rows[idx + n], rows[idx]


def backfill_outcomes(days_back=BACKFILL_DAYS):
    """回填 T+1/3/5 收益与超额。返回本次回填条数。

    成熟条件：trade_date 距今 ≥ 7 个自然日（覆盖周末；节假日不足 5 根
    K 线时自然顺延到下一轮）。超过 30 个自然日仍拉不到行情 → label=na。
    """
    _ensure()
    from stock_server import fetch_kline  # 惰性导入避免循环依赖

    now = time.time()
    with _lock:
        conn = _connect()
        rows = conn.execute(
            "SELECT d.id, d.code, d.trade_date FROM decision d "
            "LEFT JOIN outcome o ON o.decision_id = d.id "
            "WHERE o.decision_id IS NULL AND d.trade_date IS NOT NULL "
            "AND d.trade_date <= date('now', '-7 day') "
            "AND d.trade_date >= date('now', ?) "
            "ORDER BY d.id", ("-%d day" % days_back,)).fetchall()
    if not rows:
        return 0

    kcache = {}
    bench_rows = None
    th = label_thresholds()  # 自适应 win/loss 阈值（样本不足时即常数回退值）

    def _kline(code):
        if code not in kcache:
            kcache[code] = fetch_kline(code, 160)  # 失败抛异常由调用方捕获
        return kcache[code]

    filled = 0
    with _lock:
        conn = _connect()
        for d in rows:
            did, code, t0 = d["id"], d["code"], d["trade_date"]
            too_old = False
            try:
                ts = time.mktime(time.strptime(t0, "%Y-%m-%d"))
                too_old = (now - ts) > 30 * 86400
            except (ValueError, OverflowError, OSError):
                pass
            try:
                srows = _kline(code)
                if bench_rows is None:
                    bench_rows = _kline(BENCH_CODE)
                b = _t_plus(bench_rows, t0, 5)
                s5 = _t_plus(srows, t0, 5)
                if s5 is None or b is None:
                    if too_old:
                        raise ValueError("T+5 不足（超 30 天仍未成熟）")
                    continue  # 未成熟，下轮再试
                price_t0 = s5[1]["close"]  # T0 收盘作基准
                ret1 = _t_plus(srows, t0, 1)
                ret3 = _t_plus(srows, t0, 3)
                r1 = (ret1[0]["close"] / price_t0 - 1) if ret1 else None
                r3 = (ret3[0]["close"] / price_t0 - 1) if ret3 else None
                r5 = s5[0]["close"] / price_t0 - 1
                # 未来 5 根的低点算最大回撤
                i0 = None
                for i, r in enumerate(srows):
                    if r.get("date") == t0:
                        i0 = i
                        break
                if i0 is None:
                    i0 = max(i for i, r in enumerate(srows) if r.get("date") < t0)
                fut = srows[i0 + 1:i0 + 6]
                max_dd = min((f["low"] / price_t0 - 1) for f in fut) if fut else None
                bench5 = b[0]["close"] / b[1]["close"] - 1
                excess = r5 - bench5
                label = _classify(excess, th)
                conn.execute(
                    "INSERT OR REPLACE INTO outcome(decision_id, code, trade_date,"
                    " ret_1d, ret_3d, ret_5d, bench_ret_5d, excess_5d, max_dd_5d,"
                    " label, filled_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (did, code, t0, r1, r3, r5, bench5, excess, max_dd,
                     label, time.strftime("%Y-%m-%d %H:%M:%S")))
                conn.commit()
                filled += 1
            except Exception as e:  # noqa: BLE001 单只失败不阻断整批
                if too_old:
                    try:
                        conn.execute(
                            "INSERT OR REPLACE INTO outcome(decision_id, code,"
                            " trade_date, label, filled_at) VALUES(?,?,?,?,?)",
                            (did, code, t0, LABEL_NA,
                             time.strftime("%Y-%m-%d %H:%M:%S")))
                        conn.commit()
                    except sqlite3.Error:
                        pass
                    _note(e)
                else:
                    _note(e)
                    break  # 行情源整体故障时停止本批，避免逐条超时
    return filled


# ====================================================================== 反思
def _decay(t0, now):
    """30 天半衰期衰减系数：t0 为 YYYY-MM-DD；解析失败按 1.0 计。"""
    try:
        age = max(0.0, (now - time.mktime(time.strptime(t0, "%Y-%m-%d"))) / 86400.0)
    except (ValueError, OverflowError, OSError):
        return 1.0
    return 0.5 ** (age / HALF_LIFE_DAYS)


def write_reflections():
    """按 tag 统计胜率 → 反思行 + 幂等重算 tag_weight + prompt 自进化。返回摘要。

    规则（保守反哺，P1 版 + 自学习 2.0）：
      标签按当前自适应阈值从 excess_5d 现算（不信任落库 label——阈值会漂移）；
      胜率 = 半衰期加权胜率（30 天半衰，抗概念漂移）；样本门槛仍按原始笔数；
      n≥10 且胜率 < 基线-10pt → -1；n≥15 且 < 基线-20pt → -2；
      n≥10 且胜率 > 基线+10pt → +1；n≥15 且 > 基线+20pt → +2；其余 0。
      有非零权重时同步生成评估指令文本（prompt_evo），注入 LLM prompt 实现自进化。
    只对权重发生变化的 tag 写反思行，避免重复刷屏。
    """
    _ensure()
    now_ts = time.time()
    with _lock:
        conn = _connect()
        th = label_thresholds()
        stats = {}  # tag -> {"n","w","win_w","ids"}
        total_n = 0
        total_w = total_win_w = 0.0
        for r in conn.execute(
                "SELECT d.id, d.tags, d.trade_date, o.excess_5d FROM decision d "
                "JOIN outcome o ON o.decision_id = d.id "
                "WHERE o.label IN ('win','loss','flat')").fetchall():
            try:
                tags = json.loads(r["tags"] or "[]")
            except ValueError:
                continue
            is_win = _classify(r["excess_5d"], th) == LABEL_WIN
            wt = _decay(r["trade_date"] or "", now_ts)
            total_n += 1
            total_w += wt
            if is_win:
                total_win_w += wt
            for t in tags:
                s = stats.setdefault(t, {"n": 0, "w": 0.0, "win_w": 0.0, "ids": []})
                s["n"] += 1
                s["w"] += wt
                if is_win:
                    s["win_w"] += wt
                if len(s["ids"]) < 50:
                    s["ids"].append(r["id"])
        if total_n < REFLECT_MIN_N or total_w <= 0:
            return {"changed": 0, "reason": "样本不足（%d）" % total_n}
        baseline = total_win_w / total_w

        old = {r["tag"]: r["weight"] for r in
               conn.execute("SELECT tag, weight FROM tag_weight").fetchall()}
        new = {}
        for tag, s in stats.items():
            wr = s["win_w"] / s["w"] if s["w"] > 0 else 0.0
            w = 0
            if s["n"] >= REFLECT_STRICT_N and wr < baseline - MARGIN_STRONG:
                w = -WEIGHT_STRONG
            elif s["n"] >= REFLECT_MIN_N and wr < baseline - MARGIN_MILD:
                w = -WEIGHT_MILD
            elif s["n"] >= REFLECT_STRICT_N and wr > baseline + MARGIN_STRONG:
                w = WEIGHT_STRONG
            elif s["n"] >= REFLECT_MIN_N and wr > baseline + MARGIN_MILD:
                w = WEIGHT_MILD
            if w:
                new[tag] = (w, wr, s)

        # 幂等重建权重表
        conn.execute("DELETE FROM tag_weight")
        for tag, (w, _, _) in new.items():
            conn.execute(
                "INSERT INTO tag_weight(tag, weight, updated_at) VALUES(?,?,?)",
                (tag, w, time.strftime("%Y-%m-%d %H:%M:%S")))

        # 只写变化的反思
        changed = 0
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        for tag, (w, wr, s) in new.items():
            if old.get(tag) == w:
                continue
            conn.execute(
                "INSERT INTO reflection(ts, scope, statement, evidence, hit, miss, weight)"
                " VALUES(?,?,?,?,?,?,?)",
                (now, "tag:%s" % tag,
                 "tag「%s」近 %d 笔加权胜率 %.1f%%（基线 %.1f%%），权重 %+d"
                 % (tag, s["n"], wr * 100, baseline * 100, w),
                 json.dumps({"ids": s["ids"][:20]}, ensure_ascii=False),
                 round(s["win_w"], 2), round(s["w"] - s["win_w"], 2), w))
            changed += 1
        # prompt 自进化：非零权重 → 生成评估指令；权重清零 → 停用指令
        _evolve_prompt(conn, new, baseline, th, now)
        conn.commit()
    rb = maybe_auto_rollback()
    return {"changed": changed, "baseline": round(baseline, 4), "tags": len(new),
            "thresholds": [round(th[0], 4), round(th[1], 4)],
            "rollback": rb}


PROMPT_MAX_LEN = 400     # 自进化指令长度上限（保护 8k 上下文与 KV 内存）


def _evolve_prompt(conn, nonzero, baseline, th, now):
    """prompt 自进化：把非零 tag 权重转成注入 LLM 的评估指令文本。

    幂等：文本哈希与当前 active 版本相同则不重复插入；权重全清零时停用
    （active=0）但保留历史行可审计。
    """
    if not nonzero:
        conn.execute("UPDATE prompt_evo SET active = 0 WHERE active = 1")
        return
    lows = sorted(t for t, (w, _, _) in nonzero.items() if w < 0)
    highs = sorted(t for t, (w, _, _) in nonzero.items() if w > 0)
    parts = []
    if lows:
        parts.append("以下特征近期5日超额胜率显著低于基线，研判遇到时须提高确认门槛、"
                     "倾向谨慎或下调评分：%s"
                     % "、".join("「%s」" % t for t in lows))
    if highs:
        parts.append("以下特征近期胜率高于基线，可作为加分侧重关注：%s"
                     % "、".join("「%s」" % t for t in highs))
    parts.append("本指令由收益回填反思自动生成（win线%+.1f%%/loss线%+.1f%%，基线胜率%.0f%%），"
                 "仅供交叉验证，不得违背合规与风控要求。"
                 % (th[0] * 100, th[1] * 100, baseline * 100))
    text = "；".join(parts)[:PROMPT_MAX_LEN]
    ver = "pe" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]
    cur = conn.execute(
        "SELECT ver FROM prompt_evo WHERE active = 1 ORDER BY id DESC LIMIT 1").fetchone()
    if cur and cur["ver"] == ver:
        return
    conn.execute("UPDATE prompt_evo SET active = 0 WHERE active = 1")
    conn.execute(
        "INSERT INTO prompt_evo(ver, text, evidence, active, created_at)"
        " VALUES(?,?,?,1,?)",
        (ver, text,
         json.dumps({"tags": sorted(nonzero), "baseline": round(baseline, 4),
                     "thresholds": [round(th[0], 4), round(th[1], 4)]},
                    ensure_ascii=False),
         now))


def active_prompt():
    """当前生效的 prompt 自进化指令（无则 None）。"""
    _ensure()
    with _lock:
        conn = _connect()
        r = conn.execute(
            "SELECT ver, text, created_at FROM prompt_evo WHERE active = 1 "
            "ORDER BY id DESC LIMIT 1").fetchone()
    return dict(r) if r else None


def tag_weights():
    """当前 tag 权重表（只有非零项）。"""
    _ensure()
    with _lock:
        conn = _connect()
        return {r["tag"]: r["weight"] for r in
                conn.execute("SELECT tag, weight FROM tag_weight").fetchall()}


def reset_weights():
    """一键清零权重回退（strategy_ver 随即回到 v1-base）。"""
    _ensure()
    with _lock:
        conn = _connect()
        conn.execute("DELETE FROM tag_weight")
        conn.commit()


def strategy_version(weights, guidance=None):
    """v1-base / v1-w<hash8>：权重或 prompt 自进化文本变化则版本变化，decision 表可归因。

    guidance 传 active_prompt() 的 dict（取其 ver 参与哈希）或 None/字符串。
    整型权重统一归一为 int 再哈希：tag_weight 列是 REAL，读回是 float
    （-1.0），若直接 json.dumps 会与 int 形式（-1）产生不同版本串。
    """
    gver = guidance.get("ver") if isinstance(guidance, dict) else guidance
    if not weights and not gver:
        return "v1-base"
    norm = {k: (int(v) if isinstance(v, float) and v.is_integer() else v)
            for k, v in weights.items()}
    blob = json.dumps({"w": sorted(norm.items()), "p": gver},
                      ensure_ascii=False, separators=(",", ":"))
    return "v1-w" + hashlib.sha256(blob.encode("utf-8")).hexdigest()[:8]


# ====================================================================== LLM 自校准
def llm_reliability():
    """llm_score 与实际 5 日超额收益的相关性 → 排序可靠性因子（自学习 2.0）。

    factor = clamp(1 + Pearson_r, 0.5, 1.5)：
      r≈0 → 1.0 中性（LLM 分不参与排名，维持纯量化排序）；
      r>0 → LLM 评分有预测力，>50 的评分在排序中获得加成；
      r<0 → LLM 评分反向，评分在排序中被反向修正。
    样本 < LLM_CALIB_MIN_N 时返回中性 1.0。纯标准库 Pearson，百行级查询。
    """
    _ensure()
    with _lock:
        conn = _connect()
        rows = conn.execute(
            "SELECT d.llm_score, o.excess_5d FROM decision d "
            "JOIN outcome o ON o.decision_id = d.id "
            "WHERE o.label IN ('win','loss','flat') "
            "AND d.llm_score IS NOT NULL AND o.excess_5d IS NOT NULL "
            "ORDER BY d.id DESC LIMIT ?", (LABEL_QUANTILE_N,)).fetchall()
    n = len(rows)
    if n < LLM_CALIB_MIN_N:
        return {"n": n, "corr": None, "factor": 1.0,
                "reason": "样本不足（%d/%d）" % (n, LLM_CALIB_MIN_N)}
    xs = [float(r["llm_score"]) for r in rows]
    ys = [float(r["excess_5d"]) for r in rows]
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx = (sum((x - mx) ** 2 for x in xs)) ** 0.5
    vy = (sum((y - my) ** 2 for y in ys)) ** 0.5
    corr = cov / vx / vy if vx > 0 and vy > 0 else 0.0
    return {"n": n, "corr": round(corr, 4),
            "factor": round(max(0.5, min(1.5, 1.0 + corr)), 4)}


# ====================================================================== 自动回滚
def maybe_auto_rollback():
    """自动回滚闸门（保守版）：在 write_reflections 之后调用。

    触发条件（三条同时满足）：
      当前 strategy_ver ≠ v1-base（权重表非空）；
      当前版本与 v1-base 的已标注样本均 ≥ AUTO_ROLLBACK_MIN_N；
      当前版本胜率 < v1-base 胜率 − AUTO_ROLLBACK_MARGIN。
    触发动作：tag_weight 清零（回退基线）+ 写一条 scope='auto-rollback'
    的反思行 + _note 透出。返回摘要 dict（rolled_back 标记）。
    """
    _ensure()
    with _lock:
        conn = _connect()
        th = label_thresholds()
        w = {r["tag"]: r["weight"] for r in
             conn.execute("SELECT tag, weight FROM tag_weight").fetchall()}
        cur_ver = strategy_version(w)
        if cur_ver == "v1-base":
            return {"rolled_back": False, "reason": "当前已是基线"}
        agg = {}
        for r in conn.execute(
                "SELECT d.strategy_ver, o.excess_5d FROM decision d "
                "JOIN outcome o ON o.decision_id = d.id "
                "WHERE o.label IN ('win','loss','flat')").fetchall():
            ver = r["strategy_ver"] or "v1-base"
            s = agg.setdefault(ver, {"n": 0, "win": 0})
            s["n"] += 1
            if _classify(r["excess_5d"], th) == LABEL_WIN:
                s["win"] += 1
        cur = agg.get(cur_ver)
        base = agg.get("v1-base")
        if not cur or cur["n"] < AUTO_ROLLBACK_MIN_N:
            return {"rolled_back": False,
                    "reason": "当前版本样本不足（%d）" % (cur["n"] if cur else 0)}
        if not base or base["n"] < AUTO_ROLLBACK_MIN_N:
            return {"rolled_back": False,
                    "reason": "基线样本不足（%d）" % (base["n"] if base else 0)}
        cur_wr = cur["win"] / cur["n"]
        base_wr = base["win"] / base["n"]
        info = {"strategy_ver": cur_ver, "cur_n": cur["n"],
                "cur_win_rate": round(cur_wr, 4), "base_n": base["n"],
                "base_win_rate": round(base_wr, 4)}
        if cur_wr >= base_wr - AUTO_ROLLBACK_MARGIN:
            info.update(rolled_back=False)
            return info
        conn.execute("DELETE FROM tag_weight")
        # prompt 自进化指令与权重同属被回滚版本，一并停用回基线
        conn.execute("UPDATE prompt_evo SET active = 0 WHERE active = 1")
        stmt = ("自动回滚：%s 已标注 %d 笔胜率 %.1f%%，低于 v1-base"
                "（%d 笔 %.1f%%）超 %dpt，权重与自进化指令清零回退基线"
                % (cur_ver, cur["n"], cur_wr * 100, base["n"], base_wr * 100,
                   round(AUTO_ROLLBACK_MARGIN * 100)))
        conn.execute(
            "INSERT INTO reflection(ts, scope, statement, evidence, hit, miss,"
            " weight) VALUES(?,?,?,?,?,?,?)",
            (time.strftime("%Y-%m-%d %H:%M:%S"), "auto-rollback", stmt,
             json.dumps(info, ensure_ascii=False),
             cur["win"], cur["n"] - cur["win"], 0))
        conn.commit()
        _note(stmt)
        info.update(rolled_back=True, statement=stmt)
        return info


# ====================================================================== 状态
def learning_status():
    """学习看板数据：决策/回填/滚动胜率/权重/反思/记忆分层。"""
    _ensure()
    with _lock:
        conn = _connect()
        n_dec = conn.execute("SELECT COUNT(*) c FROM decision").fetchone()["c"]
        n_out = conn.execute(
            "SELECT COUNT(*) c FROM outcome WHERE label != 'na'").fetchone()["c"]
        n_na = conn.execute(
            "SELECT COUNT(*) c FROM outcome WHERE label = 'na'").fetchone()["c"]
        mem = {r["layer"]: r["c"] for r in conn.execute(
            "SELECT layer, COUNT(*) c FROM memory GROUP BY layer").fetchall()}

        def _rolling(n):
            rows = conn.execute(
                "SELECT o.label, o.excess_5d FROM decision d "
                "JOIN outcome o ON o.decision_id = d.id "
                "WHERE o.label IN ('win','loss','flat') "
                "ORDER BY d.id DESC LIMIT ?", (n,)).fetchall()
            if not rows:
                return None
            wins = sum(1 for r in rows if r["label"] == LABEL_WIN)
            exs = [r["excess_5d"] for r in rows if r["excess_5d"] is not None]
            return {"n": len(rows), "win_rate": round(wins / len(rows), 4),
                    "avg_excess": round(sum(exs) / len(exs), 4) if exs else None}

        def _rolling_by_ver(n):
            """近 n 笔已标注决策按 strategy_ver 分层的胜率——评估「带权重版本
            是否优于基线」的依据，混算会让回滚决策失去数据支撑。"""
            rows = conn.execute(
                "SELECT d.strategy_ver, o.label, o.excess_5d FROM decision d "
                "JOIN outcome o ON o.decision_id = d.id "
                "WHERE o.label IN ('win','loss','flat') "
                "ORDER BY d.id DESC LIMIT ?", (n,)).fetchall()
            agg = {}
            for r in rows:
                ver = r["strategy_ver"] or "v1-base"
                s = agg.setdefault(ver, {"n": 0, "win": 0, "exs": []})
                s["n"] += 1
                if r["label"] == LABEL_WIN:
                    s["win"] += 1
                if r["excess_5d"] is not None:
                    s["exs"].append(r["excess_5d"])
            if not agg:
                return None
            return {v: {"n": s["n"], "win_rate": round(s["win"] / s["n"], 4),
                        "avg_excess": round(sum(s["exs"]) / len(s["exs"]), 4)
                        if s["exs"] else None}
                    for v, s in sorted(agg.items())}

        reflects = [dict(r) for r in conn.execute(
            "SELECT ts, scope, statement, hit, miss, weight FROM reflection "
            "ORDER BY id DESC LIMIT 8").fetchall()]
        rb = conn.execute(
            "SELECT ts, statement FROM reflection "
            "WHERE scope = 'auto-rollback' ORDER BY id DESC LIMIT 1").fetchone()
    w = tag_weights()
    guidance = active_prompt()
    th = label_thresholds()
    return {
        "decisions": n_dec,
        "backfilled": n_out,
        "unfilled": max(0, n_dec - n_out - n_na),
        "na": n_na,
        "coverage": round(n_out / n_dec, 4) if n_dec else 0,
        "rolling": {"20": _rolling(20), "60": _rolling(60)},
        "rolling_by_ver": {"20": _rolling_by_ver(20), "60": _rolling_by_ver(60)},
        "memory": mem,
        "reflections": len(reflects),
        "recent_reflections": reflects,
        "tag_weights": w,
        # 自学习 2.0：prompt 自进化 / LLM 自校准 / 自适应阈值
        "prompt_evo": guidance,
        "llm_calibration": llm_reliability(),
        "thresholds": {"win": round(th[0], 4), "loss": round(th[1], 4),
                       "n": th[2], "source": th[3]},
        "strategy_ver": strategy_version(w, guidance),
        "auto_rollback": dict(rb) if rb else None,
        "db": DB_PATH,
        "last_note": last_note,
    }
