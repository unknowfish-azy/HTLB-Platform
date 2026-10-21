import os, shutil

outer = r'E:\Tools\mingw64'
inner = os.path.join(outer, 'mingw64')
tmp = r'E:\Tools\_mingw_tmp'

if os.path.isdir(inner) and not os.path.isfile(os.path.join(outer, 'bin', 'g++.exe')):
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.rename(outer, tmp)            # mingw64 -> _mingw_tmp
    os.rename(os.path.join(tmp, 'mingw64'), outer)  # _mingw_tmp/mingw64 -> mingw64
    try:
        os.rmdir(tmp)
    except OSError as e:
        print('rmdir tmp failed (may still contain files):', e)

print('final g++:', os.path.isfile(os.path.join(outer, 'bin', 'g++.exe')))
print('final make:', os.path.isfile(os.path.join(outer, 'bin', 'mingw32-make.exe')))
print('tmp left:', os.path.isdir(tmp))
