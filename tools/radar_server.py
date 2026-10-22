# -*- coding: utf-8 -*-
"""
HTLB 时效雷达 · 浏览器 MCP 连接器
=================================

把 Playwright MCP 浏览器作为一个最小 HTTP 服务暴露，专门给 Java 端的
RadarServiceImpl 兜底 **SPA 空壳来源**（仅能抓到 HTML shell、正文需要 JS
渲染的那些站点）。

和 stock_server.py 同源：复用 tools/mcp_browser.py 的 BrowserMCP 单例，
只监听 127.0.0.1，零第三方依赖。所有异常都降级为结构化错误，绝不影响
雷达主流程（Java 端失败后会自动退回纯 HTTP 快照，只是正文拿不到而已）。

设计要点：
  * 仅回环绑定，杜绝 SSRF；
  * 不做 DB 不做队列：浏览器启动慢，按需拉起后常驻复用；
  * 读多写少：所有端点都是只读抓取；

端口：5105（可通过 HTLB_RADAR_PORT 覆盖）

端点：
  GET /v1/health       → {ok: true}
  GET /v1/status       → 浏览器 MCP 状态（enabled / running / ready / last_error）
  GET /v1/browser/probe → 拉起浏览器打开 example.com，返回连通性报告
  GET /v1/fetch-text?url=...&max_chars=2000 → 打开页面返回正文
"""

import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

try:
    from mcp_browser import BROWSER, browser_status
except ImportError:  # 模块缺失时静默降级：所有抓取返回 503
    BROWSER = None

    def browser_status():  # noqa: E302
        return {"enabled": False, "running": False, "ready": False,
                "last_error": "mcp_browser 模块未找到"}

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_RADAR_PORT", "5105") or 5105)


# ------------------------------------------------------------------ 动作实现


def _browser_probe():
    """显式连通性自检：拉起浏览器打开 example.com 确认 MCP 活着。"""
    if BROWSER is None or not browser_status().get("enabled"):
        return {"ok": False, "browser": browser_status(), "reason": "浏览器 MCP 未启用"}
    try:
        text = BROWSER.fetch_text("https://example.com", max_chars=160, timeout=50)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "browser": browser_status(), "reason": str(e)[:200]}
    return {"ok": True, "browser": browser_status(), "sample": text[:160]}


def fetch_text(url, max_chars=2000, timeout=45):
    """打开 URL 并返回正文；失败抛 RuntimeError，调用方降级处理。"""
    if not url or not url.startswith("http"):
        raise RuntimeError("非法 URL（仅允许 http/https）")
    if BROWSER is None or not browser_status().get("enabled"):
        raise RuntimeError("浏览器 MCP 未启用")
    if max_chars and max_chars > 30000:
        max_chars = 30000
    return BROWSER.fetch_text(url, max_chars=int(max_chars or 2000), timeout=int(timeout or 45))


# ------------------------------------------------------------------ HTTP


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Radar/1.0"

    def log_message(self, fmt, *args):  # 静默
        pass

    def _send(self, status, body, content_type="application/json"):
        payload = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _query(self):
        raw = urllib.parse.urlparse(self.path).query
        return {k: v[0] if len(v) == 1 else v for k, v in urllib.parse.parse_qs(raw).items()}

    def do_GET(self):  # noqa: N802
        path = urllib.parse.urlparse(self.path).path.rstrip("/")
        if path == "":
            path = "/"
        try:
            if path == "/v1/health":
                return self._send(200, {"ok": True, "service": "radar_browser"})
            if path == "/v1/status":
                return self._send(200, {"ok": True, "browser": browser_status()})
            if path == "/v1/browser/probe":
                return self._send(200, _browser_probe())
            if path == "/v1/fetch-text":
                q = self._query()
                url = (q.get("url") or "").strip()
                if not url:
                    return self._send(400, {"ok": False, "error": "url 不能为空"})
                try:
                    text = fetch_text(
                        url,
                        max_chars=int(q.get("max_chars") or 2000),
                        timeout=int(q.get("timeout") or 45),
                    )
                except Exception as e:  # noqa: BLE001
                    return self._send(502, {"ok": False, "error": str(e)[:300]})
                return self._send(200, {"ok": True, "url": url, "text": text})
            return self._send(404, {"ok": False, "error": "not found: " + path})
        except Exception as e:  # noqa: BLE001
            return self._send(500, {"ok": False, "error": str(e)[:300]})


def main():
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("[radar_server] browser MCP connector listening on %s:%d (PID %d)" % (HOST, PORT, os.getpid()),
          flush=True)
    print("[radar_server] browser MCP enabled=%s pkg=%s" % (
        browser_status().get("enabled"), browser_status().get("package")), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("[radar_server] shutting down", flush=True)


if __name__ == "__main__":
    main()
