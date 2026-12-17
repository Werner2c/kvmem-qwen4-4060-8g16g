import copy, json, os
ROOT = r'D:\kvmem-tuning'
BASE = json.load(open(os.path.join(ROOT, 'configs', 'b0_speed_h4096_base.json'), encoding='utf-8'))

def w(name, **over):
    c = copy.deepcopy(BASE)
    for k, v in over.items():
        if v is None:
            c.pop(k, None)
        else:
            c[k] = v
    with open(os.path.join(ROOT, 'configs', name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(c, f, ensure_ascii=False, indent=2)
        f.write('\n')

# Round 1: host KV pool and PLE direct
w('b1_speed_h1536', HostMiB=1536)
w('b2_speed_h3072', HostMiB=3072)
w('b3_speed_h6144', HostMiB=6144)
wa_pd = BASE['WorkerArgs'] + ['--ple-direct']
w('b4_speed_h4096_pledirect', WorkerArgs=wa_pd)
w('b5_speed_h6144_pledirect', HostMiB=6144, WorkerArgs=wa_pd)
w('b6_speed_h3072_pledirect', HostMiB=3072, WorkerArgs=wa_pd)

# Round 2: prefill / block / mtp variants (to be refined after Round 1)
w('c1_speed_prefill512', Prefill=512)
w('c2_speed_prefill2048', Prefill=2048)
w('c3_speed_block64', BlockTokens=64)
w('c4_speed_mtp_none', SpeculativeMode='none', DraftTokens=0)
w('c5_speed_mtp_window8', WorkerArgs=BASE['WorkerArgs'] + ['--window', '8', '--mtp-window', '8'])

# Round 3: Quality / Agent preset (32K/4K, 8K+8K, CacheMin=2048, 3 sessions)
w('d0_quality_h4096', Budget=32768, Reserve=4096, SinkTokens=8192, RecentTokens=8192,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=2048)
w('d1_quality_h6144', Budget=32768, Reserve=4096, SinkTokens=8192, RecentTokens=8192,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=2048, HostMiB=6144)
w('d2_quality_h6144_pledirect', Budget=32768, Reserve=4096, SinkTokens=8192, RecentTokens=8192,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=2048, HostMiB=6144, WorkerArgs=wa_pd)
w('d3_quality_h4096_ple_pc', Budget=32768, Reserve=4096, SinkTokens=8192, RecentTokens=8192,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=2048,
  WorkerArgs=wa_pd + ['--prompt-cache', '6', '--conversation-cache-mib', '2048', '--conversation-cache-slots', '3'])

print('generated', len([f for f in os.listdir(os.path.join(ROOT, 'configs')) if f.endswith('.json')]), 'configs')
