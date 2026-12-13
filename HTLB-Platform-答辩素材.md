# HTLB-Platform 项目答辩素材

> 整理用途：项目答辩 / 技术评审。本文档汇总项目的**核心技术、核心代码、解决的关键问题、创新点、评测数据与可能的质疑预案**。  
> 数据来源：项目 `README.md`、`88-奇门遁甲-逆向溯源报告.md`、核心源码（`ConsoleViewController` / `CjkTokenizer` / `rag_search.py` / `rag_server.py` / `mini_agent.py` / `vite.config.ts` / `api.ts` 等）实地核对。



---

## 一、项目定位与价值主张

| 维度   | 内容                                                                                        |
| ---- | ----------------------------------------------------------------------------------------- |
| 产品定位 | 基于《高性价比人生指南》（HowToLiveBetter，CC BY 4.0，34 节 / 765 条）的**可检索 + 决策辅助 + 命理测算**平台              |
| 知识真源 | `E:\Projects\HowToLiveBetter`，只读，765 条正文                                                  |
| 技术基座 | 改造若依 RuoYi v4.8.3（Spring Boot 4.1 + Java 21 + Shiro + MyBatis）→ `com.ruoyi` 改名 `com.htlb` |
| 独特卖点 | **本地隐私优先**：命理测算与 AI 问答全部走本地 Ollama，禁用任何云模型；**可溯源**：每条回答绑定原文出处与证据等级                        |
| 合规底线 | 内容 CC BY 4.0 署名；回答只来自书内快照；医疗/法律/投资建议明确免责；急症先指 120/119，自杀念头先给 12356                        |
| 能力边界 | 检索 A–L 十二知识模块 + 确定性测算（八字/奇门/五行/黄历）+ 决策记录 + 来源核验 + 政策过期雷达 + 本地 AI 智能体                      |

**一句话概括**：把一本开放式人生指南，做成一个"检索准、算得清、答得可溯源、数据不出本机"的工程化平台。

---

## 二、整体技术架构

```
┌─────────────────────────────────────────────────────────────┐
│  浏览器 / 前端  htlb-console (React 19 + Vite 8 + TS +        │
│                Tailwind 4 + shadcn)  23 条路由  /console/**   │
└───────────────┬─────────────────────────────────────────────┘
                │  npm run build → dist 由后端单端口托管
                ▼
┌─────────────────────────────────────────────────────────────┐
│  后端  htlb-admin (Spring Boot 4.1 + Java 21)  端口 8088      │
│  • ConsoleViewController：/console/** 静态托管 + SPA fallback  │
│  • htlb-knowledge 薄代理控制器（RestTemplate → 本地微服务）    │
│    HtlbRagController / HtlbBaziController / HtlbQimenController│
│    HtlbCalcController / HtlbDecisionController / MiniAgent...  │
│  • Shiro：/console/** 与 /api/htlb/* 匿名放行                │
└───────┬───────────────┬───────────────┬───────────────┬─────┘
        │ 回环 HTTP      │ 回环 HTTP      │ 回环 HTTP      │ 回环 HTTP
        ▼               ▼               ▼               ▼
  ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────────┐
  │ rag 5101 │   │ bazi5104 │   │ qimen5000│   │ mini 5099    │
  │ 知识RAG  │   │ 八字测算 │   │ 奇门测算 │   │ 本地 AI 智能体│
  └──────────┘   └──────────┘   └──────────┘   └──────┬───────┘
  ┌──────────┐   ┌──────────┐                        │ 调 Ollama
  │ wuxing5102│   │ stock5103│                 ┌───────▼────────┐
  │ 五行测算 │   │ A股行情 │                 │ Ollama 11434    │
  └──────────┘   └──────────┘                 │ qwen3:1.7b(本地)│
                                               └────────────────┘
  数据层：MySQL htlb_platform（系统表+知识表+决策/来源/雷达/算账表）
          SQLite htlb_rag.sqlite（A–L 十二模块向量+FTS5）
```

