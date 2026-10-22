#!/bin/bash
# ============================================================
# HTLB 盘算台 Linux 停止脚本：按端口找 PID 再杀（与 Windows stop-all.bat 同策略）
# 用法： bash stop.sh
# ============================================================
set -u

for PORT in 8088 5099 5100 5101 5102 5103 5104; do
  PID=$(ss -ltnp 2>/dev/null | awk -v p=":$PORT" '$4 ~ p"$"' \
        | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
  if [ -n "${PID:-}" ]; then
    kill "$PID" 2>/dev/null && echo "stopped :$PORT (pid $PID)" \
      || echo "failed  :$PORT (pid $PID)"
  else
    echo "none     :$PORT 未在监听"
  fi
done
