import json, urllib.request, urllib.error, os
base = 'http://127.0.0.1:18199'
info = json.load(urllib.request.urlopen(base + '/api/launcher/info', timeout=20))
token = info['token']
gpus = [g['uuid'] for g in info['gpus']]

def post(path, data):
    req = urllib.request.Request(base + path, data=json.dumps(data).encode(), headers={'Content-Type': 'application/json', 'X-KVMem-Token': token}, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return {'error': e.read().decode('utf-8', 'replace')}

for name in ('agent-balanced', 'daily-speed', 'longdoc-quality'):
    tpl = json.load(open(rf'D:\kvmem-tuning\templates\{name}.json', encoding='utf-8'))
    tpl['Port'] = 18200
    tpl['ListenHost'] = '127.0.0.1'
    tpl['Gpu'] = gpus[0]
    tpl.pop('CpuVisionIdleSeconds', None)
    r = post('/api/launcher/preview', {'schema_version': 1, 'parameters': tpl})
    if 'error' in r:
        print(name, 'ERROR', r['error'])
    else:
        ts = r.get('token_settings', {})
        print(name, 'OK', 'effective=', ts.get('effective'), 'preflight=', r.get('preflight'))
