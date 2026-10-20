# -*- coding: utf-8 -*-
import json, ssl, urllib.request
UA = "Mozilla/5.0"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE

def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(r, timeout=25, context=CTX) as x:
        return json.loads(x.read().decode("utf-8", "replace"))

for repo in ["dglijin-oss/chinese-metaphysics-skills",
             "dglijin-oss/qimen-dunjia",
             "qfdk/qimen",
             "kentang2017/kinqimen",
             "FANzR-arch/Numerologist_skills",
             "oceanjustinlin/qimen"]:
    try:
        d = get("https://api.github.com/repos/" + repo)
        print(f"{d['full_name']:<48} ★{d['stargazers_count']:<6} forks={d['forks_count']:<5} "
              f"lang={d.get('language')} lic={(d.get('license') or {}).get('spdx_id')}")
        print(f"    建:{d['created_at'][:10]} 推:{d['pushed_at'][:10]} 大小:{d['size']}KB "
              f"topics={d.get('topics')}")
        print(f"    {(d.get('description') or '')[:160]}")
        print(f"    {d['html_url']}")
    except Exception as e:
        print(f"[!] {repo} {repr(e)}")
    print()
