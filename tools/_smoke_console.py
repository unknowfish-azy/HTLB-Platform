import urllib.request, sys
url = "http://localhost:5177/"
try:
    with urllib.request.urlopen(url, timeout=5) as r:
        body = r.read().decode("utf-8", "replace")
        print("HTTP", r.status)
        print("has #root div:", 'id="root"' in body)
        print("has main.tsx script:", 'src/main.tsx' in body or '/src/main.tsx' in body)
except Exception as e:
    print("SMOKE FAILED:", e)
    sys.exit(1)
sys.exit(0)
