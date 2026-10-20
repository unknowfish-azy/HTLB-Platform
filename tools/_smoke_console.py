import urllib.request, time

for i in range(20):
    try:
        r = urllib.request.urlopen("http://127.0.0.1:5177/", timeout=3)
        body = r.read().decode("utf-8", "replace")
        print("HTTP", r.status, "len", len(body))
        print(body[:400])
        break
    except Exception as e:
        print("wait", i, repr(e)[:120])
        time.sleep(1.5)
else:
    print("NOT UP")

try:
    c = urllib.request.urlopen("http://127.0.0.1:5177/src/main.tsx", timeout=5)
    print("main.tsx HTTP", c.status, "len", len(c.read()))
except Exception as e:
    print("main.tsx ERR", repr(e)[:200])
