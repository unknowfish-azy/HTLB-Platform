# HTLB-Platform

基于《高性价比人生指南》(HowToLiveBetter) 知识库的可检索平台，后端为改造后的若依 v4.8.3
(Spring Boot 4.1 + **Java 21** + Shiro + MyBatis)。

- 主前端：**htlb-console**（React 19 + Vite 8 + TS + Tailwind 4 / shadcn 结构），23 条前端路由
- 旧前端：htlb-ui（Vue3 + Vite），**已不再是默认入口**，代码保留供对照

- 代码：`E:\Projects\HTLB-Platform`（从 `E:\RuoYi` 复制改名，`com.ruoyi → com.htlb`）
- 知识库真源（只读）：`E:\Projects\HowToLiveBetter`，34 节 / 765 条 / CC BY 4.0
- 数据库：MySQL 库 `htlb_platform`（系统表 + 知识库表 + P0 表）
- 上游快照：commit `5f210ca953b7b538c042ad8515d5c355b766a194`（2026-10-20）
- 上游项目：<https://github.com/eternity4719/HowToLiveBetter>
- 许可与署名：见 `LICENSE`（RuoYi MIT）与 `NOTICE`（上游内容 CC BY 4.0）

> 本项目是检索与决策辅助工具，不构成医疗、法律或投资建议。数字与法条以原文及官方来源为准。

## 启动

### 一键启动（推荐）

用 `start.bat` 可一键拉起**后端 + 控制台 + 六个本地 Python 微服务**（5099 智能体 / 5100 奇门 /
5101 知识库 RAG / 5102 五行 / 5103 行情 / 5104 八字），已在监听的端口会自动跳过。
这些服务是「知识检索 / 确定性测算 / 股票分析 / 智能体」几组页面的数据源，没起对应页面会显示
「服务离线」。手动单起知识库服务：

```
python -X utf8 E:\Projects\HTLB-Platform\tools\rag_server.py      # 5101
```

### 分步启动

```powershell
# 0. 首次初始化：系统表 + 知识库 JSON 导入 + P0 迁移/种子
#    若 htlb_platform 已有系统表与 htlb_entry，可跳过前两步
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 -e "create database if not exists htlb_platform default character set utf8mb4 collate utf8mb4_0900_ai_ci"
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 htlb_platform -e "source E:/Projects/HTLB-Platform/sql/ry_20260319.sql"
python -X utf8 E:\Projects\HTLB-Platform\tools\import_book.py --load
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 htlb_platform -e "source E:/Projects/HTLB-Platform/sql/htlb_p0.sql"
python -X utf8 E:\Projects\HTLB-Platform\tools\seed_sources.py

# 1. 后端 8088（Spring Boot 4 必须 JDK21；系统默认 java 1.8 不行）
#    ⚠ 必须显式带 --server.port=8088：环境中存在覆盖 server.port 的变量，
#      否则后端会去绑 64160（已被其它进程占用）而启动失败
$env:JAVA_HOME='C:\Users\33908\scoop\apps\openjdk21\current'
$env:Path="$env:JAVA_HOME\bin;$env:PATH"
mvn -q -DskipTests package
& "$env:JAVA_HOME\bin\java.exe" -jar E:\Projects\HTLB-Platform\htlb-admin\target\htlb-admin.jar --server.port=8088

# 2. React 控制台 —— 开发模式 5177（改代码即时生效）
cd E:\Projects\HTLB-Platform\htlb-console
npm install
npm run dev

# 3. React 控制台 —— 单端口部署（推荐给非开发场景）
#    构建产物由后端直接托管在 /console/** 下，前端重新 build 无需重打 jar
cd E:\Projects\HTLB-Platform\htlb-console
npm run build
# 之后访问 http://localhost:8088/console/ ，只跑后端一个进程即可
```

- 控制台（单端口）：<http://localhost:8088/console/>（需先 `npm run build`）
- 控制台（开发）：<http://localhost:5177/>
- 内置管理台：<http://localhost:8088>（默认 `admin / admin123`，首次登录后请改密）
- 旧 Vue 前端：代码保留在 `htlb-ui`，需手动 `npm run dev`（端口 5176），不再随 `start.bat` 启动

