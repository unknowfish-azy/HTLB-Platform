# -*- coding: utf-8 -*-
"""
HTLB RAG 本地回环服务
=====================

把 ``rag_search.search`` / ``build_context`` 暴露成**只监听 127.0.0.1** 的
HTTP JSON 服务，供后端（htlb-knowledge 的 HtlbRagController）薄代理调用。

与 mini_server / qimen_server 同一模式：Java 侧不直接读 SQLite，
只转发请求；RAG 库由 Python 侧独占。

设计要点：
  * 关键词通道仅标准库 + rag_search；
  * ``mode=vector/hybrid`` 走向量通道，需 numpy + onnxruntime +
    .tmp/bge-model 模型文件；模型缺失时自动退化为纯关键词，不报错；
  * 仅回环绑定，杜绝把本地运行时暴露到公网；
  * 请求体上限 64KB，兼容 Content-Length 与 chunked 两种传输编码
    （Java RestTemplate 默认 chunked）；
  * 检索失败返回 500 并带 message，不泄漏堆栈。

启动：
    python tools/rag_server.py
    HTLB_RAG_PORT=5101 HTLB_RAG_TOKEN=xxxx python tools/rag_server.py
"""
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import rag_search as R  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_RAG_PORT", "5101"))
TOKEN = (os.environ.get("HTLB_RAG_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16  # 64KB


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-RAG/1.0"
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
        return (self.headers.get("X-Rag-Token") or "").strip() == TOKEN

    def _read_body(self):
        """读取请求体，兼容 Content-Length 与 Transfer-Encoding: chunked。"""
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
                self._send(200, {"ok": True, "service": "rag",
                                 "db": os.path.basename(R.DB_PATH),
                                 "vector": R.vector_status()})
            elif path == "/v1/stats":
                self._send(200, {"ok": True, "stats": R.stats()})
            elif path == "/v1/days":
                # 日历页专用：按区间精确取日课，不走 BM25 排序
                qs = parse_qs(urlparse(self.path).query)
                dfrom = (qs.get("from") or [""])[0].strip()
                dto = (qs.get("to") or [""])[0].strip()
                full = (qs.get("full") or [""])[0].strip().lower() in ("1", "true", "yes")
                days = R.day_range(dfrom or None, dto or None, full=full)
                self._send(200, {"ok": True, "count": len(days), "days": days})
            elif path.startswith("/v1/chunk/"):
                cid = path[len("/v1/chunk/"):]
                row = R.get_by_id(cid)
                if not row:
                    self._send(404, {"error": "not_found",
                                     "message": "chunk 不存在：%s" % cid})
                    return
                self._send(200, {"ok": True, "chunk": row})
            else:
                self._send(404, {"error": "not_found", "message": "未知路径"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc)})

    def do_POST(self):
        try:
            if not self._auth():
                self._send(401, {"error": "unauthorized", "message": "RAG 令牌无效"})
                return
            path = self.path.split("?", 1)[0]
            if path != "/v1/search":
                self._send(404, {"error": "not_found", "message": "未知路径"})
                return
            raw = self._read_body()
            data = json.loads(raw.decode("utf-8")) if raw else {}

            query = data.get("query")
            if not query:
                self._send(400, {"error": "bad_request", "message": "缺参数 query"})
                return

            mode = (data.get("mode") or "keyword").lower()
            top_k = int(data.get("top_k") or 5)
            mods = data.get("module")
            do_expand = data.get("expanded") is not False
            expanded = query

            if mode == "vector":
                hits = R.search_vector(
                    query,
                    module=mods,
                    top_k=top_k,
                )
            elif mode == "hybrid":
                # 关键词通道走内部同义词扩展（search 默认 expand=True），
                # 向量通道始终用原始 query —— 语义匹配不需要词表同义词。
                hits = R.search_hybrid(
                    query,
                    module=mods,
                    kind=data.get("kind"),
                    grade=data.get("grade"),
                    scope=data.get("scope"),
                    top_k=top_k,
                )
            else:
                # 同义词扩展统一在 search() 内部完成（含按模块选表），
                # 这里只额外算一次给响应用，避免服务端和检索端各扩各的。
                hits = R.search(
                    query,
                    module=mods,
                    kind=data.get("kind"),
                    grade=data.get("grade"),
                    scope=data.get("scope"),
                    top_k=top_k,
                    full=bool(data.get("full")),
                    expand=do_expand,
                )
                expanded = R.expand_query(query, mods) if do_expand else query

            resp = {"ok": True, "query": query, "mode": mode,
                    "expanded": expanded,
                    "count": len(hits), "hits": hits}
            if mode in ("vector", "hybrid"):
                # 向量通道没起来时（模型缺失 / 索引重建未重算向量），
                # 结果实际来自关键词通道，这里如实标注而不是假装是语义检索
                vs = R.vector_status()
                resp["vector"] = vs
                if not vs["ready"]:
                    resp["degraded"] = "vector unavailable; keyword channel only"
            if data.get("context"):
                resp["context"] = R.build_context(hits)
            self._send(200, resp)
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
    print("HTLB RAG 服务已启动： http://%s:%d  %s" % (HOST, PORT, auth_note))
    print("  索引：%s   仅监听回环地址，外部不可访问" % R.DB_PATH)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\nHTLB RAG 服务已关闭")


if __name__ == "__main__":
    main()
