# -*- coding: utf-8 -*-
"""第二轮：收紧查询条件，专攻八字/命理/历法方向（第一轮被 GitHub 模糊匹配污染）。"""
import json, time, urllib.request, urllib.parse, ssl, datetime

UA = {'User-Agent': 'HTLB-Platform-Research/1.0', 'Accept': 'application/vnd.github+json'}
ctx = ssl.create_default_context()

# 收紧：用 topic: / in:name / 明确短语，避免 OR 泛化
QUERIES = [
    ('八字topic', 'topic:bazi'),
    ('八字name', '八字 in:name'),
    ('bazi-name', 'bazi in:name'),
    ('紫微斗数', '紫微斗数 in:name,description'),
    ('黄历历法', '黄历 in:name,description OR huangli in:name'),
    ('chinese-astrology', 'topic:chinese-astrology OR topic:astrology language:python'),
    ('lunar-python', 'lunar-python in:name,description OR cnlunar in:name,description'),
    ('sxtwl寿星历', 'sxtwl in:name,description'),
    ('命理排盘', '排盘 in:name,description'),
    ('干支五行lib', 'ganzhi OR 干支 in:name,description'),
]


def get(url):
    r = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(r, timeout=30, context=ctx) as resp:
        return json.loads(resp.read().decode('utf-8'))


results = {}
for label, q in QUERIES:
    url = ('https://api.github.com/search/repositories?q=' + urllib.parse.quote(q)
           + '&sort=stars&order=desc&per_page=10')
    try:
        d = get(url)
        items = [{
            'full_name': i['full_name'], 'stars': i['stargazers_count'],
            'forks': i['forks_count'], 'lang': i.get('language'),
            'license': (i.get('license') or {}).get('spdx_id'),
            'pushed_at': i.get('pushed_at'), 'created_at': i.get('created_at'),
            'desc': (i.get('description') or '')[:200], 'url': i['html_url'],
            'topics': i.get('topics', [])[:6], 'archived': i.get('archived'),
        } for i in d.get('items', [])]
        results[label] = {'query': q, 'total': d.get('total_count'), 'items': items}
        print('%-20s total=%-7d got=%d' % (label, d.get('total_count'), len(items)))
    except Exception as e:
        results[label] = {'query': q, 'error': repr(e), 'items': []}
        print('%-20s ERR %s' % (label, e))
    time.sleep(7)

out = {'meta': {
    'collected_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
    'source': 'GitHub REST API /search/repositories (public read-only)',
    'note': '第二轮收紧查询；未认证限额 10 次/分，串行限速 7s'},
    'results': results}
p = r'E:\Projects\HTLB-Platform\tools\_github2.json'
json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

# 汇总去重 top
seen, top = set(), []
for v in results.values():
    for it in v.get('items', []):
        if it['full_name'] in seen:
            continue
        seen.add(it['full_name'])
        top.append(it)
top.sort(key=lambda x: -x['stars'])
print('\n===== 八字/历法方向 去重 TOP20 =====')
for it in top[:20]:
    print('  %-44s *%-6d %-9s %s' % (it['full_name'], it['stars'], it['lang'] or '-',
                                     (it['desc'] or '')[:56]))
print('\n[saved] %s  (unique=%d)' % (p, len(top)))
json.dump(top, open(r'E:\Projects\HTLB-Platform\tools\_github_top.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)