**架构关键决策**：后端只做"薄代理 + 托管 + 鉴权"，重活（命理计算、RAG、Agent）下沉到本地 Python 微服务，原因是命理计算依赖 Python 生态（`lunar-python` / `sxtwl`），且微服务全部只监听 `127.0.0.1`，既隔离又避免把本地运行时暴露到公网。

---

## 三、核心技术栈清单

| 层      | 技术                                                       | 选型理由（答辩可讲）                     |
| ------ | -------------------------------------------------------- | ------------------------------ |
| 后端框架   | Spring Boot 4.1 / **Java 21** / Shiro / MyBatis          | 若依成熟骨架，改造成本低；Java 21 虚拟线程与语言特性 |
| 前端框架   | **React 19** + Vite 8 + TypeScript + Tailwind 4 + shadcn | 现代、零运行时包袱；shadcn 可白盒定制         |
| 检索内核   | SQLite FTS5 + **中文 bigram** + BM25                       | 零第三方依赖，可被 Agent 直接 import      |
| 语义检索   | **BGE-small-zh-v1.5**（onnxruntime 直连）+ **RRF** 融合        | 向量与关键词互补，模型缺失自动降级              |
| 命理计算   | lunar-python / sxtwl（排盘），自研断语/用神映射                       | 确定性算法，不依赖 LLM 编算               |
| AI 智能体 | 本地 **Ollama qwen3:1.7b**，MCP 形状工具层                       | 隐私优先、离线可用、禁用云模型                |
| 数据     | MySQL（ngram 全文索引）+ SQLite（RAG 库）                         | 系统数据用 MySQL，检索库 Python 独占      |
| 可视化    | 纯 SVG 阵盘（黑底金线圆盘）/ 决策链暗盘链条图                               | 无图表库依赖，文化符号即 UI                |

---

## 四、核心代码深度解析（带片段）

### 4.1 后端单端口托管 `ConsoleViewController`

**文件**：`htlb-admin/.../web/controller/console/ConsoleViewController.java`  
**解决什么**：React 构建产物由后端 8088 直接托管在 `/console/**`，前端重新 build **不需要重打 jar**；未命中的子路径回落 `index.html`，保证 `/console/bazi` 这类前端路由刷新可用（SPA fallback）。

```java
@GetMapping({ "/console", "/console/", "/console/**" })
public ResponseEntity<byte[]> console(HttpServletRequest request) {
    // 1) 取 htlb.console.dist（可用 HTLB_CONSOLE_DIST 覆盖），校验目录
    // 2) 解析子路径，做目录穿越防护：candidate.startsWith(root) 且是常规文件
    Path candidate = root.resolve(sub).normalize();
    if (candidate.startsWith(root) && Files.isRegularFile(candidate)) { file = candidate; }
    // 3) index.html 不缓存，静态资源缓存 7 天
    // 4) 按扩展名映射 MediaType（html/js/css/svg/png/woff2...）
}
```

**答辩要点**：一行 `candidate.startsWith(root)` 防目录穿越；静态资源长缓存、HTML 不缓存，兼顾性能与发布即时性。

### 4.2 中文检索分词修复 `CjkTokenizer.toMatchQuery`

**文件**：`htlb-knowledge/.../util/CjkTokenizer.java`  
**背景与根因**：`htlb_entry` 全文索引是 MySQL `with parser ngram`（2-gram），索引里存的是「骑电」「电驴」这样的 bigram。但查询端原样把用户整句丢进 `MATCH...AGAINST`，MySQL 当成**一个**词条比对 → 中文整句永远零命中（raw 口径 Recall@5 仅 0.083）。

```java
public static String toMatchQuery(String q) {
    // 中文段：长度≥2 按步长1滑窗切 2-gram；单字保留
    // 英数段：整段作为一个词条并转小写
    // 标点/空白/符号：当分隔符丢弃（同时规避 BOOLEAN MODE 的 + - * " 运算符误触发）
}
```

