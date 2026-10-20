# 开源数据集 —— A 人生指南 / B 人格测试 / C 八字 / D 五行卦象

「用八字定先天底色、用人格测后天性格、用五行卦象看人事、用人生指南给最优解」
四大开源数据集，已抓取、归一、并**实跑校验通过**。

> 抓取时间：2026-10-20 ｜ 授权范围：全部为 GitHub **公开开源仓库**
> （A=CC BY 4.0，B=MIT，C=各仓库 LICENSE，D=MulanPSL-2.0）
> 未触碰任何非公开/需授权目标。

---

## 一、总览

| 模块 | 数据集 | 上游仓库 | 协议 | 规模 |
|---|---|---|---|---|
| **A 策略层** | 高性价比人生指南（人生优化算法） | `github.com/eternity4719/HowToLiveBetter` | 正文 CC BY 4.0 | **34 节 / 765 条** |
| **B 后天层** | SBTI 赛博人格测试 | `github.com/pingfanfan/SBTI`（B站 @蛆肉儿串儿 原创） | MIT | **30 题 + 15 维度 + 27 人格** |
| **C 先天层** | 开源八字命理（排盘/喜用神/流年） | `Zijian-Ni/tianji`、`dglijin-oss/chinese-metaphysics-skills`、`zaoxu001/tianzhi-core` | 各仓库 LICENSE | **79 张命理常量表 / 3 仓库** |
| **D 五行层** | 五行卦象（倪海厦《天纪》体系） | `github.com/jangviktor-web/nihaixia` | MulanPSL-2.0（声明） | **14 主星 / 12 宫位 / 64 卦 / 5 地理要** |
| **Q 奇门层** | 奇门遁甲上游仓库（非语料） | `qfdk/qimen` 等 5 仓 | MIT ×3 / 未声明 ×2 | **5 仓库**（计算走 Java+Python，不进 RAG） |

融合公式：`最终方案 = C 先天天赋上限 + B 后天性格行为 + D 五行卦象人事参照 + A 高性价比最优策略修正`

> **Q 与 A/B/C/D 的区别**：Q 是「奇门遁甲」的**确定性排盘引擎**上游仓库清单
> （时柱+节气→遁局→九宫盘面），不是知识问答语料，故不进 RAG；
> 落地形态见 `docs/qimen-module.md`。

---

## 二、目录结构

```
datasets/
├── MANIFEST.json              # 总索引：来源、commit、协议、记录数
├── README.md                  # 本文件
├── UPSTREAM_QIMEN.json        # Q：奇门遁甲上游仓库清单 + 校验证据（非语料）
├── raw/                       # 上游仓库浅克隆（--depth 1，证据保全）
│   ├── HowToLiveBetter/       # A：book/*.md 34 节原文
│   ├── SBTI/                  # B：data/*.json + src/engine.js + docs/analysis.md
│   ├── tianji/                # C1：天机（纯 Python，八字/六爻/紫微）
│   ├── chinese-metaphysics-skills/  # C2：bazi-pan-skill（纯 Python 无依赖）
│   ├── tianzhi-core/          # C3：面向 AI 的结构化计算核心
│   ├── nihaixia/              # D：倪海厦 Skill，天纪体系（五行/六十四卦/阳宅）
│   ├── qfdk-qimen/            # Q1：奇门遁甲在线排盘(转盘) MIT ★206 —— 算法来源
│   ├── kentang2017-kinqimen/  # Q2：日家/拆补置闰时家/刻家（算法覆盖最全）★168
│   ├── FANzR-arch-Numerologist_skills/  # Q3：防 LLM 幻觉框架（含奇门/紫微）★1474
│   ├── oceanjustinlin-qimen/  # Q4：AI 起局 + 局势分析 + 可视化 MIT ★24（含 bazi 子模块）
│   └── dglijin-oss-qimen-dunjia/  # Q5：同作者奇门遁甲独立仓库 MIT
└── normalized/                # 归一产物，直接给 LLM / 后端用
    ├── A_lifeguide.json       # 2.51 MB
    ├── B_sbti.json            # 0.04 MB
    ├── C_bazi.json            # 0.04 MB
    └── D_wuxing_gua.json      # 五行卦象（14 主星 / 12 宫位 / 64 卦 / 5 地理要）
```

---

## 三、各模块字段

### A_lifeguide.json
```
sections[] : section_no, title, intro, file_name, entry_count, commit_hash, synced_at
entries[]  : entry_no, section_no, section_title, title, plain, gain, note, sources,
             cost_money, cost_time, cost_will, cost_text, cost_label,
             ratio(性价比档), scope(口径:死亡率/金钱/时间/自由),
             grade(证据等级 A/B/C), is_dispute, extra_fields, entry_key
```
证据分布：**A 495 / B 218 / C 52**，争议条目 88 条（输出时必须带反方证据）。

