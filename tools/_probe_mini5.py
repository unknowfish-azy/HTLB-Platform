import os, zipfile

ZIP = r"E:\SmartOpsAgent4.2\SmartOpsAgent.zip"
OUT = r"E:\tmp\smartops_ref"
z = zipfile.ZipFile(ZIP)
WANT = [
    "backend/src/main/java/com/smartops/assistant/LocalKnowledgeIndex.java",
    "backend/src/main/java/com/smartops/assistant/OllamaTransport.java",
    "backend/src/main/java/com/smartops/assistant/BuiltinKnowledgeCatalog.java",
    "backend/src/main/java/com/smartops/controller/AssistantController.java",
    "backend/src/main/java/com/smartops/service/AssistantService.java",
    "frontend/src/api/assistant.js",
    "frontend/src/components/ai/AssistantSelector.vue",
    "frontend/src/components/ai/AssistantEvidence.vue",
]
for w in WANT:
    try:
        d = z.read(w)
    except KeyError:
        print("MISS", w); continue
    dst = os.path.join(OUT, os.path.basename(w))
    open(dst, "wb").write(d)
    print("OK", dst, len(d))
