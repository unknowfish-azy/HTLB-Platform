# -*- coding: utf-8 -*-
"""把两轮 GitHub 采集的全部去重仓库整理成 Markdown，输出到桌面。

数据源：
  tools/_github.json    第一轮 9 组宽查询
  tools/_github2.json   第二轮 10 组收紧查询
  两轮合并去重 = 147 个仓库
"""
import json, os, datetime

ROOT = r'E:\Projects\HTLB-Platform'
DESKTOP = r'C:\Users\33908\Desktop'

gh1 = json.load(open(os.path.join(ROOT, 'tools', '_github.json'), encoding='utf-8'))
gh2 = json.load(open(os.path.join(ROOT, 'tools', '_github2.json'), encoding='utf-8'))

# ---------- 合并去重，记录每个仓库命中的查询组 ----------
idx, groups = {}, {}
for src in (gh1, gh2):
    for gname, v in src['results'].items():
        for it in v.get('items', []):
            n = it['full_name']
            groups.setdefault(n, set()).add(gname)
            if n not in idx:
                idx[n] = it

# 人工筛选：与 HTLB-Platform 真正相关的仓库
CURATED = {
    'A · 八字 / 历法 / 排盘（可直接复用的轮子）': [
        ('6tail/lunar-java', '本报告所用 lunar-python 的 Java 姊妹库；要在本项目内做八字能力，'
                             '它能直接进 htlb-knowledge，无需跨语言'),
        ('6tail/lunar-javascript', '同系列 JS 版，前端 htlb-ui 若要加历法/黄历展示可直接用'),
        ('china-testing/bazi', 'Python 八字排盘软件，含冲刑合会、阴阳关系判定与合婚、风水等'),
        ('jinchenma94/bazi-skill', '四柱八字命理分析，以「skill」形态组织，可参考其提示词结构'),
        ('SylarLong/iztro', '轻量级紫微斗数排盘工具包（TypeScript）'),
        ('Renhuai123/ziwei-doushu', '紫微斗数开源排盘引擎，含四化系统与格局知识库'),
        ('OPN48/cnlunar', '以《钦定协纪辨方书》为核心的 Python 农历/黄历/二十四节气库'),
        ('DestinyLinker/MingLi-Bench', '命理领域的 LLM 评测基准 —— 与本项目路线图 LifeBench '
                                       '同一套打法（结构化条目生成评测集），方法可整体平移'),
        ('learnwithu/mingli-master', '紫微斗数命盘解读 skill，基于 iztro-py 排盘并生成可视化命盘 HTML'),
        ('FANzR-arch/Numerologist_skills', '面向命理计算的「防 LLM 幻觉」工程框架，'
                                           '与本项目「不凭记忆补数字」的硬约束同思路'),
    ],
    'B · RuoYi 若依生态（本项目骨架来源）': [
        ('yangzongzhuan/RuoYi', '若依官方仓库 —— 本项目改造自 v4.8.3（README 明载）'),
        ('yangzongzhuan/RuoYi-Vue', '官方 Vue 版，本项目前端形态的对照基线'),
        ('yangzongzhuan/RuoYi-Vue3', '官方 Vue3 版，与本项目 Vue3 + Vite 前端栈一致'),
        ('YunaiV/ruoyi-vue-pro', '若依生态星标最高的 Pro 重构版，重构思路与最佳实践参考'),
        ('YunaiV/yudao-cloud', 'ruoyi-vue-pro 的 Cloud 版本，微服务化参考'),
        ('dromara/RuoYi-Vue-Plus', '重写 RuoYi-Vue，集成 Sa-Token / Mybatis-Plus，'
                                   '对比本项目保留的 Shiro 方案'),
        ('ageerle/ruoyi-ai', '若依 + AI Agent 框架，与本项目「知识库作为 Agent 工具底座」方向最接近'),
        ('insistence/RuoYi-FastAPI', '若依的 FastAPI 版，非 JVM 技术栈的对照实现'),
    ],
    'C · 循证生活指南 / 知识库（上游与同类）': [
        ('eternity4719/HowToLiveBetter', '**上游真源（只读）** —— 34 节 / 765 条 / CC BY 4.0，'
                                         '本项目 data/*.json 的唯一数据源'),
        ('HuiTurn/HowToLiveBetter', '同为 765 条的小程序版，支持全文搜索/收藏/离线 —— '
                                    '最直接的差异化对照物'),
        ('Shijiuwei/HowToLiveBetter-mirror-949', '上游高可用镜像，可做多源对账'),
        ('yuf22300-lmyfy/htlb', 'HowToLiveBetter 手机阅读页 + PDF，展示层参考'),
    ],
    'D · Agent 评测 / RAG 溯源（路线图对标物）': [
        ('suyoumo/ClawProBench', 'live-first 的 Agent benchmark harness，LifeBench 工程形态参考'),
        ('agentscope-ai/PawBench', '评测 LLM × harness 性能的基准，指标设计可借鉴'),
        ('logic-star-ai/swt-bench', 'NeurIPS 2024 的评测 harness，学术级评测集构造范式'),
        ('ZubinGou/math-evaluation-harness', '简洁的 LLM 基准测试工具包，适合小团队照抄结构'),
        ('Champ-X/MMA-RAG', '自建多模态 RAG，含上下文治理'),
        ('xing-0803/rag-trace-auditor', '离线 RAG 溯源审计，检测上下文膨胀 —— '
                                        '与本项目 Decision Trace「证据链可视化」高度契合'),
        ('HeZhongTian-xjtu/PaperRAG', '面向论文的证据感知 RAG Agent，强调引用可核验'),
    ],
}

