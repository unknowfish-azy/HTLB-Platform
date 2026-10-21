import os, subprocess

OBJDUMP = r'E:\Tools\mingw64\bin\objdump.exe'
DLL = r'E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\CUE4Parse-Natives\bin\Release\CUE4Parse-Natives.dll'

p = subprocess.run([OBJDUMP, '-f', DLL], capture_output=True, text=True, errors='replace', timeout=120)
print('=== file header ===')
print(p.stdout or p.stderr)

p = subprocess.run([OBJDUMP, '-p', DLL], capture_output=True, text=True, errors='replace', timeout=120)
print('=== DLL dependencies (import tables) ===')
for line in (p.stdout or p.stderr).splitlines():
    s = line.strip()
    if s.startswith('DLL Name') or 'vma:' in s.lower() and 'Hint' in s:
        print(' ', s)
