import os, subprocess, sys

b = r'E:\Tools\mingw64\bin'
print('mingw bin exists:', os.path.isdir(b))
for f in ['g++.exe', 'gcc.exe', 'mingw32-make.exe', 'make.exe']:
    print(' ', f, os.path.isfile(os.path.join(b, f)))

gp = os.path.join(b, 'g++.exe')
p = subprocess.run([gp, '--version'], capture_output=True, text=True, errors='replace', timeout=60)
print('g++ version:', (p.stdout or '').strip().splitlines()[0] if p.stdout.strip() else (p.stderr or '')[:200])

mk = os.path.join(b, 'mingw32-make.exe')
p = subprocess.run([mk, '--version'], capture_output=True, text=True, errors='replace', timeout=60)
print('make version:', (p.stdout or '').strip().splitlines()[0] if p.stdout.strip() else (p.stderr or '')[:200])

cm = r'C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts\cmake.exe'
print('cmake exists:', os.path.isfile(cm))
p = subprocess.run([cm, '--version'], capture_output=True, text=True, errors='replace', timeout=60)
print('cmake version:', (p.stdout or '').strip().splitlines()[0] if p.stdout.strip() else (p.stderr or '')[:200])

nat = r'E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\CUE4Parse-Natives'
for rel in ['ACL/external/acl/includes', 'ACL/external/acl/external/rtm/includes', 'ACL/ACL.cpp',
            'Oodle/external/oodle2/core', 'Features.cpp', 'common']:
    print(' ', rel, os.path.exists(os.path.join(nat, rel)))
