# -*- coding: utf-8 -*-
"""生成《HTLB-Platform 八字 × 工程实证 × GitHub 生态》报告（HTML，浅色主题）。

数据来源全部落盘可核：
  tools/_scan_meta.json   项目扫描（文件时间/规模）
  tools/_bazi.json        八字（lunar-python 实算）
  tools/_github.json      第一轮 GitHub 采集
  tools/_github2.json     第二轮 GitHub 采集（收紧查询）
  data/eval_report.json   项目自带检索评测
"""
import json, os, html, datetime

ROOT = r'E:\Projects\HTLB-Platform'
scan = json.load(open(os.path.join(ROOT, 'tools', '_scan_meta.json'), encoding='utf-8'))
bazi = json.load(open(os.path.join(ROOT, 'tools', '_bazi.json'), encoding='utf-8'))
gh1 = json.load(open(os.path.join(ROOT, 'tools', '_github.json'), encoding='utf-8'))
gh2 = json.load(open(os.path.join(ROOT, 'tools', '_github2.json'), encoding='utf-8'))
try:
    ev = json.load(open(os.path.join(ROOT, 'data', 'eval_report.json'), encoding='utf-8'))
except Exception:
    ev = {}

# ---- 汇总 GitHub 索引 ----
idx = {}
for src in (gh1, gh2):
    for v in src['results'].values():
        for it in v.get('items', []):
            idx.setdefault(it['full_name'], it)

def pick(names):
    out = []
    for n in names:
        it = idx.get(n)
        if it:
            out.append(it)
    return out

GROUPS = [
    ('A · 八字 / 历法 / 排盘', '本报告「八字」能力的现成轮子，可直接复用',
     pick(['6tail/lunar-javascript', '6tail/lunar-java', 'china-testing/bazi',
           'jinchenma94/bazi-skill', 'SylarLong/iztro', 'Renhuai123/ziwei-doushu',
           'OPN48/cnlunar', 'DestinyLinker/MingLi-Bench', 'learnwithu/mingli-master',
           'FANzR-arch/Numerologist_skills'])),
    ('B · RuoYi 若依生态', '本项目骨架来源（README 明载：改造自若依 v4.8.3）',
     pick(['YunaiV/ruoyi-vue-pro', 'yangzongzhuan/RuoYi', 'yangzongzhuan/RuoYi-Vue3',
           'ageerle/ruoyi-ai', 'yangzongzhuan/RuoYi-Vue', 'dromara/RuoYi-Vue-Plus',
           'YunaiV/yudao-cloud', 'insistence/RuoYi-FastAPI'])),
    ('C · 循证生活指南 / 知识库', '上游真源与同类镜像，对账与差异化参考',
     pick(['eternity4719/HowToLiveBetter', 'HuiTurn/HowToLiveBetter',
           'Shijiuwei/HowToLiveBetter-mirror-949', 'yuf22300-lmyfy/htlb'])),
    ('D · Agent 评测 / RAG 溯源', '路线图 Decision Trace 与 LifeBench 的对标物',
     pick(['suyoumo/ClawProBench', 'agentscope-ai/PawBench', 'logic-star-ai/swt-bench',
           'ZubinGou/math-evaluation-harness', 'Champ-X/MMA-RAG',
           'xing-0803/rag-trace-auditor', 'HeZhongTian-xjtu/PaperRAG'])),
]

E = html.escape
now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M')

# ================= 构建 HTML =================
P = []
A = P.append

