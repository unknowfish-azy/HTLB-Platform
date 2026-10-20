# -*- coding: utf-8 -*-
"""爬取 GitHub 上与 HTLB-Platform 相关的开源项目。

四个方向（对应项目的四层身份）：
  A. 八字 / 命理 / 历法   —— 本报告的"运势/八字"能力来源，可复用的轮子
  B. RuoYi 若依生态       —— 本项目的骨架来源（v4.8.3 改造）
  C. 循证生活指南 / 知识库 —— 765 条知识库同类项目
  D. Agent / RAG 评测     —— 路线图里的 Decision Trace / LifeBench 方向

只用 GitHub 公开 REST API，只读、限速内、不碰私有数据。
REA 模式纪律：每条结果保留原始证据（stars/forks/pushed_at/url），标注采集时间与局限。
"""
import json, time, urllib.request, urllib.parse, ssl, datetime

UA = {'User-Agent': 'HTLB-Platform-Research/1.0', 'Accept': 'application/vnd.github+json'}
ssl_ctx = ssl.create_default_context()

QUERIES = [
    ('A 八字命理', 'bazi OR "八字" OR "紫微斗数" in:name,description,readme'),
    ('A 历法库', 'lunar OR "chinese calendar" OR 农历 in:name,description'),
    ('A 排盘实现', '八字排盘 OR 命理 OR fortunetelling in:name,description'),
    ('B 若依', 'RuoYi in:name,description'),
    ('B 若依衍生', '"若依" OR "ruoyi-vue" OR "ruoyi-cloud" in:name,description'),
    ('C 生活指南', 'HowToLiveBetter OR "生活指南" OR "life advice" in:name,description'),
    ('C 知识库', 'knowledge-base evidence-based in:name,description'),
    ('D Agent评测', 'LLM benchmark evaluation harness in:name,description'),
    ('D RAG溯源', 'RAG citation traceability in:name,description'),
]

def gh_get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30, context=ssl_ctx) as r:
        return json.loads(r.read().decode('utf-8')), dict(r.headers)

results = {}
meta = {'collected_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'source': 'GitHub REST API v3 /search/repositories (public, read-only)'}

for label, q in QUERIES:
    url = ('https://api.github.com/search/repositories?q=' + urllib.parse.quote(q)
           + '&sort=stars&order=desc&per_page=12')
    try:
        data, hdr = gh_get(url)
        items = []
        for it in data.get('items', []):
            items.append({
                'full_name': it['full_name'],
                'stars': it['stargazers_count'],
                'forks': it['forks_count'],
                'lang': it.get('language'),
                'license': (it.get('license') or {}).get('spdx_id'),
                'pushed_at': it.get('pushed_at'),
                'created_at': it.get('created_at'),
                'open_issues': it.get('open_issues_count'),
                'desc': (it.get('description') or '')[:160],
                'url': it['html_url'],
                'topics': it.get('topics', [])[:6],
            })
        results[label] = {'query': q, 'total_count': data.get('total_count'), 'items': items}
        print('%-14s total=%-8s got=%d' % (label, data.get('total_count'), len(items)))
    except Exception as e:
        results[label] = {'query': q, 'error': repr(e), 'items': []}
        print('%-14s ERROR %s' % (label, e))
    time.sleep(7)   # 尊重 search API 限速（10 次/分）

meta['ratelimit_note'] = '未认证 search API 限额 10 次/分钟，已串行限速 7s/次'
out = {'meta': meta, 'results': results}
p = r'E:\Projects\HTLB-Platform\tools\_github.json'
with open(p, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print('\n[saved] %s' % p)

# 打印 A 类明细（八字方向，报告要用）
for k in ['A 八字命理', 'A 历法库', 'A 排盘实现']:
    print('\n===== %s =====' % k)
    for it in results.get(k, {}).get('items', [])[:8]:
        print('  %-42s ★%-7d %-10s %s' % (it['full_name'], it['stars'],
                                          it['lang'] or '-', (it['desc'] or '')[:60]))
