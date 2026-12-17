import difflib, os
out = r'D:\kvmem-tuning\ui-patch'
os.makedirs(out, exist_ok=True)
pairs = [
    (r'D:\kvmem-tuning\backup\kvmem-orig\launcher.js', r'D:\KVMem\ui\monitor\launcher.js', 'launcher.js'),
    (r'D:\kvmem-tuning\backup\kvmem-orig\config.py', r'D:\KVMem\scripts\launcher\config.py', 'config.py'),
]
for a, b, name in pairs:
    al = open(a, encoding='utf-8').read().splitlines(keepends=True)
    bl = open(b, encoding='utf-8').read().splitlines(keepends=True)
    diff = list(difflib.unified_diff(al, bl, fromfile='kvmem-orig/' + name, tofile='kvmem-patched/' + name, n=3))
    open(os.path.join(out, name + '.diff'), 'w', encoding='utf-8').writelines(diff)
    print(name, 'diff lines', len(diff), '->', os.path.join(out, name + '.diff'))
