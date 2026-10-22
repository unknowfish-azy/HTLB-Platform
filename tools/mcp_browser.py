"""MCP 浏览器客户端（stock_server 专用，纯标准库）

把 Playwright MCP 服务器（stdio）作为子进程拉起，按 MCP 协议握手后调用
``browser_navigate`` / ``browser_evaluate`` 等工具，用于抓取需要 JS 渲染的
新闻正文、公告页面，以及在行情 JSON 接口异常时兜底。

设计要点：
1. 单例常驻：浏览器冷启动数秒，按需拉起后复用；子进程退出会自动重建一次。
2. 读线程 + 队列：MCP 的 stdio 是「一行一条 JSON」，读线程避免请求互相阻塞，
   也避免 Windows 管道阻塞把服务卡死。
3. 失败静默降级：任何异常都只记录 last_error，调用方按「浏览器不可用」
   继续走纯 HTTP 数据链，绝不影响诊股主流程。

环境变量：
    HTLB_MCP_BROWSER_ENABLED   默认 true
    HTLB_MCP_BROWSER_CMD       npx.cmd / npx 路径（留空自动探测）
    HTLB_MCP_BROWSER_PKG       默认 @playwright/mcp@0.0.83
    HTLB_MCP_BROWSER_STATE     登录态文件，默认 <project>/data/mcp-auth.json
    HTLB_MCP_TIMEOUT_MS        单次工具调用超时，默认 45000
    HTLB_MCP_BROWSER_IDLE_SEC  空闲多少秒自动关掉浏览器子进程，默认 300；0 = 常驻
"""

import json
import os
import queue
import shutil
import subprocess
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ENABLED = os.environ.get("HTLB_MCP_BROWSER_ENABLED", "true").strip().lower() not in (
    "0", "false", "no", "off")
PKG = os.environ.get("HTLB_MCP_BROWSER_PKG", "@playwright/mcp@0.0.83").strip()
STATE = os.environ.get(
    "HTLB_MCP_BROWSER_STATE", os.path.join(ROOT, "data", "mcp-auth.json")).strip()
CALL_TIMEOUT = int(os.environ.get("HTLB_MCP_TIMEOUT_MS", "45000") or 45000) / 1000.0
# 浏览器子进程（npx + node cli + chromium）空闲时常驻 150–250MB，用完就关
IDLE_SEC = float(os.environ.get("HTLB_MCP_BROWSER_IDLE_SEC", "300") or 300)

_NPX_CANDIDATES = (
    os.environ.get("HTLB_MCP_BROWSER_CMD", "").strip(),
    # 动态扫描 workbuddy 安装的 node 版本（版本号会随时间推进，如 22.22.2-3 → 22.22.2-6）
    *(
        os.path.join(r"C:\Users\33908\.workbuddy\binaries\node\versions", d, "npx.cmd")
        for d in reversed(
            sorted(
                (
                    os.listdir(r"C:\Users\33908\.workbuddy\binaries\node\versions")
                    if os.path.isdir(r"C:\Users\33908\.workbuddy\binaries\node\versions")
                    else []
                )
            )
        )
    ),
)


def _find_npx():
    for c in _NPX_CANDIDATES:
        if c and os.path.exists(c):
            return c
    for name in ("npx.cmd", "npx"):
        p = shutil.which(name)
        if p:
            return p
    return None


