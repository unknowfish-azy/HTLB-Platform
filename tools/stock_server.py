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
import hashlib
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import gzip
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    from mcp_browser import BROWSER, browser_status
except ImportError:  # 浏览器 MCP 模块缺失时静默降级为纯 HTTP 数据链
    BROWSER = None
    browser_status = lambda: {"enabled": False, "ready": False,
                              "last_error": "mcp_browser 模块未找到"}

try:
    import stock_memory  # 自学习记忆库（决策留痕/收益回填/反思反哺）
except ImportError:  # 记忆库缺失时静默降级：选股主流程不受影响
    stock_memory = None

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


# 浏览器（Playwright MCP）增强：只用于新闻正文与新闻源兜底，失败不影响主流程
BROWSER_NEWS = os.environ.get("HTLB_STOCK_BROWSER_NEWS", "true").strip().lower() not in (
    "0", "false", "no", "off")
BROWSER_NEWS_ITEMS = max(0, min(env_int(os.environ.get("HTLB_STOCK_BROWSER_NEWS_ITEMS"), 2), 5))


# 直连 opener：urllib 默认会吃 HTTP_PROXY/HTTPS_PROXY 环境变量，托管进程若
# 继承了失效的代理配置，所有上游请求会被导向已关闭的本地端口（WinError 10061）。
# 免费行情接口本就应直连，这里显式清空代理链。
_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url, timeout=TIMEOUT_HTTP, encoding="utf-8",
             referer="https://gu.qq.com/"):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate",
        "Referer": referer,
    })
    with _DIRECT.open(req, timeout=timeout) as resp:
        raw = resp.read()
        enc = (resp.headers.get("Content-Encoding") or "").lower()
    # 东财 emweb F10 等接口会强制 gzip，不解压会让 json.loads 直接失败
    if enc == "gzip" and raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except (OSError, EOFError):
            pass
    elif enc == "deflate":
        try:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        except zlib.error:
            pass
    return raw.decode(encoding, errors="replace")


def http_post_json(url, payload, timeout):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={
        "Content-Type": "application/json",
        "User-Agent": UA,
    }, method="POST")
    with _DIRECT.open(req, timeout=timeout) as resp:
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


# ---------------------------------------------------------------- 大盘 / 资金 / 行业
INDEX_CODES = ("sh000001", "sz399001", "sz399006", "sh000300")
INDEX_LABELS = {"sh000001": "上证指数", "sz399001": "深证成指",
                "sz399006": "创业板指", "sh000300": "沪深300"}


# ---------------------------------------------------------------- 名称→代码
# 聊天里用户习惯说「茅台怎么样」而不是 600519。名称解析放在服务端做，
# 与行情/指标共用同一套 normalize_code 口径，避免各调用方各自维护映射表。
_LOOKUP_CACHE = {}      # 关键词 -> (过期时间, items)
_LOOKUP_TTL = 600       # 10 分钟；名称映射极少变化，不值得每次打上游


def lookup_stocks(name, limit=3):
    """中文名称/简称 → 股票代码（新浪 suggest 接口，进程内缓存 10 分钟）。"""
    key = (name or "").strip()
    if not key:
        raise StockError(400, "缺少参数 name")
    now = time.time()
    cached = _LOOKUP_CACHE.get(key)
    if cached and cached[0] > now:
        return cached[1]
    url = ("https://suggest3.sinajs.cn/suggest/type=11,12,13,14,15&key=%s"
           % urllib.parse.quote(key))
    try:
        text = http_get(url, timeout=2.5, encoding="gbk",
                        referer="https://finance.sina.com.cn/")
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as e:
        raise StockError(502, "股票名称检索失败（新浪 suggest）：%s" % e)
    m = re.search(r'="(.*)"', text, re.S)
    items, seen = [], set()
    for row in (m.group(1).split(";") if m else []):
        parts = row.split(",")
        if len(parts) < 4:
            continue
        name_cn = parts[0].strip()
        symbol = parts[3].strip().lower()
        # 代码必须从带交易所前缀的 symbol 推，parts[2] 只有 6 位，推不出沪深
        code = normalize_code(symbol) or normalize_code(parts[2])
        if not code or not name_cn or not re.match(r"^(sh|sz)\d{6}$", symbol or ""):
            continue
        num = symbol[2:]
        # 只收沪深个股：剔除 sh000xxx/399xxx 指数、5xxxxx 基金与 sz399xxx 指数
        if symbol.startswith("sh") and not num.startswith(
                ("600", "601", "603", "605", "688", "689")):
            continue
        if symbol.startswith("sz") and not num.startswith(
                ("000", "001", "002", "003", "300", "301")):
            continue
        if code in seen:
            continue
        seen.add(code)
        items.append({"code": code, "symbol": symbol, "name": name_cn})
        if len(items) >= limit:
            break
    _LOOKUP_CACHE[key] = (now + _LOOKUP_TTL, items)
    if len(_LOOKUP_CACHE) > 200:  # 简单防膨胀：清理过期键
        for k in [k for k, v in _LOOKUP_CACHE.items() if v[0] <= now]:
            _LOOKUP_CACHE.pop(k, None)
    return items


def fetch_indices():
    """大盘环境：主要指数涨跌幅，用于诊股时判断系统性风险。"""
    try:
        quotes = fetch_quotes(list(INDEX_CODES))
    except StockError:
        return []
    out = []
    for q in quotes:
        code = q.get("code")
        if code not in INDEX_LABELS or "price" not in q:
            continue
        out.append({
            "code": code,
            "name": INDEX_LABELS[code],
            "price": q.get("price"),
            "change_pct": q.get("change_pct"),
            "amount_wan": q.get("amount_wan"),
        })
    return out


def _eastmoney_secid(code):
    """sh600519 → 1.600519；sz000001 → 0.000001。"""
    if code.startswith("sh"):
        return "1." + code[2:]
    if code.startswith("sz"):
        return "0." + code[2:]
    return None


