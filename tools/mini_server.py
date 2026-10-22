# -*- coding: utf-8 -*-
"""
HTLB Mini 本地回环服务（阉割版）
================================

把 ``mini_agent.MiniEngine`` 暴露成一个**只监听 127.0.0.1** 的 HTTP JSON 服务，
供后端（htlb-knowledge 的 MiniAgentController）薄代理调用。

设计要点（与 SmartOps Mini 一致）：
  * 仅标准库，零第三方依赖；
  * 仅回环绑定，杜绝把本地运行时暴露到公网 / 被 SSRF 打穿；
  * 可选令牌（HTLB_MINI_TOKEN），不设置则放行；
  * 请求体上限 64KB，JSON 解析失败 / 过大都明确 400；
  * 引擎自身的语义错误（MiniError: 400/429/502/503）直接映射成 HTTP 状态码。

启动：
    python tools/mini_server.py
    HTLB_MINI_PORT=5099 HTLB_MINI_TOKEN=xxxx python tools/mini_server.py

前置：本地需先有 Ollama 并装好 qwen3:1.7b（或改 HTLB_MINI_MODEL）。
没装模型时 /v1/status 会报告离线，/v1/chat 返回 503，但不影响服务本身启动。
"""
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import mini_agent as M  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_MINI_PORT", "5099"))
TOKEN = (os.environ.get("HTLB_MINI_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16  # 64KB

engine = M.MiniEngine()


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Mini/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        # 静默常规日志；排查时去掉这行即可
        pass

    # ---------------------------------------------------------- 基础发送
    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # 本地回环调试时允许前端直连（生产走后端代理，CORS 不影响）
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _auth(self):
        if not TOKEN:
            return True
        return (self.headers.get("X-Mini-Token") or "").strip() == TOKEN

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("请求体超过 64KB 上限")
        return self.rfile.read(length) if length else b""

    def _json_body(self):
        raw = self._read_body()
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    # ---------------------------------------------------------- 路由
    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        try:
            path = self.path.split("?", 1)[0]
            if path == "/v1/health":
                self._send(200, {"ok": True, "model": engine.model})
            elif path == "/v1/tools":
                self._send(200, {"tools": M.list_tools()})
            elif path == "/v1/status":
                self._send(200, engine.status())
            else:
                self._send(404, {"error": "not_found", "message": "未知路径"})
        except Exception as exc:  # 兜底，永远不要对外抛 500 堆栈
            self._send(500, {"error": "internal", "message": str(exc)})

    def do_POST(self):
        try:
            if not self._auth():
                self._send(401, {"error": "unauthorized", "message": "Mini 令牌无效"})
                return
            path = self.path.split("?", 1)[0]
            if path != "/v1/chat":
                self._send(404, {"error": "not_found", "message": "未知路径"})
                return
            data = self._json_body()
            try:
                result = engine.chat(
                    data.get("message"),
                    history=data.get("history"),
                    profile=data.get("profile"),
                    role_name=data.get("roleName"),
                    role_id=data.get("roleId"),
                )
                self._send(200, result)
            except M.MiniError as exc:
                # 引擎语义错误直接映射成 HTTP 状态码
                self._send(exc.code, {
                    "error": "mini_error",
                    "code": exc.code,
                    "message": exc.message,
                })
        except ValueError as exc:
            self._send(400, {"error": "bad_request", "message": str(exc)})
        except json.JSONDecodeError:
            self._send(400, {"error": "bad_json", "message": "JSON 解析失败"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc)})


def main():
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    auth_note = "（已启用令牌校验）" if TOKEN else "（无令牌）"
    print("HTLB Mini 本地服务已启动： http://%s:%d  %s" % (HOST, PORT, auth_note))
    print("  模型：%s   仅监听回环地址，外部不可访问" % engine.model)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\nHTLB Mini 本地服务已关闭")


if __name__ == "__main__":
    main()
