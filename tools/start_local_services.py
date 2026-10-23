# -*- coding: utf-8 -*-
"""
HTLB 本地回环微服务统一拉起脚本
===============================

后端 htlb-admin（8088）是一堆**薄代理**：它自己不算命、不检索、不爬行情，
全部转发给本机的 Python 微服务。所以这些服务没起来时，前端对应页面必然 503。

这些进程之前是各自手工 `python tools/xxx_server.py` 起的，容易被环境回收，
一掉就是整页不可用且报错信息不直观。本脚本一次拉起全部，并逐个等健康通过。

端口约定（改端口必须同步 htlb-admin/src/main/resources/application.yml）：
    5099 mini   算卦智能体
    5100 qimen  奇门排盘
    5101 rag    RAG 检索（FTS5 + 向量）
    5102 wuxing 五行人格
    5103 stock  股票行情/指标/舆情/诊股
    5104 bazi   八字排盘（tianzhi-core）

用法：
    python tools/start_local_services.py            # 拉起全部（已健康的跳过）
    python tools/start_local_services.py rag bazi   # 只拉起指定服务
    python tools/start_local_services.py --stay     # 拉起后常驻，不退出

⚠ 关于常驻：本机环境下，一个前台命令结束时**它整棵进程树会被回收**，
所以直接前台跑完本脚本，刚拉起的服务会跟着没。要么加 `--stay` 让它常驻，
要么（更稳）逐个用后台任务启动，例如：
    python tools/bazi_server.py &
    python tools/rag_server.py &
"""
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TOOLS = os.path.join(ROOT, "tools")
LOG_DIR = os.path.join(TOOLS, "logs")

SERVICES = [
    ("mini", 5099, "mini_server.py"),
    ("qimen", 5100, "qimen_server.py"),
    ("rag", 5101, "rag_server.py"),
    ("wuxing", 5102, "wuxing_server.py"),
    ("stock", 5103, "stock_server.py"),
    ("bazi", 5104, "bazi_server.py"),
]

def healthy(port: int, timeout: float = 1.5) -> bool:
    try:
        r = urllib.request.urlopen("http://127.0.0.1:%d/v1/health" % port, timeout=timeout)
        return r.status == 200
    except (urllib.error.URLError, OSError):
        return False

def start(name: str, port: int, script: str) -> bool:
    if healthy(port):
        print("  [%s] 已在运行（:%d），跳过" % (name, port))
        return True

    path = os.path.join(TOOLS, script)
    if not os.path.exists(path):
        print("  [%s] 脚本缺失：%s" % (name, path))
        return False

    os.makedirs(LOG_DIR, exist_ok=True)
    log = open(os.path.join(LOG_DIR, "%s.log" % name), "a", encoding="utf-8")
    # DETACHED_PROCESS：让服务脱离本脚本独立存活
    subprocess.Popen([sys.executable, "-u", path], cwd=ROOT, stdout=log, stderr=log,
                     creationflags=0x00000008)

    for _ in range(60):
        time.sleep(0.5)
        if healthy(port):
            print("  [%s] 已启动（:%d）" % (name, port))
            return True
    print("  [%s] 启动超时（:%d），请查看 logs/%s.log" % (name, port, name))
    return False

def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    stay = "--stay" in sys.argv[1:]
    want = args or [s[0] for s in SERVICES]
    picked = [s for s in SERVICES if s[0] in want]
    unknown = [w for w in want if w not in {s[0] for s in SERVICES}]
    if unknown:
        print("未知服务：%s（可选：%s）" % ("、".join(unknown), "、".join(s[0] for s in SERVICES)))

    print("拉起 HTLB 本地微服务…")
    ok = True
    for name, port, script in picked:
        ok = start(name, port, script) and ok

    print("\n健康巡检：")
    for name, port, _ in SERVICES:
        print("  %-7s %5d  %s" % (name, port, "在线" if healthy(port) else "离线"))

    if stay:
        # 常驻：本进程不退，子进程才不会被环境随进程树一起回收
        print("\n常驻中（Ctrl+C 退出）…")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