def fetch_fund_flow(code, days=5):
    """资金流：优先东财历史日线，失败降级新浪当日快照（单位万元）。

    东财 push2his 对 urllib 已出现 RemoteDisconnected（风控/TLS 指纹），
    故增加新浪兜底：只给当日主力/各档净额，字段结构保持一致。
    """
    em = _fund_flow_eastmoney(code, days)
    if em:
        return em
    return _fund_flow_sina(code)


def _fund_flow_eastmoney(code, days):
    secid = _eastmoney_secid(code)
    if not secid:
        return None
    url = ("https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?"
           "lmt=%d&klt=101&secid=%s&fields1=f1,f2,f3,f7"
           "&fields2=f51,f52,f53,f54,f55,f56" % (max(1, days), secid))
    try:
        data = json.loads(http_get(url))
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None
    klines = ((data.get("data") or {}).get("klines")) or []
    rows = []
    for line in klines:
        parts = str(line).split(",")
        if len(parts) < 6:
            continue
        try:
            rows.append({
                "date": parts[0],
                "main": round(float(parts[1]) / 1e4, 1),
                "small": round(float(parts[2]) / 1e4, 1),
                "medium": round(float(parts[3]) / 1e4, 1),
                "large": round(float(parts[4]) / 1e4, 1),
                "super_large": round(float(parts[5]) / 1e4, 1),
            })
        except ValueError:
            continue
    if not rows:
        return None
    return {
        "days": len(rows),
        "main_today_wan": rows[-1]["main"],
        "main_sum_wan": round(sum(r["main"] for r in rows), 1),
        "super_large_today_wan": rows[-1]["super_large"],
        "large_today_wan": rows[-1]["large"],
        "rows": rows,
        "source": "eastmoney",
    }


def _fund_flow_sina(code):
    """新浪个股资金流当日快照：r0 超大单 / r1 大单 / r2 中单 / r3 小单。"""
    url = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           "MoneyFlow.ssi_ssfx_flzjtj?daima=" + code)
    try:
        data = json.loads(http_get(url, referer="https://finance.sina.com.cn/"))
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None
    if not isinstance(data, dict):
        return None

    def net_wan(k):
        try:
            return round((float(data["%s_in" % k]) - float(data["%s_out" % k])) / 1e4, 1)
        except (KeyError, TypeError, ValueError):
            return None

    try:
        main_wan = round(float(data.get("netamount") or 0) / 1e4, 1)
    except (TypeError, ValueError):
        main_wan = None
    if main_wan is None:
        sup, big = net_wan("r0"), net_wan("r1")
        if sup is None and big is None:
            return None
        main_wan = round((sup or 0) + (big or 0), 1)
    date = time.strftime("%Y-%m-%d")
    return {
        "days": 1,
        "main_today_wan": main_wan,
        "main_sum_wan": main_wan,
        "super_large_today_wan": net_wan("r0"),
        "large_today_wan": net_wan("r1"),
        "rows": [{"date": date, "main": main_wan,
                  "super_large": net_wan("r0"), "large": net_wan("r1"),
                  "medium": net_wan("r2"), "small": net_wan("r3")}],
        "source": "sina",
    }


def fetch_profile(code):
    """东财 F10 核心题材：所属板块链（行业/地域）+ 核心题材关键词。"""
    market = "SH" if code.startswith("sh") else "SZ"
    url = ("https://emweb.securities.eastmoney.com/PC_HSF10/CoreConception/"
           "PageAjax?code=%s%s" % (market, code[2:]))
    try:
        data = json.loads(http_get(url, referer="https://emweb.securities.eastmoney.com/"))
    except (urllib.error.URLError, OSError, TimeoutError, ValueError):
        return None
    boards = [str(b.get("BOARD_NAME") or "").strip()
              for b in (data.get("ssbk") or []) if b.get("BOARD_NAME")]
    if not boards:
        return None
    concepts = []
    for it in (data.get("hxtc") or []):
        kw = str(it.get("KEYWORD") or "").strip()
        if kw and kw not in ("经营范围", "主营业务") and kw not in concepts:
            concepts.append(kw)
    industry = [b for b in boards if not b.endswith("板块")][:3]
    region = [b for b in boards if b.endswith("板块")][:1]
    return {
        "industry": " / ".join(industry),
        "region": region[0] if region else "",
        "concepts": concepts[:8],
        "boards": boards[:8],
        "source": "eastmoney_f10",
    }


def fetch_kline(code, days):
    """新浪前复权日 K：[{day, open, close, high, low, volume}, ...]。

    腾讯源（web.ifzq.gtimg.cn / ifzq.gtimg.cn）已连续两次对同路径返回 501，
    属上游风控/下线。换用新浪 CN_MarketData.getKLineData，稳定且直接返回
    前复权日 K JSON。字段全为字符串，需 float/int 转换。
    """
    days = max(20, min(env_int(days, 120), MAX_KLINE_DAYS))
    # 新浪 scale=240 日 K，前复权（接口默认即前复权），datalen 直接取 days
    url = ("https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           "CN_MarketData.getKLineData?symbol=%s&scale=240&ma=no&datalen=%d"
           % (code, days))
    try:
        text = http_get(url, encoding="gbk", referer="https://finance.sina.com.cn/")
        data = json.loads(text)
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise StockError(502, "K线源（新浪）请求失败：%s" % e)
    except ValueError:
        raise StockError(502, "K线源（新浪）返回非 JSON 数据")
    if not isinstance(data, list) or not data:
        raise StockError(422, "K线源未返回 %s 的日 K 数据（代码可能不存在或已退市）" % code)
    out = []
    for r in data:
        try:
            out.append({
                "date": str(r.get("day") or ""),
                "open": float(r.get("open") or 0),
                "close": float(r.get("close") or 0),
                "high": float(r.get("high") or 0),
                "low": float(r.get("low") or 0),
                "volume": float(r.get("volume") or 0),
            })
        except (ValueError, TypeError):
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
    # 最后兜底：用浏览器打开东财新闻搜索页（JSON 接口失效时仍能拿到个股新闻）
    try:
        items = _news_from_browser(code, size)
        if items:
            return {"items": items, "scope": "stock", "source": "browser_eastmoney"}
    except StockError as e:
        errors.append("browser: %s" % e.message)
    except Exception as e:  # noqa: BLE001 浏览器异常一律降级
        errors.append("browser: %s" % e)
    raise StockError(502, "新闻源暂不可用（%s）" % "; ".join(errors))