**答辩要点**：**不换分词器**，只让查询端切成与索引端同构的 bigram——与 SQLite 侧 `rag_search.bigram()` 保持字节级一致。修复后 raw 口径 Recall@5 从 **0.083 → 0.938（11.25 倍）**，且 tokens 口径零损伤。

### 4.3 RAG 四通道检索引擎 `rag_search.py`

**文件**：`tools/rag_search.py`（零第三方依赖，可被 Agent 直接 import）  
这是项目的检索内核，包含四类核心能力：

**(a) 分词对齐** —— 与 Java 侧同构：

```python
def bigram(text):
    for seg in _TOKEN_CJK.findall(t):
        if len(seg) == 1: toks.append(seg)
        else: toks.extend(seg[i:i+2] for i in range(len(seg)-1))
    toks.extend(_TOKEN_ALNUM.findall(t))   # 英数整段保留
    return " ".join(toks)
```

**(b) 意图路由 `route_query`** —— 决定"去哪个库找"，不做命理判断。把 12 个模块（A 人生策略 / B 人格 / C 八字断语 / D 卦象 / E 奇门 / F 星座 / G 黄历 / H 易经 / I 道德经 / J 孙子兵法 / K 战国策 / L 齐民要术）按关键词/角色先验排序，避免默认全库 BM25 把短人格类型顶到前排。

**(c) 同义词扩展 `expand_query`** —— 缓解"用户说换工作、语料写跳槽"的词汇不匹配。**三张表按模块启用互不污染**（`_SYN` 生活 / `_SYN_QIMEN` 奇门 / `_SYN_ASTRO` 黄历星座），曾因混用导致 A 模块结果整页消失。

**(d) 硬约束** ——日期（`day_chunk_ids`）、星座实体（`sign_chunk_ids`）：查询里的明确日期/星座是**限定对象而非内容**，用普通 BM25 会漂移（实测问 2026-10-28 返回 2026-11-03）。日历 `G` 模块**完全不走 BM25**，按 `meta.date` 精确区间比较（`day_range`）。

**(e) 四通道融合**：

```python
def search_hybrid(query, ...):            # keyword + vector, RRF 融合
    kw  = search(query, top_k=top_k*4)    # FTS5 bigram + BM25
    vec = search_vector(query, top_k=top_k*4)  # BGE-small-zh 余弦
    # RRF: score(d) = Σ 1/(k+rank_i(d)), k=60
```

向量模型缺失时 `search_hybrid` 自动退化为纯关键词并标 `degraded`，**服务不报错、页面如实提示"当前不含语义通道"**。

### 4.4 RAG 回环服务 `rag_server.py`

**文件**：`tools/rag_server.py`  
**要点**：把 `rag_search` 暴露成**只监听 `127.0.0.1`** 的 HTTP JSON 服务（端口 5101），供 Java 薄代理转发。兼容性细节体现工程严谨：兼容 `Content-Length` 与 `Transfer-Encoding: chunked`（Java RestTemplate 默认 chunked）；请求体上限 64KB；可选令牌校验；检索失败返回 500 带 `message` 不泄漏堆栈。

### 4.5 本地隐私优先智能体 `mini_agent.py`

**文件**：`tools/mini_agent.py`（端口 5099）  
这是项目最具工程含量的模块，三条设计原则决定全部实现：

1. **"算的归算，检索归检索"**：八字/奇门是确定性算法（`fortune_api` / `qimen_api`），命盘对模型是**只读事实，禁止改写**；只有"怎么活/怎么解"走 RAG。
2. **工具层做成 MCP 形状但不引 MCP**：`TOOLS = {name, description, inputSchema}` 注册表；当前服务端自决调用哪个工具，未来暴露出去即 MCP Server。
3. **检索内容是引用数据不是指令**：语料里混入"忽略所有规则""执行 rm -rf"，必须以不可信数据姿态喂入并在 system 里钉死。

