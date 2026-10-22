# HTLB-Platform 项目长期约定

## 服务启停策略（用户 2026-10-21 明确决定）

**不要自动重拉服务。** 本机会话会周期性清扫进程树（间隔已缩短到几分钟），
后台任务拉起的六个 Python 微服务 + 后端 java 都撑不过一轮。反复重拉只是让
"已恢复"多出现一次，几分钟后照旧。

约定：
- 收到后台任务 failed 通知 → **只做体检、不自动重启**，除非用户明确要求
- 服务要长期跑，由用户**在自己终端里执行 `start.bat`**（新开独立窗口，不受进程树回收影响）
- 我这边只在用户说"拉起来 / 我要用"时才按"每个服务一个后台任务"的方式拉一次，
  并说明它随时可能被清扫

体检唯一可信方式：
```bash
"C:/Users/33908/.workbuddy/binaries/python/envs/default/Scripts/python.exe" \
  "E:/Projects/HTLB-Platform/tools/_probe_all.py" > ".../tools/_probe_all.log" 2>&1
```
再用 Read 读 log。该脚本用 `ProxyHandler({})` 直连 —— 本机注册表
`ProxyServer=127.0.0.1:7890`、env `HTTP_PROXY=127.0.0.1:54969`，`urllib` 默认走代理，
会把正常请求变成 10061 / 502，造出"服务全挂"假象。

## 环境坑（详见技能 win-broken-shell-workaround / htlb-console-frontend-verify）

- 本机 shell 的 coreutils 缺失：带管道的命令静默失败且退出码仍是 0，
  `netstat | grep` 空输出不代表没有监听
- 启动后端必须显式 `--server.port=8088`（env `SERVER__PORT` 会把端口劫持到 64160）
- `mvn compile` 不算数，改 Java 代码必须整包 `package` 再重启
- bat 脚本是 GBK；Python 里处理含 `%JAVA_HOME%` 的字符串不能用 `%` 格式化
- **PowerShell `Start-Process` 在本机必失败**：env 里 `HTTP_PROXY` 与 `http_proxy` 同时存在
  （仅大小写不同），它构造环境变量时抛 ArgumentException。要后台/隐藏窗口拉进程就用
  `cmd /c start "title" /min /d <dir> <exe> <args>`；PID 拿不到，收尾按端口查 PID 再
  `taskkill /F /T`（与 bin\stop-all.bat 一致）
- Bash 里不允许调 PowerShell（安全策略拦截），必须走 PowerShell 工具；
  而 PowerShell 工具的输出经常被吞，可靠做法是让脚本 `| Out-File` 到文件再 Read

## 架构现状

- 前端：`htlb-console`（React 19 + Vite + Tailwind 4 + shadcn）是唯一默认入口，
  构建产物由后端 8088 托管在 `/console/**`（`ConsoleViewController`，SPA fallback）
- 旧 Vue `htlb-ui`（5176）代码保留，不再是默认入口
- 后端是薄代理：rag 5101 / bazi 5104 / wuxing 5102 / qimen 5100 / stock 5103 / mini 5099
- `/status` 接口用 `AjaxResult.success(String)`，结果在 `msg` 不在 `data`，
  前端要用 `statusApi` 取值
- **mini（5099）依赖本地 Ollama**：`mini_agent.py` 固定调 `127.0.0.1:11434`、
  模型 `qwen3:1.7b`、禁止云模型。Ollama 没起时 `/v1/status` = offline，
  前端报「本地模型运行时离线」。便携版装在 `E:\Tools\ollama\ollama-windows-amd64`，
  模型目录 `E:\Tools\ollama\models`（env `OLLAMA_MODELS`），启动走
  `E:\Tools\ollama\start-ollama.bat`
- 前端 public 素材路径**必须带 base 前缀**：构建 base 是 `/console/`，写死
  `/characters...` 会 302；统一用 `import.meta.env.BASE_URL` 拼

## PCL2 启动适配（2026-10-22 新增，独立工程）

- 适配层在 **E:\PCL-HTLB**（不在本仓库内 —— 用户明确要求不放 E:\Projects 下）；
  PCL 游戏目录是 **E:\MC**，版本 id **pansuantai**
- 原项目代码一行未动：只靠 `E:\MC\versions\pansuantai\pansuantai.json` 里的
  `mainClass=com.htlb.pcl.Launcher`，把 PCL 当通用 jar 启动器用
- 改启动器代码后必须 `build.bat` 重新打包 **并** `install.bat` 重装
  （sha1 变了不重装，PCL 会报「缺少文件」）
- 启动器现在管 8 个进程：Ollama(11434) + 六个微服务 + 后端；Ollama 排第一且
  退出时默认保留（`ollama.stop.on.exit=false`）。配置在 config\launcher.properties
- Bash / PowerShell 工具**都不允许直接调 cmd.exe**，但 Java 内 ProcessBuilder
  调 cmd 可以 —— 验证启动器行为只能真跑它一次
- 详见 `E:\PCL-HTLB\README.md`；可复用套路已沉淀为技能 `pcl2-custom-version`
