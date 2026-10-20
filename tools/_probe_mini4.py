import os, zipfile

ZIP = r"E:\SmartOpsAgent4.2\SmartOpsAgent.zip"
OUT = r"E:\tmp\smartops_ref"
os.makedirs(OUT, exist_ok=True)

WANT = [
    "backend/src/main/java/com/smartops/assistant/MiniAssistantEngine.java",
    "backend/src/test/java/com/smartops/assistant/MiniAssistantEngineTest.java",
    "frontend/test/assistant-mini.browser.mjs",
    "docs/superpowers/plans/2026-10-02-smartops-mini.md",
    ".env.example",
]
z = zipfile.ZipFile(ZIP)
for w in WANT:
    try:
        data = z.read(w)
    except KeyError:
        print("MISSING:", w)
        continue
    dst = os.path.join(OUT, os.path.basename(w))
    open(dst, "wb").write(data)
    print("OK:", w, "->", dst, len(data))

# also dump all java under assistant package + any mini controller/service
print()
print("=== java files in assistant pkg ===")
for n in z.namelist():
    if n.startswith("backend/src/main/java") and ("assistant" in n.lower() or "mini" in n.lower()):
        print(" ", n)
print()
print("=== frontend files with 'assistant' or 'mini' (src only) ===")
for n in z.namelist():
    if n.startswith("frontend/src") and ("assistant" in n.lower() or "mini" in n.lower()):
        print(" ", n)
print()
print("=== docs plans ===")
for n in z.namelist():
    if n.startswith("docs/") and n.endswith(".md") and ("mini" in n.lower() or "plan" in n.lower()):
        print(" ", n)
