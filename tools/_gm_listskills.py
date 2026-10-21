import os

for p in [r'C:\Users\33908\.workbuddy\skills', r'E:\Tools\WorkBuddy-Skills']:
    print('===', p)
    print('  isdir:', os.path.isdir(p))
    if os.path.isdir(p):
        try:
            for e in sorted(os.listdir(p)):
                full = os.path.join(p, e)
                sub = []
                if os.path.isdir(full):
                    try:
                        sub = sorted(os.listdir(full))[:8]
                    except OSError as ex:
                        sub = ['<err %s>' % ex]
                print('   -', e, '|', sub)
        except OSError as ex:
            print('  err', ex)