单端口托管由 `htlb.web.controller.console.ConsoleViewController` 负责：把
`htlb.console.dist`（默认 `E:/Projects/HTLB-Platform/htlb-console/dist`，可用环境变量
`HTLB_CONSOLE_DIST` 覆盖）挂在 `/console/**` 下，未命中的子路径回落到 `index.html`
（保证 `/console/bazi` 这类前端路由刷新可用）；Shiro 对 `/console/**` 匿名放行，
登录由前端自己的 `/login` 页与 `RequireAuth` 守卫承担。
- 匿名 API：`/api/htlb/*`；知识读接口匿名，决策写接口按浏览器匿名 ID 隔离，雷达写操作只允许本机或令牌

### 时效雷达配置

`htlb-admin/src/main/resources/application.yml`：

```yaml
htlb:
  radar:
    token: ${HTLB_RADAR_TOKEN:}   # 留空 = 只允许本机回环调用
    cron: "${HTLB_RADAR_CRON:0 30 4 * * ?}"
    # 单轮最多检查多少个到期来源（旧值为硬编码 5，20 个启用源要 4 天才轮完一遍）
    max-per-run: ${HTLB_RADAR_MAX_PER_RUN:20}
    # 跨域并发度；同一域名仍然串行，避免给政府站点造成并发压力
    parallel: ${HTLB_RADAR_PARALLEL:4}
    # 同一域名两次请求之间的最小间隔（毫秒），0 表示不限
    per-domain-gap-ms: ${HTLB_RADAR_GAP_MS:1200}
    # 整轮任务的兜底超时（分钟），防止某个源卡死拖住定时任务
    run-timeout-minutes: ${HTLB_RADAR_TIMEOUT_MIN:15}
```

- 定时任务默认每天 `04:30` 检查到期来源，单轮上限默认 20（旧值硬编码 5）：20 个启用源一轮跑完，
  轮转周期从 4 天压到 1 天；抓取按域名分组，**同域串行、跨域并发**，任何单一站点看到的仍是「一次一个请求」；
- 手动检查：`POST /api/htlb/radar/check?limit=3`，本机直接可用；远程需请求头 `X-Radar-Token`；
- 令牌不再有仓库内默认值：留空时仅本机回环可调用写接口，远程调用请在 `.env` / systemd `EnvironmentFile` 里设 `HTLB_RADAR_TOKEN`；
- Windows 上雷达 HttpClient 使用 `Windows-ROOT` 系统根证书，避免 JDK 自带 cacerts 缺少部分政府站点证书链。

## P0 能力（2026-10-20）

### 1. 来源登记 + 引文卡片

- `tools/seed_sources.py` 从 765 条正文中抽取 2,491 个 URL 出现，去重 1,931 个来源，建立 2,487 条条目-来源关系；
- 每条来源记录 publisher、domain、doc_type、jurisdiction、TTL、检查频率、引文与 quote；
- 条目详情页优先展示结构化来源卡片，带 `verified / reachable / js_rendered / unverified / broken` 核验状态；
  `js_rendered` 表示该页是 JS 渲染空壳（静态抓取只拿到挂载点 div），**抓到了但正文拿不到**，
  与 `reachable`（正文拿到了、引文没对上）含义不同，不要把两者混为一谈；
- 来源注册表不是人工编造：全部来自上游正文中已有的引用 URL。

### 2. 决策记录（Decision Trace MVP）

- 匿名 ID：前端生成 `X-Anon-Id`（8-64 位字母/数字/-/_），存 `localStorage`；
- 记录：问题、背景、选定方案、预期成本/收益、信心、复盘日期、关联 entryKey；
- 复盘：实际成本/收益、结果、满意度、笔记；支持更新复盘与删除；
- 条目详情页“用这条做决策”会把 `entryKey` 带入新建表单；
- 注意：这不是账号体系，只保证同一浏览器匿名 ID 下的记录隔离，不能作为多用户权限系统。

### 3. 算账器 + 规则参数

