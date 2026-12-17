import json, os, csv
root = r'D:\kvmem-tuning\results'
order = ['b0_speed_h4096_base','b1_speed_h1536','b2_speed_h3072','b3_speed_h6144','b4_speed_h4096_pledirect','b5_speed_h6144_pledirect','c1_speed_prefill512','c2_speed_prefill2048','c3_speed_block64','c4_speed_mtp_none','c6_speed_draftheadq4','c7_speed_elastic_auto','c8_speed_defer0','d5_balanced_h6144','d5_balanced_truebands','d2_quality_h6144_pledirect']
rows = []
for tag in order:
    p = os.path.join(root, tag + '.json')
    if not os.path.exists(p):
        continue
    j = json.load(open(p, encoding='utf-8')); s = j.get('summary', {})
    def g(k, f): return s.get(k, {}).get(f)
    r = {
        'tag': tag,
        'short_dec': g('short','decode_tok_s_med'), 'short_pre': g('short','prefill_tok_s_med'),
        'code_dec': g('code','decode_tok_s_med'), 'code_pre': g('code','prefill_tok_s_med'),
        'long_dec': g('long','decode_tok_s_med'), 'long_pre': g('long','prefill_tok_s_med'),
        'gpu_peak': max((g(k,'gpu_peak_mib_max') or 0) for k in ('short','code','long')),
        'ram_peak': max((g(k,'ram_peak_mib_max') or 0) for k in ('short','code','long')),
        'ram_free_min': min((g(k,'ram_min_free_mib_min') or 9**9) for k in ('short','code','long')),
    }
    rows.append(r)
    print(f"{tag}|{r['short_dec']}/{r['short_pre']}|{r['code_dec']}/{r['code_pre']}|{r['long_dec']}/{r['long_pre']}|{r['gpu_peak']}|{r['ram_peak']}|{r['ram_free_min']}")
with open(os.path.join(root, 'summary.csv'), 'w', newline='', encoding='utf-8-sig') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
