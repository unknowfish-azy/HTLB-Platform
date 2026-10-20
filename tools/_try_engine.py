import json
import os
os.environ.setdefault("HTLB_MINI_TIMEOUT_STATUS", "2")
import mini_agent as M

print("=== tools ===")
for t in M.list_tools():
    print(" ", t["name"], t["kind"], "enabled=%s" % t["enabled"])

print()
print("=== status ===")
e = M.MiniEngine()
print(json.dumps(e.status(), ensure_ascii=False))

print()
print("=== rag_search tool ===")
hits = M.call_tool("rag_search", {"query": "被裁员了怎么办", "module": "A", "top_k": 3})["hits"]
for h in hits:
    print(" ", h["score"], h["title"][:40], "|", (h.get("meta") or {}).get("cite"))

print()
print("=== clean_question ===")
print(repr(M.clean_question("今年适合换工作吗")))

print()
print("=== gather (no birth) ===")
pan, chart, ev = e._gather("被裁员了怎么办", None)
print("pan is None:", pan is None, "citations:", len(ev))
for c in ev[:3]:
    print("   ", c["title"][:40], c.get("source"), c.get("license"))

print()
print("=== gather (with birth) ===")
pan2, chart2, ev2 = e._gather("今年适合换工作吗", {"birth": "1990-05-15 14:30", "gender": "male", "longitude": 116.4})
print("pan head:", (pan2 or "")[:80].replace("\n", " / "))
print("chart:", json.dumps(chart2, ensure_ascii=False))
print("citations:", len(ev2))
for c in ev2:
    print("   [%s] score=%-8s %s | %s | %s" % (c.get("module"), c.get("score"), c["title"][:36], c.get("cite"), c.get("license")))

print()
print("=== compose messages ===")
msgs, kept = e._compose("今年适合换工作吗", [{"role": "user", "content": "你好"}], pan2, ev2)
for m in msgs:
    print("  role=%s len=%d head=%r" % (m["role"], len(m["content"]), m["content"][:50]))
total = sum(len(m["content"]) for m in msgs)
print("  total chars:", total, "<= 6000:", total <= 6000)

print()
print("=== loopback guard ===")
for bad in ["https://ollama.com", "http://192.168.1.2:11434", "http://127.0.0.1:11434/x",
            "http://user:p@127.0.0.1:11434", "http://127.1:11434"]:
    try:
        M.loopback_url(bad)
        print("  FAIL: accepted", bad)
    except M.MiniError as exc:
        print("  ok rejected %-32s -> %s" % (bad, exc.message))
print("  ok accepted ->", M.loopback_url("http://localhost:11434"))
