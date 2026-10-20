# HTLB RAG 知识库

> 八字（先天）· 人格（后天）· 人生哲学（策略）三套数据的本地检索与计算底座。
> 目标场景：**聊天算卦智能体**。

---

## 一、现在到哪一步了

| 环节 | 状态 | 位置 |
|---|---|---|
| 上游仓库落地 | ✅ 已完成 | `datasets/raw/`（5 个仓库） |
| 结构化归一 | ✅ 已完成 | `datasets/normalized/*.json` |
| 检索索引 | ✅ **本次新建** | `datasets/rag/htlb_rag.sqlite`（1105 chunk） |
| 排盘工具层 | ✅ **本次新建** | `tools/fortune_api.py` |
| 上下文装配 | ✅ **本次新建** | `tools/agent_bridge.py` |
| 向量通道 | ⬜ 未做 | 见文末「已知边界」 |

---

## 二、架构：算的归算，检索归检索

这是本库最重要的一个决定。

八字排盘、格局、喜用神、大运流年是**确定性算法**，不是知识问答。
让大模型凭记忆去「想」四柱干支，或把排盘结果塞进向量库做模糊匹配，
必然产生幻觉——数据集里 `FANzR-arch/Numerologist_skills`、
`qianye-wuyu/yueyuan-bazi` 强调要防的正是这件事。

所以拆成两层：

```
                 ┌──────────────────────────────────────┐
  出生时间 ─────► │ 计算层  tools/fortune_api.py         │  确定性、可复现
                 │  四柱·十神·强弱·格局·喜用神·大运·流年  │  禁止 LLM 改写
                 └───────────────┬──────────────────────┘
                                 │ 格局 / 喜用神 / 十神
                                 ▼
                 ┌──────────────────────────────────────┐
                 │ 检索层  tools/rag_search.py           │  语义、可溯源
                 │  C 断语库 · A 人生策略 · B 人格       │  必须带引用
                 └───────────────┬──────────────────────┘
                                 ▼
                 ┌──────────────────────────────────────┐
  用户问题 ─────► │ 装配层  tools/agent_bridge.py         │
                 │  命盘 + 断语 + 策略 + 防幻觉约束       │
                 └──────────────────────────────────────┘
```

### 融合公式（沿用 `datasets/MANIFEST.json` 的定义）

```
最终方案 = C 先天天赋上限（八字）
         + B 后天性格行为（SBTI）
         + A 高性价比最优策略修正（人生指南）
```

其中 **C 与 B 以计算为主**，**A 以检索为主**。

---

## 三、快速开始

所有命令在本机 venv 下执行：

```bash
PY="C:/Users/33908/.workbuddy/binaries/python/envs/default/Scripts/python.exe"
cd E:/Projects/HTLB-Platform
```

### 1 · 重建索引

```bash
$PY tools/rag_build.py
```

### 2 · 检索

```bash
$PY tools/rag_search.py "系安全带后排要不要系" -k 3
$PY tools/rag_search.py "正官格" --module C
$PY tools/rag_search.py "跳槽" --grade A          # 只要 A 级证据
$PY tools/rag_search.py "CTRL 人格" --module B --json
$PY tools/rag_search.py --stats
```

Python 里用：

```python
from rag_search import search, build_context
hits = search("被裁员怎么办", module="A", grade="A", top_k=5)
ctx  = build_context(hits)          # 拼成带出处的 prompt 块
```

### 3 · 排盘（纯计算）

```bash
$PY tools/fortune_api.py "1990-05-15 14:30" --gender male --lng 116.4 -v
$PY tools/fortune_api.py "1990年5月15日14时30分" --city 北京 --json
```

输出示例：

```
【四柱】庚午 辛巳 庚辰 癸未　日主：庚
【输入】1990-05-15 14:30　男　经度 116.4（真太阳时 14:19:21，修正 -10.65 分钟）
【日主强弱】偏旺　生扶 73.6 / 克泄 67.12　比值 0.523
【格局】月劫格（透干）
【喜用神】用 火　喜 木　忌 水　仇 金　闲 土　取法：扶抑·身旺抑
【大运】顺行　起运 7.2 岁　壬午 → 癸未 → 甲申 → 乙酉 → …
【当前】2026 年（丙午）　大运 甲申
　流年评分 61.2（顺）　十神 七杀
　构成：{"base": 50.0, "year_gan|丙(火)喜用": 8.0, "dayun_zhi|申(金)忌神": -4.8, …}
```

