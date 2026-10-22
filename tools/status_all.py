# -*- coding: utf-8 -*-
r"""
HTLB-Platform 全部服务健康巡检（纯标准库，无三方依赖）
=====================================================
被 bin\status-all.bat 调用，也可以单独跑：

    python tools/status_all.py

输出三列：端口 / 服务 / 状态（谁在监听 + HTTP 探测结果）。

注意：这里刻意禁用了系统代理。本机配过 Clash 之类的代理（注册表 ProxyServer
=127.0.0.1:7890），代理关掉后 urllib 会把「连不上代理」误报成服务离线，
上一版 stock_server 就是这么被坑的（详见 2026-10-21 排查记录）。
"""
import socket
import urllib.error
import urllib.request

# (端口, 名称, 健康探测路径)  路径为 None 表示只查端口
SERVICES = [
    (3306, "MySQL 数据库", None),
    (6379, "Redis 缓存", None),
    (11434, "Ollama 大模型", "/api/tags"),
    (8088, "后端 htlb-admin", "/"),
    (5177, "控制台 htlb-console", "/"),
    (5176, "旧版界面 htlb-ui", "/"),
    (5099, "微服务 mini 智能体", "/v1/health"),
    (5100, "微服务 qimen 奇门", "/v1/health"),
    (5101, "微服务 rag 知识库", "/v1/health"),
    (5102, "微服务 wuxing 五行", "/v1/health"),
    (5103, "微服务 stock 行情", "/v1/health"),
    (5104, "微服务 bazi 八字", "/v1/health"),
]

OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def listener(port, timeout=0.4):
    """端口是否有人监听（只连不读，判定占用）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def probe(port, path, timeout=2.0):
    """HTTP 健康探测，返回 (是否通, 说明)。"""
    try:
        with OPENER.open("http://127.0.0.1:%d%s" % (port, path), timeout=timeout) as r:
            return True, "HTTP %d" % r.status
    except urllib.error.HTTPError as e:
        # 401/404 之类说明服务活着，只是路径不对
        return True, "HTTP %d" % e.code
    except Exception as e:  # noqa: BLE001
        return False, type(e).__name__


def main():
    print("")
    print("  端口     服务                    状态")
    print("  ------   --------------------    ----------------------------------")
    for port, name, path in SERVICES:
        if not listener(port):
            print("  %-7d  %-20s  离线（端口未监听）" % (port, name))
            continue
        if path is None:
            print("  %-7d  %-20s  在线（端口已监听）" % (port, name))
            continue
        ok, detail = probe(port, path)
        flag = "在线" if ok else "端口在但无响应"
        print("  %-7d  %-20s  %s  %s" % (port, name, flag, detail))
    print("")


if __name__ == "__main__":
    main()