curated_names = set()
for v in CURATED.values():
    for n, _ in v:
        curated_names.add(n)


def render_item(it, note=None):
    lic = it.get('license') or '—'
    push = (it.get('pushed_at') or '—')[:10]
    arch = ' 🗄️' if it.get('archived') else ''
    desc = (it.get('desc') or '').replace('\n', ' ').strip() or '—'
    line = '- **[%s](%s)**%s　★%s　`%s`　%s　推送 %s\n' % (
        it['full_name'], it['url'], arch, it['stars'],
        it.get('lang') or '—', lic, push)
    line += '  - %s\n' % desc
    if note:
        line += '  - **与本项目关系：** %s\n' % note
    line += '  - 命中查询：%s\n' % '、'.join(sorted(groups.get(it['full_name'], [])))
    return line


P = []
A = P.append
A('# HTLB-Platform · GitHub 相关开源项目数据集\n')
A('> 采集自 GitHub 公开 REST API（`/search/repositories`），只读、未认证、'
  '受 10 次/分钟限额约束，串行限速 7 秒/次。\n')
A('| 项 | 值 |\n|---|---|')
A('| 采集时间 | %s |' % datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))
A('| 轮次 | 2 轮，共 19 次查询 |')
A('| 去重后仓库数 | **%d** |' % len(idx))
A('| 人工筛选相关项 | %d |' % len(curated_names))
A('| 数据文件 | `tools/_github.json`、`tools/_github2.json` |')
A('| 采集脚本 | `tools/_github_crawl.py`、`tools/_github_crawl2.py` |')
A('')
A('> ⚠️ ★ 数与推送时间为**采集时刻快照**，会随时间变化；许可证字段为 GitHub 自动识别结果，'
  '个别仓库可能识别为空（`—`），商用前请自行核对仓库内的 LICENSE 文件。\n')
A('---\n')

# ---------- 精选 ----------
A('## 一、人工筛选：与 HTLB-Platform 直接相关\n')
A('> 从 147 个去重结果中筛出的 %d 个。第一轮宽查询被 GitHub 模糊匹配污染，'
  '返回了大量无关大仓（如 awesome 列表、网盘搜索等），已剔除；'
  '第二轮改用 `topic:` / `in:name` 收紧后命中质量显著提升。\n' % len(curated_names))

for g, items in CURATED.items():
    A('### %s\n' % g)
    A('| 仓库 | ★ | 语言 | 许可证 | 最近推送 |')
    A('|---|---:|---|---|---|')
    for n, note in items:
        it = idx.get(n)
        if not it:
            A('| %s（本次未采集到） | — | — | — | — |' % n)
            continue
        A('| [%s](%s)%s | %s | `%s` | %s | %s |' % (
            it['full_name'], it['url'], ' 🗄️' if it.get('archived') else '',
            it['stars'], it.get('lang') or '—', it.get('license') or '—',
            (it.get('pushed_at') or '—')[:10]))
    A('')
    A('<details><summary>展开每个仓库的说明与命中查询</summary>\n')
    for n, note in items:
        it = idx.get(n)
        if it:
            A(render_item(it, note))
    A('\n</details>\n')

