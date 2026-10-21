# data/ 目录说明（数据集索引）

本目录集中存放 HTLB-Platform 平台的数据资产：评测数据集、数据库快照、
参考素材与验收截图。

## 评测数据集（人工撰写 / 检索评测）

| 文件 | 说明 |
| --- | --- |
| `eval_cases.json` | P0 黄金检索基线 100 条（标题/正文自动构造），`tools/eval/run_eval.py` 使用 |
| `eval_report.json` | 黄金基线报告：Recall@5/10 = 1.0，Top1 0.97，MRR 0.985 |
| `eval_cases_semantic.json` | 人工语义评测集 48 条：32 语义改写 + 10 数字一致性 + 6 引用完整性，`tools/eval/run_eval_semantic.py` 使用 |
| `eval_report_semantic.json` | 语义评测报告（双口径）。2026-10-21 修复查询端中文分词后：tokens Recall@10 = 1.000 / 用户整句 Recall@5 = 0.938（修复前 0.083） |
| `eval_retrieval_modes.json` | RAG 四通道对照报告：87 条（48 A + 39 跨模块），`tools/eval/run_retrieval_modes.py` 使用；跨模块用例在 `tools/eval/cases_retrieval_cross.json` |

## 数据库快照（`dataset_dump/`，2026-10-21 导出）

| 文件 | 内容 |
| --- | --- |
| `entries_snapshot.jsonl` | 条目库全量 765 条：entry_key/章节/标题/等级/正文(plain)/依据(gain)/成本口径 |
| `sources_snapshot.csv` | 来源登记全量 1,931 条：URL、域名、类型、辖区、雷达频率、最近检查状态 |
| `entry_source_relations.csv` | 条目↔来源引用关系 2,487 条：引文文本（citation_text/quote）、核验状态、域名 |
| `calc_rules_snapshot.json` | 算账规则 3 套 + 参数 14 项（htlb_rule / htlb_rule_param） |

> 快照是导出时点的只读副本；线上数据以数据库为准（MySQL `htlb_platform`）。
> 保持以 `dataset_dump/export` 命名规律重新导出即可覆盖更新。

## 参考素材（`media/`）

| 路径 | 内容 |
| --- | --- |
| `media/xhs_video.mp4` | 算账阵盘视觉语言的小红书参考视频（6:08，约 144 MB） |
| `media/xhs_frames/` | 参考视频关键帧 19 张（金线刻度环 / 发光节点连线 / 盘枢构图） |
| `media/xhs_cover.jpg` | 视频封面 |
| `media/screenshots/` | 各阶段验收截图 28 张：算账阵盘三盘数值、决策链（待复盘/已复盘）、雷达逐字 diff、条目核验外环等 |

仅供内部设计参考，不随构建发布（`htlb-ui/dist` 不包含本目录）。