class BrowserMCP:
    def __init__(self):
        self._lock = threading.RLock()
        self._proc = None
        self._lines = None
        self._reader = None
        self._next_id = 0
        self._ready = False
        self._consec_failures = 0  # 连续 call 失败计数，用于指数退避重连
        self._next_retry_at = 0.0   # 下次允许重连的时间戳
        self.last_error = ""
        self.last_ok = 0.0
        self.calls = 0
        self._idle_guard = None

    # ---------------------------------------------------------------- 生命周期
    def status(self):
        return {
            "enabled": ENABLED,
            "command": _find_npx() if ENABLED else None,
            "package": PKG,
            "running": bool(self._proc and self._proc.poll() is None),
            "ready": self._ready,
            "calls": self.calls,
            "last_ok": self.last_ok,
            "last_error": self.last_error,
        }

    def _start(self):
        """拉起 MCP 服务器并完成 initialize 握手；失败抛 RuntimeError。"""
        if not ENABLED:
            raise RuntimeError("浏览器 MCP 未启用")
        npx = _find_npx()
        if not npx:
            raise RuntimeError("未找到 npx（可用 HTLB_MCP_BROWSER_CMD 指定）")
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        args = ["cmd", "/c", npx, "-y", PKG, "--headless", "--no-sandbox",
                "--storage-state", STATE]
        env = dict(os.environ)
        env.setdefault("NODE_NO_WARNINGS", "1")
        self._proc = subprocess.Popen(
            args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
            errors="replace", bufsize=1, env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._lines = queue.Queue()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        self._send({
            "jsonrpc": "2.0", "id": self._id(), "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "htlb-stock", "version": "1.0"},
            },
        })
        self._await_result(timeout=60)
        self._notify({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._ready = True
        self.last_ok = time.time()
        if IDLE_SEC > 0 and not (self._idle_guard and self._idle_guard.is_alive()):
            self._idle_guard = threading.Thread(target=self._idle_loop, daemon=True)
            self._idle_guard.start()

    def _idle_loop(self):
        """空闲超时后关掉浏览器子进程，把 150–250MB 还给系统。"""
        interval = max(5.0, min(60.0, IDLE_SEC / 4))
        while True:
            time.sleep(interval)
            with self._lock:
                proc = self._proc
                if not (proc and proc.poll() is None):
                    return
                if time.time() - self.last_ok >= IDLE_SEC:
                    self.close()
                    return

    def _read_loop(self):
        try:
            for line in self._proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    self._lines.put(json.loads(line))
                except ValueError:
                    continue
        except (ValueError, OSError):
            pass
        finally:
            self._lines.put({"__eof__": True})

    def _id(self):
        self._next_id += 1
        return self._next_id

    def _send(self, payload):
        raw = json.dumps(payload, ensure_ascii=False) + "\n"
        self._proc.stdin.write(raw)
        self._proc.stdin.flush()

    def _notify(self, payload):
        self._send(payload)

    def _await_result(self, timeout=CALL_TIMEOUT, want_id=None):
        deadline = time.time() + timeout
        while time.time() < deadline:
            left = max(0.05, deadline - time.time())
            try:
                msg = self._lines.get(timeout=left)
            except queue.Empty:
                break
            if msg.get("__eof__"):
                raise RuntimeError("MCP 子进程已退出")
            if want_id is not None and msg.get("id") != want_id:
                continue  # 服务器通知 / 其他响应
            if "error" in msg:
                raise RuntimeError(str((msg.get("error") or {}).get("message") or msg["error"]))
            if want_id is not None or "result" in msg:
                return msg.get("result")
        raise RuntimeError("MCP 调用超时（%.0fs）" % timeout)

    def _restart(self):
        self.close()
        self._start()

    def close(self):
        self._ready = False
        proc = self._proc
        self._proc = None
        if proc and proc.poll() is None:
            try:
                proc.stdin.close()
            except (OSError, ValueError):
                pass
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()

    # ---------------------------------------------------------------- 工具调用
    def call(self, tool, arguments, timeout=CALL_TIMEOUT):
        if not ENABLED:
            raise RuntimeError("浏览器 MCP 未启用")
        with self._lock:
            # 指数退避：连续失败后先等，避免故障时反复拉起浏览器
            if self._consec_failures > 0 and time.time() < self._next_retry_at:
                raise RuntimeError(
                    "浏览器 MCP 连续失败 %d 次，冷却中 %.1fs 后重试"
                    % (self._consec_failures, max(0, self._next_retry_at - time.time())))
            try:
                if not (self._proc and self._proc.poll() is None and self._ready):
                    self._start()
            except Exception:
                self._schedule_retry()
                raise
            self.calls += 1
            mid = self._id()
            self._send({"jsonrpc": "2.0", "id": mid, "method": "tools/call",
                        "params": {"name": tool, "arguments": arguments}})
            try:
                result = self._await_result(timeout=timeout, want_id=mid)
            except Exception:
                # 失败后尝试重连一次；若仍失败则指数退避
                self._consec_failures += 1
                self._ready = False
                if self._consec_failures <= 5:
                    try:
                        self._restart()
                        self.calls += 1
                        self._send({"jsonrpc": "2.0", "id": self._id(),
                                    "method": "tools/call",
                                    "params": {"name": tool, "arguments": arguments}})
                        result = self._await_result(timeout=timeout, want_id=mid + 1)
                    except Exception:
                        self._schedule_retry()
                        raise
                else:
                    self._schedule_retry()
                    raise
            self._consec_failures = 0
            self.last_ok = time.time()
            return result

    def _schedule_retry(self):
        """指数退避：1s → 2s → 4s → 8s → 16s，上限 30s。"""
        self._ready = False
        failures = self._consec_failures
        if failures <= 1:
            wait = 1.0
        elif failures <= 2:
            wait = 2.0
        elif failures <= 3:
            wait = 5.0
        elif failures <= 4:
            wait = 12.0
        else:
            wait = 30.0
        self._next_retry_at = time.time() + wait

    @staticmethod
    def result_text(result):
        """拼出工具返回文本；Playwright MCP 会带 ``### Result`` 前缀，这里剥掉。"""
        out = []
        for item in ((result or {}).get("content") or []):
            if isinstance(item, dict) and item.get("type") == "text":
                out.append(str(item.get("text") or ""))
        text = "\n".join(out).strip()
        if text.startswith("### Result"):
            text = text[len("### Result"):].lstrip("\r\n").strip()
        return text

    @classmethod
    def result_value(cls, result):
        """工具返回值可能是 JSON 字符串/数组，尽量反序列化，失败则回退文本。"""
        text = cls.result_text(result)
        try:
            return json.loads(text)
        except ValueError:
            pass
        # MCP 输出过长会被截断，导致半个 JSON 字符串带引号：剥掉外层引号
        if len(text) >= 2 and text.startswith('"') and not text.endswith('"'):
            text = text[1:]
        return text

    # ---------------------------------------------------------------- 高层动作
    def fetch_text(self, url, max_chars=1200, timeout=CALL_TIMEOUT):
        """打开页面并返回正文（优先正文容器，避开导航/推荐位噪声）。"""
        self.call("browser_navigate", {"url": url}, timeout=timeout)
        js = ("() => { const sels = ['#ContentBody', '.article-body', '.newsContent',"
              " '#articleContent', '.txtinfos', 'article', '.article', '#artibody'];"
              " let best = '';"
              " for (const s of sels) {"
              "   for (const el of document.querySelectorAll(s)) {"
              "     const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();"
              "     if (t.length > best.length) best = t;"
              "   }"
              " }"
              " if (!best) {"
              "   const t = document.body ? document.body.innerText : '';"
              "   best = t.replace(/\\s+/g, ' ').trim();"
              " }"
              " return best; }")
        value = self.result_value(
            self.call("browser_evaluate", {"function": js}, timeout=timeout))
        text = value if isinstance(value, str) else self.result_text(value)
        return text[:max_chars]

    def search_titles(self, url, max_items=8, timeout=CALL_TIMEOUT):
        """打开搜索/列表页，抽取前 N 条带链接的标题（新闻兜底）。"""
        self.call("browser_navigate", {"url": url}, timeout=timeout)
        js = ("() => Array.from(document.querySelectorAll('a')).map(a => ({"
              " t: (a.innerText || '').replace(/\\s+/g, ' ').trim(),"
              " h: a.href })).filter(x => x.t.length >= 8 && /^https?:/.test(x.h))"
              ".slice(0, %d)" % max(1, max_items))
        data = self.result_value(
            self.call("browser_evaluate", {"function": js}, timeout=timeout))
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except ValueError:
                return []
        if not isinstance(data, list):
            return []
        return [x for x in data if isinstance(x, dict)]


BROWSER = BrowserMCP()


def browser_status():
    return BROWSER.status()