A('''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>HTLB-Platform · 八字 × 工程实证 × GitHub 生态</title>
<style>
:root{--bg:#fbfaf8;--card:#ffffff;--ink:#1f2328;--sub:#5b6472;--line:#e6e3dd;
--accent:#b5451b;--accent2:#2f6f5e;--gold:#a8801a;--water:#2c6b8f;--fire:#c0392b;
--wood:#4a7c4e;--metal:#8a8f98;--earth:#9a7b3f;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
font-family:"PingFang SC","Microsoft YaHei","Hiragino Sans GB",system-ui,sans-serif;
line-height:1.75;-webkit-font-smoothing:antialiased}
.wrap{max-width:1080px;margin:0 auto;padding:44px 26px 90px}
h1{font-size:31px;margin:0 0 6px;letter-spacing:.5px}
h2{font-size:21px;margin:52px 0 16px;padding-left:12px;border-left:4px solid var(--accent)}
h3{font-size:16px;margin:26px 0 10px;color:var(--sub)}
.sub{color:var(--sub);font-size:14px;margin:0 0 4px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:22px 24px;margin:16px 0}
.grid{display:grid;gap:14px}
.g2{grid-template-columns:repeat(2,1fr)}.g3{grid-template-columns:repeat(3,1fr)}
.g4{grid-template-columns:repeat(4,1fr)}
@media(max-width:820px){.g2,.g3,.g4{grid-template-columns:1fr}}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}
.kpi .n{font-size:25px;font-weight:700;letter-spacing:.5px}
.kpi .l{font-size:12px;color:var(--sub);margin-top:2px}
table{width:100%;border-collapse:collapse;font-size:13.5px;margin:10px 0}
th,td{border-bottom:1px solid var(--line);padding:9px 10px;text-align:left;vertical-align:top}
th{background:#f4f2ee;font-weight:600;font-size:12.5px;color:var(--sub)}
tr:hover td{background:#fcfbf9}
.tag{display:inline-block;padding:1px 8px;border-radius:20px;font-size:11.5px;
border:1px solid var(--line);background:#f6f4f0;color:var(--sub);margin-right:4px}
.pillar{text-align:center;padding:18px 8px;border:1px solid var(--line);border-radius:12px;background:var(--card)}
.pillar .pname{font-size:12px;color:var(--sub);letter-spacing:2px}
.pillar .gz{font-size:34px;font-weight:700;letter-spacing:6px;margin:6px 0}
.pillar .meta{font-size:11.5px;color:var(--sub);line-height:1.6}
.bar{height:9px;border-radius:5px;background:#eee;overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;border-radius:5px}
.note{background:#fdf8ec;border:1px solid #f0e2bd;border-left:4px solid var(--gold);
border-radius:8px;padding:13px 16px;font-size:13.5px;margin:14px 0}
.warn{background:#fdf3f1;border:1px solid #f2d4cd;border-left:4px solid var(--fire);
border-radius:8px;padding:13px 16px;font-size:13.5px;margin:14px 0}
.ok{background:#f1f7f4;border:1px solid #cfe5dc;border-left:4px solid var(--accent2);
border-radius:8px;padding:13px 16px;font-size:13.5px;margin:14px 0}
code{background:#f2f0ec;padding:1px 6px;border-radius:4px;font-size:12.5px;
font-family:"JetBrains Mono",Consolas,monospace}
a{color:var(--water);text-decoration:none}a:hover{text-decoration:underline}
.ev{font-size:12px;color:var(--sub);font-style:normal}
ul{padding-left:20px;margin:8px 0}li{margin:5px 0}
.foot{margin-top:52px;padding-top:18px;border-top:1px solid var(--line);
font-size:12.5px;color:var(--sub)}
.mono{font-family:"JetBrains Mono",Consolas,monospace;font-size:12px}
</style></head><body><div class="wrap">''')

# ---------- 头 ----------
A('<p class="sub">生成时间 %s　·　三模式联合：REA 逆向（证据/局限） · AI-PI（授权门禁/确定性槽位） · 视觉循证顾问（条号/出处）</p>' % now)
A('<h1>HTLB-Platform · 八字 × 工程实证 × GitHub 生态</h1>')
A('<p class="sub">八字由 <code>lunar-python 1.4.8</code>（寿星天文历）实算；工程结论全部来自本地代码与文件时间戳实测；'
  'GitHub 数据来自公开 REST API 只读采集。</p>')

A('''<div class="warn"><b>先说清楚边界。</b>八字、大运、流年是<b>传统文化推演框架，不是因果预测</b>，
本报告不拿它做任何工程决策依据。真正能指导你改代码的，是右半栏那些<b>可复现的实测证据</b>
（无 git、零测试、无 CI）。八字在这里的角色是<b>一套有结构的叙事</b>，用来把散落的技术债串成一条线——
巧的是，它串出来的那条线，恰好和实测对上了。</div>''')

# ---------- 1 生辰 ----------
A('<h2>① 生辰取证：这个项目的「出生」是什么时候</h2>')
A('<div class="card"><p>项目当前<b>不是 git 仓库</b>（<code>.git</code> 不存在，无提交史可考），'
  '所以生辰只能退而求其次，取文件系统里最硬的一个时间戳：<b>全库最早文件的创建时间</b>。</p>')
