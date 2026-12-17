import json, os
R = r'D:\kvmem-tuning\results'

def load(n): return json.load(open(os.path.join(R, n + '.json'), encoding='utf-8'))

print('=== Agent multi-turn (warm, 12K system) ===')
for n in ['b5_speed_agent_warm', 'd2_quality_agent']:
    j = load(n)
    print(n, '->', [(t['turn'], t['prompt_tokens'], t['ttft_s'], t['predicted_per_second']) for t in j['turns']])

print('=== Agent long system (25.6K prompt, 3 facts) ===')
for n in ['b5_speed_agentneedle', 'd5_balanced_agentneedle', 'd2_quality_agentneedle']:
    j = load(n)
    print(n, 'facts_ok=', j.get('facts_ok'), '->', [(t['turn'], t['prompt_tokens'], t['ttft_s'], t['prompt_per_second'], t['predicted_per_second']) for t in j['turns']])

print('=== Needles ===')
for n in ['b5_speed_needle138k', 'd2_quality_needle220k', 'b5_speed_needle252k', 'd5_balanced_needle252k', 'd2_quality_needle252k',
          'd5_balanced_truebands_needle252k', 'd2_quality_truebands_needle252k']:
    if not os.path.exists(os.path.join(R, n + '.json')): continue
    j = load(n)
    print(n, 'tokens=', j.get('prompt_tokens'), 'hits=', j.get('all_hits'), j.get('needle_hits'), 'ttft=', j.get('ttft_s'),
          'pre=', j.get('prompt_per_second'), 'dec=', j.get('predicted_per_second'), 'ram=', j.get('ram_peak_mib'), 'gpu=', j.get('gpu_peak_mib'))

print('=== Vision ===')
for n in ['b5_vision_cpu', 'v1_overlay_vision']:
    j = load(n)
    print(n, 'img=', {k: j['image'][k] for k in ('wall_s', 'ttft_s', 'prompt_tokens', 'output_tokens', 'all_checks')},
          'slots=', j['before']['expert_slots'], '->', j['after_image']['expert_slots'], '->', (j.get('after_idle') or {}).get('expert_slots'),
          'text=', j['text_after_image']['decode_tok_s'], 'idle_text=', (j.get('text_after_idle') or {}).get('decode_tok_s'))