| ruleKey | 用途 | 关键口径 |
|---|---|---|
| `severance_cn` | 经济补偿 N / N+1 | 满 1 年计 1；6 个月以上不满 1 年计 1；不满 6 个月计 0.5；高收入 3 倍封顶 + 12 年封顶；代通知金另计 |
| `work_injury_cn` | 一次性伤残补助金（1-10 级） | 27/25/23/21/18/16/13/11/9/7 个月本人工资 |
| `rent_deposit_cn` | 押金 / 违约金参考 | 押金 − 欠租 − 损坏 − 违约金；违约金超过实际损失 30% 时按参考上限酌减 |

- 公式在 Java，参数在 `htlb_rule_param`，带生效日期；
- 每次计算返回 `trace`（可复核算式）、来源、免责声明，并写入 `htlb_calc_record`；
- 算账界面为「阵盘」风格：纯黑底金线 SVG 圆盘，盘枢显示总额、八方位放参数节点（按应得金额/计发基数/扣减项/月数年限/口径状态五类着色）、外环为刻度与出处；改参数自动重算重画，八卦纹样仅为装饰、无占卜语义；
- 外环按来源核验状态点亮：`GET /api/htlb/sources/verify?url=…` 精确命中登记来源返回来源卡 + 各核验状态数量，未登记则退化为同域汇总；引文已核验 → 绿环，来源/引文可达 → 金环，最近检查不可达 → 红环；
- 规则与参数仅作参考口径，具体案件需结合合同、证据和当地裁判口径。

### 4. 政策过期雷达

- 20 个高频官方/非学术来源，单域名最多 2 个，按 `check_freq_days` 排队；
- 抓取正文 → SHA-256 → 与上一有效快照比对 → 生成 `htlb_change_event`；
- 变更事件带 severity、摘要、受影响 `entryKey`，可在前端确认/忽略；
- 抓取成功时回写关联条目的引文核验状态；
- P0 只存 4,000 字摘要，不做完整全文 diff 存储；正文超过 2MB 截断。

### 5. LifeBench P0 检索基线

- `tools/eval/build_cases.py` 生成 100 条黄金查询：68 条标题型 + 32 条“说人话”型，覆盖 34 个小节；
- `tools/eval/run_eval.py` 跑 `/api/htlb/search`，计算 Recall@5 / Recall@10 / MRR / Top1 / 延迟；
- 当前结果（`data/eval_report.json`）：

| 指标 | 数值 |
|---|---|
| Recall@5 | 1.000 |
| Recall@10 | 1.000 |
| Top1 | 0.970 |
| MRR@10 | 0.985 |
| 零结果率 | 0.000 |
| 平均延迟 | ≈ 50 ms |

> 这是检索烟测基线，不是语义问答准确率。查询由上游标题/正文自动构造，仍需后续人工标注语义改写与“数字一致性”判定。

### 人工语义评测集（`data/eval_cases_semantic.json`，48 条，全部人工撰写）

用 `tools/eval/run_eval_semantic.py` 运行，报告写到 `data/eval_report_semantic.json`。三类用例：

- **semantic（32 条）**：口语整句改写，不含条目标题原文；
- **number（10 条）**：数字一致性——标注 `expectedNumbers`，期望条目的正文/收益栏必须包含这些数字；
- **citation（6 条）**：引用完整性——期望条目须登记 ≥minSources 个来源，并校验域名为来源 `expectDomain`。

**两个口径**：tokens = 人工把关键词用空格拆开（能力口径）；raw = 用户原样整句（体验口径）。

修复前首测基线：

| 口径 | Recall@5 | Recall@10 | Top1 | MRR@10 |
| --- | --- | --- | --- | --- |
| 关键词拆分（tokens） | 0.979 | 1.000 | 0.771 | 0.867 |
| 用户原样整句 | 0.083 | 0.083 | 0.042 | 0.057 |

**根因（已修）**：`htlb_entry` 的全文索引是 MySQL `with parser ngram`（2-gram），索引里存的是
「骑电」「电驴」这样的 bigram；而查询端把用户整句原样丢进 `MATCH ... AGAINST`，MySQL 把它当成
**一个**词条去比对，于是中文整句永远零命中（零结果率 87.5%）。修法不换分词器，而是在查询端
切成与索引端同构的 bigram —— `CjkTokenizer.toMatchQuery()`，逻辑与 SQLite 侧
`tools/rag_search.py:bigram()` 保持一致（中文段滑窗 2-gram、英数段整段保留、标点符号当分隔符）。

