import json, urllib.request, urllib.error

def get(url, timeout=5):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "probe"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]
    except Exception as e:
        return 0, str(e)

for u in [
    "http://127.0.0.1:8088/api/htlb/stats",
    "http://127.0.0.1:5177/",
    "http://127.0.0.1:5176/",
]:
    code, body = get(u)
    print("=== %s -> %s" % (u, code))
    print(body[:400])
    print()