### B_sbti.json
```
models{}            5 大模型：自我 / 情感 / 态度 / 行动驱力 / 社交
dimension_order[]   15 维：S1-S3, E1-E3, A1-A3, Ac1-Ac3, So1-So3
dimensions{}        每维 L/M/H 三档解读文案（可直接喂 LLM）
questions{main[30], special[2]}
types_standard[25]  code / pattern(15位LMH) / cn / intro / desc
types_special[2]    DRUNK 酒鬼、HHHH 傻乐者（兜底）
config{}            levelThresholds L[2,3] M[4,4] H[5,6]；maxDistance 30；fallback 60
engine_js           官方评分算法源码原文
algorithm{}         5 步流程中文说明
```
25 种人格：CTRL / ATM-er / Dior-s / BOSS / THAN-K / OH-NO / GOGO / SEXY / LOVE-R / MUM /
FAKE / OG8K / MALO / JOKE-R / WOC! / THIN-K / SHIT / ZZZZ / POOR / MONK / IMSB / SOLO /
FU?K / DEAD / IMFW

### C_bazi.json
```
upstream_repos[]   3 仓库 url / commit / commit_time / license_file
tables{}           79 张常量表，键格式「项目::常量名」
table_index{}      每张表的来源文件、类型、大小
capabilities{}     能力清单（十项）
```
关键表（`bazi-pan-skill::` 前缀）：`TIAN_GAN`(10) `DI_ZHI`(12) `GAN_WUXING` `ZHI_WUXING`
`GAN_YIN_YANG` `ZHI_YIN_YANG` `ZHI_CANG_GAN`(藏干) `SHI_SHEN`(十神) `LIU_SHI_JIA_ZI`(60甲子)
`JIE_QI`(节气) `GE_JU_RULES`(格局) `YONG_SHEN_RULES`(喜用神) `SHEN_SHA`(神煞) `DUAN_YU_KU`(断语库)

### D_wuxing_gua.json
```
upstream{}        nihaixia 仓库 url / commit / license / source_file
tables{}          十四主星{name:{五行,特性}} / 十二宫位{name:{主管}} / 地理五要{name:desc}
hexagrams[64]     no / name / symbol(卦象符号) / usage(人事应用)
notes{}           泰卦精解 / 阴阳五行基础（天干地支纳五行）
capabilities{}    五行配星 / 六十四卦 / 阳宅应用 / 地理五要 / 阴阳五行基础
```
来源：`raw/nihaixia/modules/09_zhenjiu_bencao.md` 的「天纪体系」段
（天机道·十四主星与十二宫位 / 人间道·六十四卦人事应用 / 地脉道·地理五要）。

> ⚠ 内容性质：六十四卦「人事应用」为**倪师个人人间道解读**，非《易经》原文；
> 属传统术数，输出时须标注「倪师观点」而非客观事实。
> ⚠ 协议：README 声明 MulanPSL-2.0，但**仓库内未见 LICENSE 文件**（GitHub API 亦未识别），
> 商用前须自行核实。

---

## 四、校验证据（实跑，非推断）

脚本：`tools/verify.py`　日志：`tools/_verify.log`

| 槽位 | 结论 |
|---|---|
| V1 排盘 | 1995-08-20 14:30 乾造 → **乙亥 甲申 癸未 己未**；十神 食神/伤官/七杀；纳音 山头火 泉中水 杨柳木 天上火 |
| V2 交叉校验 | 数据集天干/地支表 100% 覆盖排盘结果；月令申藏干 `[庚壬戊]` 与 lunar-python **一致** |
| V3 大运流年 | 起运 1999-09-20（4岁1月）；六步大运 癸未→壬午→辛巳→庚辰→己卯→戊寅；2026 丙午 … 2031 辛亥 |
| V4 SBTI 引擎 | 复刻 engine.js 跑通：全高分→**CTRL 87%**、全低分→**DEAD 83%**、drinkGate→**DRUNK**（mode=drunk） |
| V5 条目检索 | 765 条可按关键词/证据等级/口径检索，命中第1节第1条「系安全带」等 |
| V6 奇门排盘 | `qfdk/qimen` + `kentang2017/kinqimen` 实跑 2026-10-20 16:00/20:00 → 四柱、节气、**阴遁6局** 与 lunar-python 基准**三方一致**；八门/八神/九星唯一性校验全过 |
| V7 缺陷复现 | 本地 `chinese-metaphysics-skills/qimen-pan-skill` 实跑 → 节气误判冬至、月柱己子（非法干支）、八神八门重复，**5 项缺陷全部复现** |
| V8 五行卦象 | `normalize_nihaixia.py` 抽取 → 14 主星 / 12 宫位 / **64 卦** / 5 地理要 全部提取成功；RAG 检索「乾卦」「紫微 五行属土」「地理五要」均命中 D 模块 |

