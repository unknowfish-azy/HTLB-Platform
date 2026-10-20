# -*- coding: utf-8 -*-
"""探测 datasets/normalized/*.json 的结构，为切分与建索引做准备。"""
import os, json

NORM = r"E:\Projects\HTLB-Platform\datasets\normalized"

def brief(v, n=70):
    s = json.dumps(v, ensure_ascii=False)
    return s if len(s) <= n else s[:n] + "…"

def walk(obj, prefix="", depth=0, lines=None, maxd=3):
    if lines is None:
        lines = []
    if depth > maxd:
        return lines
    if isinstance(obj, dict):
        for k, v in list(obj.items())[:14]:
            if isinstance(v, (dict, list)):
                lines.append(f"{'  '*depth}{prefix}{k}: {type(v).__name__}({len(v)})")
                walk(v, "", depth+1, lines, maxd)
            else:
                lines.append(f"{'  '*depth}{prefix}{k}: {brief(v)}")
    elif isinstance(obj, list) and obj:
        lines.append(f"{'  '*depth}[0] ->")
        walk(obj[0], "", depth+1, lines, maxd)
    return lines

def main():
    out = []
    for fn in sorted(os.listdir(NORM)):
        p = os.path.join(NORM, fn)
        if not fn.endswith(".json"):
            continue
        out.append("=" * 72)
        out.append(f"### {fn}   ({os.path.getsize(p)/1024:.1f} KB)")
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            out.append(f"顶层 dict, keys = {list(data.keys())[:12]}")
            # 找到真正的记录列表
            rec_key = None
            for k, v in data.items():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    rec_key = k
                    break
            out.append(f"记录字段 = {rec_key}  (共 {len(data[rec_key])} 条)" if rec_key else "未在顶层发现记录列表")
            out.append("--- 结构 ---")
            out.extend(walk(data, maxd=3))
            if rec_key:
                out.append("--- 首条样例文本 ---")
                r = data[rec_key][0]
                txt = json.dumps(r, ensure_ascii=False, indent=2)
                out.append(txt[:1400])
                # 采样一条中部的
                mid = data[rec_key][len(data[rec_key])//2]
                out.append("--- 中部样例 ---")
                out.append(json.dumps(mid, ensure_ascii=False, indent=2)[:900])
        elif isinstance(data, list):
            out.append(f"顶层 list, 共 {len(data)} 条")
            out.append(json.dumps(data[0], ensure_ascii=False, indent=2)[:1200])
    print("\n".join(out))

if __name__ == "__main__":
    main()
