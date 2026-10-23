#!/bin/bash
# 启动 8080 控制台静态托管（与 8088 并存，互不影响）。也可单独执行。
# 8088 仍由 Java 托管 /console/，本进程只读取同一份 dist 并转发 /api。
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGDIR="${HTLB_LOGDIR:-/var/log/htlb}"
mkdir -p "$LOGDIR"
if [ -f "$ROOT/.env" ]; then set -a; . "$ROOT/.env"; set +a; fi
PY="${HTLB_PYTHON:-python3}"
PORT="${HTLB_CONSOLE_PORT:-8080}"
# 默认优先用精简产物（排盘三件套）；没有就用完整 dist
if [ -d "$ROOT/htlb-console/dist-divination" ]; then
  DIST="${HTLB_CONSOLE_DIST:-$ROOT/htlb-console/dist-divination}"
else
  DIST="${HTLB_CONSOLE_DIST:-$ROOT/htlb-console/dist}"
fi
BACKEND="${HTLB_CONSOLE_BACKEND:-127.0.0.1:8088}"

pkill -f "deploy/console_8080.py" 2>/dev/null || true
sleep 1
setsid nohup "$PY" "$ROOT/deploy/console_8080.py" \
  --port "$PORT" --root "$DIST" --backend "$BACKEND" \
  >"$LOGDIR/console-8080.log" 2>&1 </dev/null &
sleep 2

if curl -sL -o /dev/null -w "%{http_code}" --max-time 5 "http://127.0.0.1:${PORT}/" | grep -q 200; then
  echo "CONSOLE_${PORT}_OK  root=$DIST  proxy=$BACKEND"
else
  echo "CONSOLE_${PORT}_FAIL  看 $LOGDIR/console-8080.log"
fi
