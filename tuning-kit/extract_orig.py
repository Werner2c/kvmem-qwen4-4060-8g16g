import os, zipfile
z = zipfile.ZipFile(r'D:\AI\download\kvmem-v0.20.poly2-nvidia.zip')
out = r'D:\kvmem-tuning\backup\kvmem-orig'
os.makedirs(out, exist_ok=True)
for name in z.namelist():
    if name.endswith('/ui/monitor/launcher.js') or name.endswith('/scripts/launcher/config.py'):
        base = os.path.basename(name)
        data = z.read(name)
        open(os.path.join(out, base), 'wb').write(data)
        print('extracted', name, len(data), '->', base)
