# -*- coding: utf-8 -*-
"""
HTLB 本地服务一键托管
====================
把本项目全部本地服务统一拉起 / 查看状态 / 停止。零第三方依赖。

用法:
    python tools/start_all.py            # 拉起所有未运行的服务（幂等，已在跑的跳过）
    python tools/start_all.py --status   # 只看状态，不做任何操作
    python tools/start_all.py --stop     # 停掉全部服务（按端口找 PID 再结束进程）

托管范围（端口固定，前后端依赖关系见 datasets/rag/README.md）:
    mini_server.py   5099  chat 智能体
    qimen_server.py  5100  奇门排盘
    rag_server.py    5101  知识检索（RAG）
    wuxing_server.py 5102  五行人格
    stock_server.py  5103  股票行情/诊股
    htlb-admin.jar   8088  Java 后端（JDK21 全路径启动）

子进程以 DETACHED 方式启动，本脚本退出后服务继续存活；
stdout/stderr 落盘 tools/_logs/<name>.log，排障直接看文件。
"""
import os
import socket
import subprocess
import sys
import time

ROOT = r"E:\Projects\HTLB-Platform"
LOG_DIR = os.path.join(ROOT, "tools", "_logs")

# JDK21 全路径：PATH 里的 java 是 Java 8，直接 java -jar 会报 UnsupportedClassVersionError
JAVA = r"C:\Users\33908\scoop\apps\openjdk21\current\bin\java.exe"
JAR = os.path.join(ROOT, "htlb-admin", "target", "htlb-admin.jar")

SERVICES = [
    ("mini",   5099, os.path.join(ROOT, "tools", "mini_server.py")),
    ("qimen",  5100, os.path.join(ROOT, "tools", "qimen_server.py")),
    ("rag",    5101, os.path.join(ROOT, "tools", "rag_server.py")),
    ("wuxing", 5102, os.path.join(ROOT, "tools", "wuxing_server.py")),
    ("stock",  5103, os.path.join(ROOT, "tools", "stock_server.py")),
]
BACKEND = ("backend", 8088)

DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP


def port_open(port, timeout=0.4):
    """端口有进程监听即视为服务在线。"""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def pids_on(port):
    """netstat 找出监听该端口的 PID 集合（跨 python/java 通用）。"""
    out = subprocess.run(["netstat", "-ano", "-p", "TCP"],
                         capture_output=True, text=True).stdout
    pids = set()
    for ln in out.splitlines():
        parts = ln.split()
        # TCP    0.0.0.0:5099   0.0.0.0:0    LISTENING    1234
        if len(parts) >= 5 and parts[3].upper() == "LISTENING":
            if parts[1].rsplit(":", 1)[-1].isdigit():
                if int(parts[1].rsplit(":", 1)[-1]) == port:
                    pids.add(parts[4])
    return pids


def spawn(name, cmd):
    """独立进程拉起服务，日志落盘。"""
    os.makedirs(LOG_DIR, exist_ok=True)
    log = open(os.path.join(LOG_DIR, f"{name}.log"), "ab")
    subprocess.Popen(
        cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL, creationflags=DETACHED, close_fds=True,
    )


def wait_port(port, seconds=30):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if port_open(port):
            return True
        time.sleep(1)
    return False


def collect_status():
    rows = []
    for name, port, script in SERVICES:
        rows.append((name, port, port_open(port)))
    rows.append((BACKEND[0], BACKEND[1], port_open(BACKEND[1])))
    return rows


def show_status():
    rows = collect_status()
    print(f"{'服务':<10}{'端口':<8}状态")
    for name, port, up in rows:
        print(f"{name:<10}{port:<8}{'在线' if up else '未运行'}")
    return rows


def start_all():
    started, failed = [], []
    for name, port, script in SERVICES:
        if port_open(port):
            print(f"[跳过] {name:<8} {port} 已在运行")
            continue
        if not os.path.exists(script):
            print(f"[缺失] {name:<8} 脚本不存在: {script}")
            failed.append(name)
            continue
        spawn(name, [sys.executable, "-X", "utf8", "-u", script])
        ok = wait_port(port, 20)
        print(f"[启动] {name:<8} {port} {'OK' if ok else '超时（看 tools/_logs/%s.log）' % name}")
        (started if ok else failed).append(name)

    name, port = BACKEND
    if port_open(port):
        print(f"[跳过] {name:<8} {port} 已在运行")
    elif not os.path.exists(JAR):
        print(f"[缺失] {name:<8} jar 不存在: {JAR}（先 mvn clean package）")
        failed.append(name)
    elif not os.path.exists(JAVA):
        print(f"[缺失] {name:<8} JDK21 不存在: {JAVA}")
        failed.append(name)
    else:
        spawn(name, [JAVA, "-jar", JAR])
        ok = wait_port(port, 60)
        print(f"[启动] {name:<8} {port} {'OK' if ok else '超时（看 tools/_logs/backend.log）'}")
        (started if ok else failed).append(name)

    print("-" * 40)
    if failed:
        print(f"未就绪: {', '.join(failed)}")
    else:
        print("全部服务在线。日志目录: tools/_logs/")


def stop_all():
    targets = [(name, port) for name, port, _ in SERVICES] + [BACKEND]
    for name, port in targets:
        pids = pids_on(port)
        if not pids:
            print(f"[无进程] {name:<8} {port}")
            continue
        for pid in pids:
            subprocess.run(["taskkill", "/PID", pid, "/F", "/T"],
                           capture_output=True)
        print(f"[停止] {name:<8} {port} PID={','.join(pids)}")
    time.sleep(1)
    show_status()


def main():
    arg = (sys.argv[1].lower() if len(sys.argv) > 1 else "")
    if arg in ("--stop", "-s"):
        stop_all()
    elif arg in ("--status", "-t"):
        show_status()
    else:
        start_all()


if __name__ == "__main__":
    main()
