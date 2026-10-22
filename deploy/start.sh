#!/usr/bin/env bash
# HTLB-Platform 生产启动（内存优化版，目标 < 1.7GB）
# 用法： bash deploy/start.sh
#
# 设计要点（对应内存优化 Tier 2）：
#   1) Java 后端：堆 512m / 元空间 160m / SerialGC（单用户低并发比 G1 少十几个线程）
#   2) 7 个 Python 微服务合并为单进程（deploy/run_services.py），省 6 份解释器开销
#   3) RAG 的 BGE 模型保持惰性，空闲时不占内存
#   4) 前端走 npm run build 后由 Java 托管 /console/**，无常驻 node 进程
#   5) MySQL 建议用阿里云 RDS（本机 0 占用）；Ollama 仅 mini 对话需要，可关
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# 读取 .env（数据库口令等）；生产更推荐 systemd EnvironmentFile，两者都生效时以已注入的为准
if [ -f "$ROOT/.env" ]; then
  set -a
  . "$ROOT/.env"
  set +a
fi
TOOLS="$ROOT/tools"
PY="${HTLB_PYTHON:-python3}"
JAVA="${HTLB_JAVA:-java}"
LOGDIR="${HTLB_LOGDIR:-/var/log/htlb}"
mkdir -p "$LOGDIR"

echo "==> HTLB 启动（ROOT=$ROOT）"

# 1) 可选 Ollama（mini 对话所需；不需要对话能力请设 ENABLE_OLLAMA=0）
if [ "${ENABLE_OLLAMA:-0}" = "1" ]; then
  if command -v ollama >/dev/null 2>&1; then
    echo "[start] Ollama (11434)"
    nohup ollama serve >"$LOGDIR/ollama.log" 2>&1 &
  else
    echo "[warn] 未找到 ollama，跳过（mini 对话将离线）"
  fi
fi

# 2) Java 后端（调优后的 JVM 参数：堆 512m / 元空间 160m / SerialGC）
if [ ! -f "$ROOT/htlb-admin/target/htlb-admin.jar" ]; then
  echo "[warn] 后端 jar 缺失，请先 mvn -DskipTests package"
else
  echo "[start] Java 后端 (8088)"
  nohup "$JAVA" \
    -Xms64m -Xmx512m -XX:MaxMetaspaceSize=160m \
    -XX:ReservedCodeCacheSize=96m -XX:MaxDirectMemorySize=128m \
    -XX:+UseSerialGC -XX:+ExitOnOutOfMemoryError \
    -jar "$ROOT/htlb-admin/target/htlb-admin.jar" \
    --server.port=8088 --logging.level.com.htlb=info \
    >"$LOGDIR/backend.log" 2>&1 &
fi

# 3) 7 个 Python 微服务（合并为单进程，含 radar 5105）
echo "[start] Python 微服务 (5099-5105)"
HTLB_TOOLS_DIR="$TOOLS" nohup "$PY" "$ROOT/deploy/run_services.py" \
  >"$LOGDIR/services.log" 2>&1 &

echo "==> 启动完成。日志：$LOGDIR/{backend,services,ollama}.log"
echo "    内存目标：HTLB 全栈（含 MySQL）≤ 1.7 GB；Ollama 模型有 GPU 时走显存、无 GPU 时按 ~1.5 GB 计"