修复后（2026-10-21 复测，同一份 48 条用例）：

| 口径 | Recall@5 | Recall@10 | Top1 | MRR@10 |
| --- | --- | --- | --- | --- |
| 关键词拆分（tokens） | 0.979 | 1.000 | 0.771 | 0.867 |
| 用户原样整句 | **0.938** | **0.958** | **0.563** | **0.737** |

raw 口径 Recall@5 提升 11.25 倍且 tokens 口径**零损伤**；`tools/test_rag_regression.py` 14/14 通过。

剩余 3 条 raw 未进 top5 全部是**同义词/语义**问题而非分词问题（「半夜情绪崩溃…热线」tokens 口径也
只有 rank 8；「想减少喝酒的量」rank 7；「睡不规律凑够七小时」tokens rank 1 但整句召回不到）。
下一步应从中文分词转向**同义改写 / 向量通道**，见下节 RAG 四通道对照。
数字对账 10/10 全过；引用覆盖 6/6；来源可达率 0% 是因为 72 条来源尚未被雷达检查（数据状态，非评测缺陷）。

### RAG 四通道对照（87 条，评测日固定 2026-10-21）

`tools/eval/run_retrieval_modes.py` 用同一批用户问法跑 keyword / vector / hybrid / agent：

- 48 条 A 模块人工语义用例（复用 `data/eval_cases_semantic.json`）；
- 39 条跨模块用例（`tools/eval/cases_retrieval_cross.json`），覆盖 B–K、相对日期、经典精确查询；
- 只按模块过滤，不把 kind/grade 当作先知条件；agent 走上线用的 `_gather()` 和 8 条引用预算。

```bash
python -X utf8 tools/eval/run_retrieval_modes.py --with-agent
```

| 通道 | n | Recall@5 | hit@10 / hit@8 | Top1 | MRR | 平均延迟（本机） |
|---|---:|---:|---:|---:|---:|---:|
| keyword | 87 | 0.977 | 0.989 | 0.851 | 0.906 | ≈15 ms |
| vector | 87 | 0.989 | 1.000 | 0.908 | 0.948 | ≈33 ms |
| hybrid | 87 | **1.000** | **1.000** | **0.943** | **0.968** | ≈44 ms |
| agent | 87 | 0.989 | 0.989 | 0.793 | 0.868 | ≈12 ms |

> agent 的 Top1 不是纯排序指标：路由、证据配额和固定顺序都会影响它；衡量可回查性主要看
> hit@8。失败只剩 2 条：A-S011 关键词排第 8、agent 的 A 证据只取 5 条；I03
> 「道德经 第一章」关键词不认中文数字，agent 的精确章节解析通过。
> 报告见 `data/eval_retrieval_modes.json`。

本轮同时修了四类低风险问题：日期查询在向量通道也做硬约束（修复 G 模块日期漂移）；
「天蓬星 / 生门 / 乾为天 / 潜龙勿用 / 狐假虎威」等实体名不再回退到 A；
「情绪崩溃 / 几点睡」等口语补进同义词表；
「自尊心低」按规则重排到 `B:DIM:S1:L`（向量本身仍把 H 排第一）。


## 数据库

### 本地知识库（RAG，A–L 十二模块）

`datasets/rag/htlb_rag.sqlite`（由 `tools/rag_build.py` 构建，Python 侧独占，Java 不直接读）：

| 模块 | 内容 | 模块 | 内容 |
|---|---|---|---|
| A | 人生指南条目 | G | 日历通书（2025–2027 共 1095 天） |
| B | 人格维度/类型 | H | 易经六十四卦与十翼 |
| C | 八字常量表与断语 | I | 道德经八十一章 |
| D | 五行卦象 | J | 孙子兵法十三篇 |
| E | 奇门格局/门星神 | K | 战国策 498 篇 + 30 精读 |
| F | 星座 | L | 齐民要术 10 卷 92 篇 + 序/杂说 |

- 检索走 Java 薄代理 → `tools/rag_server.py`（5101）；关键词 FTS5 bigram + BM25，
  `mode=vector/hybrid` 叠加 BGE-small-zh 向量并以 RRF 融合；模型缺失时自动降级为纯关键词并在
  响应里标 `degraded`，页面上如实提示「当前不含语义通道」。
