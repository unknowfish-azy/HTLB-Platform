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
    bazi_server.py   5104  八字排盘
    radar_server.py  5105  时效雷达浏览器 MCP
    htlb-admin.jar   8088  Java 后端（JDK21 全路径启动）

本脚本与 deploy/run_services.py 共用 tools/service_manifest.py 的服务清单，
新增服务只改那份清单，两边自动保持一致。

子进程以 DETACHED 方式启动，本脚本退出后服务继续存活；
stdout/stderr 落盘 tools/_logs/<name>.log，排障直接看文件。
"""
import os
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from service_manifest import SERVICES as SERVICE_MANIFEST  # noqa: E402

ROOT = r"E:\Projects\HTLB-Platform"
LOG_DIR = os.path.join(ROOT, "tools", "_logs")

# JDK21 全路径：PATH 里的 java 是 Java 8，直接 java -jar 会报 UnsupportedClassVersionError
JAVA = r"C:\Users\33908\scoop\apps\openjdk21\current\bin\java.exe"
JAR = os.path.join(ROOT, "htlb-admin", "target", "htlb-admin.jar")

# 堆内存上限：本地只服务一个控制台 + 薄代理，实测堆用 ~215MB / 元空间 ~98MB。
# 用 SerialGC 而不是 G1：单用户低并发下少十几个 GC 线程和 Remset，常驻内存更低。
# 可用 HTLB_JAVA_OPTS 整体覆盖（空格分隔）。
JAVA_OPTS = [
    "-Xms64m", "-Xmx512m",
    "-XX:MaxMetaspaceSize=160m",
    "-XX:ReservedCodeCacheSize=96m",
    "-XX:MaxDirectMemorySize=128m",
    "-XX:+UseSerialGC",
    "-XX:+ExitOnOutOfMemoryError",
]
JAVA_OPTS = os.environ.get("HTLB_JAVA_OPTS", "").split() or JAVA_OPTS

SERVICES = [
    (name, port, os.path.join(ROOT, "tools", module + ".py"))
    for name, module, port, _env, _desc in SERVICE_MANIFEST
]
BACKEND = ("backend", 8088)

DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

# Ollama 本地推理（内存优化三件套）：
#   NUM_PARALLEL=1        单用户本地只跑一路对话；每多一路就多一份 KV 缓存
#   MAX_LOADED_MODELS=1   只驻留一个模型
#   KV_CACHE_TYPE=q8_0    KV 缓存 8bit 量化，上下文内存省约一半
#   FLASH_ATTENTION=1     FlashAttention，推理省显存/内存
#   KEEP_ALIVE=3m         空闲 3 分钟自动卸载模型（省 ~1.3GB 常驻）
OLLAMA_EXE = r"C:\Users\33908\AppData\Local\Programs\Ollama\ollama.exe"
OLLAMA_PORT = 11434
OLLAMA_ENV = {
    "OLLAMA_NUM_PARALLEL": "1",
    "OLLAMA_MAX_LOADED_MODELS": "1",
    "OLLAMA_KV_CACHE_TYPE": "q8_0",
    "OLLAMA_FLASH_ATTENTION": "1",
    "OLLAMA_KEEP_ALIVE": "3m",
}


def _load_env():
    """读取仓库根 .env（KEY=VALUE，# 注释），不覆盖已存在的环境变量。

    数据库口令等敏感项只从环境注入，仓库里不存明文默认值。
    """
    path = os.path.join(ROOT, ".env")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if key and key not in os.environ:
                    os.environ[key] = value.strip()
    except OSError:
        pass


_load_env()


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
        spawn(name, [JAVA, *JAVA_OPTS, "-jar", JAR])
        ok = wait_port(port, 60)
        print(f"[启动] {name:<8} {port} {'OK' if ok else '超时（看 tools/_logs/backend.log）'}")
        (started if ok else failed).append(name)

    # Ollama：带内存优化环境变量拉起（模型按需加载，KEEP_ALIVE 空闲自卸载）
    if not os.path.exists(OLLAMA_EXE):
        print(f"[缺失] {'ollama':<8} exe 不存在: {OLLAMA_EXE}")
    elif port_open(OLLAMA_PORT):
        print(f"[跳过] {'ollama':<8} {OLLAMA_PORT} 已在运行（如需新环境变量请先 taskkill）")
    else:
        env = dict(os.environ)
        env.update(OLLAMA_ENV)
        os.makedirs(LOG_DIR, exist_ok=True)
        log = open(os.path.join(LOG_DIR, "ollama.log"), "ab")
        subprocess.Popen([OLLAMA_EXE, "serve"], cwd=ROOT, env=env,
                         stdout=log, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, creationflags=DETACHED,
                         close_fds=True)
        ok = wait_port(OLLAMA_PORT, 20)
        print(f"[启动] {'ollama':<8} {OLLAMA_PORT} {'OK' if ok else '超时（看 tools/_logs/ollama.log）'}")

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
