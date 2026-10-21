import os, subprocess

ROOT = r"E:\Projects\HTLB-Platform"

print("=== file existence ===")
for p in [
    r"htlb-console\src\pages\Qimin.tsx",
    r"htlb-console\src\pages\QiminBook.tsx",
    r"htlb-console\src\components\QiminAnim.tsx",
]:
    print(os.path.exists(os.path.join(ROOT, p)), p)

def git(args):
    p = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout

targets = [
    "htlb-knowledge/src/main/java/com/htlb/knowledge/controller/HtlbEvidenceController.java",
    "htlb-knowledge/src/main/java/com/htlb/knowledge/service/IEvidenceService.java",
    "htlb-knowledge/src/main/java/com/htlb/knowledge/service/impl/EvidenceServiceImpl.java",
    "htlb-knowledge/src/main/java/com/htlb/knowledge/mapper/HtlbEvidenceMapper.java",
    "htlb-knowledge/src/main/resources/mapper/knowledge/HtlbEvidenceMapper.xml",
    "htlb-console/src/main.tsx",
    "htlb-console/src/App.tsx",
    "htlb-console/src/components/ui/dashboard-sidebar.tsx",
]
for t in targets:
    print("\n\n########## DIFF " + t + " ##########")
    print(git(["diff", "--", t])[:8000])