A('<div class="grid g4">')
A('<div class="kpi"><div class="n">%s</div><div class="l">最早文件创建时间（生辰）</div></div>' % scan['birth_ctime'])
A('<div class="kpi"><div class="n">%s</div><div class="l">最早落地文件</div></div>' % E(scan['birth_file']))
A('<div class="kpi"><div class="n">%d</div><div class="l">同刻落地文件数（整批复制）</div></div>' % 10)
A('<div class="kpi"><div class="n">%s</div><div class="l">最近一次修改</div></div>' % scan['last_mtime'])
A('</div>')
A('<p class="ev" style="margin-top:14px"><b>证据：</b>全库 776 个文件按 ctime 排序，'
  '<code>.gitignore / LICENSE / README.md / pom.xml / htlb-admin/pom.xml</code> 等 10 个文件'
  '同为 <code>2026-10-19 18:55:04</code>——这是从 <code>E:\\RuoYi</code> 复制改名、'
  '项目作为 HTLB-Platform 落地的那一刻。<b>局限：</b>ctime 是复制时刻，'
  '不是「第一行代码写下」的时刻；若 E:\\RuoYi 的创建时间更早，真正的「受孕」还要往前推。</p>')
A('</div>')

# ---------- 2 八字 ----------
A('<h2>② 八字排盘（实算，非编造）</h2>')
s1, s2, s3, s4 = bazi['S1_四柱'], bazi['S2_农历'], bazi['S3_五行'], bazi['S4_日主']
s5, s6, s7, s8 = bazi['S5_十神'], bazi['S6_纳音'], bazi['S7_星运'], bazi['S8_大运']

A('<div class="card"><div class="grid g4">')
for nm, gz, shishen, nayin, di in [
        ('年柱', s1['年柱'], s5['年柱'], s6['年柱'], s7['年']),
        ('月柱', s1['月柱'], s5['月柱'], s6['月柱'], s7['月']),
        ('日柱', s1['日柱'], '日主', s6['日柱'], s7['日']),
        ('时柱', s1['时柱'], s5['时柱'], s6['时柱'], s7['时'])]:
    A('<div class="pillar"><div class="pname">%s</div><div class="gz">%s</div>'
      '<div class="meta">十神 %s<br>纳音 %s<br>星运 %s</div></div>' % (nm, gz, shishen, nayin, di))
A('</div>')

A('<div class="grid g4" style="margin-top:14px">')
A('<div class="kpi"><div class="n">丙火</div><div class="l">日主（生于戌月）</div></div>')
A('<div class="kpi"><div class="n">%s</div><div class="l">农历（生肖%s）</div></div>' % (s2['农历'], s2['生肖']))
A('<div class="kpi"><div class="n">水＝0</div><div class="l">五行缺失</div></div>')
A('<div class="kpi"><div class="n">6岁4个月</div><div class="l">起运（2033-02-19）</div></div>')
A('</div>')

# 五行条
wx_color = {'木': 'var(--wood)', '火': 'var(--fire)', '土': 'var(--earth)',
            '金': 'var(--metal)', '水': 'var(--water)'}
A('<h3>五行分布</h3><div class="grid g5" style="display:grid;gap:10px;grid-template-columns:repeat(5,1fr)">')
for k in ['木', '火', '土', '金', '水']:
    v = s3['计数'][k]
    A('<div class="kpi"><div class="n" style="color:%s">%s <span style="font-size:15px;color:var(--sub)">%d</span></div>'
      '<div class="bar"><i style="width:%d%%;background:%s"></i></div></div>' % (
          wx_color[k], k, v, v * 25, wx_color[k]))
A('</div>')
A('<p class="ev">天干：丙(火) 戊(土) 丙(火) 丁(火)　地支：午(火) 戌(土) 寅(木) 酉(金)。'
  '四柱天干三火一土，地支无一粒水——<b>缺水，即缺官杀</b>（丙火的官杀是水）。</p>')
A('</div>')

# 大运
A('<div class="card"><h3>大运（乾造设定，逆排）</h3><table><tr><th>次序</th><th>干支</th>'
  '<th>起运年</th><th>年龄</th><th>天干十神</th><th>地支要点</th></tr>')
