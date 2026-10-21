import json, os, urllib.request

API = "https://api.github.com/repos/TheNaeem/Unreal-Mappings-Archive/git/trees/main?recursive=1"
out = r"E:\Projects\GMTalker\model\mappings\_listing.json"

req = urllib.request.Request(API, headers={"User-Agent": "curl/8", "Accept": "application/vnd.github+json"})
try:
    data = json.load(urllib.request.urlopen(req, timeout=60))
except Exception as ex:
    print("API FAIL:", ex)
    raise SystemExit(1)

tree = data.get("tree", [])
usmaps = [t["path"] for t in tree if t["path"].lower().endswith(".usmap")]
print("total .usmap:", len(usmaps))
json.dump(usmaps, open(out, "w", encoding="utf-8"), indent=1)

# group by UE version token in name
import re, collections
g = collections.Counter()
for p in usmaps:
    m = re.search(r"(UE5[_.]?\d|UE4[_.]?\d)", p, re.I)
    g[m.group(1).upper().replace(".", "") if m else "?"] += 1
for k in sorted(g):
    print(f"  {k:8s} {g[k]}")

print("\n--- sample paths ---")
for p in usmaps[:30]:
    print("  ", p)
