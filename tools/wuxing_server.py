# -*- coding: utf-8 -*-
"""
HTLB 五行人格本地回环服务
==========================

把 ``wuxing_persona.wuxing_persona`` 暴露成**只监听 127.0.0.1** 的 HTTP JSON 服务，
供后端（htlb-knowledge 的 HtlbWuxingController）薄代理调用。

与 rag_server / qimen_server 同一模式：Java 侧不持有任何推导逻辑，只做转发与降级。

设计要点：
  * 仅标准库 + fortune_api（底层 tianzhi-core）+ D 模块 JSON；
  * 仅回环绑定；
  * 兼容 Content-Length 与 chunked（Java RestTemplate 默认 chunked）；
  * 推导失败返回 500 并带 message。

启动：
    python tools/wuxing_server.py
    HTLB_WUXING_PORT=5102 HTLB_WUXING_TOKEN=xxxx python tools/wuxing_server.py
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

import wuxing_persona as W  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_WUXING_PORT", "5102"))
TOKEN = (os.environ.get("HTLB_WUXING_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Wuxing/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    # ---------------------------------------------------------- 基础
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
        return (self.headers.get("X-Wuxing-Token") or "").strip() == TOKEN

    def _read_body(self):
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            return self._read_chunked()
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise ValueError("请求体超过 64KB 上限")
        if not length:
            return b""
        chunks, remaining = [], length
        while remaining > 0:
            chunk = self.rfile.read(remaining)
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _read_chunked(self):
        chunks, total = [], 0
        while True:
            line = self.rfile.readline(1024).strip()
            if not line:
                break
            size_str = line.split(b";", 1)[0].strip()
            try:
                size = int(size_str, 16)
            except ValueError:
                raise ValueError("chunked 长度解析失败：%r" % size_str)
            if size == 0:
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
            self.rfile.readline(2)
        return b"".join(chunks)

    # ---------------------------------------------------------- 路由
    def do_OPTIONS(self):
        self._send(204, {})

    def do_GET(self):
        try:
            path = self.path.split("?", 1)[0]
            if path == "/v1/health":
                self._send(200, {"ok": True, "service": "wuxing_persona"})
            else:
                self._send(404, {"error": "not_found", "message": "未知路径"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc)})

    def do_POST(self):
        try:
            if not self._auth():
                self._send(401, {"error": "unauthorized", "message": "五行人格令牌无效"})
                return
            path = self.path.split("?", 1)[0]
            if path != "/v1/persona":
                self._send(404, {"error": "not_found", "message": "未知路径"})
                return
            raw = self._read_body()
            data = json.loads(raw.decode("utf-8")) if raw else {}

            birth = data.get("birth") or data.get("when") or data.get("date")
            if not birth:
                self._send(400, {"error": "bad_request",
                                 "message": "缺参数 birth（如 1990-05-15T14:30）"})
                return
            try:
                when = W._parse_birth(str(birth))
            except ValueError as exc:
                self._send(400, {"error": "bad_request", "message": str(exc)})
                return

            gender = data.get("gender") or "male"
            city = data.get("city")
            lng = data.get("lng")
            if lng is not None:
                try:
                    lng = float(lng)
                except (TypeError, ValueError):
                    lng = None

            res = W.wuxing_persona(when, gender=gender, lng=lng, city=city)
            self._send(200, {"ok": True, "persona": res})
        except ValueError as exc:
            self._send(400, {"error": "bad_request", "message": str(exc)})
        except json.JSONDecodeError:
            self._send(400, {"error": "bad_json", "message": "JSON 解析失败"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc),
                             "trace": traceback.format_exc()[:2000]})


def main():
    httpd = ThreadingHTTPServer((HOST, PORT), Handler)
    auth_note = "（已启用令牌校验）" if TOKEN else "（无令牌）"
    print("HTLB 五行人格服务已启动： http://%s:%d  %s" % (HOST, PORT, auth_note))
    print("  推导链：出生 -> 四柱 -> 日主 -> 五行 -> 十四主星；仅监听回环地址")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\nHTLB 五行人格服务已关闭")


if __name__ == "__main__":
    main()