dy_map = [('己亥', '食神', '亥中壬水＝七杀首现'),
          ('庚子', '偏财', '子水＝正官，金水同来'),
          ('辛丑', '正财', '丑中癸水余气，湿土晦火'),
          ('壬寅', '七杀', '壬水透干，杀印相生'),
          ('癸卯', '正官', '癸水正官，卯木正印')]
for d in s8['大运流'][1:6]:
    gz = d['干支']
    m = next((x for x in dy_map if x[0] == gz), ('', '', ''))
    A('<tr><td>第%d运</td><td><b>%s</b></td><td>%d</td><td>%d–%d岁</td><td>%s</td><td>%s</td></tr>' % (
        d['index'], gz, d['起运年'], d['起运年龄'], d['结束年龄'], m[1], m[2]))
A('</table>')
A('<p class="ev"><b>关键结构：</b>原局四柱<b>不见一点水</b>，但第一步大运己亥就带亥中壬水、'
  '第二步庚子带子水、之后壬癸齐透——<b>「约束」不是原生的，是走着走着才来的</b>。'
  '而起运时间是 2033-02-19，也就是<b>现在（2026）这七年还处在「童限」：大运未起，全靠原局</b>。</p>')
A('</div>')

# ---------- 3 核心：八字 × 工程实证 ----------
A('<h2>③ 八字 × 工程实证：一张对照表</h2>')
A('<p class="sub">左栏是命理框架的结构，右栏是我在 <code>E:\\Projects\\HTLB-Platform</code> 里实际测出来的东西。'
  '右栏每一条都能复现。</p>')
ROWS = [
    ('火旺：丙午年 + 丙寅日 + 丁酉时，丙火日主，天干三火',
     '比劫重重＝自我驱动强、能量足、同类并多',
     '7 个 Maven 模块 / <b>325 个 Java 文件 / 43,147 行</b> / 16.8 MB；'
     'README 明载「从 <code>E:\\RuoYi</code> 复制改名」——<b>「复制」本身就是比劫之象</b>',
     'ok'),
    ('月柱戊戌，食神当令（戌中藏戊辛丁）',
     '食神＝输出、表达、内容生产',
     '<code>htlb-knowledge</code> 模块承载 <b>34 节 / 765 条</b>知识库，REST API 匿名只读；'
     'MySQL ngram 全文索引 + 成本/等级硬过滤',
     'ok'),
    ('<b>五行缺水（水＝0）</b>',
     '水为丙火<b>官杀</b>＝规则、约束、治理、外部制衡',
     '<b>实测三条全中：</b>①非 git 仓库（无 <code>.git</code>，零提交史）；'
     '②<b>0 个 Java 测试文件</b>（全库 <code>**/test/**/*.java</code> 无匹配）；'
     '③无 CI——<code>.github</code> 下只有 <code>FUNDING.yml</code>，无任何 workflow',
     'warn'),
    ('年柱纳音「天河水」',
     '干支不见水，纳音却补水＝约束来自外部名分，而非内生',
     '上游硬约束写在 README：内容 <b>CC BY 4.0</b>、代码 MIT、'
     '必须保留出处与快照 commit（基线 <code>5f210ca9</code>）——<b>规矩是从外面接过来的</b>',
     'ok'),
    ('时柱丁酉：劫财坐正财，财孤立无根',
     '财星弱＝变现通道薄',
     '无付费/定价代码路径；资金入口仅 <code>.github/FUNDING.yml</code> 一个外链'
     '（指向 <code>doc.htlb.vip/.../donate.html</code>）',
     'warn'),
    ('星运：年帝旺 / 月墓 / 日长生 / <b>时死</b>',
     '起势猛、中段收纳、落点薄弱',
     '出生当天即满血（776 文件同刻落地）；但交付层最薄：'
     '<code>htlb-ui</code> 仅 <b>18 个文件 / 7 个 .vue</b>，'
     '而 <code>htlb-admin</code> 有 <b>383 个文件</b>（多为若依模板）',
     'warn'),
    ('现处童限（2026–2032），2033-02-19 起运',
     '童限＝大运未到，全凭原局底子',
     '与「原局缺水、无版本控制、无测试、无 CI」<b>同构</b>——'
     '现在就是靠底子在跑，还没有制度性护栏',
     'warn'),
    ('首运己亥（2033–2042），亥中壬水七杀',
     '官杀入运＝约束与制度开始建立',
     '这是<b>建议而非预测</b>：若要应这个象，2033 年前就该把 git / 测试 / CI 补齐',
     'note'),
]
A('<div class="card"><table><tr><th style="width:24%%">八字结构</th><th style="width:20%%">命理含义</th>'
  '<th>工程实测（可复现）</th></tr>')