def _news_from_browser(code, size):
    """浏览器兜底：打开东财新闻搜索页，从渲染后的 DOM 抽取个股新闻链接。"""
    if BROWSER is None or not BROWSER.status().get("enabled"):
        raise StockError(502, "浏览器 MCP 未启用")
    keyword = code[2:]
    url = "https://so.eastmoney.com/news/s?keyword=" + urllib.parse.quote(keyword)
    try:
        links = BROWSER.search_titles(url, max_items=80, timeout=40)
    except Exception as e:  # noqa: BLE001
        raise StockError(502, "浏览器抓取失败：%s" % e)
    out = []
    seen = set()
    for x in links:
        href = str(x.get("h") or "")
        title = re.sub(r"\s+", " ", str(x.get("t") or "")).strip()
        if len(title) < 10 or title in seen:
            continue
        if "eastmoney.com" not in href or not ("/a/" in href or "/news/" in href):
            continue
        seen.add(title)
        out.append({
            "title": title,
            "url": href,
            "source": "东方财富（浏览器）",
            "date": "",
            "sentiment": score_sentiment(title),
            "via": "browser",
        })
        if len(out) >= size:
            break
    return out


def enrich_news(news):
    """用浏览器抓头部新闻的正文摘要，给模型补事实细节；失败保持标题级数据。"""
    if not news or not BROWSER_NEWS or BROWSER is None or BROWSER_NEWS_ITEMS <= 0:
        return news
    if not BROWSER.status().get("enabled"):
        return news
    used = 0
    for item in (news.get("items") or []):
        if used >= BROWSER_NEWS_ITEMS:
            break
        url = str(item.get("url") or "")
        if not url.startswith("http"):
            continue
        try:
            text = BROWSER.fetch_text(url, max_chars=420, timeout=35)
        except Exception as e:  # noqa: BLE001 浏览器失败不阻断诊股
            news["browser_error"] = str(e)[:120]
            break
        if text and len(text) >= 40:
            item["summary"] = text[:300]
            item["via_browser"] = True
            used += 1
    news["browser_used"] = used
    return news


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
def _fmt_pct(v):
    try:
        return "%+.2f%%" % float(v)
    except (TypeError, ValueError):
        return "-"


def _fmt_num(v):
    try:
        return "%.1f" % float(v)
    except (TypeError, ValueError):
        return "-"


def build_analyze_payload(code, days):
    quote = fetch_quotes([code])
    rows = fetch_kline(code, days)
    ind = compute_indicators(rows)
    indices = fetch_indices()
    fund = fetch_fund_flow(code, 5)
    profile = fetch_profile(code)
    news = None
    try:
        news = enrich_news(fetch_news(code, 8))
    except StockError:
        news = None  # 新闻是辅助项，失败不阻断诊股
    return quote[0], rows, ind, news, indices, fund, profile


