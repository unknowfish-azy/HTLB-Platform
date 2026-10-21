# -*- coding: utf-8 -*-
"""拉取 MartingKing/AAAI（寕玄奇门）完整奇门排盘源码到 E:\\Projects\\AAAI_qimen。"""
import os, json, urllib.request, urllib.parse, base64

REPO = "MartingKing/AAAI"
DEST = r"E:\Projects\AAAI_qimen"
FILES = [
    "app/src/main/java/com/bsyun/aaai/PaipanActivity.java",
    "app/src/main/java/com/bsyun/aaai/PanAdapter.java",
    "app/src/main/java/com/bsyun/aaai/PanEntity.java",
    "app/src/main/java/com/bsyun/aaai/MainActivity.java",
    "app/src/main/java/com/bsyun/aaai/Jieqi.java",
    "app/src/main/java/com/bsyun/aaai/utils/CommmonUtil.java",
    "app/src/main/java/com/bsyun/aaai/utils/DateUtil.java",
    "app/src/main/java/com/bsyun/aaai/utils/XuanxueUtil.java",
    "app/src/main/java/com/bsyun/aaai/utils/SolarTermsUtil.java",
    "app/src/main/java/com/bsyun/aaai/utils/MatrixUtil.java",
    "app/src/main/java/com/bsyun/aaai/ItemDetailActivity.java",
    "app/src/main/assets/aaa.txt",
    "app/src/main/assets/bamen.txt",
    "app/src/main/assets/bashen.txt",
    "app/src/main/assets/jiuxing.txt",
    "README.md",
]

def get_json(u):
    r = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0",
                                           "Accept": "application/vnd.github+json"})
    return json.loads(urllib.request.urlopen(r, timeout=90).read().decode("utf-8"))

ok = fail = 0
for p in FILES:
    local = os.path.join(DEST, p.replace("/", os.sep))
    os.makedirs(os.path.dirname(local), exist_ok=True)
    url = ("https://api.github.com/repos/%s/contents/%s?ref=HEAD" % (REPO, urllib.parse.quote(p)))
    for attempt in range(4):
        try:
            d = get_json(url)
            content = base64.b64decode(d["content"]).decode("utf-8", errors="replace")
            with open(local, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"  ✓ {p}  ({len(content)} chars)")
            ok += 1
            break
        except Exception as e:
            if attempt == 3:
                print(f"  ✗ {p}  {e}")
                fail += 1
            else:
                import time; time.sleep(2)

print(f"\n[DONE] 成功 {ok} / 失败 {fail} -> {DEST}")
