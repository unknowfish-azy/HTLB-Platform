# HTLB-Platform

基于《高性价比人生指南》(HowToLiveBetter) 知识库的可检索平台，后端为改造后的若依 v4.8.3
(Spring Boot 4.1 + **Java 21** + Shiro + MyBatis)，前端 Vue3 + Vite。

- 代码：`E:\Projects\HTLB-Platform`（从 `E:\RuoYi` 复制改名，`com.ruoyi → com.htlb`）
- 知识库真源（只读）：`E:\Projects\HowToLiveBetter`，34 节 / 765 条 / CC BY 4.0
- 数据库：MySQL 库 `htlb_platform`（系统表 + 知识库表 + P0 表）
- 上游快照：commit `5f210ca953b7b538c042ad8515d5c355b766a194`（2026-10-20）
- 上游项目：<https://github.com/eternity4719/HowToLiveBetter>
- 许可与署名：见 `LICENSE`（RuoYi MIT）与 `NOTICE`（上游内容 CC BY 4.0）

> 本项目是检索与决策辅助工具，不构成医疗、法律或投资建议。数字与法条以原文及官方来源为准。

## 启动

```powershell
# 0. 首次初始化：系统表 + 知识库 JSON 导入 + P0 迁移/种子
#    若 htlb_platform 已有系统表与 htlb_entry，可跳过前两步
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 -e "create database if not exists htlb_platform default character set utf8mb4 collate utf8mb4_0900_ai_ci"
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 htlb_platform -e "source E:/Projects/HTLB-Platform/sql/ry_20260319.sql"
python -X utf8 E:\Projects\HTLB-Platform\tools\import_book.py --load
& 'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe' -uroot -ppassword --default-character-set=utf8mb4 htlb_platform -e "source E:/Projects/HTLB-Platform/sql/htlb_p0.sql"
python -X utf8 E:\Projects\HTLB-Platform\tools\seed_sources.py

# 1. 后端 8088（Spring Boot 4 必须 JDK21；系统默认 java 1.8 不行）
$env:JAVA_HOME='C:\Users\33908\scoop\apps\openjdk21\current'
$env:Path="$env:JAVA_HOME\bin;$env:PATH"
mvn -q -DskipTests package
& "$env:JAVA_HOME\bin\java.exe" -jar E:\Projects\HTLB-Platform\htlb-admin\target\htlb-admin.jar

# 2. 前端 5176（/api 代理到 8088）
cd E:\Projects\HTLB-Platform\htlb-ui
npm install
npm run dev
```

- 前端：<http://localhost:5176>（检索 / 条目详情 / 决策记录 / 算账 / 时效雷达）
- 内置管理台：<http://localhost:8088>（默认 `admin / admin123`，首次登录后请改密）
- 匿名 API：`/api/htlb/*`；知识读接口匿名，决策写接口按浏览器匿名 ID 隔离，雷达写操作只允许本机或令牌

### 时效雷达配置

`htlb-admin/src/main/resources/application.yml`：

```yaml
htlb:
  radar:
    token: ${HTLB_RADAR_TOKEN:htlb-local-radar}
    cron: "${HTLB_RADAR_CRON:0 30 4 * * ?}"
```

- 定时任务默认每天 `04:30` 检查最多 5 个到期来源；
- 手动检查：`POST /api/htlb/radar/check?limit=3`，本机直接可用；远程需请求头 `X-Radar-Token`；
- 生产部署请通过环境变量覆盖默认令牌；
- Windows 上雷达 HttpClient 使用 `Windows-ROOT` 系统根证书，避免 JDK 自带 cacerts 缺少部分政府站点证书链。

## P0 能力（2026-10-20）

### 1. 来源登记 + 引文卡片

- `tools/seed_sources.py` 从 765 条正文中抽取 2,491 个 URL 出现，去重 1,931 个来源，建立 2,487 条条目-来源关系；
- 每条来源记录 publisher、domain、doc_type、jurisdiction、TTL、检查频率、引文与 quote；
- 条目详情页优先展示结构化来源卡片，带 `verified / reachable / unverified / broken` 核验状态；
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

## 数据库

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
| `POST /api/htlb/radar/check?limit=3` | 手动检查到期来源（本机或令牌） |
| `POST /api/htlb/radar/sources/{id}/check` | 单来源检查（本机或令牌） |
| `POST /api/htlb/radar/changes/{id}/review?status=confirmed` | 复核变更（本机或令牌） |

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
3. 引文核验做归一化子串匹配，扫描件/PDF/反爬页面只能标 `reachable`，不能标 `verified`；
4. 雷达只保存正文摘要和哈希，不提供完整逐字 diff；
5. 算账器是参考口径，参数表需按当地最新标准维护；
6. 100 条 LifeBench 查询是自动构造的检索基线，不是人工语义评测集。

## 后续

1. 把决策链可视化从“卡片列表”升级为“问题 → 条目 → 成本标签 → 收益数字 → 原始文献”的链条图；
2. 给雷达加 changedetection.io 式逐字 diff 与订阅通知；
3. 扩充 LifeBench：人工语义改写、数字一致性判定、引用完整性评分；
4. 管理台增加来源/TTL/规则参数的编辑页，不再依赖 SQL；
5. 生产化：登录与多用户、令牌轮换、抓取队列与失败重试、审计日志。