def run_analyze(code, days, cache_ttl=3600, extra=None):
    """诊股（多角色研判）。

    内置 **prompt 缓存**：把传入 ollama_chat 的 (system, user) 内容拼接后做
    SHA1 作为 key，结果落盘 ``datasets/stock/cache/analyze/<key>.json``。
    同一只股票只要 kline 末尾 15 条 + news 标题 + 大盘没显著变化，后续调用
    就能直接秒级命中。Ollama 不可用时若缓存命中也能返回有效结果。

    缓存默认 1 小时 TTL（可通过 cache_ttl 参数覆盖，Agent 轮次用 30 分钟）。
    extra 为可选的历史复盘教训文本（选股 Agent 注入），不进缓存 key——
    教训是慢变量，缓存命中的旧报告不含最新教训可接受。
    """
    # --- 拼 prompt（和 ollama_chat 里用的 system/user 文本完全一致） ---
    q, rows, ind, news, indices, fund, profile = build_analyze_payload(code, days)
    closes = [r["close"] for r in rows[-20:]]
    kline_tail = "\n".join(
        "%s 开%.2f 收%.2f 高%.2f 低%.2f" % (r["date"], r["open"], r["close"], r["high"], r["low"])
        for r in rows[-15:])
    news_text = "（新闻源暂不可用，仅基于行情与指标研判）"
    if news and news.get("items"):
        lines = []
        for n in news["items"][:8]:
            line = "- %s（%s，情绪分%d）" % (n["title"][:60], (n["date"] or "")[:10], n["sentiment"])
            if n.get("summary"):
                line += "｜正文摘要：%s" % n["summary"][:120]
            lines.append(line)
        news_text = "\n".join(lines)

    market_text = "（大盘指数暂不可用）"
    if indices:
        market_text = "；".join(
            "%s %s（%s）" % (i["name"], i.get("price"), _fmt_pct(i.get("change_pct")))
            for i in indices if i.get("price") is not None)

    fund_text = "（资金流数据暂不可用）"
    if fund:
        fund_text = ("今日主力净流入 %s 万元，近%d日合计 %s 万元；"
                     "今日超大单 %s 万元、大单 %s 万元"
                     % (_fmt_num(fund["main_today_wan"]), fund["days"],
                        _fmt_num(fund["main_sum_wan"]),
                        _fmt_num(fund["super_large_today_wan"]),
                        _fmt_num(fund["large_today_wan"])))

    profile_text = "（行业资料暂不可用）"
    if profile:
        bits = []
        if profile.get("industry"):
            bits.append("行业：%s" % profile["industry"])
        if profile.get("region"):
            bits.append("地域：%s" % profile["region"])
        if profile.get("concepts"):
            bits.append("概念：%s" % "、".join(profile["concepts"][:6]))
        if bits:
            profile_text = "；".join(bits)

    ind_text = json.dumps(ind, ensure_ascii=False)
    quote_text = json.dumps({k: v for k, v in q.items()
                             if k in ("name", "price", "prev_close", "change_pct",
                                      "turnover_pct", "pe_ttm", "pb", "total_mv_yi")},
                            ensure_ascii=False)

    system = (
        "你是 A 股研判团队，依次以五个角色输出简明研判，使用 Markdown 小节：\n"
        "【技术面分析师】基于指标数据判断趋势与关键位；\n"
        "【资金情绪分析师】结合涨跌幅、换手率、主力资金净流入与新闻标题/摘要判断情绪；\n"
        "【多头研究员】给出看多理由（最多3条）；\n"
        "【空头研究员】给出看空理由（最多3条）；\n"
        "【风控官】结合大盘环境与行业板块指出主要风险，强调仓位控制。\n"
        "最后三行必须严格是：\n"
        "综合评分: XX/100\n"
        "趋势判断: 偏多/震荡/偏空 三选一\n"
        "一句话结论: （20字内）\n"
        "要求：只依据给定的数据，不编造未提供的数字；语言克制，不荐股不承诺收益。"
    )
    user = (
        "股票：%s（%s）\n实时快照：%s\n行业与板块：%s\n大盘环境：%s\n"
        "资金流：%s\n\n"
        "近 15 个交易日（前复权）：\n%s\n\n"
        "技术指标（确定性计算）：%s\n近20日收盘序列：%s\n\n"
        "近期新闻：\n%s\n\n"
        "请按系统设定的五个角色与结尾三行格式输出。"
    ) % (q.get("name") or code, code, quote_text, profile_text, market_text,
         fund_text, kline_tail, ind_text,
         json.dumps([round(c, 2) for c in closes], ensure_ascii=False), news_text)
    if extra:
        user += ("\n\n历史复盘参考（往期同股决策的收益回填教训，仅作交叉验证参考，"
                 "不必采纳）：\n%s\n" % extra)

    # --- 缓存查询 ---
    # SHA1 key 只包含 **慢变字段**（K线+技术指标+行业概念+代码）。
    # 实时字段（新闻、大盘、今日资金流、quote 实时价）不进 key——它们太频繁变，
    # 每次跑都换 key 会导致缓存永远不命中。
    cache_key_input = json.dumps({
        "code": code,
        "kline_tail": kline_tail,
        "indicators_signals": ind.get("signals"),
        "profile": profile,
        # closes 也是慢变（跟 K 线同步）
        "closes_last20": [round(c, 2) for c in closes],
    }, ensure_ascii=False, sort_keys=True)
    cache_dir = os.path.join(_ROOT, "datasets", "stock", "cache", "analyze")
    prompt_hash = hashlib.sha1(cache_key_input.encode("utf-8")).hexdigest()
    cache_path = os.path.join(cache_dir, prompt_hash + ".json")
    cached = None
    if os.path.exists(cache_path):
        try:
            mtime = os.path.getmtime(cache_path)
            if time.time() - mtime <= cache_ttl:
                with open(cache_path, "r", encoding="utf-8") as f:
                    cached = json.load(f)
        except (OSError, ValueError):
            cached = None

    if cached and cached.get("report"):
        # 命中缓存，直接返回（给调用方看这是缓存）
        out = dict(cached)
        out["from_cache"] = True
        return out

    # --- 调用 LLM（Ollama 不可用时若还有过期缓存则降级返回） ---
    try:
        report = ollama_chat([
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ])
    except StockError:
        if cached and cached.get("report"):
            out = dict(cached)
            out["from_cache"] = True
            out["cache_expired"] = True
            return out
        raise

    # --- 解析 + 缓存写入 ---
    score = None
    trend = None
    m = re.search(r"综合评分[:：]\s*(\d{1,3})", report)
    if m:
        score = min(100, max(0, int(m.group(1))))
    m = re.search(r"趋势判断[:：]\s*(偏多|震荡|偏空)", report)
    if m:
        trend = m.group(1)
    fund_view = None
    if fund:
        fund_view = {k: fund.get(k) for k in
                     ("days", "main_today_wan", "main_sum_wan",
                      "super_large_today_wan", "large_today_wan", "source")}
    result = {
        "code": code,
        "name": q.get("name") or "",
        "report": report,
        "score": score,
        "trend": trend,
        "snapshot": {
            "quote": q,
            "indicators": ind,
            "market": indices,
            "fund_flow": fund_view,
            "profile": profile,
            "news_count": len(news["items"]) if news else 0,
            "news_scope": news.get("scope") if news else None,
            "news_source": news.get("source") if news else None,
            "news_browser_used": (news or {}).get("browser_used", 0),
            "browser": browser_status(),
        },
        "from_cache": False,
        "cached_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    # 落盘缓存（原子写）
    try:
        os.makedirs(cache_dir, exist_ok=True)
        tmp = cache_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False)
        os.replace(tmp, cache_path)
    except OSError:
        pass  # 缓存写入失败不影响主流程

    return result


# ====================================================================== 选股 Agent
# 无人值守选股：后台调度线程在交易时段按间隔自动运行，也可手动触发。
# 两阶段漏斗：
#   阶段一（确定性，不调模型）——新浪行情中心按成交额取热门池，逐只拉日 K
#           计算指标并量化打分（均线/MACD/RSI/KDJ/BOLL/涨跌幅/换手/主力资金），
#           筛出 Top N；
#   阶段二（独立思考，调本地 Ollama）——对头部候选复用 run_analyze 的多角色
#           推演（技术面→资金情绪→多空→风控），产出评分/趋势/一句话结论。
# 结果落盘 datasets/stock_agent/<run_id>.json + latest.json，读接口只读文件，
# 绝不触发任何抓取；所有外部失败一律降级，Agent 崩溃不影响其他端点。
AGENT_ENABLED = os.environ.get("HTLB_STOCK_AGENT_ENABLED", "true").strip().lower() not in (
    "0", "false", "no", "off")
AGENT_DIR = os.environ.get("HTLB_STOCK_AGENT_DIR",
                           os.path.join(_ROOT, "datasets", "stock_agent"))
