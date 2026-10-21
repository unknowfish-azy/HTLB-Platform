import os, shutil, sys

top = r"E:\Projects\GMTalker-main"
DEST = r"E:\Projects\GMTalker"

print("top exists:", os.path.isdir(top), "files:",
      sum(len(f) for _, _, f in os.walk(top)) if os.path.isdir(top) else 0)
print("dest exists:", os.path.exists(DEST))

if os.path.isdir(top) and not os.path.exists(DEST):
    # rename 被拒时改用 shutil.move
    try:
        shutil.move(top, DEST)
        print("moved to", DEST)
    except Exception as e:
        print("move failed:", type(e).__name__, e)
        # 兜底：逐项移动
        os.makedirs(DEST, exist_ok=True)
        moved = 0
        for name in os.listdir(top):
            try:
                shutil.move(os.path.join(top, name), os.path.join(DEST, name))
                moved += 1
            except Exception as e2:
                print("  item fail:", name, type(e2).__name__, str(e2)[:120])
        print("moved items:", moved)
        if moved and not os.listdir(top):
            os.rmdir(top)

n = sum(len(f) for _, _, f in os.walk(DEST)) if os.path.isdir(DEST) else 0
print("DEST files:", n)
