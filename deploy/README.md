# HTLB-Platform 阿里云部署（内存优化 Tier 2）

把运行内存压到 **2 GB 以下** 的部署方案。核心优化两点：

1. **JVM 调优**：`-Xmx768m -XX:MaxMetaspaceSize=256m` → `-Xms128m -Xmx512m -XX:MaxMetaspaceSize=128m -XX:+UseG1GC`
2. **7 个 Python 微服务合并为单进程**：原本 7 个独立 Python 解释器（各占 30–60 MB 常驻），
   改成由 `deploy/run_services.py` 在一个进程里开 7 个 socket，行为不变，省 200–300 MB。

> RAG 的 BGE 模型本就惰性加载（首次向量检索才初始化 `onnxruntime`），
> 前端走 `npm run build` 后由 Java 托管 `/console/**`（无常驻 node），MySQL 用 RDS（本机 0 占用）。
> 这些已经是最优状态，不需再动。

## 预期内存（来自源码/启动脚本推算）

| 组件 | 优化前 | 优化后 |
|---|---|---|
| Java 后端 (8088) | ~1.1–1.3 GB | **~0.6–0.8 GB** |
| 7 个 Python 微服务 | ~0.35–0.5 GB（7 进程） | **~0.1–0.2 GB（1 进程，空闲）** |
| Ollama (mini 对话) | ~1.5 GB | ~1.5 GB（可选，不装=0） |
| MySQL | 自管 ~0.5 GB | **0（用 RDS）** |
| **不含 Ollama 合计** | ~2.4–2.6 GB（保守上界） | **≈ 0.8–1.1 GB** |
| **含 Ollama 合计** | ~3.9–4.1 GB | **≈ 2.3–2.6 GB** |

→ 不含 Ollama：ECS **4 GB** 绰绰有余（实际只用 ~1 GB，留大把余量）。
→ 含 Ollama：4 GB 偏紧（峰值可能触 2.6 GB），建议 **8 GB**。

## 部署步骤

```bash
# 1) 后端打 jar（本地或 CI 完成，上传到服务器 /opt/htlb）
mvn -DskipTests package

# 2) 前端构建（构建产物由 Java 托管，无需单独 node 进程）
cd htlb-console && npm install && npm run build && cd ..

# 3) 服务器上准备 Python 依赖（一个 venv 即可）
python3 -m venv /opt/htlb/.venv
/opt/htlb/.venv/bin/pip install onnxruntime numpy tokenizers lunar-python
# tianzhi_core 是源码包，位于 datasets/raw/tianzhi-core，fortune_api 会自动加进 sys.path

# 4) 启动
bash deploy/start.sh
# 仅要确定性测算/检索、不要对话：ENABLE_OLLAMA=0 bash deploy/start.sh

# 5) 停止
bash deploy/stop.sh
```

### 用 systemd（推荐生产）

```bash
cp deploy/htlb-backend.service /etc/systemd/system/
cp deploy/htlb-services.service /etc/systemd/system/
# 按需改 /opt/htlb 路径与 java/python3 绝对路径
systemctl daemon-reload
systemctl enable --now htlb-backend htlb-services
```

## 验证内存

部署后用以下命令实测峰值，再微调 `-Xmx`：

```bash
free -h                 # 整机已用/可用
ps -o pid,rss,comm -p $(pgrep -f htlb-admin.jar)   # Java RSS(KB)
ps -o pid,rss,comm -p $(pgrep -f run_services.py)  # 合并 Python RSS
```

若 Java RSS 长期接近 512m，说明流量偏高，把 `-Xmx512m` 调到 `768m` 即可（仍远低于旧值）。

## 端口表

| 端口 | 服务 | 监听 |
|---|---|---|
| 8088 | Java 后端 / 控制台 /console/** | 0.0.0.0（对外） |
| 5099 | mini（智能体，需 Ollama） | 127.0.0.1 |
| 5100 | qimen（奇门） | 127.0.0.1 |
| 5101 | rag（知识库 RAG） | 127.0.0.1 |
| 5102 | wuxing（五行） | 127.0.0.1 |
| 5103 | stock（行情） | 127.0.0.1 |
| 5104 | bazi（八字） | 127.0.0.1 |
| 5105 | radar（时效雷达浏览器 MCP） | 127.0.0.1 |
| 11434 | Ollama（可选） | 127.0.0.1 |

后端经 Nginx 反代 8088 对外；7 个 Python 微服务只回环，由后端薄代理调用，不直接暴露公网。

## 环境变量（凭据不进仓库）

仓库里只有模板 `.env.example`，真实口令写在服务器本地 `.env`（已被 `.gitignore` 忽略：
`deploy/start.sh` 与 `tools/start_all.py` 启动时自动读取）。systemd 部署改用 `EnvironmentFile`。

| 变量 | 说明 | 默认 |
|---|---|---|
| `HTLB_DB_URL` | JDBC 连接串 | 本机 `htlb_platform` |
| `HTLB_DB_USER` / `HTLB_DB_PASSWORD` | 数据库账号口令 | `root` / **空**（必须显式提供） |
| `HTLB_DRUID_ENABLED` | Druid 监控台开关 | `false` |
| `HTLB_DRUID_ALLOW` | Druid 白名单 | `127.0.0.1` |
| `HTLB_DRUID_USER` / `HTLB_DRUID_PASSWORD` | Druid 控制台口令 | **空**（开启时必填） |
| `HTLB_RADAR_TOKEN` | 雷达写接口远程令牌 | **空** = 仅本机回环可写 |

```bash
# 服务器上首次部署
cp .env.example .env && vi .env   # 填 HTLB_DB_PASSWORD 等
```

## 交付冒烟

```bash
python tools/smoke_test.py              # 全量（含 Ollama 对话）：14 项
python tools/smoke_test.py --skip-chat  # 无 Ollama 环境
```

退出码 `0` = 全过，`1` = 有失败项；输出逐项 `PASS/FAIL`，可直接作为发布前门禁。
CI（`.github/workflows/ci.yml`）在 Python / 前端 / Java 三条流水线各自独立跑编译与构建。