AGENT_INTERVAL_MIN = max(5, env_int(os.environ.get("HTLB_STOCK_AGENT_INTERVAL_MIN"), 30))
AGENT_POOL_PAGES = max(1, min(env_int(os.environ.get("HTLB_STOCK_AGENT_PAGES"), 3), 5))
AGENT_SCREEN_SIZE = max(10, min(env_int(os.environ.get("HTLB_STOCK_AGENT_SCREEN"), 60), 150))
AGENT_PICKS = max(3, min(env_int(os.environ.get("HTLB_STOCK_AGENT_PICKS"), 10), 20))
AGENT_LLM_TOP = max(0, min(env_int(os.environ.get("HTLB_STOCK_AGENT_LLM_TOP"), 5), 10))
AGENT_KEEP_RUNS = 40          # 历史运行文件保留上限
AGENT_MIN_AMOUNT_WAN = 8000   # 热门池过滤：当日成交额低于 8000 万直接跳过（流动性）
# 内存背压阈值：系统可用物理内存低于该值（MB）时本轮跳过 LLM 推演只出量化分，
# 从根上杜绝「Windows 内存耗尽直接 kill 进程」。可用 HTLB_STOCK_MIN_AVAIL_MB 覆盖。
AGENT_MIN_AVAIL_MB = max(300, env_int(os.environ.get("HTLB_STOCK_MIN_AVAIL_MB"), 900))

_AGENT = {
    "running": False,
    "trigger": None,
    "started_at": None,
    "progress": {"stage": "idle", "done": 0, "total": 0, "note": ""},
    "last_run": None,          # 最近一次完成运行的摘要
    "last_error": None,
    "last_started": 0.0,       # epoch，用于调度间隔判断
    "runs": 0,
    "next_run_at": None,
}
_agent_lock = threading.Lock()


def _agent_progress(stage, done=0, total=0, note=""):
    _AGENT["progress"] = {"stage": stage, "done": done, "total": total, "note": note}


def fetch_hot_pool(num=AGENT_SCREEN_SIZE + 10):
    """新浪行情中心：沪深 A 股按成交额降序的热门池（确定性数据源，不调模型）。

    只拉 **1 页**，num 取 AGENT_SCREEN_SIZE + 10（留一点 ST/退市过滤后的余量）。
    多页并不能显著提高筛选质量（成交额 60 名之后的股票本来就会被筛掉），
    但会多两次 HTTP 往返和冗余 JSON 解析。
    """
    out = []
    seen = set()
    url = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           "Market_Center.getHQNodeData?page=1&num=%d&sort=amount&asc=0"
           "&node=hs_a&symbol=&_s_r_a=page" % num)
    try:
        data = json.loads(http_get(url, referer="https://finance.sina.com.cn/"))
    except (urllib.error.URLError, OSError, TimeoutError, ValueError) as e:
        raise StockError(502, "热门池数据源（新浪）请求失败：%s" % e)
    if not isinstance(data, list) or not data:
        raise StockError(502, "热门池为空：数据源（新浪）未返回有效股票列表")
    for it in data:
        code = str(it.get("symbol") or "").lower()
        if not re.match(r"^(sh|sz)\d{6}$", code) or code in seen:
            continue
        name = str(it.get("name") or "").strip()
        if not name or "ST" in name.upper() or "退" in name:
            continue
        try:
            trade = float(it.get("trade") or 0)
            amount_wan = round(float(it.get("amount") or 0) / 1e4, 1)
        except (TypeError, ValueError):
            continue
        if trade <= 0 or amount_wan < AGENT_MIN_AMOUNT_WAN:
            continue
        seen.add(code)
        out.append({
            "code": code,
            "name": name,
            "price": trade,
            "change_pct": float(it.get("changepercent") or 0),
            "turnover_pct": float(it.get("turnoverratio") or 0),
            "amount_wan": amount_wan,
        })
    if not out:
        raise StockError(502, "热门池为空：数据源（新浪）未返回有效股票列表")
    return out


def _tag_weight_adjust(tags, tw):
    """反思权重反哺：对 tags 求权重和，封顶 ±2（与 stock_memory 反思规则配套）。"""
    if not tw:
        return 0.0
    return round(max(-2.0, min(2.0, sum(tw.get(t, 0.0) for t in tags))), 2)


def quant_score(item, ind, fund, tag_weights=None):
    """阶段一确定性打分：同一输入必得同一结果，不调大模型。

    tag_weights 为反思层产出的保守反哺权重（低胜率 tag 降权封顶 -2、
    高胜率加权封顶 +2，由 stock_memory.write_reflections 幂等重算）。
    """
    score = 0
    tags = []
    sigs = {s["name"]: s["state"] for s in ind.get("signals") or []}

    ma = sigs.get("均线")
    if ma == "多头排列":
        score += 3
        tags.append("均线多头")
    elif ma == "空头排列":
        score -= 3

    macd = sigs.get("MACD")
    if macd == "金叉":
        score += 3
        tags.append("MACD金叉")
    elif macd == "多头区间":
        score += 1
    elif macd == "死叉":
        score -= 2

    rsi = sigs.get("RSI14")
    if rsi == "超卖":
        score += 1
        tags.append("RSI超卖")
    elif rsi == "超买":
        score -= 1
        tags.append("RSI超买")

    boll = sigs.get("BOLL")
    if boll in ("中上轨", "上轨上方"):
        score += 1
    elif boll == "下轨下方":
        score -= 1

    if sigs.get("KDJ") == "K 在 D 上方":
        score += 1

    cp = item.get("change_pct")
    if isinstance(cp, (int, float)):
        if 0 < cp <= 6:
            score += 1
            tags.append("温和上涨")
        elif cp > 9.5:
            score -= 2
            tags.append("已涨停")
        elif cp < -5:
            score -= 2
            tags.append("大跌")

    to = item.get("turnover_pct")
    if isinstance(to, (int, float)) and 2 <= to <= 15:
        score += 1
        tags.append("换手健康")

    if fund and isinstance(fund.get("main_today_wan"), (int, float)):
        if fund["main_today_wan"] > 0:
            score += 2
            tags.append("主力净流入")
        elif fund["main_today_wan"] < -3000:
            score -= 1

    # 自学习反哺：历史低胜率 tag 降权 / 高胜率加权（无反思数据时恒为 0，行为不变）
    if tag_weights:
        score += _tag_weight_adjust(tags, tag_weights)

    return score, tags