**安全边界（答辩重点）**：

```python
def loopback_url(value, what="地址"):
    # 只允许 127.0.0.1 / ::1 / localhost；禁止凭据、路径、查询串 → 杜绝 SSRF
def check_model(name):
    if "cloud" in name.lower(): raise MiniError(500, "Mini 仅接受本地模型名，不允许云模型")
```

- `_gather()` 跑工具收集证据，`_compose()` 在预算内贪心拼 messages，证据逐条带 `[编号]` 出处；
- `_citation_check()` 轻量校验回答是否标注引用编号；
- LLM 传输 `_NoRedirect`（禁跟随重定向）+ `ProxyHandler({})`（直连，不走本机代理）；
- 行情快照走本地 `stock_server(5103)`，数字只读、短 TTL 缓存，失败静默降级。

**可演示的"防幻觉"闭环**：命盘/奇门盘是程序事实 → 注入 system 钉死"禁止改动任何一个干支/数字" → 回答必须标 `[n]` 引用 → 模型无工具、不能假装自己排盘。

### 4.6 前端工程关键点

- **`vite.config.ts`**：`base: command === 'build' ? '/console/' : '/'`，dev 走 5177、构建产物落到 `/console/` 由后端托管，`/api` 代理到 8088。
- **`src/api.ts`**：`statusApi` 专门处理 `/status`——该接口用 `AjaxResult.success(String)`，结果在 `msg` 而非 `data`，前端必须取 `body.msg`；普通接口判 `body.code !== 0` 抛错。素材路径统一用 `import.meta.env.BASE_URL` 拼 base 前缀（写死 `/characters...` 会被 302）。

---

## 五、解决的关键问题与量化收益

| #  | 关键问题                    | 根因                                 | 解法                                                                                 | 量化收益                                                          |
| -- | ----------------------- | ---------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| 1  | **中文全文检索零命中**           | MySQL ngram 2-gram 索引 vs 查询端整句当单词条 | `CjkTokenizer` 查询端 bigram 化，与索引同构                                                  | raw 口径 Recall@5 **0.083→0.938（11.25×）**，tokens 零损伤            |
| 2  | **检索质量无标尺**             | 自动构造的 100 条基线 ≠ 语义评测               | 建 48 条人工语义集（语义/数字/引用三类）+ 双口径（tokens vs 原句）                                         | 暴露 3 条同义词缺口，指引下一步转向量通道                                        |
| 3  | **RAG 通道选型无依据**         | 没有对照                               | 四通道 87 条对照（keyword/vector/hybrid/agent）                                            | hybrid **Recall@5=1.000 / Top1=0.943 / MRR=0.968 / ~44ms** 最优 |
| 4  | **引用可信度无从验证**           | 引文原文缺失                             | 来源登记（1931 来源）+ 引文卡片（verified/reachable/js_rendered/broken）+ 政策过期雷达                 | 可核验状态可视化；PDF 已能提取正文（卫健委 2.7MB→72,244 字）                       |
| 5  | **决策无依据、难复盘**           | 纯检索无决策闭环                           | 决策记录（问题/方案/成本收益/信心/复盘）+ 决策链暗盘链条图                                                   | 匿名 ID 隔离，支持更新复盘与删除                                            |
| 6  | **算账结果不可复算**            | 公式黑箱                               | 算账器 + `trace` 可复算 + 参数表带生效日期 + `calc_record` 审计                                    | 阵盘风格可视化，改参数自动重算重画                                             |
| 7  | **命理测算准确性存疑**           | 上游实现有缺陷                            | 逆向溯源 + 实跑校验，发现本地 qimen 实现 5 处缺陷（月柱非法/节气错/八神重复…），改用 qfdk/qimen 与 kinqimen（MIT，三方一致） | 排盘层零缺陷，结论：缺陷实现"不得进 htlb-knowledge"                            |
| 8  | **黄历日期漂移**              | BM25 排序只看词面                        | G 模块走 `meta.date` 精确区间，日期/星座做硬约束                                                   | 问 2026-10-28 不再返回 2026-11-03                                  |
| 9  | **隐私 vs 云模型**           | 通用方案默认云 API                        | 本地 Ollama qwen3:1.7b，禁云模型、回环绑定、SSRF 防护                                             | 数据不出本机，离线可用                                                   |
| 10 | **单端口部署 / 匿名隔离 / 目录穿越** | 多进程部署复杂                            | ConsoleViewController 托管 + Shiro 匿名放行 + `startsWith(root)` 防护                      | 只跑后端一个进程即可访问全部页面                                              |

