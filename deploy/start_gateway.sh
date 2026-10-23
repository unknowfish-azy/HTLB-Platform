#!/bin/bash
# 启动 Ollama 兼容网关（云端转发）。由 deploy/start.sh 调用，也可单独执行。
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGDIR="${HTLB_LOGDIR:-/var/log/htlb}"
mkdir -p "$LOGDIR"
if [ -f "$ROOT/.env" ]; then set -a; . "$ROOT/.env"; set +a; fi
PY="${HTLB_PYTHON:-python3}"
pkill -f "tools/deploy/ollama_compat.py" 2>/dev/null || true
sleep 1
OLLAMA_COMPAT_API_KEY="${OLLAMA_COMPAT_API_KEY:-}" \
OLLAMA_COMPAT_UPSTREAM="${OLLAMA_COMPAT_UPSTREAM:-qwen-plus}" \
OLLAMA_COMPAT_NAME="${HTLB_MINI_MODEL:-qwen2.5:0.5b}" \
OLLAMA_COMPAT_PORT="${OLLAMA_COMPAT_PORT:-11434}" \
setsid nohup "$PY" "$ROOT/tools/deploy/ollama_compat.py" \
  >"$LOGDIR/ollama.log" 2>&1 </dev/null &
sleep 2
curl -s --max-time 5 "http://127.0.0.1:11434/api/version" && echo " GATEWAY_OK" || echo "GATEWAY_FAIL"