- **日历不走 BM25**：日期是确定值，按 `meta.date` 做精确区间比较（`GET /api/htlb/rag/days`）。
  用检索通道查日历会出现「问 2026-10-28 返回 2026-11-03」的日期漂移，因为排序只看词面像不像。

> 数据资产集中在 `data/`（索引见 `data/README.md`）：评测数据集与报告（黄金基线 + 人工语义 48 条 + 四通道 87 条）、
> 数据库只读快照 `dataset_dump/`（条目 765 / 来源 1,931 / 引用关系 2,487 / 算账规则）、
> 参考素材 `media/`（阵盘视觉参考视频与关键帧、各阶段验收截图）。

### 知识库

`htlb_section`、`htlb_entry`：34 节 / 765 条，MySQL ngram 全文索引；
`is_dispute` 为 1 表示备注以“争议”开头；证据等级 A/B/C。

### P0 新增表

| 表 | 作用 |
|---|---|
| `htlb_source` | 来源注册表（URL 去重、publisher、TTL、雷达开关） |
| `htlb_entry_source` | 条目-来源关系、引文、核验状态 |
| `htlb_source_snapshot` | 抓取快照（HTTP 状态、SHA-256、摘要、diff 摘要） |
| `htlb_change_event` | 变更事件（severity、affected entryKeys、复核状态） |
| `htlb_decision` | 决策主记录 |
| `htlb_decision_option` | 决策选项（P0 保存选定方案） |
| `htlb_decision_evidence` | 决策-条目证据链 |
| `htlb_decision_review` | 复盘记录 |
| `htlb_rule` / `htlb_rule_param` | 算账规则与带生效日期的参数 |
| `htlb_calc_record` | 每次计算的输入/结果/trace 审计 |

## API（匿名可访问）

| 路径 | 说明 |
|---|---|
| `GET /api/htlb/stats` | 节数/条数/等级/争议/快照 commit |
| `GET /api/htlb/sections`、`/sections/{no}` | 节列表（含导语） |
| `GET /api/htlb/entries` | 条目列表，支持 sectionNo/grade/costMoney/costTime/costWill/ratio/scope/isDispute |
| `GET /api/htlb/search?q=安全带&grade=A` | 全文检索，按相关度→证据等级→节条号排序 |
| `GET /api/htlb/entries/{id}`、`/entries/key/{s07e01}` | 单条详情 |
| `GET /api/htlb/entries/{entryKey}/sources` | 条目结构化来源卡片 |
| `GET /api/htlb/sources` | 来源注册表（status/radarEnabled/limit） |
| `GET /api/htlb/decisions` | 当前 `X-Anon-Id` 的决策列表 |
| `POST /api/htlb/decisions` | 新建决策（JSON，需 `X-Anon-Id`） |
| `GET/DELETE /api/htlb/decisions/{id}` | 决策详情/删除（需同一 `X-Anon-Id`） |
| `POST /api/htlb/decisions/{id}/review` | 新增/更新复盘 |
| `GET /api/htlb/calc/rules`、`/rules/{ruleKey}` | 规则与参数 |
| `POST /api/htlb/calc/{ruleKey}` | 计算并返回 result + trace |
| `GET /api/htlb/radar/sources` | 雷达来源 |
| `GET /api/htlb/radar/changes?status=pending` | 变更事件 |
| `GET /api/htlb/radar/changes/{id}/diff` | 变更事件的新旧快照逐字差异（只读，不抓取） |
| `POST /api/htlb/radar/check?limit=3` | 手动检查到期来源（本机或令牌） |
| `POST /api/htlb/radar/sources/{id}/check` | 单来源检查（本机或令牌） |
| `POST /api/htlb/radar/changes/{id}/review?status=confirmed` | 复核变更（本机或令牌） |
| `GET /api/htlb/rag/search?q=…&module=A,K&mode=hybrid&topK=8` | RAG 检索，覆盖 A–L 十二个知识模块；`module` 逗号分隔，缺省 A+C |
| `GET /api/htlb/rag/days?from=2026-10-01&to=2026-10-31` | 日历日课区间（G 模块）；`full=1` 附带正文与出处 |
| `GET /api/htlb/rag/health`、`/rag/status` | 本地检索服务在线状态与向量通道是否就绪 |