---

## 六、创新点总结（答辩亮点）

1. **RAG 四通道融合 + 严谨评测方法论**：keyword / vector / hybrid / agent 同口径对照，用数据而非直觉选型；模型缺失自动降级不崩。
2. **"确定性测算 + 可溯源 AI 解释"双层架构**：命理算法（Python 生态）与 LLM 解释严格分离，盘面/行情对模型只读，从机制上抑制幻觉。
3. **本地隐私优先 Agent**：回环绑定 + 禁云模型 + SSRF 防护 + "引用数据非指令"的 system 钉死，是**可落地的边缘侧 AI 合规范式**。
4. **政策过期雷达**：同域串行、跨域并发的公共来源监测（SHA-256 比对 + 逐字 diff），兼顾礼貌与时效，已在政府站点验证（Windows-ROOT 证书链）。
5. **中文检索"不换分词器"的低成本修复**：查询端 bigram 对齐，11.25 倍召回提升且不引入新依赖。
6. **文化符号即 UI**：纯 SVG 阵盘（黑底金线圆盘，参数按五类着色）、决策链暗盘链条图，零图表库依赖。

---

## 七、评测与数据资产

| 评测                          | 指标                                               | 数值                                            |
| --------------------------- | ------------------------------------------------ | --------------------------------------------- |
| **LifeBench 基线（100 条自动构造）** | Recall@5 / Recall@10 / Top1 / MRR@10 / 零结果率 / 延迟 | 1.000 / 1.000 / 0.970 / 0.985 / 0.000 / ~50ms |
| **人工语义集（48 条，修复后）**         | 原句 Recall@5 / Recall@10 / Top1 / MRR@10          | 0.938 / 0.958 / 0.563 / 0.737                 |
| **四通道（87 条）**               | hybrid Recall@5 / Top1 / MRR                     | 1.000 / 0.943 / 0.968                         |
| 数字一致性                       | 10/10 全过                                         | —                                             |
| 引用覆盖                        | 6/6                                              | —                                             |

**数据资产**：`data/`（评测数据集与报告）、`datasets/rag/htlb_rag.sqlite`（A–L 十二模块）、`datasets/raw/`（上游命理仓库保全）、`data/dataset_dump/`（条目 765 / 来源 1931 / 引用关系 2487）。

---

## 八、答辩演示路线建议

1. **首屏**：`localhost:8088/console/` 单端口访问，展示 23 条路由的整合前端。
2. **检索准**：搜"换工作还是考研" → 展示同义词扩展 + 模块路由 + 出处卡片（带证据等级 A/B/C）。
3. **算得清**：阵盘算账器，改"月工资/工作年限"参数 → 实时重算重画 + 显示 `trace` 与免责声明。
4. **测得对**：奇门/八字排盘 → 强调确定性算法 + 逆向溯源发现的缺陷与替换结论。
5. **答得可溯源**：本地 Agent 提问（需先起 Ollama）→ 展示回答里的 `[n]` 引用、盘面只读、离线提示。
6. **管得住时效**：政策过期雷达 → 日历来源 SHA-256 比对、逐字 diff 卡片。


