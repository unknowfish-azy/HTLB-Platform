# -*- coding: utf-8 -*-
"""启动前环境体检：jar / JDK / node_modules / 端口占用 / MySQL。"""
import os, socket, subprocess, sys

ROOT = r'E:\Projects\HTLB-Platform'
OUT = []

def chk_port(p):
    s = socket.socket()
    s.settimeout(0.6)
    r = s.connect_ex(('127.0.0.1', p))
    s.close()
    return r == 0

OUT.append('=== 1. 后端 jar ===')
jar = os.path.join(ROOT, 'htlb-admin', 'target', 'htlb-admin.jar')
OUT.append('  路径: %s' % jar)
OUT.append('  存在: %s %s' % (os.path.exists(jar),
                            ('%.1f MB' % (os.path.getsize(jar) / 1024 / 1024)) if os.path.exists(jar) else ''))
td = os.path.join(ROOT, 'htlb-admin', 'target')
if os.path.isdir(td):
    OUT.append('  target 目录内容: %s' % sorted(os.listdir(td))[:20])

OUT.append('\n=== 2. JDK 候选 ===')
cands = [
    r'C:\Users\33908\scoop\apps\openjdk21\current\bin\java.exe',
    r'C:\Users\33908\scoop\apps\openjdk17\current\bin\java.exe',
    r'C:\Users\33908\.workbuddy\binaries\jdk\versions\21\bin\java.exe',
]
for c in cands:
    OUT.append('  %-70s %s' % (c, os.path.exists(c)))
try:
    r = subprocess.run(['java', '-version'], capture_output=True, text=True, timeout=20)
    OUT.append('  默认 java -version: %s' % (r.stderr.strip().splitlines() or ['?'])[0])
except Exception as e:
    OUT.append('  默认 java 调用失败: %s' % e)

OUT.append('\n=== 3. 前端依赖 ===')
ui = os.path.join(ROOT, 'htlb-ui')
for d in ['node_modules', 'package.json', 'vite.config.ts', 'vite.config.js', '.env']:
    p = os.path.join(ui, d)
    OUT.append('  %-18s %s' % (d, os.path.exists(p)))
nm = os.path.join(ui, 'node_modules')
if os.path.isdir(nm):
    OUT.append('  node_modules 包数: %d' % len(os.listdir(nm)))

OUT.append('\n=== 4. 端口占用 ===')
for p in (8088, 5176, 3306):
    OUT.append('  %-6s %s' % (p, '已被占用' if chk_port(p) else '空闲'))

OUT.append('\n=== 5. MySQL 进程 ===')
try:
    r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq mysqld.exe'],
                       capture_output=True, text=True, timeout=25)
    OUT.append('  ' + (r.stdout.strip().replace('\n', '\n  ') or '(无输出)'))
except Exception as e:
    OUT.append('  查询失败: %s' % e)

OUT.append('\n=== 6. 数据库配置（只显示库名与端口，不显示口令） ===')
yml = os.path.join(ROOT, 'htlb-admin', 'src', 'main', 'resources', 'application-druid.yml')
OUT.append('  文件存在: %s' % os.path.exists(yml))
if os.path.exists(yml):
    for line in open(yml, encoding='utf-8', errors='ignore'):
        s = line.strip()
        if s.startswith('#') or not s:
            continue
        low = s.lower()
        if 'password' in low or 'username' in low:
            k = s.split(':')[0]
            OUT.append('    %s: ****** （已脱敏）' % k)
        elif any(k in low for k in ('url', 'driver', 'jdbc')):
            OUT.append('    %s' % s)

OUT.append('\n=== 7. package.json scripts ===')
pj = os.path.join(ui, 'package.json')
if os.path.exists(pj):
    import json
    try:
        d = json.load(open(pj, encoding='utf-8'))
        OUT.append('  ' + json.dumps(d.get('scripts', {}), ensure_ascii=False))
    except Exception as e:
        OUT.append('  解析失败 %s' % e)

print('\n'.join(OUT))
