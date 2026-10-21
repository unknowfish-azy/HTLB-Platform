# -*- coding: utf-8 -*-
"""追加「五行人格页面落地」记录。"""
import os

LOG = r"E:\Projects\HTLB-Platform\.workbuddy\memory\2026-10-21.md"

ADD = """

### 追加：五行人格（D 模块）落地为真实页面，不再是缺口

上一节的「后端有接口、console 无入口」已补齐，且**做成真实页面而非占位**——因为链路本来就是通的。

**链路**（已逐环节核实）
浏览器 → `/api/htlb/wuxing/persona` → `htlb-knowledge` 的 `HtlbWuxingController`（薄代理）
→ 本地 `tools/wuxing_server.py`（127.0.0.1:5102）→ `tools/wuxing_persona.py`
→ 底层 `tianzhi-core`（MIT，排盘）+ `datasets/normalized/D_wuxing_gua.json`（主星）。

**请求**：`GET /api/htlb/wuxing/persona?birth=1990-05-15T14:30&gender=male&city=`
**`（另有 /persona-pos` POST 与 `/status` 返回 online|offline）

**实跑样例**（1990-05-15T14:30 / 男）返回的真实字段：
`input / si_zhu{year,month,day,hour} / day_master / day_master_wuxing / strength_label /
strength_category / yongshen{yong,xi,ji,method} / wuxing_count{木火土金水} / missing_wuxing[] /
matched_stars[{name,wuxing,feature}] / star_count / sheng / ke / image / hint /
source{paipan,stars} / caveat`
→ 庚午 辛巳 庚辰 癸未；日主庚（金）；偏旺；用火喜木忌水（扶抑·身旺抑）；缺木；主星 武曲·七杀。

**新增 `pages/Wuxing.tsx`**（React 版，移植自老版 `htlb-ui/src/views/Wuxing.vue` 并转成 console 风格）：
- 挂载先探 `/api/htlb/wuxing/status`，离线时提示启动命令；在线则自动起算当前时刻
- 离线/报错有独立提示区，不静默失败
- 五行配色给了明暗两套 Tailwind 类（`-700 dark:-400`），避免暗色主题下固定色对比度不足
- 底部固定展示 `caveat` + `source`（tianzhi-core MIT / nihaixia MulanPSL-2.0）——这是署名类协议的硬要求

**接线**：sidebar 确定性测算组加 `{ id:'wuxing', title:'五行人格', icon:Shapes }`（排在八字排盘之后，
同属四柱/日主体系）；`App.tsx` 的 `routeToNavId` + 跳转 map；`main.tsx` 的 `/wuxing` 路由。

**验证**：`tsc -b --noEmit` 无输出；`vite build` 通过（3.18s，718KB / gzip 231KB）。

⚠ **并行改动注意**：同一时段另一个会话在往 console 加股票模块
（`pages/StockWatch|StockTech|StockAI|StockNews|StockData` + sidebar「股票分析」组 + `main.tsx` 路由）。
改 `App.tsx` / `dashboard-sidebar.tsx` / `main.tsx` 前务必**重读最新内容**，这三个文件是热点，
Edit 会因 old_string 不匹配而失败（本次已踩到一次）。
"""

head = open(LOG, encoding="utf-8").read() if os.path.exists(LOG) else "# 2026-10-21 工作日志\n"
marker = "五行人格（D 模块）落地为真实页面"
if marker in head:
    print("已存在，跳过")
else:
    with open(LOG, "w", encoding="utf-8") as f:
        f.write(head.rstrip() + ADD)
    print("已追加")
print("总行数:", open(LOG, encoding="utf-8").read().count(chr(10)) + 1)