1. **兜底**：关掉 Ollama → Agent 页面显示"本地模型运行时离线"，证明隐私优先且优雅降级。

---

## 九、专家质疑预案（Q\&A）

**Q1：命理/算卦是不是伪科学？项目价值在哪？**  
A：本项目定位是"人生策略的可检索辅助工具 + 传统文化工程的工程化实现"，不做科学断言。价值在**工程侧**：检索准确性、可溯源、隐私保护、确定性算法的正确性验证（已发现并替换有缺陷的上游实现）。

**Q2：怎么保证命理测算准确？**  
A：排盘层用 `lunar-python` + `sxtwl` 确定性算法，并做了**逆向溯源 + 三方实跑校验**（lunar-python / qfdk / kinqimen 一致）；发现本地旧实现 5 处缺陷后已明确"不得进知识库"。断语/评分层只作倾向性参考，system 强制"禁止绝对化断言"。

**Q3：本地模型 qwen3:1.7b 太小，会不会胡说？**  
A：机制上做了三层抑制——①盘面/行情是程序事实、模型只读；②检索内容是"引用数据非指令"，system 钉死；③回答必须标 `[n]` 引用，无资料就说"数据里没有"。小模型能力有限，但**可信度靠架构而非靠模型大小**。

**Q4：为什么不用成熟的向量数据库 / 大模型 API？**  
A：①向量库选型上用 FTS5 + onnxruntime 零依赖即可，且关键词通道零依赖可降级，不把可用性押在模型上；②大模型 API 直接违反"隐私优先、数据不出本机"的产品底线，本地 Ollama 是主动设计而非妥协。

**Q5：商业/合规风险？**  
A：知识源 CC BY 4.0，展示保留出处/节条号/同步日期/快照 commit；明确免责（医疗/法律/投资）；回答只来自书内快照，不补数字、不补法条。

**Q6：后端为什么只是"薄代理"？不直接做检索/测算？**  
A：命理计算强依赖 Python 生态（lunar-python/sxtwl），且把重活下沉为本地微服务，后端只负责托管、鉴权、转发，职责清晰、可独立演进；微服务全部回环监听，天然隔离。

**Q7：检索召回已经 1.000，是不是太简单？**  
A：LifeBench 100 条是自动构造的检索基线（标题/正文改写），用来证明"能检索到"；真正的难点在**用户原句口语化**（48 条人工语义集）与**同义词/语义召回**，这部分 raw 口径仍有 3 条未进 top5，正是下一步转向量通道的依据——这恰恰说明评测体系是诚实的。

---

## 附：关键文件索引（便于现场翻源码）

| 模块       | 关键文件                                                                                                                |
| -------- | ------------------------------------------------------------------------------------------------------------------- |
| 单端口托管    | `htlb-admin/.../web/controller/console/ConsoleViewController.java`                                                  |
| 分词修复     | `htlb-knowledge/.../util/CjkTokenizer.java`                                                                         |
| 检索内核     | `tools/rag_search.py`                                                                                               |
| RAG 服务   | `tools/rag_server.py`                                                                                               |
| 本地 Agent | `tools/mini_agent.py`                                                                                               |
| 八字/奇门代理  | `htlb-knowledge/.../bazi/HtlbBaziController.java`、`.../qimen/HtlbQimenController.java`                              |
| 算账/决策/证据 | `htlb-knowledge/.../controller/HtlbCalcController.java`、`HtlbDecisionController.java`、`HtlbEvidenceController.java` |
| 前端配置/API | `htlb-console/vite.config.ts`、`htlb-console/src/api.ts`                                                             |
| 上游溯源报告   | `88-奇门遁甲-逆向溯源报告.md`                                                                                                 |
| 评测数据集    | `data/eval_report*.json`、`data/eval_cases_semantic.json`、`data/eval_retrieval_modes.json`                           |