> V6/V7 证据：`tools/_qimen_upstream_verify.log`（汇总）、`_kinqimen_run.txt`、`_local_defect_run.txt`
> 对应报告：`88-奇门遁甲-逆向溯源报告.md` §6.2
> V8 证据：`tools/_normalize_nihaixia.log`、`tools/rag_search.py --module D`

---

## 五、局限（必须随结论一起带出）

1. **A**：性价比档与证据等级是原作者判断，输出时须以「书里的说法」呈现；88 条争议条目必须带反方证据；政策类条目（金额/时限）须带原书截至日期并提示以官方渠道为准。
2. **B**：官方 `config.display.funNote` 明确「仅供娱乐，别当诊断、面试、相亲、算命或人生判决书」；隐藏人格与傻乐兜底是作者故意埋的损招，不可当心理学依据。
3. **C**：命理存在**流派分歧**。tianzhi-core 明确其部分系数属工程取值而非典籍直接推导；本数据集未做真太阳时校正（需出生地经度）；样例按东八区北京时间处理，时柱在时辰边界（如 17:00-19:00）可能变动。
4. **覆盖范围**：tianji / tianzhi-core 的常量多为函数内构造，AST 仅提取到模块级与类级字面量，故其表数量偏少——两者的价值在**算法代码**而非静态表，已整仓库保留于 `raw/`。
5. **八字/人格均不替代**医生、律师、会计师与专业心理从业者。
6. **Q（奇门）**：5 个上游仓库已**整仓落地 + 溯源保全**；其中 `qfdk/qimen` 与
   `kentang2017/kinqimen` 已**实跑校验**（V6），另 3 个仅落地未实跑。
   已实测 `chinese-metaphysics-skills/qimen-pan-skill/scripts/qimen_pan_v2.py` 存在
   **节气判定错误 → 阴阳遁/局数全错**、月柱非法干支、八神八门不唯一等缺陷（V7），
   **不可直接进 `htlb-knowledge`**；排盘内核应以 `qfdk/qimen`（MIT，转盘）或
   `kentang2017/kinqimen`（拆补/置闰/刻家）为准。
   **未做全量 1080 局枚举校验**，仅 2026-10-20 两个时点交叉比对。
7. **D（五行卦象）**：
   - 内容全部来自倪海厦《天纪》体系，是**个人中医与命理观点**，非客观事实；
     六十四卦「人事应用」是倪师人间道解读，**不是《易经》原文**，输出必须标注来源。
   - **协议文件缺失**：README/README_EN 声明 MulanPSL-2.0，但仓库内**无 LICENSE 文件**
     （GitHub API 的 license 字段为 None），商用前须自行核实。
   - 仅抽取 `modules/09` 的天纪体系段；`modules/01-08`（伤寒论/金匮/黄帝内经等）与
     `cases/`（1257 例医案）**未纳入**，因属中医临床内容，与「五行卦象」主题无关。

---

## 六、给下游（融合层）的接口建议

```jsonc
{
  "profile_id": "u_001",
  "C_先天": { "四柱": "乙亥 甲申 癸未 己未", "日主": "癸水", "五行": {"木":2,"火":0,"土":3,"金":1,"水":2},
              "喜用神": "按 YONG_SHEN_RULES + tiaohou 计算", "大运": "辛巳(2019-2028)", "流年": "丙午" },
  "B_后天": { "code": "CTRL", "cn": "拿捏者", "向量": "HHHHHHHHHHHHHHH", "相似度": 87,
              "优势": "types_standard[].desc", "雷点": "dimensions 各维 L 档文案" },
  "D_五行": { "主星": "紫微(土)", "卦象": "地天泰 ☷☰", "人事应用": "hexagrams[].usage",
              "地理": "地理五要[].desc" },
  "A_策略": { "命中条目": ["第X节第Y条"], "排序": "危机 > 性价比档 > 证据等级" }
}
```
推演固定顺序：**读 C 先天底色 → 读 B 性格强弱项 → 参照 D 五行卦象 → 套 A 最优解 → 输出带出处的行动清单**。

> D 模块只提供「倪师观点」类人事参照，**不参与确定性计算**，也不得当作事实断言。
