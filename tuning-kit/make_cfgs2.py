import copy, json, os
ROOT = r'D:\kvmem-tuning'
BASE = json.load(open(os.path.join(ROOT, 'configs', 'b5_speed_h6144_pledirect.json'), encoding='utf-8'))
WA = BASE['WorkerArgs']

def w(name, **over):
    c = copy.deepcopy(BASE)
    for k, v in over.items():
        if v is None:
            c.pop(k, None)
        else:
            c[k] = v
    with open(os.path.join(ROOT, 'configs', name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(c, f, ensure_ascii=False, indent=2); f.write('\n')

# Round 2 on best base (H6144 + PLE direct)
w('c1_speed_prefill512', Prefill=512)
w('c2_speed_prefill2048', Prefill=2048)
w('c3_speed_block64', BlockTokens=64)
w('c4_speed_mtp_none', SpeculativeMode='none', DraftTokens=0)
w('c6_speed_draftheadq4', WorkerArgs=WA + ['--draft-head-q4'])
auto_wa = [('auto' if (i > 0 and WA[i-1] == '--elastic-headroom-mib') else x) for i, x in enumerate(WA)]
w('c7_speed_elastic_auto', WorkerArgs=auto_wa)
w('c8_speed_defer0', WorkerArgs=WA + ['--defer-rank', '0'])
w('c9_speed_stage_ring', WorkerArgs=WA + ['--stage-ring', '1', '--stage-next', '1'])

# Quality / balanced variants
w('d4_quality_h4096_ple', HostMiB=4096, Budget=32768, Reserve=4096, SinkTokens=8192, RecentTokens=8192,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=2048)
w('d5_balanced_h6144', Budget=24576, Reserve=3072, SinkTokens=4096, RecentTokens=4096,
  CacheMinTokens=2048, RetainedSessions=3, Prefill=1024)
w('v1_overlay_h6144', VisionResidency='overlay')
print('ok')
