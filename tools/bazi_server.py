# -*- coding: utf-8 -*-
"""
HTLB 八字排盘本地回环服务
========================

把 ``fortune_api.paipan``（确定性排盘）暴露成**只监听 127.0.0.1** 的 HTTP JSON
服务，供后端（htlb-knowledge 的 HtlbBaziController）薄代理调用。

与 rag_server / qimen_server / wuxing_server 同一模式：Java 侧不持有任何推导
逻辑，只做转发与降级；排盘全部由本服务完成。

为什么排盘必须单独成服务
------------------------
八字四柱、格局、喜用神、大运流年是**确定性算法**，不是知识问答。让 LLM 直接
「回忆」干支，或把盘面塞进向量库去模糊匹配，必然产生幻觉。所以它和 RAG 是
两条互不干扰的通道：

    排盘 / 格局 / 喜用神 / 大运 / 流年  ->  本服务（算出来的，可复现）
    断语 / 人生策略 / 人格解读          ->  rag_server（检索出来的，可溯源）

底层引擎：tianzhi-core（MIT，位于 datasets/raw/tianzhi-core）

设计要点：
  * 仅标准库 + fortune_api + tianzhi-core，无第三方依赖；
  * 仅回环绑定，杜绝把本地运行时暴露出去；
  * 兼容 Content-Length 与 chunked（Java RestTemplate 默认 chunked）；
  * 排盘失败返回 500 并带 message，不泄漏完整堆栈给上游；
  * ``format=text`` 直接返回人话摘要，可塞进 LLM prompt。

启动：
    python tools/bazi_server.py
    HTLB_BAZI_PORT=5104 HTLB_BAZI_TOKEN=xxxx python tools/bazi_server.py

端口约定（本地回环微服务族，别撞车）：
    5099 mini / 5100 qimen / 5101 rag / 5102 wuxing / 5103 stock / 5104 bazi
"""
import json
import os
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import fortune_api as F  # noqa: E402

HOST = "127.0.0.1"
PORT = int(os.environ.get("HTLB_BAZI_PORT", "5104"))
TOKEN = (os.environ.get("HTLB_BAZI_TOKEN", "") or "").strip()
MAX_BODY = 1 << 16  # 64KB


class Handler(BaseHTTPRequestHandler):
    server_version = "HTLB-Bazi/1.0"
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
        return (self.headers.get("X-Bazi-Token") or "").strip() == TOKEN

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
                self._send(200, {
                    "ok": True,
                    "service": "bazi_paipan",
                    "engine": "tianzhi-core",
                    "license": "MIT",
                })
            elif path == "/v1/cities":
                # 真太阳时修正支持的城市与经度，供前端做下拉
                self._send(200, {"ok": True, "cities": F.CITY_LNG})
            else:
                self._send(404, {"error": "not_found", "message": "未知路径"})
        except Exception as exc:
            self._send(500, {"error": "internal", "message": str(exc)})

    def do_POST(self):
        try:
            if not self._auth():
                self._send(401, {"error": "unauthorized", "message": "排盘令牌无效"})
                return
            path = self.path.split("?", 1)[0]
            if path != "/v1/paipan":
                self._send(404, {"error": "not_found", "message": "未知路径"})
                return

            raw = self._read_body()
            data = json.loads(raw.decode("utf-8")) if raw else {}

            birth = data.get("birth") or data.get("when") or data.get("date")
            if not birth:
                self._send(400, {"error": "bad_request",
                                 "message": "缺参数 birth（如 1990-05-15T14:30）"})
                return

            # gender 允许 male/female/男/女/0/1，fortune_api.norm_gender 统一收敛
            try:
                gender = F.norm_gender(data.get("gender") or "male")
            except ValueError as exc:
                self._send(400, {"error": "bad_request", "message": str(exc)})
                return

            lng = data.get("lng")
            if lng is not None:
                try:
                    lng = float(lng)
                except (TypeError, ValueError):
                    lng = None

            city = data.get("city")

            def _bool(v, default=True):
                if v is None:
                    return default
                if isinstance(v, bool):
                    return v
                return str(v).strip().lower() not in ("0", "false", "no", "off")

            try:
                luck_count = int(data.get("luckCount") or 8)
            except (TypeError, ValueError):
                luck_count = 8
            luck_count = max(1, min(luck_count, 12))

            late_zi = str(data.get("lateZi") or "next_day")
            if late_zi not in ("next_day", "same_day"):
                late_zi = "next_day"

            try:
                chart = F.paipan(
                    str(birth),
                    gender=gender,
                    longitude=lng,
                    city=city,
                    use_true_solar=_bool(data.get("useTrueSolar"), True),
                    late_zi=late_zi,
                    luck_count=luck_count,
                )
            except ValueError as exc:
                self._send(400, {"error": "bad_request", "message": str(exc)})
                return

            if str(data.get("format") or "json").lower() == "text":
                self._send(200, {"ok": True, "text": F.to_text(chart)})
            else:
                self._send(200, {"ok": True, "chart": chart})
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
    print("HTLB 八字排盘服务已启动： http://%s:%d  %s" % (HOST, PORT, auth_note))
    print("  推导链：出生 -> 四柱 -> 十神/强弱 -> 格局 -> 喜用神 -> 大运流年；仅监听回环地址")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        print("\nHTLB 八字排盘服务已关闭")


if __name__ == "__main__":
    main()
