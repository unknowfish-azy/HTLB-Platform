#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTLB 控制台独立端口托管（默认 8080）
====================================
把 htlb-console 的构建产物额外暴露在 8080，用于在服务器上直接预览界面；
8088 原样保留（/console/ 仍由 Java 托管），两边共用同一份 dist，样式永远一致。

- 静态：htlb.console.dist（默认 /opt/htlb/htlb-console/dist）
  构建产物的资源前缀是 /console/assets/...，这里剥掉 /console 前缀，
  因此 http://<host>:8080/ 与 http://<host>:8080/console/ 都能打开；
  未命中文件的路径回落到 index.html，前端路由刷新不会 404。
- 接口：/api/** 反向代理到 127.0.0.1:8088，前端 fetch 地址无需改动。
- 仅用 Python 标准库（阿里云那台是 3.6.8），无第三方依赖。

用法：
    python3 deploy/console_8080.py
    python3 deploy/console_8080.py --port 8080 --root /opt/htlb/htlb-console/dist --backend 127.0.0.1:8088
"""
import argparse
import http.client
import mimetypes
import os
import socketserver
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

# (端口, 路径后缀) —— 点击式配置很少，直接命令行参数覆盖
DEFAULT_PORT = 8080
DEFAULT_ROOT = "/opt/htlb/htlb-console/dist"
DEFAULT_BACKEND = "127.0.0.1:8088"

# 这些前缀走反向代理，其余按静态文件处理
PROXY_PREFIXES = ("/api/", "/api")

# 静态资源的缓存策略：带 hash 的 assets 长缓存，html 不缓存
LONG_CACHE_EXT = (".js", ".css", ".woff2", ".woff", ".ttf", ".png", ".jpg", ".jpeg", ".webp", ".svg", ".glb", ".mp3")


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLBConsole/1.0"
    protocol_version = "HTTP/1.1"

    root = DEFAULT_ROOT
    backend_host = "127.0.0.1"
    backend_port = 8088
    proxy_timeout = 180

    # ---------------------------------------------------------------- 入口
    def do_GET(self):
        if self._is_api():
            self._proxy("GET")
        else:
            self._static()

    def do_HEAD(self):
        if self._is_api():
            self._proxy("HEAD")
        else:
            self._static(head_only=True)

    def do_POST(self):
        if self._is_api():
            self._proxy("POST")
        else:
            self.send_error(405, "静态目录不支持 POST")

    def do_PUT(self):
        self._proxy("PUT") if self._is_api() else self.send_error(405)

    def do_DELETE(self):
        self._proxy("DELETE") if self._is_api() else self.send_error(405)

    def do_OPTIONS(self):
        if self._is_api():
            self._proxy("OPTIONS")
        else:
            self.send_response(204)
            self.send_header("Allow", "GET, HEAD, OPTIONS")
            self.send_header("Content-Length", "0")
            self.end_headers()

    # ---------------------------------------------------------------- 工具
    def _is_api(self):
        path = self.path.split("?", 1)[0]
        return path == "/api" or path.startswith("/api/")

    def _log(self, text):
        sys.stderr.write("%s %s -> %s\n" % (self.client_address[0], self.command, text))
        sys.stderr.flush()

    # ---------------------------------------------------------------- 静态
    def _static(self, head_only=False):
        parsed = urllib.parse.urlsplit(self.path)
        raw = urllib.parse.unquote(parsed.path)
        query = ("?" + parsed.query) if parsed.query else ""

        # 前端构建基址是 /console/，React Router 的 basename 也在构建时写死为 /console。
        # 直接在根路径渲染时路由无法匹配（#root 为空、白屏），所以非 /console 前缀的页面
        # 统一 302 到 /console/ 下；这样 8080 根地址也能看到界面，且不用为它单独构建。
        if not (raw == "/console" or raw.startswith("/console/")):
            self.send_response(302)
            self.send_header("Location", "/console" + raw + query)
            self.send_header("Content-Length", "0")
            self.end_headers()
            self._log("302 -> /console%s%s" % (raw, query))
            return

        raw = raw[len("/console"):] or "/"
        if raw in ("", "/"):
            raw = "/index.html"

        root = os.path.realpath(self.root)
        target = os.path.realpath(os.path.join(root, raw.lstrip("/")))
        # 防目录穿越：解析后必须仍在 dist 内
        if target != root and not target.startswith(root + os.sep):
            self.send_error(403, "forbidden")
            return
        if os.path.isdir(target):
            target = os.path.join(target, "index.html")
        if not os.path.isfile(target):
            # SPA 兜底：/bazi、/stock/ai 这类前端路由刷新时回 index.html
            target = os.path.join(root, "index.html")
            if not os.path.isfile(target):
                self.send_error(404, "console dist not found: %s" % root)
                return

        try:
            with open(target, "rb") as f:
                body = f.read()
        except OSError as exc:
            self.send_error(500, "read failed: %s" % exc)
            return

        ctype = mimetypes.guess_type(target)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"

        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if target.endswith(LONG_CACHE_EXT):
            self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        else:
            self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)
        self._log(target)

    # ---------------------------------------------------------------- 反代
    def _proxy(self, method):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length > 0 else None

        headers = {}
        for key, value in self.headers.items():
            if key.lower() in ("host", "connection", "content-length", "accept-encoding"):
                continue
            headers[key] = value
        headers["Host"] = "%s:%d" % (self.backend_host, self.backend_port)
        headers["X-Forwarded-For"] = self.client_address[0]
        headers["X-Forwarded-Proto"] = "http"
        if body is not None:
            headers["Content-Length"] = str(len(body))

        conn = http.client.HTTPConnection(self.backend_host, self.backend_port, timeout=self.proxy_timeout)
        try:
            conn.request(method, self.path, body=body, headers=headers)
            resp = conn.getresponse()
            payload = resp.read()
        except Exception as exc:  # 后端没起、超时、连接被拒
            self.send_error(502, "backend %s:%d unreachable: %s" % (self.backend_host, self.backend_port, exc))
            return
        finally:
            conn.close()

        self.send_response(resp.status)
        for key, value in resp.getheaders():
            if key.lower() in ("transfer-encoding", "connection", "content-length"):
                continue
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if method != "HEAD":
            self.wfile.write(payload)
        self._log(self.path)

    def log_message(self, fmt, *args):
        # 默认实现往 stderr 打日志，nohup 已重定向；保留但不重复时间戳
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


class ThreadingServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main(argv=None):
    ap = argparse.ArgumentParser(description="HTLB 控制台 8080 静态托管 + /api 反代")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--root", default=os.environ.get("HTLB_CONSOLE_DIST", DEFAULT_ROOT))
    ap.add_argument("--backend", default=DEFAULT_BACKEND, help="后端地址 host:port")
    args = ap.parse_args(argv)

    host, _, port = args.backend.partition(":")
    Handler.root = args.root
    Handler.backend_host = host or "127.0.0.1"
    Handler.backend_port = int(port or 8088)

    if not os.path.isfile(os.path.join(args.root, "index.html")):
        sys.stderr.write("[warn] %s 下没有 index.html，先执行 htlb-console 的 npm run build\n" % args.root)

    try:
        httpd = ThreadingServer((args.host, args.port), Handler)
    except OSError as exc:
        sys.stderr.write("[fatal] 端口 %d 绑定失败：%s\n" % (args.port, exc))
        return 1

    sys.stderr.write("[ok] console on http://%s:%d/  root=%s  proxy=/api -> %s:%d\n"
                     % (args.host, args.port, args.root, Handler.backend_host, Handler.backend_port))
    sys.stderr.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
