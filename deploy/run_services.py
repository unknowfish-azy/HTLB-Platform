#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTLB 微服务合并运行器（单进程托管 7 个 HTTP 服务）
================================================
把原本 7 个独立 Python 进程（mini/qimen/rag/wuxing/stock/bazi/radar）合并到
**一个** Python 进程里，各服务仍监听各自端口（5099-5105），对外行为不变，
但省掉 6 份解释器常驻开销（约 200-300 MB）。

内存收益来自：
  * 单一解释器 + 共享已加载模块（lunar_python / tianzhi_core 只加载一次）
  * RAG 的 BGE 模型仍保持惰性（rag_search._EMBEDDER 首次向量检索才初始化，
    onnxruntime / numpy / tokenizers 不会在 import 时加载）

用法：
    python3 deploy/run_services.py
    HTLB_TOOLS_DIR=/path/to/tools python3 deploy/run_services.py
端口可用环境变量覆盖，与原各服务一致：
    HTLB_MINI_PORT / HTLB_QIMEN_PORT / HTLB_RAG_PORT /
    HTLB_WUXING_PORT / HTLB_STOCK_PORT / HTLB_BAZI_PORT / HTLB_RADAR_PORT
服务清单来自 tools/service_manifest.py，与 Windows 的 tools/start_all.py 共用一份。
"""
import importlib
import os
import signal
import sys
import threading
from http.server import ThreadingHTTPServer

# 定位 tools 目录（包含各 *_server.py 及其依赖模块）
TOOLS_DIR = os.environ.get("HTLB_TOOLS_DIR") or os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools")
)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from service_manifest import SERVICES  # noqa: E402  单一数据源

_servers = []
_stop = threading.Event()


def _run_one(modname, host, port):
    try:
        mod = importlib.import_module(modname)
    except Exception as exc:  # 单个服务加载失败不应拖垮整体
        print(f"[warn] 加载 {modname} 失败：{exc}", file=sys.stderr)
        return
    # 模块自带的常驻维护线程（如 stock_server 的记忆库回填/反思调度）：
    # 合并运行不走各模块 main()，这里补齐，保证与独立运行行为一致
    sched = getattr(mod, "_memory_scheduler", None)
    if callable(sched):
        threading.Thread(target=sched, daemon=True).start()
    try:
        httpd = ThreadingHTTPServer((host, port), mod.Handler)
    except OSError as exc:
        print(f"[error] {modname} 绑定 {host}:{port} 失败：{exc}", file=sys.stderr)
        return
    _servers.append(httpd)
    print(f"[ok] {modname} -> http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except Exception:
        pass


def _shutdown(*_):
    print("\n[stop] 正在关闭所有服务...", flush=True)
    for s in _servers:
        try:
            s.shutdown()
        except Exception:
            pass
    _stop.set()


def main():
    for _name, modname, port, envkey, _desc in SERVICES:
        p = int(os.environ.get(envkey, port))
        t = threading.Thread(target=_run_one, args=(modname, "127.0.0.1", p), daemon=True)
        t.start()
    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    print(f"[start] 已启动 {len(SERVICES)} 个微服务（单进程）", flush=True)
    _stop.wait()
    print("[done] 全部服务已停止", flush=True)


if __name__ == "__main__":
    main()