def _in_trading_hours(now=None):
    t = time.localtime(time.time() if now is None else now)
    if t.tm_wday >= 5:
        return False
    hm = t.tm_hour * 100 + t.tm_min
    return (930 <= hm <= 1130) or (1300 <= hm <= 1505)


def _sys_avail_mb():
    """系统可用物理内存（MB）——内存背压守卫的探测端。

    纯 ctypes 调 GlobalMemoryStatusEx（Win32，无第三方依赖）；失败返回 None
    （探测不到就不拦截，保持与旧行为一致）。
    """
    try:
        import ctypes

        class _MS(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64),
            ]

        ms = _MS()
        ms.dwLength = ctypes.sizeof(_MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            return ms.ullAvailPhys / (1024.0 * 1024.0)
    except Exception:  # noqa: BLE001
        return None
    return None


def _agent_run_once(trigger):
    from concurrent.futures import ThreadPoolExecutor, as_completed

    run_id = time.strftime("%Y%m%d_%H%M%S")
    started = time.time()

    _agent_progress("pool", 0, 1, "正在拉取热门池…")
    pool = fetch_hot_pool()
    candidates = pool[:AGENT_SCREEN_SIZE]

    # ---------------- 阶段一：量化初筛（并发拉数据，顺序算分）
    _agent_progress("screen", 0, len(candidates), "并发拉取 %d 只数据…" % len(candidates))

    def _fetch_one(item):
        """单只数据拉取（kline + fund_flow），失败返回 None 让上层跳过。"""
        code = item["code"]
        try:
            rows = fetch_kline(code, 120)
        except StockError:
            return None
        try:
            fund = fetch_fund_flow(code, 5)
        except Exception:  # noqa: BLE001 资金流失败不阻断
            fund = None
        return item, rows, fund

    # 并发拉取数据（max_workers 平衡速度与行情源礼貌节奏）
    workers = max(3, min(AGENT_SCREEN_SIZE, 8))
    fetched = {}  # code -> (item, rows, fund)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {ex.submit(_fetch_one, it): it for it in candidates}
        done_count = 0
        for fut in as_completed(futures):
            done_count += 1
            item = futures[fut]
            _agent_progress("screen", done_count, len(candidates),
                            "拉取 %s" % item["name"])
            try:
                res = fut.result()
            except Exception:  # noqa: BLE001 单只异常不影响整体
                res = None
            if res is not None:
                fetched[item["code"]] = res

    # 顺序计算指标并打分（compute_indicators 内部可能无全局状态，保持简单稳妥）
    # 反思权重反哺（保守封顶 ±2）；strategy_ver 随权重与 prompt 自进化文本变化
    tw = stock_memory.tag_weights() if stock_memory else {}
    guidance = stock_memory.active_prompt() if stock_memory else None
    sver = stock_memory.strategy_version(tw, guidance) if stock_memory else "v1-base"
    scored = []
    for i, item in enumerate(candidates):
        hit = fetched.get(item["code"])
        if hit is None:
            continue
        it, rows, fund = hit
        ind = compute_indicators(rows)
        score, tags = quant_score(it, ind, fund, tag_weights=tw)
        scored.append({
            "code": it["code"],
            "name": it["name"],
            "price": it["price"],
            "change_pct": it["change_pct"],
            "turnover_pct": it["turnover_pct"],
            "amount_wan": it["amount_wan"],
            "quant_score": score,
            "tags": tags,
            "signals": ind.get("signals") or [],
            "last_date": ind.get("last_date"),
            "weight_adj": _tag_weight_adjust(tags, tw),
        })

    scored.sort(key=lambda x: (-x["quant_score"], -(x["amount_wan"] or 0)))
    picks = scored[:AGENT_PICKS]

    # ---------------- 阶段二：LLM 独立思考精选
    # 串行跑，但 run_analyze 内置 prompt 缓存：同一股票同一天 K 线没变化就秒级返回。
    # 用串行而非 ThreadPoolExecutor 是因为 16GB 机器跑并发 ThreadPoolExecutor +
    # Ollama 会触发 OOM，缓存命中后 5 只串行也就几秒，足够快。
    llm_picks = picks[:AGENT_LLM_TOP]
    # 内存背压守卫：推理前探测系统可用内存，低于阈值本轮整体跳过 LLM 只出量化分
    # （下轮 K 线没变会走缓存补上推演）。探测失败（None）不拦截。
    avail_mb = _sys_avail_mb()
    skip_llm = avail_mb is not None and avail_mb < AGENT_MIN_AVAIL_MB
    if skip_llm:
        _agent_progress("llm", 0, len(llm_picks),
                        "可用内存 %.0fMB <%dMB，本轮跳过 LLM" % (avail_mb, AGENT_MIN_AVAIL_MB))
    for i, pick in enumerate(llm_picks):
        _agent_progress("llm", i + 1, len(llm_picks), "推演 %s" % pick["name"])
        if skip_llm:
            pick["llm"] = None
            pick["llm_error"] = ("系统可用内存不足（%.0fMB<%dMB），本轮跳过 LLM 推演"
                                 % (avail_mb, AGENT_MIN_AVAIL_MB))
            continue
        try:
            # 历史教训 + prompt 自进化指令注入（失败不影响推演）；
            # 两者都是慢变量，不进 prompt 缓存 key
            extra = None
            if stock_memory is not None:
                try:
                    parts = []
                    if guidance:
                        parts.append("[策略自进化指令] %s" % guidance["text"])
                    lessons = stock_memory.retrieve(
                        code=pick["code"], k=3,
                        query="%s %s" % (pick.get("name") or "",
                                         " ".join(pick.get("tags") or [])))
                    if lessons:
                        parts.extend("- %s" % s for s in lessons)
                    if parts:
                        extra = "\n".join(parts)
                except Exception:  # noqa: BLE001
                    extra = None
            rep = run_analyze(pick["code"], 120, cache_ttl=1800, extra=extra)
            conclusion = None
            m = re.search(r"一句话结论[:：]\s*(.+)", rep.get("report") or "")
            if m:
                conclusion = m.group(1).strip()[:60]
            pick["llm"] = {
                "score": rep.get("score"),
                "trend": rep.get("trend"),
                "conclusion": conclusion,
                "report": rep.get("report"),
                "from_cache": rep.get("from_cache", False),
                "cache_expired": rep.get("cache_expired", False),
            }
        except StockError as e:
            pick["llm"] = None
            pick["llm_error"] = e.message
        except Exception as e:  # noqa: BLE001 单只失败不影响整轮
            pick["llm"] = None
            pick["llm_error"] = str(e)[:120]

    # LLM 评分自校准：历史 llm_score 与真实收益相关性 → 排序可靠性因子。
    # |factor-1| < 0.1 视为中性，LLM 分不进排名（维持纯量化排序）；达到阈值后
    # 按 (llm_score-50) 方向修正，llm_adj 与 weight_adj 同样封顶 ±2。
    llm_calib = stock_memory.llm_reliability() if stock_memory else None
    llm_factor = (llm_calib or {}).get("factor") or 1.0
    if abs(llm_factor - 1.0) >= 0.1:
        for p in picks:
            ls = (p.get("llm") or {}).get("score")
            if isinstance(ls, (int, float)):
                p["llm_adj"] = round(
                    max(-2.0, min(2.0, (ls - 50) / 10.0 * (llm_factor - 1.0) * 2.0)), 2)
        picks.sort(key=lambda x: -((x["quant_score"] or 0)
                                   + (x.get("weight_adj") or 0)
                                   + (x.get("llm_adj") or 0)))

    _agent_progress("save", 0, 1, "正在落盘…")
    result = {
        "ok": True,
        "run_id": run_id,
        "trigger": trigger,
        "started_at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_sec": round(time.time() - started, 1),
        "trading_hours": _in_trading_hours(started),
        "market": fetch_indices(),
        "pool_size": len(pool),
        "screened": len(scored),
        "params": {"pages": AGENT_POOL_PAGES, "screen": AGENT_SCREEN_SIZE,
                   "picks": AGENT_PICKS, "llm_top": AGENT_LLM_TOP},
        "strategy_ver": sver,
        "llm_calibration": llm_calib,
        "llm_skipped_low_mem": bool(skip_llm),
        "picks": picks,
        "disclaimer": "AI 自动研判结果，仅供研究参考，不构成投资建议。",
    }
    _agent_save(result)
    return result


def _agent_save(result):
    os.makedirs(AGENT_DIR, exist_ok=True)
    path = os.path.join(AGENT_DIR, "%s.json" % result["run_id"])
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    os.replace(tmp, path)
    latest = os.path.join(AGENT_DIR, "latest.json")
    with open(latest + ".tmp", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    os.replace(latest + ".tmp", latest)
    # 修剪历史：只保留最近 AGENT_KEEP_RUNS 份（latest.json 不计）
    # 注意：自学习的 decisions.jsonl 与 memory.sqlite 永不修剪，run json 丢了
    # 也能从决策库重建归因。
    runs = sorted(fn for fn in os.listdir(AGENT_DIR)
                  if fn.endswith(".json") and fn != "latest.json")
    for fn in runs[:-AGENT_KEEP_RUNS]:
        try:
            os.remove(os.path.join(AGENT_DIR, fn))
        except OSError:
            pass
    # 自学习留痕：decision 表 + decisions.jsonl + 市场级记忆（失败不影响主流程）
    if stock_memory is not None:
        try:
            stock_memory.record_run(result, result.get("strategy_ver") or "v1-base")
        except Exception as e:  # noqa: BLE001 记忆库异常绝不拖垮 Agent
            try:
                stock_memory._note(e)
            except Exception:  # noqa: BLE001
                pass


def _agent_run_safe(trigger):
    try:
        _AGENT["last_started"] = time.time()
        result = _agent_run_once(trigger)
        _AGENT["last_run"] = {
            "run_id": result["run_id"],
            "trigger": trigger,
            "finished_at": result["finished_at"],
            "duration_sec": result["duration_sec"],
            "picks": len(result["picks"]),
            "top": [p["name"] for p in result["picks"][:3]],
        }
        _AGENT["last_error"] = None
    except Exception as e:  # noqa: BLE001 Agent 崩溃绝不拖垮服务
        _AGENT["last_error"] = str(e)[:200]
    finally:
        with _agent_lock:
            _AGENT["running"] = False
            _AGENT["runs"] += 1
            _AGENT["last_finished"] = time.time()
        _agent_progress("idle", 0, 0, "")
        # 本轮结束顺手补一次收益回填（后台线程，不阻塞）
        if stock_memory is not None:
            threading.Thread(target=_memory_backfill_once, daemon=True).start()


def agent_run(trigger="manual"):
    """手动触发一轮：立即返回，运行在后台线程中推进。"""
    if not AGENT_ENABLED:
        raise StockError(503, "选股 Agent 未启用（HTLB_STOCK_AGENT_ENABLED）")
    min_interval = max(30, AGENT_INTERVAL_MIN * 60 // 5)  # 至少 30s 间隔，防两轮交叠
    with _agent_lock:
        if _AGENT["running"]:
            raise StockError(409, "选股 Agent 正在运行中，请稍后刷新看进度")
        last = _AGENT.get("last_finished", 0)
        if last and time.time() - last < min_interval:
            raise StockError(409, "选股 Agent 刚跑完（%.0fs 前），请 %ds 后再试" % (time.time() - last, min_interval - (time.time() - last)))
        _AGENT["running"] = True
        _AGENT["trigger"] = trigger
        _AGENT["started_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    th = threading.Thread(target=_agent_run_safe, args=(trigger,), daemon=True)
    th.start()
    return {"started": True, "trigger": trigger,
            "started_at": _AGENT["started_at"]}


def agent_status():
    return {
        "enabled": AGENT_ENABLED,
        "running": _AGENT["running"],
        "trigger": _AGENT["trigger"],
        "started_at": _AGENT["started_at"],
        "progress": _AGENT["progress"],
        "last_run": _AGENT["last_run"],
        "last_error": _AGENT["last_error"],
        "runs": _AGENT["runs"],
        "next_run_at": _AGENT["next_run_at"],
        "in_trading_hours": _in_trading_hours(),
        "interval_min": AGENT_INTERVAL_MIN,
        "dir": AGENT_DIR,
        "params": {"pages": AGENT_POOL_PAGES, "screen": AGENT_SCREEN_SIZE,
                   "picks": AGENT_PICKS, "llm_top": AGENT_LLM_TOP},
        "llm": ollama_status(),
    }


def agent_latest():
    path = os.path.join(AGENT_DIR, "latest.json")
    if not os.path.exists(path):
        raise StockError(404, "还没有任何运行结果，点「立即运行」或等待交易时段自动调度")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise StockError(502, "读取运行结果失败：%s" % e)


def agent_history(limit=20):
    out = []
    if os.path.isdir(AGENT_DIR):
        runs = sorted((fn for fn in os.listdir(AGENT_DIR)
                       if fn.endswith(".json") and fn != "latest.json"),
                      reverse=True)
        for fn in runs[:max(1, min(limit, 50))]:
            try:
                with open(os.path.join(AGENT_DIR, fn), "r", encoding="utf-8") as f:
                    r = json.load(f)
                out.append({
                    "run_id": r.get("run_id") or fn[:-5],
                    "trigger": r.get("trigger"),
                    "finished_at": r.get("finished_at"),
                    "duration_sec": r.get("duration_sec"),
                    "pool_size": r.get("pool_size"),
                    "screened": r.get("screened"),
                    "picks": [p.get("name") for p in (r.get("picks") or [])[:5]],
                })
            except (OSError, ValueError):
                continue
    return {"items": out, "dir": AGENT_DIR}


def _memory_backfill_once():
    """单次收益回填（后台线程调用，异常吞掉，不干扰主流程）。"""
    try:
        if stock_memory is not None:
            stock_memory.backfill_outcomes()
    except Exception:  # noqa: BLE001
        pass


def _memory_scheduler():
    """记忆库常驻线程：启动 60s 后首次回填，此后每小时回填、每 7 天反思重算、
    每日淘汰 short 层过期记忆（prune_memory）。"""
    if stock_memory is None:
        return
    time.sleep(60)
    last_reflect = 0.0
    last_prune = 0.0
    while True:
        try:
            stock_memory.backfill_outcomes()
            now = time.time()
            if now - last_reflect >= 7 * 86400:
                stock_memory.write_reflections()
                last_reflect = now
            if now - last_prune >= 86400:
                stock_memory.prune_memory()
                last_prune = now
        except Exception:  # noqa: BLE001 调度线程永不退出
            pass
        time.sleep(3600)


def _agent_scheduler():
    """常驻调度线程：交易时段内按间隔自动运行；只触发，不阻塞 HTTP。"""
    time.sleep(15)  # 服务启动后稍等，让端口先就绪
    while True:
        try:
            if AGENT_ENABLED and not _AGENT["running"]:
                now = time.time()
                due = now - (_AGENT["last_started"] or 0) >= AGENT_INTERVAL_MIN * 60
                if _in_trading_hours():
                    if due:
                        with _agent_lock:
                            if not _AGENT["running"]:
                                _AGENT["running"] = True
                                _AGENT["trigger"] = "auto"
                                _AGENT["started_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                                threading.Thread(target=_agent_run_safe,
                                                 args=("auto",), daemon=True).start()
                    _AGENT["next_run_at"] = time.strftime(
                        "%Y-%m-%d %H:%M:%S",
                        time.localtime((_AGENT["last_started"] or now) + AGENT_INTERVAL_MIN * 60))
                else:
                    _AGENT["next_run_at"] = None
        except Exception:  # noqa: BLE001 调度线程永不退出
            pass
        time.sleep(30)


# ====================================================================== HTTP
def _browser_probe():
    """显式连通性自检：拉起 MCP 浏览器并打开一个页面，供排查用。"""
    st = browser_status()
    if BROWSER is None or not st.get("enabled"):
        raise StockError(503, "浏览器 MCP 未启用")
    try:
        text = BROWSER.fetch_text("https://example.com", max_chars=160, timeout=50)
    except Exception as e:  # noqa: BLE001
        raise StockError(502, "浏览器 MCP 连通失败：%s" % e)
    return {"browser": browser_status(), "sample": text[:160]}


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
                                      store_count=len(store_list()["items"]),
                                      browser=browser_status()))
        elif path == "/v1/browser/probe":
            self._handle(lambda: dict(_browser_probe(), ok=True))
        elif path == "/v1/quote":
            self._handle(lambda: {"ok": True, "items": fetch_quotes(parse_codes(q1("codes")))})
        elif path == "/v1/lookup":
            self._handle(lambda: {"ok": True, "items": lookup_stocks(q1("name"))})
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
        elif path == "/v1/agent/status":
            self._handle(lambda: dict(agent_status(), ok=True))
        elif path == "/v1/agent/latest":
            self._handle(lambda: agent_latest())
        elif path == "/v1/agent/history":
            self._handle(lambda: dict(agent_history(env_int(q1("limit"), 20)), ok=True))
        elif path == "/v1/agent/learning":
            if stock_memory is None:
                self._handle(lambda: (_ for _ in ()).throw(
                    StockError(503, "记忆库模块（stock_memory）未找到")))
            else:
                self._handle(lambda: dict(stock_memory.learning_status(), ok=True))
        else:
            self._send(404, {"ok": False, "message": "未知路径 %s" % path})

    def do_POST(self):  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        if path == "/v1/analyze":
            self._handle(self._post_analyze)
        elif path == "/v1/crawl":
            self._handle(self._post_crawl)
        elif path == "/v1/agent/run":
            self._handle(lambda: dict(agent_run("manual"), ok=True))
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
    os.makedirs(AGENT_DIR, exist_ok=True)
    if AGENT_ENABLED:
        threading.Thread(target=_agent_scheduler, daemon=True).start()
    threading.Thread(target=_memory_scheduler, daemon=True).start()
    print("HTLB-Stock listening on http://%s:%d (model=%s, store=%s, agent=%s)"
          % (HOST, PORT, MODEL, STORE_DIR,
             "on/%dmin" % AGENT_INTERVAL_MIN if AGENT_ENABLED else "off"), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
