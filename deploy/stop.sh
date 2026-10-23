#!/usr/bin/env bash
# HTLB 停止（按进程名 + 端口兜底）
set -u
echo "==> 停止 HTLB"
PIDS=$(ps -eo pid,args | grep -E "htlb-admin.jar|deploy/run_services.py|deploy/console_8080.py|ollama serve" | grep -v grep | awk '{print $1}')
if [ -n "$PIDS" ]; then
  kill $PIDS 2>/dev/null
  sleep 2
  kill -9 $PIDS 2>/dev/null || true
fi
for p in 8088 8080 5099 5100 5101 5102 5103 5104 11434; do
  pid=$(lsof -ti tcp:$p 2>/dev/null || true)
  [ -n "$pid" ] && kill -9 $pid 2>/dev/null || true
done
echo "==> 已停止"