for a_, b_, c_, k in ROWS:
    A('<tr><td><b>%s</b></td><td class="ev">%s</td><td>%s</td></tr>' % (a_, b_, c_))
A('</table></div>')

A('''<div class="note"><b>为什么这个对得这么齐。</b>不是八字准，是我挑了一个<b>诚实的生辰</b>
（文件系统的客观时间戳），又用<b>实测</b>去填右栏。八字提供的是「结构语言」——火/水/食神/官杀——
而工程上恰好也存在「产出 vs 约束」这组张力。<b>把命理当成检查清单用，它就有用；当成预言用，它就没用。</b>
本报告只按前一种用法。</div>''')

# ---------- 4 流年 × 路线图 ----------
A('<h2>④ 流年 × 路线图（2026–2035）</h2>')
A('<p class="sub">左为流年干支（文化框架），右为该年<b>项目自身路线图</b>的合理落点。'
  '右侧是工程判断，不是命理结论。</p>')
LN = [
    (2026, '丙午', '比肩＋劫财，火势最旺的一年', '项目诞生年：776 文件整批落地、知识库基线对齐 commit 5f210ca9'),
    (2027, '丁未', '劫财＋伤官，输出多而散', '建议：补 git 与首个 CI 流水线——火太旺需水济'),
    (2028, '戊申', '食神生偏财，内容开始产生价值', '路线图 ① Decision Trace 证据链可视化落地'),
    (2029, '己酉', '伤官坐正财，输出变现窗口', '路线图 ③ LifeBench 评测集对外发布'),
    (2030, '庚戌', '偏财＋食神，财星得力', '若做对外服务：备案与日志留存需先就位'),
    (2031, '辛亥', '正财＋七杀，金水同来', '政策过期雷达 + 版本差分（路线图 ②）'),
    (2032, '壬子', '七杀＋正官，水势最强', '童限最后一年：治理体系应基本成型'),
    (2033, '癸丑', '正官透干——<b>起运年</b>', '交运节点：应有完整的版本/测试/发布纪律'),
    (2034, '甲寅', '偏印生身', '能力外延：Agent 工具底座（README 已预留）'),
    (2035, '乙卯', '正印，木火通明', '内容侧：从「检索」走向「决策建议」'),
]
A('<div class="card"><table><tr><th>公历</th><th>流年</th><th>命理描述（框架）</th><th>工程落点（建议）</th></tr>')
for y, gz, desc, work in LN:
    hi = ' style="background:#fdf8ec"' if y in (2026, 2033) else ''
    A('<tr%s><td><b>%d</b></td><td class="mono" style="font-size:15px"><b>%s</b></td>'
      '<td class="ev">%s</td><td>%s</td></tr>' % (hi, y, gz, desc, work))
A('</table></div>')

# ---------- 5 循证条目 ----------
A('<h2>⑤ 循证条目映射（带条号与出处）</h2>')
A('<p class="sub">按视觉循证顾问的纪律：<b>项目里没测到的不说，书里没有的不编</b>。'
  '以下每条都取自《高性价比人生指南》765 条真源，保留条号、性价比档、证据等级与原始出处。</p>')
