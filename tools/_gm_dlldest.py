import os

d = r'E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\GMTalkerExport\bin\Release\net10.0'
target = os.path.join(d, 'CUE4Parse-Natives.dll')
print('exists:', os.path.isfile(target), target)
if os.path.isfile(target):
    print('size:', os.path.getsize(target))
print('--- dll list (name only) ---')
for f in sorted(os.listdir(d)):
    if f.lower().endswith('.dll'):
        print(' ', f)

# also copy manually if missing
src = r'E:\Projects\HTLB-Platform\tools\dl\cue4parse\CUE4Parse-master\CUE4Parse-Natives\bin\Release\CUE4Parse-Natives.dll'
if not os.path.isfile(target) and os.path.isfile(src):
    import shutil
    shutil.copy2(src, target)
    print('copied ->', target)
