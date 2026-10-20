# -*- coding: utf-8 -*-
"""扫描 HTLB-Platform 项目，提取真实证据：文件时间、规模、技术栈、技术债线索。"""
import os, json, time, re
from collections import Counter

ROOT = r"E:\Projects\HTLB-Platform"
SKIP_DIR = {'.git', 'node_modules', 'target', '.idea', '.vscode', 'dist', '.workbuddy', 'build'}

files = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    dirnames[:] = [d for d in dirnames if d not in SKIP_DIR]
    for fn in filenames:
        fp = os.path.join(dirpath, fn)
        try:
            st = os.stat(fp)
        except OSError:
            continue
        files.append({
            'rel': os.path.relpath(fp, ROOT).replace('\\', '/'),
            'size': st.st_size,
            'ctime': st.st_ctime,
            'mtime': st.st_mtime,
        })

files.sort(key=lambda x: x['ctime'])
print("=== 最早创建的 10 个文件（项目生辰依据）===")
for f in files[:10]:
    print("  %s  %s" % (time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(f['ctime'])), f['rel']))

files_m = sorted(files, key=lambda x: x['mtime'])
print("\n=== 最后修改的 5 个文件 ===")
for f in files_m[-5:]:
    print("  %s  %s" % (time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(f['mtime'])), f['rel']))

ext = Counter(os.path.splitext(f['rel'])[1].lower() for f in files)
print("\n=== 文件类型分布 ===")
for k, v in ext.most_common(15):
    print("  %-10s %d" % (k or '(none)', v))

# 模块规模
mods = Counter(f['rel'].split('/')[0] for f in files)
print("\n=== 模块文件数 ===")
for k, v in mods.most_common():
    print("  %-20s %d" % (k, v))

# Java 代码行数
java_files = [f for f in files if f['rel'].endswith('.java')]
java_loc = 0
for f in java_files:
    try:
        with open(os.path.join(ROOT, f['rel']), 'r', encoding='utf-8', errors='ignore') as fh:
            java_loc += sum(1 for _ in fh)
    except OSError:
        pass
print("\n=== Java 文件 %d 个, 总行数 %d ===" % (len(java_files), java_loc))

print("\n总文件数: %d   总体积: %.1f MB" % (len(files), sum(f['size'] for f in files) / 1024 / 1024))

meta = {
    'birth_ctime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(files[0]['ctime'])),
    'birth_file': files[0]['rel'],
    'last_mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(files_m[-1]['mtime'])),
    'total_files': len(files),
    'total_mb': round(sum(f['size'] for f in files) / 1024 / 1024, 1),
    'java_files': len(java_files),
    'java_loc': java_loc,
    'ext': dict(ext.most_common(15)),
    'mods': dict(mods.most_common()),
}
with open(os.path.join(ROOT, 'tools', '_scan_meta.json'), 'w', encoding='utf-8') as fh:
    json.dump(meta, fh, ensure_ascii=False, indent=2)
print("\n[saved] tools/_scan_meta.json")
