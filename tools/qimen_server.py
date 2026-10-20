# -*- coding: utf-8 -*-
"""
HTLB 奇门遁甲本地回环服务
==========================

把 ``qimen_api.qimen_pan`` 暴露成一个**只监听 127.0.0.1** 的 HTTP JSON 服务，
供后端（htlb-knowledge 的 HtlbQimenController）薄代理调用。

与 mini_server 的区别：奇门排盘是**纯确定性计算**，不需要模型，
所以这个服务无状态、无依赖、启动即可用。

设计要点（与 mini_server 一致）：
  * 仅标准库 + lunar-python，零额外框架；
  * 仅回环绑定，杜绝把本地运行时暴露到公网 / 被 SSRF 打穿；
  * 请求体上限 64KB；
  * 排盘自校验失败（八门/八神/九星不唯一）直接返回 422，不给错盘。

启动：
    python tools/qimen_server.py
    HTLB_QIMEN_PORT=5100 HTLB_QIMEN_TOKEN=xxxx python tools/qimen_server.py
"""
import datetime as dt
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import qimen_api as Q  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_QIMEN_PORT", "5100"))
TOKEN = (os.environ.get("HTLB_QIMEN_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16  # 64KB

METHODS = ("时家", "日家", "月家", "年家")


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Qimen/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # ---------------------------------------------------------- 基础发送
    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _auth(self):
        if not TOKEN:
            return True
        return (self.headers.get("X-Qimen-Token") or "").strip() == TOKEN

    def _read_body(self):
        """读取请求体，兼容 Content-Length 与 Transfer-Encoding: chunked 两种传输方式。

        Java RestTemplate 默认用 chunked（无 Content-Length），若只按 Content-Length
        读会拿到空 body，导致「缺参数 when」这类假象。
        """
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            return self._read_chunked()

        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("请求体超过 64KB 上限")
        if not length:
            return b""
        # 循环读满 length：TCP 分片时 read() 可能只返回一部分
        chunks = []
        remaining = length
        while remaining > 0:
            chunk = self.rfile.read(remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _read_chunked(self):
        """按 chunked 传输编码读取：每块是「十六进制长度\\r\\n数据\\r\\n」，0 块结束。"""
        chunks = []
        total = 0
        while True:
            line = self.rfile.readline(1024).strip()
            if not line:
                break
            # 去掉 chunk 扩展（如 "1a;name=value"）
            size_str = line.split(b";", 1)[0].strip()
            try:
                size = int(size_str, 16)
            except ValueError:
                raise ValueError("chunked 长度解析失败：%r" % size_str)
            if size == 0:
                # 读掉结尾 CRLF（以及可选 trailer）
                self.rfile.readline(1024)
                break
            total += size
            if total > MAX_BODY:
                raise ValueError("请求体超过 64KB 上限")
            buf = b""
            while len(buf) < size:
                part = self.rfile.read(size - len(buf))
                if not part:
                    break
                buf += part
            chunks.append(buf)
            self.rfile.readline(2)   # 每块后的 CRLF
        return b"".join(chunks)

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
                self._send(200, {"ok": True, "service": "qimen"})
            elif path == "/v1/methods":
                self._send(200, {"methods": list(METHODS)})
            else:
                self._send(404, {"error": "not_found", "message": "未知路径"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc)})

    def do_POST(self):
        try:
            if not self._auth():
                self._send(401, {"error": "unauthorized", "message": "奇门令牌无效"})
                return
            path = self.path.split("?", 1)[0]
            if path != "/v1/pan":
                self._send(404, {"error": "not_found", "message": "未知路径"})
                return
            raw = self._read_body()
            if os.environ.get("HTLB_QIMEN_DEBUG"):
                print("[req] %s headers=%r raw=%r" % (
                    path, dict(self.headers), raw[:400]), flush=True)
            data = json.loads(raw.decode("utf-8")) if raw else {}

            when = data.get("when") or data.get("birth") or data.get("date")
            if not when:
                self._send(400, {"error": "bad_request",
                                 "message": "缺参数 when（如 2026-10-20T16:00）"})
                return
            method = data.get("method") or "时家"
            if method not in METHODS:
                self._send(400, {"error": "bad_request",
                                 "message": "method 只能是 %s" % " / ".join(METHODS)})
                return
            try:
                when_dt = Q._parse_when(str(when))
            except ValueError as exc:
                self._send(400, {"error": "bad_request", "message": str(exc)})
                return

            pan = Q.qimen_pan(when_dt, method)
            problems = Q.validate_pan(pan)
            if problems:
                # 盘面自校验失败 —— 不给错盘
                self._send(422, {
                    "error": "invalid_pan",
                    "message": "排盘自校验未通过：" + "；".join(problems),
                    "problems": problems,
                })
                return

            result = dict(pan)
            result["gongs"] = Q.pan_to_gong_list(pan)
            self._send(200, result)
        except ValueError as exc:
            self._send(400, {"error": "bad_request", "message": str(exc)})
        except json.JSONDecodeError:
            self._send(400, {"error": "bad_json", "message": "JSON 解析失败"})
        except Exception as exc:
            self._send(500, {"error": "internal",
                             "message": str(exc),
                             "trace": traceback.format_exc()[:2000]})


def main():
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    auth_note = "（已启用令牌校验）" if TOKEN else "（无令牌）"
    print("HTLB 奇门遁甲服务已启动： http://%s:%d  %s" % (HOST, PORT, auth_note))
    print("  算法来源：qfdk/qimen (MIT)，仅监听回环地址，外部不可访问")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\nHTLB 奇门遁甲服务已关闭")


if __name__ == "__main__":
    main()
