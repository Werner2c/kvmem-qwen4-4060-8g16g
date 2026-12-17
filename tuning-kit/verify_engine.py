import hashlib, os
root = r'D:\KVMem'
bad = []
n = 0
miss = 0
lines = open(os.path.join(root, 'SHA256SUMS'), encoding='utf-8').read().splitlines()
for line in lines:
    line = line.strip()
    if not line:
        continue
    h, p = line.split(None, 1)
    p = p.lstrip('*').strip()
    fp = os.path.join(root, p.replace('/', os.sep))
    if not os.path.isfile(fp):
        miss += 1
        bad.append((p, 'missing'))
        continue
    d = hashlib.sha256(open(fp, 'rb').read()).hexdigest()
    n += 1
    if d != h:
        bad.append((p, d[:12]))
print('checked', n, 'missing', miss, 'mismatch', len(bad))
print('bad_sample', bad[:10])