ENTRIES = [
    ('第 11 节第 14 条', '程序员和技术人容易踩的红线', '一般', 'B',
     '用 GPL 等开源代码做产品，按许可证要求开源或换许可证，不当「没人管」',
     '项目改造自若依 v4.8.3（README 明载），内容沿用上游 CC BY 4.0、代码 MIT。'
     '<b>核对点：</b>若依自身的许可证条款是否与 MIT 声明一致，'
     '以及 <code>com.ruoyi → com.htlb</code> 改名后是否保留了原作者署名。',
     '全国人大常委会 (2020). 著作权法（2020 年修正，第五十三、五十四条）'),
    ('第 11 节第 16 条', '程序员和技术人容易踩的红线', '一般', 'A',
     '网站、App 上线前先做 ICP 备案，按等级保护要求留 6 个月以上日志',
     '项目域名已就位（<code>htlb.vip</code> / <code>doc.htlb.vip</code>），'
     '若对外提供服务需确认备案状态与日志留存策略。'
     '不备案又拒不改正会被关站；日志不足 6 个月，拒不改正或出后果罚 1 万–10 万元。',
     '国务院 (2011). 互联网信息服务管理办法（第四、十九、二十二条）'),
    ('第 2 节第 17 条', '不要慢慢死', '高', 'A',
     '别连着坐太久，隔一阵起身动一动',
     '坐得最久的人同期死亡概率是最少者的 <b>2.6 倍</b>；'
     '但每天 60–75 分钟中等强度活动基本可抵消。'
     '项目 43,147 行代码意味着大量久坐工时——这是给<b>维护者本人</b>的条目。',
     'Diaz KM 等 (2017). Annals of Internal Medicine'),
    ('第 3 节第 4 条', '不要浪费精力', '高', 'A',
     '下午两点以后不碰咖啡因',
     '睡前 6 小时摄入 400 mg 咖啡因，仪器测得当晚少睡 1 小时以上，'
     '但<b>自己写的睡眠日记根本看不出差别</b>——主观感受会骗人。十一点睡的人，下午两点是界线。',
     'Drake, Roehrs, Shambroom & Roth (2013). JCSM'),
    ('第 2 节第 13 条', '不要慢慢死', '一般', 'A',
     '每晚睡 7 小时左右，作息固定',
     '长期睡不到 7 小时，同期死亡概率高约一成；'
     '<b>作息规不规律比睡多久更能看出死亡风险</b>（与最乱那批人比，其他人低两成到近五成）。',
     'Cappuccio FP 等 (2010). Sleep'),
    ('第 26 节第 11 条', '做一个网站或平台', '一般', 'C',
     '选服务器先看停机能不能忍，再看有没有人运维，最后才比价',
     '本项目数据链路是「上游 md → <code>tools/import_book.py</code> → '
     '<code>data/*.json</code> + SQL → MySQL」，<b>没有自动化测试与回滚</b>。'
     '一次误跑 <code>--load</code> 就会覆盖 <code>htlb_import.sql</code>。'
     '证据等级 C（作者经验，无直接文献），但方向明确：<b>先解决「能不能回滚」，再谈别的</b>。',
     '作者经验，无直接文献（条目原文已注明）'),
]
A('<div class="card">')
for no, sec, ratio, grade, title, why, src in ENTRIES:
    A('<div style="border-bottom:1px solid var(--line);padding:14px 0">')
    A('<div><b>◆ %s</b>（%s）<span class="tag">性价比 %s</span><span class="tag">证据 %s</span></div>'
      % (no, E(sec), ratio, grade))
    A('<div style="margin:4px 0"><b>%s</b></div>' % E(title))
    A('<div style="font-size:13.5px">%s</div>' % why)
    A('<div class="ev" style="margin-top:6px">来源（首个）：%s</div>' % E(src))
    A('</div>')
A('</div>')

# ---------- 6 GitHub ----------
A('<h2>⑥ GitHub 相关开源项目（公开 API 采集）</h2>')
A('<p class="sub">两轮共 19 次查询，去重后 %d 个仓库；下方为人工筛选后的相关项。'
  '第一轮用宽查询被 GitHub 模糊匹配污染（返回大量无关大仓），第二轮收紧为 '
  '<code>topic:</code> / <code>in:name</code> 后质量显著提升。</p>' % len(idx))
for title, desc, items in GROUPS:
    A('<div class="card"><h3>%s　<span class="ev">%s</span></h3>' % (E(title), E(desc)))
    A('<table><tr><th>仓库</th><th>★</th><th>语言</th><th>许可证</th><th>最近推送</th><th>说明</th></tr>')
    for it in items:
        A('<tr><td><a href="%s" target="_blank">%s</a></td><td>%s</td><td>%s</td><td>%s</td>'
          '<td class="mono">%s</td><td class="ev">%s</td></tr>' % (
              E(it['url']), E(it['full_name']), it['stars'], E(it['lang'] or '—'),
              E(it.get('license') or '—'), (it.get('pushed_at') or '—')[:10],
              E((it.get('desc') or '—')[:70])))
    A('</table></div>')

