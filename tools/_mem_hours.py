# -*- coding: utf-8 -*-
"""追加工作日志：G 模块补齐十二时辰吉凶（择吉时）+ 剩余缺口盘点。"""
import os

BASE = r"E:\Projects\HTLB-Platform\.workbuddy\memory"
P = os.path.join(BASE, "2026-10-21.md")

ADD = """
# 2026-10-21

## 审计：星座/日历方向知识库是否补齐 → 否，补了 G 的最后一块

用户问「这个方向的知识库是否补齐」。实查后的结论：**原先没补齐，G 缺最关键的一环**。

### 发现的缺口：十二时辰吉凶（择吉时）
盘点 `lunar-python` 的 `Lunar` 对象所有 get* 方法后发现一整组未使用的 `LunarTime` API：
`getYi / getJi / getTianShen / getTianShenLuck / getPositionCai / getChongDesc /
getSha / getGanZhi / getMinHm / getMaxHm`。
原 G 模块只有「当天宜忌」，答不了「今天几点搬家好」——**而黄历择日的终点就是「几点做」**。

教训：盘点别只看已用的东西，要把上游 API 全列一遍做差集。这次就是靠
`dir(Lunar) - 已用集合` 才定位到的。

### 补齐做法
- `norm_astro.py`：`day_record()` 增加 `hours` 列表（每辰：干支/时段/天神/吉凶/财神/
  喜神/冲煞/纳音/宜/忌）+ `nine_star`(日九星) + `wuhou`(物候) + `yuexiang`(月相)
- `rag_build.py`：`_hours_line()` 把 13 个时辰压成【吉时】【凶时】两行写进正文；
  meta 里另存 `ji_shi`（吉时地支列表）方便上层程序直接取
- **不单独成 chunk**：那样会多 1095×13≈1.4 万条；而「今天几点搬家好」本来就是
  先锁定当天再看时辰，同一条里 LLM 一次拿到全部上下文更自然
- 代价：day chunk 319 字 → **1024 字**，索引 15.6MB → **22.9MB**，chunk 数不变仍是 2502

### ⚠️ 三条踩坑 / 关键规则
1. **`NineStar` 不可 JSON 序列化**：`getDayNineStar()` 返回对象不是字符串，
   `json.dump` 直接抛 `TypeError: Object of type NineStar is not JSON serializable`
   （还把 G_calendar.json 写成半截损坏文件）。已加 `_nine_star_name()` 统一转换。
2. **`LunarTime.getNineStar()` 上游有 bug** 会抛
   `TypeError: '<=' not supported between Solar and str`——与之前踩到的
   「农历年节气表把冬至记成上年」同源于季节键混乱。时辰九星已 try 掉留空，
   日九星 `getDayNineStar()` 正常。
3. **当日忌 > 吉时之宜**（业务规则，必须让 LLM 知道）：
   实测 2026-10-21 当日忌入宅，但甲寅(03-05)、丁巳(09-11) 两个吉时都宜移徙、入宅。
   不知道优先级就会读出相反的建议。已写进 `G:USAGE:001` 的 priority 字段，
   并特意让 build_G 把它拼进正文（只存 meta 不进正文 LLM 读不到）。

### 顺手修的既有 bug
`rag_search.py --full` 参数一直是坏的：sql 里 `substr(c.body, 1, {'' if full else '400'})`
在 full=True 时拼成 `substr(c.body, 1, )` → `sqlite3.OperationalError: near ")": syntax error`。
改成 `{'c.body' if full else 'substr(c.body, 1, 400)'}`。

### 剩余缺口（诚实清单，问用户要不要做）
- **F 上升星座 / 月亮星座**：`lunar-python` 不支持，需真实星历（ephem/skyfield）
  + 出生经纬度。这是 F 唯一实质缺口，成本中等，属「计算层」而非「检索层」。
- F 星座配对矩阵：目前只在每条 sign 里提了「最佳配对」，可抽成独立 chunk。
- F 每日/每周星座运势：属运营内容，需要数据源或规则生成，不是静态知识。
- G 个人化：目前是「通书」，没和个人八字/生肖联动（跨 C↔G 模块，可做可由 Rin 计算层做）。
- SBTI `engine_js` → Python（README 已知边界）
- 向量通道（README 已知边界）

### 关于 5 个奇门仓库（qfdk/kinqimen/FANzR/oceanjustinlin/dglijin-qimen-dunjia）
它们**不是漏项**。`tools/normalize.py:408-429` 明确登记为 Q 模块：
「奇门排盘是确定性计算，已落地为 Java 薄代理 + Python 引擎，不进入 RAG 检索语料」。
这符合项目开篇定的「算的归算，检索归检索」原则。E 模块进 RAG 用的是
AAAI 的 assets 知识表（格局/门星神/用神这类**语料**），两边不冲突。

### 实测通过
今天几点搬家好 → 2026-10-21 + 完整吉时列表 ✅
当日忌但吉时宜怎么办 → G:USAGE:001 含优先级规则 ✅
回归：2026-10-28 签合同 / 双鱼座财运 / 换工作(A) / 想要求财看什么门(E) 全部 ✅
"""

os.makedirs(BASE, exist_ok=True)
if os.path.exists(P):
    t = open(P, encoding="utf-8").read()
    head = t.rstrip() + "\n"
else:
    head = "# 2026-10-21\n"
    # 同日已有内容时先读，避免覆盖

if "十二时辰吉凶" in head:
    print("已存在，跳过")
else:
    open(P, "w", encoding="utf-8").write(head + ADD)
    print("已写入 2026-10-21.md")

print("总行数:", open(P, encoding="utf-8").read().count(chr(10)) + 1)
