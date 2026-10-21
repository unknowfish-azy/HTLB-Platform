import os, shutil, subprocess, time

NAT = r'E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\CUE4Parse-Natives'
BUILDDIR = os.path.join(NAT, 'builddir')
MINGW = r'E:\Tools\mingw64\bin'
CMAKE = r'C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts\cmake.exe'

env = dict(os.environ)
env['PATH'] = MINGW + os.pathsep + env.get('PATH', '')

def run(args, cwd, timeout=1800):
    print('CMD:', ' '.join(args), ' (cwd=%s)' % cwd, flush=True)
    t0 = time.time()
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=timeout)
    print('EXIT:', p.returncode, ' elapsed %.1fs' % (time.time() - t0), flush=True)
    print('--- stdout ---', flush=True)
    print((p.stdout or '')[-8000:], flush=True)
    print('--- stderr ---', flush=True)
    print((p.stderr or '')[-8000:], flush=True)
    return p.returncode

if os.path.isdir(BUILDDIR):
    print('removing stale builddir', flush=True)
    shutil.rmtree(BUILDDIR, ignore_errors=True)
os.makedirs(BUILDDIR, exist_ok=True)

rc = run([CMAKE, '-G', 'MinGW Makefiles',
          '-DCMAKE_C_COMPILER=' + os.path.join(MINGW, 'gcc.exe'),
          '-DCMAKE_CXX_COMPILER=' + os.path.join(MINGW, 'g++.exe'),
          '-DCMAKE_BUILD_TYPE=Release',
          '-DCMAKE_CXX_STANDARD=17',
          '-DCMAKE_SHARED_LINKER_FLAGS=-static-libgcc -static-libstdc++ -static',
          '..'], BUILDDIR, timeout=600)
if rc != 0:
    print('CONFIGURE FAILED')
    raise SystemExit(1)

rc = run([CMAKE, '--build', '.', '--config', 'Release', '--target', 'install'],
         BUILDDIR, timeout=3600)
dll = os.path.join(NAT, 'bin', 'Release', 'CUE4Parse-Natives.dll')
print('DLL exists:', os.path.isfile(dll), dll)
if os.path.isfile(dll):
    print('DLL size:', os.path.getsize(dll))