# ---------- 全量附录 ----------
A('---\n')
A('## 二、全量附录：%d 个去重仓库\n' % len(idx))
A('> 按 ★ 降序。含被判定为噪声的条目（多为宽查询误命中），保留以保证数据集完整可核。\n')
A('| # | 仓库 | ★ | 语言 | 许可证 | 创建 | 最近推送 | 说明 |')
A('|---:|---|---:|---|---|---|---|---|')
allr = sorted(idx.values(), key=lambda x: -x['stars'])
for i, it in enumerate(allr, 1):
    mark = ' ⭐' if it['full_name'] in curated_names else ''
    desc = (it.get('desc') or '—').replace('\n', ' ').strip()
    if len(desc) > 58:
        desc = desc[:58] + '…'
    desc = desc.replace('|', '\\|')
    A('| %d | [%s](%s)%s | %s | `%s` | %s | %s | %s | %s |' % (
        i, it['full_name'], it['url'], mark, it['stars'],
        it.get('lang') or '—', it.get('license') or '—',
        (it.get('created_at') or '—')[:10], (it.get('pushed_at') or '—')[:10], desc))
A('')
A('> ⭐ = 已列入第一部分精选；🗄️ = 仓库已归档（archived）。\n')

# ---------- 查询式附录 ----------
A('---\n')
A('## 三、查询式与命中数（可复现）\n')
A('### 第一轮（宽查询，噪声较多）\n')
A('| 分组 | 查询式 | 命中总数 | 取回 |')
A('|---|---|---:|---:|')
for g, v in gh1['results'].items():
    A('| %s | `%s` | %s | %d |' % (g, v.get('query', ''), v.get('total_count', '—'),
                                   len(v.get('items', []))))
A('\n### 第二轮（收紧查询）\n')
A('| 分组 | 查询式 | 命中总数 | 取回 |')
A('|---|---|---:|---:|')
for g, v in gh2['results'].items():
    tc = v.get('total', v.get('error', '—'))
    A('| %s | `%s` | %s | %d |' % (g, v.get('query', ''), tc, len(v.get('items', []))))
A('')
A('> 第二轮 `chinese-astrology` 一条返回 HTTP 422（查询式语法不被接受），已记为失败，未重试。\n')

# ---------- 语言/许可证统计 ----------
from collections import Counter
lc = Counter(it.get('lang') or '未标注' for it in allr)
lic = Counter(it.get('license') or '未标注' for it in allr)
A('---\n')
A('## 四、分布统计\n')
A('### 编程语言（前 12）\n')
A('| 语言 | 仓库数 |')
A('|---|---:|')
for k, v in lc.most_common(12):
    A('| `%s` | %d |' % (k, v))
A('\n### 许可证（前 10）\n')
A('| 许可证 | 仓库数 |')
A('|---|---:|')
for k, v in lic.most_common(10):
    A('| %s | %d |' % (k, v))
A('')
A('---\n')
A('## 五、局限\n')
A('1. 未认证 API 限额 10 次/分钟，两轮仅 19 次查询，'
  '每组最多取回 10–12 条 —— **不是完整全集**，是「按星标排序的头部样本」。')
A('2. 宽查询（含 `OR`、泛化关键词）会被 GitHub 模糊匹配放大，命中大量无关仓库；'
  '第二部分保留了这些噪声以保证可核，实际使用时请以第一部分精选为准。')
A('3. ★ / 推送时间 / 许可证均为 2026-10-20 采集快照。')
A('4. 许可证字段来自 GitHub 自动识别，空值不代表「无许可证」，需查仓库内 LICENSE 文件确认。')
A('5. 本报告不构成任何使用建议；引入第三方代码前请自行核对许可证兼容性'
  '（尤其注意 GPL 类，见《高性价比人生指南》第 11 节第 14 条）。')
A('')

out = os.path.join(DESKTOP, 'GitHub相关开源项目数据集.md')
open(out, 'w', encoding='utf-8').write('\n'.join(P))
print('[saved] %s  (%d bytes)' % (out, os.path.getsize(out)))
print('total unique repos: %d ; curated: %d' % (len(idx), len(curated_names)))
missing = [n for v in CURATED.values() for n, _ in v if n not in idx]
print('curated but not captured:', missing or 'none')
