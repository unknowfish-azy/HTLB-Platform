# -*- coding: utf-8 -*-
"""修复 2026-10-20.md 中被 bash 命令替换吃掉反引号内容的追加段。"""
P = r"E:\Projects\HTLB-Platform\.workbuddy\memory\2026-10-20.md"

CLEAN = """## 追加：RAG 知识库新增 E 奇门遁甲模块（1376 chunk，分类已固化）

`datasets/rag/htlb_rag.sqlite` 从 1105 → **1376 chunk**（+173，E 模块）。

### 归一化
`tools/norm_qimen.py` → `datasets/normalized/E_qimen.json`（45KB）。三类来源：
- `MartingKing/AAAI` 的 `assets/{aaa,bamen,bashen,jiuxing}.txt`：81 奇仪格局 / 八门 / 八神 / 九星详解
- `dglijin-oss/chinese-metaphysics-skills` 的 `qimen-pan-skill/references/奇门基础知识.md`：概念/遁局/用神/断卦
- `datasets/normalized/luopan_model.json`：九宫底盘/长生表/生克表

### 分类（kind，16 类）
concept 10 / dun_rule 8 / palace 10 / star 9 / gate 8 / spirit 8 / **geju 81** / geju_special 8 /
**yongshen 11（算卦命中率最高）** / duangua 4 / zhangsheng 10 / shengke 2 / algorithm 1 /
state_space 1 / jieqi_engine 1 / capability 1。

**双粒度原则**：一条一义的（门星神/格局/用神/长生）拆到最细，可单条引用；
成体系的（排盘十步/生克表/状态空间）整段保留，按主题命中。
门星神三类把「详解 + 速查表（吉凶/五行/主事）」合并进同一 chunk，一次命中拿全。

### ⚠️ 检索器两个重要修正（踩坑，务必记住）
1. **`expand_query()` 原来根本没接进 `search()`**，只在对 agent_bridge 手工调用 →
   CLI 与智能体两条路径结果不一致。已收进 `search()`（`expand=True` 默认开，`--no-expand` 可关）。
2. **奇门同义词不能并进生活同义词表**：曾把「换工作」追加成「…开门 事业」，
   结果生活问法被 E 的短 chunk（yongshen 仅 240 字）抢占 BM25 前排，A 模块结果整页消失
   （BM25 有长度偏置，A 的 entry 上千字）。
   正解：**两张表 `_SYN`（生活）+ `_SYN_QIMEN`（奇门），`expand_query(q, module)` 按模块启用**，
   仅 module 含 E 时挂奇门表。
3. 奇门口白说法必须逐个列：「东西丢了」≠「丢东西」、「出远门」≠「出行」，漏一个零召回。

### 检索实测（全部 top1 命中）
求财→天乙会合/用神·财运/生门详解；生病→用神·健康+天芮星详解；考试→用神·考试+景门；
失物→用神·寻物(score 80)；出行→用神·出行+开门；合作→用神·投资合作。
生活问法「换工作」回归正常 → A 模块第19节离职条目。

### 合规（重要）
`MartingKing/AAAI` 仓库**没有 LICENSE 文件**，授权范围不明。已如实写进 `chunks.license`
字段与 README：当前仅本地学习研究用，**对外发布/商用必须先联系作者（README 留微信 kotm0066）**。
"""

t = open(P, encoding="utf-8").read()
key = "## 追加：RAG 知识库新增 E 奇门遁甲模块"
i = t.find(key)
if i < 0:
    print("未找到该段，放弃")
    raise SystemExit(1)

head = t[:i].rstrip() + "\n\n"
open(P, "w", encoding="utf-8").write(head + CLEAN)
print("已重写该段")
t2 = open(P, encoding="utf-8").read()
print("总行数:", t2.count("\n") + 1)
print("反引号对数:", t2.count("`"))
print("--- 校验片段 ---")
j = t2.find(key)
print(t2[j:j + 320])
