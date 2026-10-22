# -*- coding: utf-8 -*-
"""HTLB 本地服务清单（单一数据源）

Windows 多进程托管 tools/start_all.py 与 Linux 单进程部署
deploy/run_services.py 都从这里读，新增/调整服务只改这一处。

字段：(名称, 模块名, 默认端口, 端口环境变量, 说明)

模块名对应 tools/<模块名>.py，端口变量与各服务独立运行时的约定一致；
start_all.py 忽略环境变量（Windows 开发机固定端口），run_services.py 会读取。
"""

SERVICES = [
    ("mini",   "mini_server",   5099, "HTLB_MINI_PORT",   "chat 智能体"),
    ("qimen",  "qimen_server",  5100, "HTLB_QIMEN_PORT",  "奇门排盘"),
    ("rag",    "rag_server",    5101, "HTLB_RAG_PORT",    "知识检索（RAG）"),
    ("wuxing", "wuxing_server", 5102, "HTLB_WUXING_PORT", "五行人格"),
    ("stock",  "stock_server",  5103, "HTLB_STOCK_PORT",  "股票行情/诊股"),
    ("bazi",   "bazi_server",   5104, "HTLB_BAZI_PORT",   "八字排盘"),
    ("radar",  "radar_server",  5105, "HTLB_RADAR_PORT",  "时效雷达浏览器 MCP"),
]

BACKEND_PORT = 8088