`AjaxResult` 成功码是 `0`，不是 HTTP 200 之外的另一套语义；HTTP 状态与业务 `code` 同时判断。

## 数据流

```
E:\Projects\HowToLiveBetter\book\*.md   (唯一数据源，勿手改)
   │ python tools/import_book.py --load
   ▼
data/htlb_entries.json + htlb_import.sql
   │ 导入 MySQL
   ▼
htlb_section / htlb_entry (ngram 全文索引)
   │ tools/seed_sources.py 抽 URL
   ▼
htlb_source / htlb_entry_source
   │ 雷达抓取 + 快照
   ▼
htlb_source_snapshot / htlb_change_event
   │
   ├── /api/htlb/* ──→ htlb-ui (5176)
   └── htlb_decision_* / htlb_rule_* / htlb_calc_record
```

## 免责与协议（沿用上游硬约束）

- 内容 **CC BY 4.0**，代码 MIT；任何展示必须保留出处（第几节第几条）、同步日期与快照 commit；
- 回答只来自书内快照；不凭记忆补数字、补 DOI、补法条条款号；
- 四口径（死亡率 / 时间 / 钱 / 自由）分列，不互相折算；
- 急症先说 120/119；自杀念头先给 12356；进行中的法律程序先指引第 8 节。

## 已知限制

1. 决策记录只按浏览器匿名 ID 隔离，没有登录、找回或跨设备同步；
2. 来源核验只对已抓取来源回写；P0 只启用 20 个雷达来源，其余 1,900+ 个来源仍是 `unverified`；
3. 引文核验做归一化子串匹配。**PDF 来源已能提取正文**（2026-10-21 起走 PDFBox，卫健委那份
   2.7 MB 规范抽出 72,244 字，此前只有 38 字的「非文本内容」标记），但**扫描件仍是图片、
   抽不出文字**，反爬页面（实测 ifrc.org 返回 403，换任何 UA 都无效）只能标 `broken`；
   JS 渲染页标 `js_rendered`，需要浏览器才能进一步判定；
4. 雷达快照保存分段正文（`text_body`，上限 30 万字符）用于逐字 diff；早于该版本的旧快照只有 4000 字摘要，其差异范围以摘要为限，且还没有订阅通知；
5. 算账器是参考口径，参数表需按当地最新标准维护；
6. 100 条 LifeBench 查询是自动构造的检索基线，不是人工语义评测集；
7. **引文原文缺失是核验率的真正瓶颈**：抽样 251 条 `htlb_entry_source` 记录，`quote` 字段只有
   10.4% 非空，全库 `verified` 因此为 0。抓取侧能优化的（PDF、并发、渲染）都已到位，
   但**没有引文原文就无从逐字核验**——回填 quote 是提升 verified 率的前置条件，
   优先级高于继续优化抓取。

## 后续

1. 决策链可视化已落地：详情页顶部「决策链」暗盘链条图（建立（信心弧）→ 选定（证据星形分支，点击跳条目详情）→ 复盘（满意度弧、按结果着色））；
2. 逐字 diff 已全链路落地（快照存分段正文 → `/radar/changes/{id}/diff` 实时计算 → 雷达页事件卡片「逐字对比」懒加载展开：增/删/改统计药丸、未变段折叠、字符级删划线/新增底色）；剩余的是给雷达加订阅通知；
3. 人工语义评测集已建立：`data/eval_cases_semantic.json`（32 语义改写 + 10 数字一致性 + 6 引用完整性）+ `tools/eval/run_eval_semantic.py`（双口径：tokens vs 用户原样整句）。**中文分词缺口已于 2026-10-21 修复**（`CjkTokenizer` 查询端 bigram 化，raw 口径 Recall@5 0.083 → 0.938）。剩余 3 条未进 top5 是同义词语义问题，下一步转向同义改写 / 向量通道；
4. 管理台增加来源/TTL/规则参数的编辑页，不再依赖 SQL；
5. 生产化：登录与多用户、令牌轮换、抓取队列与失败重试、审计日志。
