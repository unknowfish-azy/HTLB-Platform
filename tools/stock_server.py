# -*- coding: utf-8 -*-
"""
HTLB 股票分析本地服务
====================

把 A 股数据爬取、确定性技术指标计算、新闻舆情粗筛与 LLM 多角色诊股
暴露成一个**只监听 127.0.0.1** 的 HTTP JSON 服务，供后端
（htlb-knowledge 的 HtlbStockController）薄代理调用。

设计要点（与 mini_server / qimen_server 一致）：
  * 仅标准库，零第三方依赖；
  * 仅回环绑定，杜绝把本地运行时暴露到公网 / 被 SSRF 打穿；
  * 可选令牌（HTLB_STOCK_TOKEN），不设置则放行；
  * 引擎语义错误映射成 HTTP 状态码（400 参数 / 422 数据 / 502 上游 / 503 依赖离线）。

数据来源（均为免费公开接口，无 token）：
  * 实时行情：腾讯 qt.gtimg.cn（GBK 文本行协议）
  * 日 K 线：  腾讯 web.ifzq.gtimg.cn 前复权接口（JSON）
  * 个股新闻： 东方财富搜索接口（JSONP，剥壳后取 Article）
  * LLM 推演： 本地 Ollama（与 mini_agent 同源配置，默认 qwen3:1.7b）

架构口径（对齐项目菜单分层）：
  * quote / indicators / news —— 爬取 + 确定性计算，同一输入必得同一结果，不调大模型；
  * analyze —— 唯一会调 LLM 的入口，把上面三者的结果串成多角色研判报告。

启动：
    python tools/stock_server.py
    HTLB_STOCK_PORT=5103 HTLB_STOCK_TOKEN=xxxx python tools/stock_server.py

爬库落盘：datasets/stock/{code}_day.json（含 rows / saved_at / 起止日期）。
"""
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_STOCK_PORT", "5103"))
TOKEN = (os.environ.get("HTLB_STOCK_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16  # 64KB
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
STORE_DIR = os.environ.get("HTLB_STOCK_STORE",
                           os.path.join(_ROOT, "datasets", "stock"))

# 与 mini_agent 同源的 Ollama 配置（复用其环境变量，便于统一换模型）
LLM_URL = (os.environ.get("HTLB_MINI_LLM_URL", "") or "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("HTLB_MINI_MODEL", "qwen3:1.7b")
NUM_PREDICT = int(os.environ.get("HTLB_STOCK_NUM_PREDICT", "1400"))
NUM_CTX = 8192
TIMEOUT_LLM = float(os.environ.get("HTLB_STOCK_TIMEOUT_LLM", "150"))
TIMEOUT_HTTP = float(os.environ.get("HTLB_STOCK_TIMEOUT_HTTP", "10"))

MAX_KLINE_DAYS = 800
MAX_NEWS = 30


class StockError(Exception):
    """语义错误：code 直接映射 HTTP 状态码。"""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


# ====================================================================== 基础
def env_int(v, default):
    try:
        n = int(str(v).strip())
        return n
    except (TypeError, ValueError):
        return default


def http_get(url, timeout=TIMEOUT_HTTP, encoding="utf-8"):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "*/*",
        "Referer": "https://gu.qq.com/",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return raw.decode(encoding, errors="replace")


def http_post_json(url, payload, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json",
        "User-Agent": UA,
    }, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def normalize_code(text):
    """'600519' / 'sh600519' / 'SZ000001' → 'sh600519'；非法返回 None。"""
    s = (text or "").strip().lower()
    if not s:
        return None
    m = re.match(r"^(sh|sz|bj)?(\d{6})$", s)
    if not m:
        return None
    prefix, num = m.group(1), m.group(2)
    if not prefix:
        if num.startswith(("6", "9", "5")):
            prefix = "sh"     # 沪市：主板 60/68、基金 5
        elif num.startswith(("4", "8")):
            prefix = "bj"     # 北交所
        else:
            prefix = "sz"     # 深市：主板 00、创业板 30
    if prefix == "bj":
        return None           # 腾讯行情接口对北交所覆盖不稳，暂不收
    return prefix + num


def parse_codes(raw):
    """'sh600519,sz000001,600519' → ['sh600519', ...]，最多 30 只。"""
    if not raw:
        raise StockError(400, "缺少参数 codes（如 sh600519 或 600519，逗号分隔）")
    out = []
    for part in re.split(r"[,，;\s]+", raw):
        code = normalize_code(part)
        if code:
            out.append(code)
    if not out:
        raise StockError(400, "没有可识别的股票代码（6 位数字，沪 6/9/5 开头，深 0/3 开头）")
    if len(out) > 30:
        out = out[:30]
    return out


# ====================================================================== 行情
# 腾讯 qt.gtimg.cn 字段下标（经验证的下标表，仅取需要项）
_TT_FIELDS = {
    1: "name", 2: "code", 3: "price", 4: "prev_close", 5: "open",
    6: "volume_hand", 30: "time", 31: "change", 32: "change_pct",
    33: "high", 34: "low", 36: "volume", 37: "amount_wan",
    38: "turnover_pct", 39: "pe_ttm", 43: "amplitude_pct",
    44: "float_mv_yi", 45: "total_mv_yi", 46: "pb",
}


def fetch_quotes(codes):
    """腾讯实时行情：GBK 文本，v_sh600519="1~贵州茅台~600519~..."。"""
    url = "https://qt.gtimg.cn/q=" + ",".join(codes)
    try:
        text = http_get(url, encoding="gbk")
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise StockError(502, "行情源（腾讯）请求失败：%s" % e)
    out = []
    for m in re.finditer(r'v_(sh|sz)(\d{6})="([^"]*)"', text):
        code = m.group(1) + m.group(2)
        parts = m.group(3).split("~")
        item = {}
        for idx, key in _TT_FIELDS.items():
            if idx < len(parts):
                item[key] = parts[idx]
        # 前缀化的完整代码（腾讯源里的 code 字段不带 sh/sz 前缀，会被覆盖，这里回写）
        item["code"] = code
        # 数值字段规范化
        for key in ("price", "prev_close", "open", "high", "low", "change",
                    "change_pct", "turnover_pct", "pe_ttm", "amplitude_pct",
                    "float_mv_yi", "total_mv_yi", "pb", "amount_wan"):
            v = item.get(key)
            if v not in (None, "", "-"):
                try:
                    item[key] = float(v)
                except ValueError:
                    pass
        out.append(item)
    missing = [c for c in codes if c not in {i["code"] for i in out}]
    if not out:
        raise StockError(502, "行情源（腾讯）未返回数据，接口可能限流")
    if missing:
        out.append({"code": missing[0], "name": "", "error": "未取到该代码行情"})
    return out


def fetch_kline(code, days):
    """腾讯前复权日 K：[[date, open, close, high, low, volume], ...]。"""
    days = max(20, min(env_int(days, 120), MAX_KLINE_DAYS))
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?"
           "param=%s,day,,,%d,qfq" % (code, days))
    try:
        text = http_get(url)
        data = json.loads(text)
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise StockError(502, "K线源（腾讯）请求失败：%s" % e)
    except ValueError:
        raise StockError(502, "K线源（腾讯）返回非 JSON 数据")
    node = (data.get("data") or {}).get(code) or {}
    rows = node.get("qfqday") or node.get("day") or []
    if not rows:
        raise StockError(422, "K线源未返回 %s 的日 K 数据（代码可能不存在或已退市）" % code)
    out = []
    for r in rows:
        try:
            out.append({
                "date": str(r[0]),
                "open": float(r[1]),
                "close": float(r[2]),
                "high": float(r[3]),
                "low": float(r[4]),
                "volume": float(r[5]) if len(r) > 5 and r[5] else 0.0,
            })
        except (ValueError, IndexError):
            continue
    if len(out) < 10:
        raise StockError(422, "%s 有效日 K 不足（%d 条），无法计算指标" % (code, len(out)))
    return out


# ====================================================================== 指标
def sma_series(values, n):
    """简单移动平均，前 n-1 位为 None。"""
    out = [None] * len(values)
    for i in range(n - 1, len(values)):
        out[i] = sum(values[i - n + 1:i + 1]) / n
    return out


def ema_series(values, n):
    """标准 EMA：首值用 SMA(n) 作种子。"""
    out = [None] * len(values)
    if len(values) < n:
        return out
    seed = sum(values[:n]) / n
    out[n - 1] = seed
    k = 2.0 / (n + 1)
    prev = seed
    for i in range(n, len(values)):
        prev = values[i] * k + prev * (1 - k)
        out[i] = prev
    return out


def macd_series(closes):
    """MACD(12,26,9)：dif=ema12-ema26，dea=ema9(dif)，hist=2*(dif-dea)。"""
    e12 = ema_series(closes, 12)
    e26 = ema_series(closes, 26)
    dif = [None if (a is None or b is None) else a - b for a, b in zip(e12, e26)]
    valid = [(i, v) for i, v in enumerate(dif) if v is not None]
    dea = [None] * len(closes)
    if len(valid) >= 9:
        seg = [v for _, v in valid]
        em = ema_series(seg, 9)
        for j, (i, _) in enumerate(valid):
            dea[i] = em[j]
    hist = [None if (a is None or b is None) else 2 * (a - b) for a, b in zip(dif, dea)]
    return dif, dea, hist


def rsi_series(closes, n=14):
    """Wilder RSI。"""
    out = [None] * len(closes)
    if len(closes) <= n:
        return out
    gains, losses = [], []
    for i in range(1, len(closes)):
        d = closes[i] - closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    ag = sum(gains[:n]) / n
    al = sum(losses[:n]) / n

    def rsi_of(g, l):
        if l == 0:
            return 100.0
        rs = g / l
        return 100.0 - 100.0 / (1.0 + rs)

    out[n] = rsi_of(ag, al)
    for i in range(n + 1, len(closes)):
        ag = (ag * (n - 1) + gains[i - 1]) / n
        al = (al * (n - 1) + losses[i - 1]) / n
        out[i] = rsi_of(ag, al)
    return out


def kdj_series(rows, n=9):
    """KDJ(9,3,3)，K/D 初值 50。"""
    k_prev = d_prev = 50.0
    ks, ds, js = [None] * len(rows), [None] * len(rows), [None] * len(rows)
    for i in range(len(rows)):
        lo = min(r["low"] for r in rows[max(0, i - n + 1):i + 1])
        hi = max(r["high"] for r in rows[max(0, i - n + 1):i + 1])
        c = rows[i]["close"]
        rsv = 50.0 if hi == lo else (c - lo) / (hi - lo) * 100.0
        k_prev = k_prev * 2 / 3 + rsv / 3
        d_prev = d_prev * 2 / 3 + k_prev / 3
        ks[i], ds[i], js[i] = k_prev, d_prev, 3 * k_prev - 2 * d_prev
    return ks, ds, js


def boll_series(closes, n=20, k=2.0):
    mid = sma_series(closes, n)
    up = [None] * len(closes)
    low = [None] * len(closes)
    for i in range(n - 1, len(closes)):
        seg = closes[i - n + 1:i + 1]
        m = mid[i]
        sd = math.sqrt(sum((x - m) ** 2 for x in seg) / n)
        up[i] = m + k * sd
        low[i] = m - k * sd
    return mid, up, low


def _round_or_none(v, nd=2):
    return None if v is None else round(v, nd)


def compute_indicators(rows):
    """确定性指标 + 信号解读（同一输入必得同一结果，不调大模型）。"""
    closes = [r["close"] for r in rows]
    last = closes[-1]
    ma5 = sma_series(closes, 5)
    ma10 = sma_series(closes, 10)
    ma20 = sma_series(closes, 20)
    ma60 = sma_series(closes, 60)
    dif, dea, hist = macd_series(closes)
    rsi14 = rsi_series(closes, 14)
    ks, ds, js = kdj_series(rows)
    bmid, bup, blow = boll_series(closes)

    i = len(rows) - 1
    signals = []

    # 均线排列
    if ma60[i] is not None:
        if ma5[i] > ma10[i] > ma20[i] > ma60[i]:
            signals.append({"name": "均线", "state": "多头排列", "note": "MA5>MA10>MA20>MA60，短中期均线依次向上"})
        elif ma5[i] < ma10[i] < ma20[i] < ma60[i]:
            signals.append({"name": "均线", "state": "空头排列", "note": "MA5<MA10<MA20<MA60，短中期均线依次向下"})
        else:
            signals.append({"name": "均线", "state": "交织", "note": "均线未形成单边排列，方向待选择"})
    else:
        signals.append({"name": "均线", "state": "样本不足", "note": "历史数据不足 60 日，MA60 未生成"})

    # MACD
    if hist[i] is not None and hist[i - 1] is not None:
        if hist[i] > 0 and hist[i - 1] <= 0:
            signals.append({"name": "MACD", "state": "金叉", "note": "DIF 上穿 DEA，红柱初起"})
        elif hist[i] < 0 and hist[i - 1] >= 0:
            signals.append({"name": "MACD", "state": "死叉", "note": "DIF 下穿 DEA，绿柱初起"})
        elif hist[i] > 0:
            signals.append({"name": "MACD", "state": "多头区间", "note": "DIF 在 DEA 上方，红柱延续"})
        else:
            signals.append({"name": "MACD", "state": "空头区间", "note": "DIF 在 DEA 下方，绿柱延续"})

    # RSI
    r = rsi14[i]
    if r is not None:
        if r >= 70:
            signals.append({"name": "RSI14", "state": "超买", "note": "RSI=%.1f ≥ 70，短期涨幅偏热" % r})
        elif r <= 30:
            signals.append({"name": "RSI14", "state": "超卖", "note": "RSI=%.1f ≤ 30，短期跌幅偏冷" % r})
        else:
            signals.append({"name": "RSI14", "state": "中性", "note": "RSI=%.1f，处于 30–70 正常区间" % r})

    # KDJ
    if js[i] is not None:
        if js[i] > 100:
            signals.append({"name": "KDJ", "state": "超买", "note": "J=%.1f > 100" % js[i]})
        elif js[i] < 0:
            signals.append({"name": "KDJ", "state": "超卖", "note": "J=%.1f < 0" % js[i]})
        elif ks[i] is not None and ds[i] is not None:
            cross = "K 在 D 上方" if ks[i] > ds[i] else "K 在 D 下方"
            signals.append({"name": "KDJ", "state": cross, "note": "K=%.1f D=%.1f J=%.1f" % (ks[i], ds[i], js[i])})

    # BOLL 位置
    if bmid[i] is not None:
        if last >= bup[i]:
            pos, note = "上轨上方", "收盘价触及布林上轨，波动放大"
        elif last >= bmid[i]:
            pos, note = "中上轨", "收盘价运行于布林中轨上方，偏强"
        elif last >= blow[i]:
            pos, note = "中下轨", "收盘价运行于布林中轨下方，偏弱"
        else:
            pos, note = "下轨下方", "收盘价跌破布林下轨，超跌待修复"
        signals.append({"name": "BOLL", "state": pos, "note": note})

    return {
        "last_date": rows[-1]["date"],
        "close": last,
        "ma": {"ma5": _round_or_none(ma5[i]), "ma10": _round_or_none(ma10[i]),
               "ma20": _round_or_none(ma20[i]), "ma60": _round_or_none(ma60[i])},
        "macd": {"dif": _round_or_none(dif[i], 3), "dea": _round_or_none(dea[i], 3),
                 "hist": _round_or_none(hist[i], 3)},
        "rsi": {"rsi14": _round_or_none(rsi14[i], 1)},
        "kdj": {"k": _round_or_none(ks[i], 1), "d": _round_or_none(ds[i], 1),
                "j": _round_or_none(js[i], 1)},
        "boll": {"mid": _round_or_none(bmid[i]), "up": _round_or_none(bup[i]),
                 "low": _round_or_none(blow[i])},
        "signals": signals,
    }


# ====================================================================== 新闻
_GOOD_WORDS = ("利好", "上涨", "涨停", "增长", "预增", "中标", "签约", "回购",
               "分红", "增持", "获批", "突破", "新高", "盈利", "超预期", "合作")
_BAD_WORDS = ("利空", "下跌", "跌停", "亏损", "预减", "预亏", "减持", "质押",
              "处罚", "违规", "调查", "退市", "风险", "警告", "下滑", "诉讼", "问询")


def score_sentiment(text):
    """确定性关键词情绪打分：[-2, 2]。"""
    s = 0
    for w in _GOOD_WORDS:
        if w in text:
            s += 1
    for w in _BAD_WORDS:
        if w in text:
            s -= 1
    return max(-2, min(2, s))


def _news_from_eastmoney(code, size):
    """东方财富搜索接口（JSONP 剥壳，数据在 result.cmsArticleWebOld 数组）。"""
    param = {
        "uid": "", "keyword": code[2:], "type": ["cmsArticleWebOld"],
        "client": "web", "clientVersion": "curr",
        "param": {"cmsArticleWebOld": {
            "searchScope": "default", "sort": "default",
            "pageIndex": 1, "pageSize": size,
            "preTag": "<em>", "postTag": "</em>"}},
    }
    url = ("https://search-api-web.eastmoney.com/search/jsonp?cb=htlb&param="
           + urllib.parse.quote(json.dumps(param, ensure_ascii=False)))
    raw = http_get(url)
    m = re.search(r"^htlb\((.*)\)\s*$", raw, re.S)
    if not m:
        raise ValueError("JSONP 剥壳失败")
    data = json.loads(m.group(1))
    items = ((data.get("result") or {}).get("cmsArticleWebOld")) or []
    out = []
    for it in items[:size]:
        title = re.sub(r"</?em>", "", str(it.get("title") or "")).strip()
        if not title:
            continue
        sent = score_sentiment(title + str(it.get("content") or "")[:200])
        out.append({
            "title": title,
            "url": str(it.get("url") or ""),
            "source": str(it.get("mediaName") or "东方财富"),
            "date": str(it.get("date") or "")[:16],
            "sentiment": sent,
        })
    return out


def _news_from_sina_roll(size):
    """兜底：新浪财经滚动新闻（非个股，仅大盘财经要闻）。"""
    url = ("https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2516"
           "&k=&num=%d&page=1" % min(size, 20))
    data = json.loads(http_get(url))
    items = ((data.get("result") or {}).get("data")) or []
    out = []
    for it in items[:size]:
        title = str(it.get("title") or "").strip()
        if not title:
            continue
        out.append({
            "title": title,
            "url": str(it.get("url") or ""),
            "source": str(it.get("media_name") or "新浪财经"),
            "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(int(it.get("ctime", 0)))),
            "sentiment": score_sentiment(title),
        })
    return out


def fetch_news(code, size=15):
    size = max(1, min(env_int(size, 15), MAX_NEWS))
    errors = []
    try:
        items = _news_from_eastmoney(code, size)
        if items:
            return {"items": items, "scope": "stock", "source": "eastmoney"}
    except (urllib.error.URLError, OSError, TimeoutError, ValueError, KeyError) as e:
        errors.append("eastmoney: %s" % e)
    try:
        items = _news_from_sina_roll(size)
        if items:
            return {"items": items, "scope": "market", "source": "sina_roll"}
    except (urllib.error.URLError, OSError, TimeoutError, ValueError, KeyError) as e:
        errors.append("sina: %s" % e)
    raise StockError(502, "新闻源暂不可用（%s）" % "; ".join(errors))


# ====================================================================== 爬库
def store_path(code):
    safe = re.sub(r"[^a-z0-9]", "", code)
    return os.path.join(STORE_DIR, "%s_day.json" % safe)


def crawl_store(code, days):
    """拉取日 K 落盘。已存在则增量合并（保留历史，去重按日期）。"""
    rows = fetch_kline(code, days)
    os.makedirs(STORE_DIR, exist_ok=True)
    path = store_path(code)
    old = []
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                old = (json.load(f) or {}).get("rows") or []
        except (OSError, ValueError):
            old = []
    by_date = {r["date"]: r for r in old}
    for r in rows:
        by_date[r["date"]] = r
    merged = sorted(by_date.values(), key=lambda r: r["date"])
    payload = {
        "code": code,
        "interval": "day",
        "adjusted": "qfq",
        "rows": merged,
        "count": len(merged),
        "from": merged[0]["date"],
        "to": merged[-1]["date"],
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)
    payload["new_rows"] = len(rows)
    return payload


def store_list():
    out = []
    if not os.path.isdir(STORE_DIR):
        return {"dir": STORE_DIR, "items": out}
    for fn in sorted(os.listdir(STORE_DIR)):
        if not fn.endswith("_day.json"):
            continue
        path = os.path.join(STORE_DIR, fn)
        try:
            with open(path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            out.append({
                "code": meta.get("code") or fn[:-9],
                "count": meta.get("count"),
                "from": meta.get("from"),
                "to": meta.get("to"),
                "saved_at": meta.get("saved_at"),
                "size_kb": round(os.path.getsize(path) / 1024, 1),
            })
        except (OSError, ValueError):
            continue
    return {"dir": STORE_DIR, "items": out}


def store_delete(code):
    path = store_path(code)
    if not os.path.exists(path):
        raise StockError(404, "本地库中没有 %s 的数据" % code)
    os.remove(path)


def read_store(code):
    path = store_path(code)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


# ====================================================================== LLM
def ollama_status():
    try:
        data = json.loads(http_get(LLM_URL + "/api/tags", timeout=3))
        names = [m.get("name", "") for m in (data.get("models") or [])]
        return {"ollama": True, "model": MODEL,
                "model_ready": any(n.split(":")[0] == MODEL.split(":")[0] for n in names)}
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return {"ollama": False, "model": MODEL, "model_ready": False}


def ollama_chat(messages, num_predict=NUM_PREDICT):
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "options": {"num_predict": num_predict, "num_ctx": NUM_CTX, "temperature": 0.6},
    }
    try:
        text = http_post_json(LLM_URL + "/api/chat", payload, timeout=TIMEOUT_LLM)
    except urllib.error.HTTPError as e:
        raise StockError(502, "本地模型返回 %s：%s" % (e.code, e.reason))
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise StockError(503, "无法连接本地 Ollama（%s），请先启动：ollama serve 并拉取 %s"
                         % (LLM_URL, MODEL))
    try:
        data = json.loads(text)
    except ValueError:
        raise StockError(502, "本地模型返回非 JSON 数据")
    msg = (data.get("message") or {}).get("content") or ""
    if not msg.strip():
        raise StockError(502, "本地模型返回空内容")
    return msg.strip()


# ====================================================================== 诊股
def build_analyze_payload(code, days):
    quote = fetch_quotes([code])
    rows = fetch_kline(code, days)
    ind = compute_indicators(rows)
    news = None
    try:
        news = fetch_news(code, 8)
    except StockError:
        news = None  # 新闻是辅助项，失败不阻断诊股
    return quote[0], rows, ind, news


def run_analyze(code, days):
    q, rows, ind, news = build_analyze_payload(code, days)
    closes = [r["close"] for r in rows[-20:]]
    kline_tail = "\n".join(
        "%s 开%.2f 收%.2f 高%.2f 低%.2f" % (r["date"], r["open"], r["close"], r["high"], r["low"])
        for r in rows[-15:])
    news_text = "（新闻源暂不可用，仅基于行情与指标研判）"
    if news and news.get("items"):
        lines = ["- %s（%s，情绪分%d）" % (n["title"][:60], n["date"][:10], n["sentiment"])
                 for n in news["items"][:8]]
        news_text = "\n".join(lines)

    ind_text = json.dumps(ind, ensure_ascii=False)
    quote_text = json.dumps({k: v for k, v in q.items()
                             if k in ("name", "price", "prev_close", "change_pct",
                                      "turnover_pct", "pe_ttm", "pb", "total_mv_yi")},
                            ensure_ascii=False)

    system = (
        "你是 A 股研判团队，依次以五个角色输出简明研判，使用 Markdown 小节：\n"
        "【技术面分析师】基于指标数据判断趋势与关键位；\n"
        "【资金情绪分析师】基于涨跌幅、换手率与新闻标题判断市场情绪；\n"
        "【多头研究员】给出看多理由（最多3条）；\n"
        "【空头研究员】给出看空理由（最多3条）；\n"
        "【风控官】指出主要风险，强调仓位控制。\n"
        "最后三行必须严格是：\n"
        "综合评分: XX/100\n"
        "趋势判断: 偏多/震荡/偏空 三选一\n"
        "一句话结论: （20字内）\n"
        "要求：只依据给定的数据，不编造未提供的数字；语言克制，不荐股不承诺收益。"
    )
    user = (
        "股票：%s（%s）\n实时快照：%s\n\n"
        "近 15 个交易日（前复权）：\n%s\n\n"
        "技术指标（确定性计算）：%s\n近20日收盘序列：%s\n\n"
        "近期新闻：\n%s\n\n"
        "请按系统设定的五个角色与结尾三行格式输出。"
    ) % (q.get("name") or code, code, quote_text, kline_tail,
         ind_text, json.dumps([round(c, 2) for c in closes], ensure_ascii=False), news_text)

    report = ollama_chat([
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ])

    score = None
    trend = None
    m = re.search(r"综合评分[:：]\s*(\d{1,3})", report)
    if m:
        score = min(100, max(0, int(m.group(1))))
    m = re.search(r"趋势判断[:：]\s*(偏多|震荡|偏空)", report)
    if m:
        trend = m.group(1)
    return {
        "code": code,
        "name": q.get("name") or "",
        "report": report,
        "score": score,
        "trend": trend,
        "snapshot": {
            "quote": q,
            "indicators": ind,
            "news_count": len(news["items"]) if news else 0,
            "news_scope": news.get("scope") if news else None,
        },
    }


# ====================================================================== HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Stock/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # 静默常规日志；排查时去掉这行即可

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _auth(self):
        if not TOKEN:
            return True
        return (self.headers.get("X-Stock-Token") or "").strip() == TOKEN

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise StockError(400, "请求体超过 64KB 上限")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def _handle(self, fn):
        try:
            if not self._auth():
                self._send(401, {"ok": False, "message": "令牌无效"})
                return
            self._send(200, fn())
        except StockError as e:
            self._send(e.code, {"ok": False, "message": e.message})
        except (ValueError, KeyError) as e:
            self._send(400, {"ok": False, "message": "请求解析失败：%s" % e})
        except Exception as e:  # noqa: BLE001 兜底，绝不把堆栈泄漏给调用方
            self._send(500, {"ok": False, "message": "内部错误：%s" % e})

    # ---------------------------------------------------------- 路由
    def do_OPTIONS(self):  # noqa: N802
        self._send(200, {"ok": True})

    def do_GET(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = urllib.parse.parse_qs(parsed.query)

        def q1(key, default=None):
            v = qs.get(key)
            return v[0] if v else default

        if path == "/v1/health":
            self._handle(lambda: {"ok": True, "service": "htlb-stock", "port": PORT})
        elif path == "/v1/status":
            self._handle(lambda: dict(ollama_status(), store_dir=STORE_DIR,
                                      store_count=len(store_list()["items"])))
        elif path == "/v1/quote":
            self._handle(lambda: {"ok": True, "items": fetch_quotes(parse_codes(q1("codes")))})
        elif path == "/v1/kline":
            code = normalize_code(q1("code"))
            if not code:
                self._handle(lambda: (_ for _ in ()).throw(
                    StockError(400, "缺少或非法参数 code")))
            else:
                self._handle(lambda: {"ok": True, "code": code,
                                      "rows": fetch_kline(code, q1("days", 120))})
        elif path == "/v1/indicators":
            code = normalize_code(q1("code"))
            if not code:
                self._handle(lambda: (_ for _ in ()).throw(
                    StockError(400, "缺少或非法参数 code")))
            else:
                def calc():
                    rows = fetch_kline(code, q1("days", 120))
                    return {"ok": True, "code": code,
                            "kline": rows[-90:], "indicators": compute_indicators(rows)}
                self._handle(calc)
        elif path == "/v1/news":
            code = normalize_code(q1("code"))
            if not code:
                self._handle(lambda: (_ for _ in ()).throw(
                    StockError(400, "缺少或非法参数 code")))
            else:
                self._handle(lambda: dict(fetch_news(code, q1("size", 15)), ok=True, code=code))
        elif path == "/v1/store":
            self._handle(lambda: dict(store_list(), ok=True))
        else:
            self._send(404, {"ok": False, "message": "未知路径 %s" % path})

    def do_POST(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/v1/analyze":
            self._handle(self._post_analyze)
        elif path == "/v1/crawl":
            self._handle(self._post_crawl)
        else:
            self._send(404, {"ok": False, "message": "未知路径 %s" % path})

    def do_DELETE(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path.rstrip("/") == "/v1/store":
            qs = urllib.parse.parse_qs(parsed.query)
            code = normalize_code(qs.get("code", [None])[0])
            if not code:
                self._handle(lambda: (_ for _ in ()).throw(
                    StockError(400, "缺少或非法参数 code")))
            else:
                self._handle(lambda: (store_delete(code), {"ok": True})[1])
        else:
            self._send(404, {"ok": False, "message": "未知路径"})

    # ---------------------------------------------------------- POST 体
    def _post_analyze(self):
        body = self._read_body()
        code = normalize_code(str(body.get("code") or ""))
        if not code:
            raise StockError(400, "缺少或非法参数 code")
        days = max(60, min(env_int(body.get("days"), 120), MAX_KLINE_DAYS))
        result = run_analyze(code, days)
        result["ok"] = True
        return result

    def _post_crawl(self):
        body = self._read_body()
        code = normalize_code(str(body.get("code") or ""))
        if not code:
            raise StockError(400, "缺少或非法参数 code")
        result = crawl_store(code, body.get("days"))
        result["ok"] = True
        return result


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    os.makedirs(STORE_DIR, exist_ok=True)
    print("HTLB-Stock listening on http://%s:%d (model=%s, store=%s)"
          % (HOST, PORT, MODEL, STORE_DIR), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
