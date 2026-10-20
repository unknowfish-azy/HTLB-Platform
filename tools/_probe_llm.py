import socket, os, subprocess, json
out = open(r"E:\Projects\HTLB-Platform\tools\_probe_llm.log", "w", encoding="utf-8")
def w(s=""):
    print(s); out.write(s + "\n")

def probe(port):
    s = socket.socket(); s.settimeout(0.4)
    try:
        s.connect(("127.0.0.1", port)); return True
    except Exception:
        return False
    finally:
        s.close()

for p in [11434, 1234, 8080, 8000, 5000, 5176, 8088, 5173]:
    w("127.0.0.1:%d open=%s" % (p, probe(p)))

w()
cands = [
    r"E:\Tools\ollama\ollama.exe",
    r"E:\SmartOpsAgent4.2\.runtime\mini\runtime\ollama.exe",
    r"E:\ollama\ollama.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\ollama.exe"),
    r"C:\Users\33908\AppData\Local\Programs\Ollama\ollama.exe",
]
for c in cands:
    w("exists=%s  %s" % (os.path.exists(c), c))

models_dirs = [
    r"C:\Users\33908\.ollama\models",
    r"E:\SmartOpsAgent4.2\.runtime\mini\models",
]
for d in models_dirs:
    w("models dir exists=%s  %s" % (os.path.isdir(d), d))
    if os.path.isdir(d):
        n = 0
        for root, dirs, files in os.walk(d):
            n += len(files)
        w("   files=%d" % n)

try:
    import urllib.request
    r = urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5)
    w()
    w("OLLAMA /api/tags OK")
    w(r.read().decode()[:3000])
except Exception as e:
    w()
    w("ollama probe failed: %r" % (e,))
out.close()