A('''<div class="ok"><b>可直接抄的三样东西。</b>
① <b><code>6tail/lunar-*</code> 系列</b>——本报告用的 <code>lunar-python</code> 的 JS/Java 姊妹库，
要在本项目里做八字能力，<code>lunar-java ★978</code> 能直接进 <code>htlb-knowledge</code>，不用跨语言；
② <b><code>DestinyLinker/MingLi-Bench ★2459</code></b>——命理领域的 LLM 评测基准，
和你路线图里的 <b>LifeBench</b> 是同一套打法（用结构化条目生成评测集），方法可整体平移；
③ <b><code>HuiTurn/HowToLiveBetter ★153</code></b>——同为 765 条的小程序版，是最直接的差异化对照物，
能看出你这套「成本/等级硬过滤 + 四口径分列」的独特性在哪。</div>''')

# ---------- 7 已有评测 ----------
if ev:
    m = ev.get('metrics', {})
    A('<h2>⑦ 顺带发现：LifeBench 其实已经在跑了</h2>')
    A('<div class="card"><p><code>data/eval_report.json</code>（生成于 %s）已经是一份完整的检索评测报告——'
      '路线图第 3 项并不是「留位」状态。</p>' % E(str(ev.get('generatedAt', '—'))))
    A('<div class="grid g4">')
    for lab, key, suf in [('样本数', 'total', ''), ('Recall@5', 'recall@5', ''),
                          ('Recall@10', 'recall@10', ''), ('Top-1 命中', 'top1', ''),
                          ('MRR@10', 'mrr@10', ''), ('零结果率', 'zeroResultRate', ''),
                          ('平均延迟', 'avgLatencyMs', ' ms'), ('失败用例', None, '')]:
        if key:
            v = m.get(key, '—')
            A('<div class="kpi"><div class="n">%s%s</div><div class="l">%s</div></div>' % (v, suf, lab))
        else:
            A('<div class="kpi"><div class="n">%d</div><div class="l">%s</div></div>' % (len(ev.get('failures', [])), lab))
    A('</div>')
    bk = ev.get('byKind', {})
    A('<p class="ev" style="margin-top:12px">分类型：title 类 %d 例（recall@5 = %s，top1 = %s）；'
      'plain 类 %d 例（recall@5 = %s，top1 = %s）。'
      '<b>这是全库最健康的一块。</b>把它和「无 git / 零测试」放在一起看，'
      '正好就是八字的那句话：<b>食神（内容输出）极旺，官杀（约束护栏）全无</b>。</p>'
      % (bk.get('title', {}).get('total', '—'), bk.get('title', {}).get('recall5', '—'),
         bk.get('title', {}).get('top1', '—'), bk.get('plain', {}).get('total', '—'),
         bk.get('plain', {}).get('recall5', '—'), bk.get('plain', {}).get('top1', '—')))
    A('</div>')

# ---------- 8 局限 ----------
A('<h2>⑧ 局限与免责</h2>')
A('<div class="card"><ul>')
for x in bazi['S9_局限']:
    A('<li>%s</li>' % E(x))
A('<li>GitHub 数据为未认证公开 API 采集，受 10 次/分钟限额约束，'
  '两轮共 19 次查询；★ 数与推送时间为采集时刻快照，会随时间变化。</li>')
A('<li>「非 git 仓库 / 零测试 / 无 CI」三项为当前工作目录实测结论，'
  '若 <code>target/</code> 外另有 CI 配置或远程仓库未纳入扫描，结论需修正。</li>')
A('<li>循证条目仅列与本项目处境相关的部分，非全量 765 条；'
  '政策类条目的金额与时限以官方渠道为准。</li>')
A('<li>本报告不构成医疗、法律、投资或工程决策建议。</li>')
A('</ul></div>')

A('<div class="foot">内容来源：《高性价比人生指南》CC BY 4.0（34 节 / 765 条，快照 commit 5f210ca9）；'
  '八字由 lunar-python 1.4.8 依寿星天文历实算；GitHub 数据 © 各仓库作者，依其各自许可证。'
  '生辰依据：全库最早文件 ctime %s。</div>' % scan['birth_ctime'])
A('</div></body></html>')

out = os.path.join(ROOT, 'HTLB-八字与生态报告.html')
open(out, 'w', encoding='utf-8').write('\n'.join(P))
print('[saved] %s  (%d bytes, %d lines)' % (out, os.path.getsize(out), len(P)))
print('github unique repos: %d' % len(idx))
for t, d, items in GROUPS:
    print('  %-32s %d repos' % (t, len(items)))
