import subprocess

ROOT = r"E:\Projects\HTLB-Platform"

def git(args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout

targets = [
    "htlb-ui/src/App.vue",
    "htlb-ui/src/router.js",
    "htlb-knowledge/src/main/java/com/htlb/knowledge/controller/HtlbKnowledgeController.java",
]
for t in targets:
    print("\n\n########## DIFF " + t + " ##########")
    print(git(["diff", "--", t])[:9000])
