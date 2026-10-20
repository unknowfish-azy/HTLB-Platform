import os
for base in [r"E:\Projects", r"E:\\", r"D:\Projects", r"C:\Users\33908\Projects"]:
    if os.path.isdir(base):
        for n in sorted(os.listdir(base)):
            p = os.path.join(base, n)
            if os.path.isdir(p):
                print(base, "|", n)
print("=== find SmartOps ===")
for base in [r"E:\\", r"D:\\", r"C:\\"]:
    if not os.path.isdir(base):
        continue
    for root, dirs, files in os.walk(base):
        depth = root[len(base):].count(os.sep)
        if depth > 2:
            dirs[:] = []
            continue
        if os.path.basename(root).lower() in ("smartopsagent", "smartops", "smart-ops-agent"):
            print("HIT:", root)
            break
        dirs[:] = [d for d in dirs if not d.startswith(('.', '$', 'node_modules', 'AppData', 'Windows', 'System'))]
