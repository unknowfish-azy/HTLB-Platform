#!/bin/bash
# ============================================================
# HTLB 盘算台 Linux 启动脚本（替代 Windows 的 start.bat）
# 用法： bash start.sh
# 特性：端口已在监听就跳过（幂等）；每个服务独立日志；带等待与超时提示
# ============================================================
set -u

APP_HOME=/home/htlb/htlb-platform
JAVA_BIN=/usr/local/java/bin/java
# 宝塔 Python 管理器装的 Python 3.11；路径按实际调整
# （`ls /www/server/python/` 看真实目录名）
PY_BIN=/www/server/python/python3.11/bin/python3
LOG_DIR=/home/htlb/logs
mkdir -p "$LOG_DIR"

port_open() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null && { exec 3>&- 3<&-; return 0; }
  return 1
}

wait_port() { # $1=port $2=seconds
  local i
  for ((i = 1; i <= $2; i++)); do
    port_open "$1" && return 0
    sleep 1
  done
  return 1
}

start_py() { # $1=key $2=port
  if port_open "$2"; then
    echo "[skip] $1 :$2 已在监听（外部进程，不动）"
    return 0
  fi
  cd "$APP_HOME/tools" || return 1
  nohup "$PY_BIN" -X utf8 "${1}_server.py" >>"$LOG_DIR/$1.log" 2>&1 &
  if wait_port "$2" 20; then
    echo "[ ok ] $1 :$2"
  else
    echo "[fail] $1 :$2 20s 未监听，查 $LOG_DIR/$1.log"
  fi
}

echo "== 后端 htlb-admin :8088 =="
if ! port_open 8088; then
  cd "$APP_HOME" || exit 1
  export HTLB_CONSOLE_DIST="$APP_HOME/htlb-console/dist"
  nohup "$JAVA_BIN" -Xms256m -Xmx768m \
    -jar htlb-admin/target/htlb-admin.jar \
    --server.port=8088 \
    --logging.level.com.htlb=info \
    >>"$LOG_DIR/admin.log" 2>&1 &
fi
if wait_port 8088 90; then
  echo "[ ok ] backend :8088"
else
  echo "[fail] backend 90s 未监听，查 $LOG_DIR/admin.log"
fi

echo "== 六个 Python 微服务 =="
start_py mini   5099
start_py qimen  5100
start_py rag    5101
start_py wuxing 5102
start_py stock  5103
start_py bazi   5104

echo ""
echo "全部就绪。控制台： http://<服务器IP>:8088/console/"
echo "日志目录： $LOG_DIR"
