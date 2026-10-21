# -*- coding: utf-8 -*-
"""把 htlb-console 左侧菜单重排的工作记录追加到今日日志（避免经 shell 传入被吞反引号）。"""
import os

LOG = r"E:\Projects\HTLB-Platform\.workbuddy\memory\2026-10-21.md"

ADD = """

## htlb-console 左侧菜单重新分类（2026-10-21）

### 分组依据改了：不再是「名词相近」，而是「数据怎么来的」
这是本项目反复强调的架构原则，拿来当导航分组依据最清晰：

| 组 | 判据 | 成员 |
|---|---|---|
| 知识检索 | 答案来自已有语料，查得到才答得出 | 人生指南(book)、RAG 检索(rag, 在建) |
| 确定性测算 | 后端跑确定性算法，**不调大模型**，同输入必同结果 | 八字排盘(divination)、奇门排盘(qimen)、人格测试(personality)、星座(zodiac)、日历通书(calendar, 在建) |
| 生活工具 | 套人工校验过的规则公式算钱/时效 | 决策记录(decisions)、算账(calc)、时效雷达(radar) |
| 智能体 | **唯一调 LLM 的一层** | 智能对话(chat) |

用户看到分组就知道「这条结论能不能信、能不能复算」。

### 改掉的命名问题（都不是口味问题，是错）
1. **「齐民要术」→「人生指南」**：QiminBook.tsx 内容是《高性价比人生指南》34 节浏览，
   与北魏农书无关，雅号被当成了功能名。菜单 + 页面 h1 都改了。
   ⚠️ 未改 `components/QiminAnim.tsx`（装饰动画，标题写「千年生存指南」，保留原雅号）与文件名 QiminBook.tsx / 路由 /book。
2. **「算卦」→「八字排盘」**：Divination.tsx 实际是提供出生信息 → 后端返回命盘摘要 + 检索断语，口语当功能名。
3. **「玄学娱乐」组撤销**：把 SBTI 人格测试（曼哈顿距离确定性算法，属心理测评）塞进玄学是错的。
4. **「智能对话」从「知识库」组移出**：它是交互入口，不是知识库；且 header 已有 MessageDock + AgentFab 两个全局入口。

### 新增占位入口
- `calendar` → `/calendar` → Placeholder（知识库 G 模块 2025-2027 共 1095 天已入库，但**后端还没有黄历接口**）
- RAG 检索加 `badge: 在建`（原本 `/rag` 就是 Placeholder，却排在知识库组显眼位置，点了只见「建设中」）
- Placeholder.tsx 加 `navId` prop 分支选图标（原来只按标题含「八字」判断，其余全用 Database 图标）

### 改动文件
- `htlb-console/src/components/ui/dashboard-sidebar.tsx`（导航组定义，+ScrollText/CalendarDays 图标，移除未用的 Sparkles）
- `htlb-console/src/App.tsx`（routeToNavId + handleSelect 增加 calendar）
- `htlb-console/src/main.tsx`（/calendar 路由；/rag 的 desc 补全七模块）
- `htlb-console/src/pages/Placeholder.tsx`（navId → 图标）
- `htlb-console/src/pages/QiminBook.tsx`（h1 与注释改「人生指南」）

### 验证
`node node_modules/typescript/bin/tsc -b --noEmit` 无输出；`vite build` 通过（2379 modules，15.1s）。
678KB chunk 警告是既有问题，非本次引入。

### ⚠️ 顺带发现但未处理（后端有接口、console 无入口）
`htlb-knowledge` 有 `HtlbWuxingController`（`/api/htlb/wuxing/{persona,status}`）对应 **D 五行卦象模块**，
`htlb-ui` 有完整 `Wuxing.vue` 页面，但 **htlb-console 侧栏没有入口**。本次未擅自加，待用户确认。
"""

os.makedirs(os.path.dirname(LOG), exist_ok=True)
head = ""
if os.path.exists(LOG):
    head = open(LOG, encoding="utf-8").read()
marker = "htlb-console 左侧菜单重新分类"
if marker in head:
    print("已存在，跳aaa过")
else:
    title = "# 2026-10-21 工作日志\n" if not head.startswith("#") else ""
    with open(LOG, "w", encoding="utf-8") as f:
        f.write((title + head).rstrip() + ADD)
    print("已追加到", LOG)
print("总行数:", open(LOG, encoding="utf-8").read().count(chr(10)) + 1)
