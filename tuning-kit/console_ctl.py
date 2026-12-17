"""Drive KVMem's local console (127.0.0.1:18199) so templates start as a managed service
and the monitor/log pages receive data. Also usable to save a template into the
console's launch draft.
"""
import argparse, json, os, sys, time, urllib.error, urllib.request

BASE = os.environ.get('KVMEM_CONSOLE', 'http://127.0.0.1:18199')
ROOT = r'D:\kvmem-tuning'
LOGS = os.path.join(ROOT, 'logs')
os.makedirs(LOGS, exist_ok=True)


def api(method, path, data=None, token=None, timeout=300):
    body = None if data is None else json.dumps(data).encode('utf-8')
    headers = {}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    if token:
        headers['X-KVMem-Token'] = token
    req = urllib.request.Request(BASE + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            return json.loads(raw.decode('utf-8', 'replace')) if raw else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode('utf-8', 'replace')
        raise RuntimeError(f'{path}: HTTP {e.code}: {txt}')


def get_info():
    return api('GET', '/api/launcher/info', timeout=30)


def build_payload(info, template_path):
    tpl = json.load(open(template_path, encoding='utf-8'))
    params = dict(tpl)
    params.pop('CpuVisionIdleSeconds', None)
    params.setdefault('Backend', 'polystrata')
    params['Port'] = 18200
    params['ListenHost'] = '127.0.0.1'
    # Keep the tuned GPU if present; otherwise select the first visible GPU.
    uuids = [g.get('uuid') for g in (info.get('gpus') or []) if g.get('uuid')]
    if params.get('Gpu') not in uuids:
        if not uuids:
            raise RuntimeError('No GPU was reported by the console')
        params['Gpu'] = uuids[0]
    # Console worker default is the bundled polystrata worker.
    params.pop('Worker', None)
    return {'schema_version': 1, 'parameters': params}, params


def summarize_status(st):
    keys = ('state', 'pid', 'exit_code', 'url', 'owner', 'instance')
    out = {k: st.get(k) for k in keys}
    if st.get('active_config'):
        p = st['active_config'].get('parameters', {})
        out['active'] = {k: p.get(k) for k in ('Backend', 'Model', 'Budget', 'Reserve', 'HostMiB', 'Prefill',
                                               'BlockTokens', 'SpeculativeMode', 'DraftTokens', 'RetainedSessions',
                                               'CacheMinTokens', 'Vision', 'VisionResidency', 'WorkerArgs')}
    if st.get('token_settings'):
        out['token_effective'] = st['token_settings'].get('effective')
    return out


def cmd_start(args):
    info = get_info()
    token = info['token']
    st = info.get('status') or {}
    payload, params = build_payload(info, args.template)
    print('template:', args.template)
    print('requested:', json.dumps({k: params.get(k) for k in ('Gpu', 'Port', 'Budget', 'Reserve', 'HostMiB',
          'Prefill', 'RetainedSessions', 'CacheMinTokens', 'SpeculativeMode', 'DraftTokens', 'Vision',
          'VisionResidency')}, ensure_ascii=False), flush=True)
    if st.get('state') in ('starting', 'ready'):
        print('A managed service is already running; stopping it first...', flush=True)
        api('POST', '/api/launcher/stop', {}, token, timeout=60)
        for _ in range(40):
            time.sleep(1)
            st = api('GET', '/api/launcher/status', timeout=30)
            if st.get('state') not in ('starting', 'ready'):
                break
    # Persist as the console draft so the UI shows the same values after refresh.
    try:
        saved = api('POST', '/api/launcher/save', payload, token, timeout=60)
        print('draft saved:', ('ok' if saved else 'empty'), flush=True)
    except Exception as e:
        print('draft save warning:', e, flush=True)
    print('starting through local console (model inspection may take a few seconds)...', flush=True)
    st = api('POST', '/api/launcher/start', payload, token, timeout=args.timeout)
    print('start response:', json.dumps(summarize_status(st), ensure_ascii=False), flush=True)
    t0 = time.time()
    last_state = None
    while time.time() - t0 < args.timeout:
        st = api('GET', '/api/launcher/status', timeout=30)
        state = st.get('state')
        if state != last_state:
            print(f'[{int(time.time()-t0)}s] state={state} pid={st.get("pid")} url={st.get("url")}', flush=True)
            last_state = state
        if state == 'ready':
            break
        if state in ('stopped', 'exited') and time.time() - t0 > 4:
            break
        time.sleep(3)
    ok = st.get('state') == 'ready'
    try:
        snap = api('GET', '/api/monitor/snapshot', timeout=30)
        with open(os.path.join(LOGS, f'console-snapshot-{args.tag}.json'), 'w', encoding='utf-8') as f:
            json.dump(snap, f, ensure_ascii=False, indent=1)
        reqs = snap.get('recent') or []
        active = snap.get('active') or []
        hw = snap.get('hardware') or {}
        print('monitor snapshot:', json.dumps({'recent_requests': len(reqs), 'active': len(active),
              'queued': snap.get('queued_count'), 'kvmem_host_budget': (snap.get('kvmem') or {}).get('host_payload_budget_bytes'),
              'hardware_keys': sorted(hw.keys())[:12]}, ensure_ascii=False), flush=True)
    except Exception as e:
        print('monitor snapshot warning:', e, flush=True)
    try:
        logs = api('GET', '/api/launcher/logs', timeout=30)
        with open(os.path.join(LOGS, f'console-{args.tag}.log'), 'w', encoding='utf-8') as f:
            f.write(json.dumps(logs, ensure_ascii=False, indent=1))
    except Exception as e:
        print('log fetch warning:', e, flush=True)
    if not ok:
        print('START NOT READY; status:', json.dumps(summarize_status(st), ensure_ascii=False), flush=True)
        return 2
    print('READY:', st.get('url'), '| monitor:', BASE + '/monitor/#config', flush=True)
    return 0


def cmd_stop(args):
    info = get_info()
    token = info['token']
    st = api('POST', '/api/launcher/stop', {}, token, timeout=60)
    for _ in range(40):
        time.sleep(1)
        st = api('GET', '/api/launcher/status', timeout=30)
        if st.get('state') not in ('starting', 'ready'):
            break
    print('stopped:', json.dumps(summarize_status(st), ensure_ascii=False))
    return 0


def cmd_status(args):
    info = get_info()
    st = info.get('status') or {}
    print('status:', json.dumps(summarize_status(st), ensure_ascii=False), flush=True)
    try:
        snap = api('GET', '/api/monitor/snapshot', timeout=30)
        reqs = snap.get('recent') or []
        active = snap.get('active') or []
        hw = snap.get('hardware') or {}
        print('monitor:', json.dumps({'recent_requests': len(reqs), 'active': len(active),
              'queued': snap.get('queued_count'), 'gpus': hw.get('gpus') or hw.get('gpu') or None}, ensure_ascii=False)[:800], flush=True)
    except Exception as e:
        print('monitor: unavailable:', e, flush=True)
    return 0


def cmd_info(args):
    info = get_info()
    print(json.dumps({'status': summarize_status(info.get('status') or {}),
                      'gpus': info.get('gpus'), 'state_dir': info.get('state_dir'),
                      'draft': (info.get('draft') or {}).get('parameters')}, ensure_ascii=False, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('start'); p.add_argument('--template', required=True); p.add_argument('--tag', default='console'); p.add_argument('--timeout', type=int, default=420); p.set_defaults(func=cmd_start)
    p = sub.add_parser('stop'); p.set_defaults(func=cmd_stop)
    p = sub.add_parser('status'); p.set_defaults(func=cmd_status)
    p = sub.add_parser('info'); p.set_defaults(func=cmd_info)
    args = ap.parse_args()
    try:
        return args.func(args)
    except Exception as e:
        print('ERROR:', e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
