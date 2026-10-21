import re, sys

raw = open(r"E:\Projects\HTLB-Platform\tools\_fmodel_export2.log", "rb").read()
text = None
for enc in ("utf-16", "utf-16-le", "utf-8"):
    try:
        text = raw.decode(enc)
        if "FModel" in text or "INF" in text:
            break
    except Exception:
        continue
if text is None:
    text = raw.decode("utf-8", "replace")

# 去掉控制字符（保留换行）
text = "".join(ch for ch in text if ch == "\n" or ch == "\r" or (ord(ch) >= 32))
lines = [l for l in text.splitlines() if l.strip()]
out = []
out.append(f"lines: {len(lines)}")
out.append("=== head 30 ===")
out += [l[:190] for l in lines[:30]]
out.append("=== tail 25 ===")
out += [l[:190] for l in lines[-25:]]
# 关键行
kw = ["archive", "Directory", "Girl_Res", "DunDun", "export", "Export", "uasset",
      "SkeletonMesh", "loaded", "Loaded", "ERROR", "ERR"]
out.append("=== keyword lines ===")
for l in lines:
    if any(k in l for k in kw) and "Fortnite" not in l:
        out.append(l[:190])
        if len(out) > 200:
            break
open(r"E:\Projects\HTLB-Platform\tools\_fmodel_tail4.log", "w", encoding="utf-8").write("\n".join(out))
print("written")
