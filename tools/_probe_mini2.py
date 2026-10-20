import os

CANDS = [r"E:\SmartOpsAgent4.0", r"E:\SmartOpsAgent4.2", r"E:\SmartOpsAgent_2.0",
         r"E:\SmartOps_1.0", r"E:\SmartOps_1.1", r"D:\d\SmartOpsAgent"]
for ROOT in CANDS:
    print("=" * 70)
    print(ROOT, "exists:", os.path.isdir(ROOT))
    if not os.path.isdir(ROOT):
        continue
    n_file = 0
    try:
        for n in sorted(os.listdir(ROOT))[:60]:
            p = os.path.join(ROOT, n)
            print(("  DIR  " if os.path.isdir(p) else "  FILE "), n)
    except Exception as e:
        print("  ERR", e)
