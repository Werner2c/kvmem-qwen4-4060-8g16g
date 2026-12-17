import base64, json, sys
src, prefix = sys.argv[1], sys.argv[2]
j = json.loads(open(src, encoding='utf-8').read())
r = j['normalized_result']
art = r['steps'][-1]['artifacts']
for name in ('screenshot', 'dom', 'accessibility'):
    a = art.get(name, {})
    if a.get('state') == 'captured':
        if name == 'screenshot':
            data = base64.b64decode(a['value']['data_base64'])
            out = rf'D:\kvmem-tuning\logs\{prefix}.png'
            open(out, 'wb').write(data)
        else:
            out = rf'D:\kvmem-tuning\logs\{prefix}-{name}.txt'
            open(out, 'w', encoding='utf-8').write(a['value']['text'])
        print('wrote', out)
