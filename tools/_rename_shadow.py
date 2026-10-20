# -*- coding: utf-8 -*-
"""把遮蔽标准库的临时脚本改名。

tools/inspect.py 会让 sys.path 里的标准库 inspect 被覆盖，
任何用 pydantic / dataclasses / typing.get_type_hints 的第三方库都会
在 import 阶段炸 AttributeError: module 'inspect' has no attribute 'get_annotations'。
"""
import os
T = r"E:\Projects\HTLB-Platform\tools"
src = os.path.join(T, "inspect.py")
dst = os.path.join(T, "_probe_legacy_htlb.py")

if os.path.exists(src):
    if os.path.exists(dst):
        os.remove(dst)
    os.rename(src, dst)
    print(f"renamed: inspect.py -> {os.path.basename(dst)}")
else:
    print("inspect.py 不存在，跳过")

# 顺带检查还有没有其他遮蔽标准库的命名
import sys
if hasattr(sys, "stdlib_module_names"):
    std = set(sys.stdlib_module_names)
    shadows = []
    for f in os.listdir(T):
        if f.endswith(".py") and not f.startswith("_"):
            mod = f[:-3]
            if mod in std:
                shadows.append(f)
    print("仍可能遮蔽标准库的文件:", shadows or "无")