流年评分的**加减构成是逐项可查的**，不是黑箱打分——后续接「证据链可视化」时直接用这份 breakdown。

### 4 · 装配智能体上下文

```bash
$PY tools/agent_bridge.py "1990-05-15 14:30" --gender male --lng 116.4 \
    -q "今年适合换工作吗"
```

输出四段：`回答约束` → `命盘（不可篡改）` → `断语参考` → `人生策略` → `请回答`。

---

## 四、数据规模

| 模块 | 内容 | chunk 数 | 说明 |
|---|---:|---|---|
| A 人生哲学 | 34 节 + 765 条循证建议 | 799 | 每条带证据等级 A/B/C、口径、性价比 |
| B 人格测试 | 27 人格 + 15 维度×3 档 + 32 题 | 105 | SBTI（MIT） |
| C 八字 | 79 张常量表 / 3 个仓库 | 201 | 断语库按条目单列，便于细粒度引用 |
| **合计** | | **1105** | 约 11.6 MB |

---

## 五、几个踩过的坑（改代码前先看）

1. **`entry_no` 是节内编号，不是全局编号。**
   34 节里 33 节都从 1 起编。全局唯一键是 `(section_no, entry_no)`，
   引用格式沿用上游语义「第 X 节第 Y 条」。用它单独做 ID 会撞车 715 次。

2. **不同仓库有同名常量表。**
   `SHI_SHEN` 在 `tianji` 和 `bazi-pan-skill` 里都有，`chunk_id` 必须用完整
   `项目::常量名`，只用常量名会重复。

3. **`tools/` 下禁止放 `inspect.py` 这类标准库同名文件。**
   脚本目录会被加进 `sys.path`，一旦遮蔽标准库 `inspect`，
   所有用 pydantic / dataclasses 的第三方库都会在导入阶段炸
   `AttributeError: module 'inspect' has no attribute 'get_annotations'`。
   （已把遗留的 `inspect.py` 改名为 `_probe_legacy_htlb.py`。）

4. **中文全文检索用 bigram，不要指望默认分词器。**
   `unicode61` 会把整句中文当一个 token。本库在写入前把文本切成
   「高性 性价 价比 比人 人生」再交给 FTS5，查询端必须保持**同一套**切分逻辑。

5. **关键词检索扛不住词汇不匹配。**
   用户问「换工作」，语料里写的是「跳槽/离职/转岗」，于是「换工」零命中，
   检索退化成靠宽泛的「工作」在匹配，结果能翻出「医美工作室」。
   本库用 `expand_query()` 的同义词表兜住了，覆盖工作/感情/钱/健康/学业
   以及「财运/姻缘/桃花」等命理口语。**但这是补丁，不是根治。**

---

## 六、已知边界

| 边界 | 表现 | 根治方向 |
|---|---|---|
| 语义反转 | 问「自尊心**低**」，SBTI 的 L/M/H 三档被同等召回，排序分不出高低 | 向量检索 或 规则重排 |
| 词汇不匹配 | 同义词表覆盖不到的说法仍会跑偏 | 向量检索 |
| 长句稀释 | 问句越长，低区分度 bigram 越多 | 查询改写（LLM 抽取关键词） |
| 人格模块未接计算 | SBTI 的 30 题评分是确定性算法（`engine_js` 已入库），目前只做了文本检索 | 把 `engine_js` 转 Python 接入计算层 |

**向量通道是当前最值得补的一块。** 建议 `bge-small-zh-v1.5`（约 100 MB，
中文效果好，CPU 可跑），与现有 bigram 通道做 RRF 融合即可，
关键词通道不用推倒重来——它本来就是混合检索的一半。

---

## 七、许可证与署名

| 模块 | 来源 | 许可证 |
|---|---|---|
| A 人生哲学 | `eternity4719/HowToLiveBetter` | 正文 **CC BY 4.0**（**要求署名**） |
| B 人格测试 | `pingfanfan/SBTI` | MIT |
| C 八字 | `Zijian-Ni/tianji`、`dglijin-oss/chinese-metaphysics-skills`、`zaoxu001/tianzhi-core` | 各上游开源协议 |

每个 chunk 都带 `source` 与 `license` 字段，`build_context()` /
`agent_bridge` 输出的每条引用都会带上来源编号。
对外提供回答时**必须保留署名**，这是 CC BY 4.0 的硬性要求。
