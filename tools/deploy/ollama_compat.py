#!/usr/bin/env python3
"""Ollama 兼容网关 v2（云端转发版）：/api/tags + /api/chat → OpenAI 兼容 API。

场景：CentOS 7 (glibc 2.17) 无法运行 Ollama/llama.cpp，服务器内存也不足跑本地模型。
本网关把 Ollama 请求转发到任意 OpenAI 兼容云端 API（默认阿里云 DashScope qwen 系列），
mini_agent.py 零改动。

环境变量：
  OLLAMA_COMPAT_API_BASE  默认 https://dashscope.aliyuncs.com/compatible-mode/v1
  OLLAMA_COMPAT_API_KEY   必填，云端 API Key
  OLLAMA_COMPAT_UPSTREAM  实际调用的云端模型名（默认 qwen-turbo）
  OLLAMA_COMPAT_NAME      对外暴露的 Ollama 模型名（默认 qwen2.5:0.5b，需与 HTLB_MINI_MODEL 一致）
  OLLAMA_COMPAT_PORT      监听端口（默认 11434）
"""
import json
import os
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_BASE = os.environ.get("OLLAMA_COMPAT_API_BASE",
                          "https://dashscope.aliyuncs.com/compatible-mode/v1")
API_KEY = os.environ.get("OLLAMA_COMPAT_API_KEY", "")
UPSTREAM = os.environ.get("OLLAMA_COMPAT_UPSTREAM", "qwen-turbo")
NAME = os.environ.get("OLLAMA_COMPAT_NAME", "qwen2.5:0.5b")
PORT = int(os.environ.get("OLLAMA_COMPAT_PORT", "11434"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, code, obj, ndjson=False):
        body = (json.dumps(obj, ensure_ascii=False) + "\n").encode() if ndjson \
            else json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/x-ndjson" if ndjson else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", 0) or 0)
            raw = self.rfile.read(n) if n else b""
            if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
                out = b""
                while True:
                    line = self.rfile.readline().strip()
                    try:
                        sz = int(line, 16)
                    except ValueError:
                        break
                    if sz == 0:
                        self.rfile.readline()
                        break
                    out += self.rfile.read(sz)
                    self.rfile.read(2)
                raw = out
            return json.loads(raw.decode()) if raw else {}
        except Exception:
            return {}

    def _upstream_chat(self, messages, max_tokens, temperature):
        payload = json.dumps({
            "model": UPSTREAM,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }).encode()
        req = urllib.request.Request(
            API_BASE.rstrip("/") + "/chat/completions", data=payload,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {API_KEY}"}, method="POST")
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode())
        return data["choices"][0]["message"]["content"]

    def do_GET(self):
        if self.path.startswith("/api/tags"):
            self._send(200, {"models": [{"name": NAME, "model": NAME,
                                         "size": 0, "digest": f"cloud:{UPSTREAM}",
                                         "details": {"family": "qwen2"}}]})
        elif self.path.startswith("/api/version"):
            self._send(200, {"version": "0.3.14-compat-cloud"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.startswith("/api/chat"):
            self._send(404, {"error": "not found"})
            return
        if not API_KEY:
            self._send(503, {"error": "OLLAMA_COMPAT_API_KEY not configured"})
            return
        req = self._body()
        msgs = req.get("messages") or []
        opts = req.get("options") or {}
        if not msgs:
            self._send(400, {"error": "messages is empty"})
            return
        try:
            content = self._upstream_chat(
                msgs,
                max_tokens=int(opts.get("num_predict", 512)),
                temperature=float(opts.get("temperature", 0.8)),
            )
            chunk = {"model": NAME, "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                     "message": {"role": "assistant", "content": content},
                     "done": True, "done_reason": "stop"}
            self._send(200, chunk, ndjson=bool(req.get("stream", True)))
        except Exception as e:  # noqa: BLE001
            self._send(502, {"error": f"upstream: {e}"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"ollama-compat-cloud: name={NAME} upstream={UPSTREAM} port={PORT} "
          f"key={'set' if API_KEY else 'MISSING'}", flush=True)
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer  # noqa: F811
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
