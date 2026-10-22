# -*- coding: utf-8 -*-
"""
HTLB 交付冒烟测试
=================
一条命令验证「服务在、检索通、排盘通、对话通、索引全」。零第三方依赖。

用法:
    python tools/smoke_test.py                 # 全量（含对话，需要 Ollama）
    python tools/smoke_test.py --skip-chat     # 无 Ollama / CI 环境
    python tools/smoke_test.py --json          # 机器可读结果

退出码 0 = 全过；1 = 有失败项（可直接接 CI / 发布前门禁）。
后端未启动时会给出一条明确的修复提示，而不是抛栈。
"""
import argparse
import json
import os
import socket
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.environ.get("HTLB_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT, "datasets", "rag", "htlb_rag.sqlite")

# (名称, 端口, 说明) —— 与 tools/service_manifest.py 保持一致，这里是交付视角的最小集合
PY_SERVICES = [
    ("mini", 5099),
    ("qimen", 5100),
    ("rag", 5101),
    ("wuxing", 5102),
    ("stock", 5103),
    ("bazi", 5104),
    ("radar", 5105),
]


class Checker:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.rows = []

    def add(self, name, ok, detail=""):
        self.rows.append({"name": name, "ok": bool(ok), "detail": detail})
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))
        return ok

    @property
    def failed(self):
        return [r for r in self.rows if not r["ok"]]


def http_json(url, payload=None, timeout=30):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def port_open(port, host="127.0.0.1", timeout=1.0):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def check_services(c):
    for name, port in PY_SERVICES:
        if not port_open(port):
            c.add(f"服务 {name}:{port}", False, "端口未监听（python tools/start_all.py）")
            continue
        try:
            body = http_json(f"http://127.0.0.1:{port}/v1/health", timeout=5)
            ok = body.get("ok", True) is not False
            c.add(f"服务 {name}:{port}", ok, "health ok" if ok else str(body)[:120])
        except Exception as e:  # noqa: BLE001  健康检查要吞掉所有网络异常
            c.add(f"服务 {name}:{port}", False, f"health 失败：{e}")


def check_backend(c):
    if not port_open(8088):
        c.add("后端 8088", False, "未启动（bin\\start-all.bat 或 deploy/start.sh）")
        return False
    try:
        body = http_json(f"{c.base}/api/htlb/rag/health", timeout=10)
        c.add("后端 8088 /rag/health", body.get("code") == 0,
              f"code={body.get('code')}")
        return body.get("code") == 0
    except Exception as e:  # noqa: BLE001
        c.add("后端 8088 /rag/health", False, str(e)[:160])
        return False


def check_search(c):
    cases = [
        ("A 人生策略", "换工作要注意什么", "A"),
        ("C 八字断语", "正官格", "C"),
        ("L 齐民要术", "梨树怎么嫁接", "L"),
    ]
    for name, query, module in cases:
        q = urllib.parse.quote(query)
        url = f"{c.base}/api/htlb/rag/search?q={q}&module={module}&topK=3&mode=keyword"
        try:
            body = http_json(url, timeout=30)
            hits = ((body.get("data") or {}).get("hits") or [])
            hit_mods = {h.get("module") for h in hits}
            ok = body.get("code") == 0 and bool(hits) and module in hit_mods
            c.add(f"检索 {name}", ok,
                  f"{len(hits)} 条，模块={sorted(m for m in hit_mods if m)}")
        except Exception as e:  # noqa: BLE001
            c.add(f"检索 {name}", False, str(e)[:160])


def check_bazi(c):
    q = urllib.parse.quote("1990-05-15 14:30")
    url = f"{c.base}/api/htlb/bazi/paipan?birth={q}&gender=male"
    try:
        body = http_json(url, timeout=60)
        data = body.get("data") or {}
        ok = body.get("code") == 0 and bool(data)
        c.add("排盘 八字", ok, f"code={body.get('code')} keys={len(data)}")
    except Exception as e:  # noqa: BLE001
        c.add("排盘 八字", False, str(e)[:160])


def check_chat(c):
    payload = {"message": "梨树怎么嫁接？", "roleId": "guji", "roleName": "古籍先生"}
    try:
        body = http_json(f"{c.base}/api/htlb/mini/chat", payload, timeout=180)
        data = body.get("data") or {}
        cites = data.get("citations") or []
        ok = body.get("code") == 0 and bool(data.get("content")) and bool(cites)
        c.add("对话 古籍先生（检索+引用）", ok,
              f"{len(cites)} 条引用，{data.get('elapsedMs')}ms")
    except Exception as e:  # noqa: BLE001
        c.add("对话 古籍先生（检索+引用）", False, f"{e}（无 Ollama 时用 --skip-chat）")


def check_index(c):
    if not os.path.exists(DB_PATH):
        c.add("索引 SQLite", False, f"缺失：{DB_PATH}（python tools/rag_build.py）")
        return
    try:
        con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        try:
            total = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            mods = dict(con.execute("SELECT module, COUNT(*) FROM chunks GROUP BY module"))
            l_count = mods.get("L", 0)
            has_vec = con.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name='chunk_embedding'"
            ).fetchone()[0] > 0
            vec = con.execute("SELECT COUNT(*) FROM chunk_embedding").fetchone()[0] if has_vec else 0
        finally:
            con.close()
        ok = total >= 3000 and l_count > 0 and (not has_vec or vec == total)
        c.add("索引 SQLite", ok,
              f"{total} chunk / L={l_count} / 向量={vec}")
    except Exception as e:  # noqa: BLE001
        c.add("索引 SQLite", False, str(e)[:160])


def main(argv=None):
    ap = argparse.ArgumentParser(description="HTLB 交付冒烟测试")
    ap.add_argument("--base", default="http://127.0.0.1:8088", help="后端地址")
    ap.add_argument("--skip-chat", action="store_true", help="跳过需要 Ollama 的对话检查")
    ap.add_argument("--json", action="store_true", dest="as_json", help="输出 JSON")
    args = ap.parse_args(argv)

    c = Checker(args.base)
    check_index(c)
    check_services(c)
    backend_ok = check_backend(c)
    if backend_ok:
        check_search(c)
        check_bazi(c)
        if not args.skip_chat:
            check_chat(c)

    total = len(c.rows)
    failed = c.failed
    if args.as_json:
        print(json.dumps({"total": total, "failed": len(failed),
                          "rows": c.rows}, ensure_ascii=False, indent=2))
    print()
    print(f"冒烟结果：{total - len(failed)}/{total} 通过")
    if failed:
        print("失败项：" + "、".join(r["name"] for r in failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
