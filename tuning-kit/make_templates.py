import copy, json, os, time
ROOT = r'D:\kvmem-tuning'
TD = os.path.join(ROOT, 'templates')
os.makedirs(TD, exist_ok=True)
CONF = os.path.join(ROOT, 'configs')

def load(name):
    return json.load(open(os.path.join(CONF, name + '.json'), encoding='utf-8'))

def save(path, obj):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2); f.write('\n')

daily = load('b5_speed_h6144_pledirect')
balanced = load('d5_balanced_h6144')
longdoc = load('d2_quality_h6144_pledirect')

def clean(c):
    c = copy.deepcopy(c)
    # keep explicit, readable keys in a stable order
    order = ["Backend", "Model", "Mmproj", "Gpu", "Port", "ListenHost", "Context", "Budget", "Reserve",
             "HostMiB", "Prefill", "MaxTokens", "KvType", "BlockTokens", "VramReserveMiB", "Concurrency",
             "RetainedSessions", "CacheMinTokens", "SinkTokens", "RecentTokens", "SpeculativeMode", "DraftTokens",
             "DraftPolicy", "ThinkingMode", "PreserveThinking", "QueryScorer", "ScoreAggregation", "GraphAlpha",
             "Lrfu", "QueryMaxTokens", "QueryReplayMaxTokens", "Vision", "VisionResidency", "VisionTokens",
             "CpuVisionIdleSeconds", "WorkerArgs"]
    out = {}
    for k in order:
        if k in c:
            out[k] = c[k]
    for k in c:
        if k not in out:
            out[k] = c[k]
    return out

daily_c, balanced_c, longdoc_c = clean(daily), clean(balanced), clean(longdoc)
# The local console does not expose CpuVisionIdleSeconds; start-backend defaults it to 300s.
for _c in (daily_c, balanced_c, longdoc_c):
    _c.pop('CpuVisionIdleSeconds', None)
# Explicit keep bands were tested and cost long-context prefill/decode on this 16GB machine
# (see experiments d5_balanced_truebands / d2_quality_truebands). Auto gives 1024/1024 here.
for _c in (balanced_c, longdoc_c):
    _c.pop('SinkTokens', None)
    _c.pop('RecentTokens', None)
save(os.path.join(TD, 'daily-speed.json'), daily_c)
save(os.path.join(TD, 'agent-balanced.json'), balanced_c)
save(os.path.join(TD, 'longdoc-quality.json'), longdoc_c)

template = {
    "schema": "kvmem-tuning-template/1",
    "name": "Qwen4-35B-A3B · RTX 4060 Laptop 8GB + 16GB · KVMem 0.20.poly2",
    "version": "2026-12-17",
    "engine": {
        "product": "KVMem v0.20.poly2",
        "backend": "PolyStrata v0.2.20-poly.13",
        "install_dir": "D:\\KVMem",
        "worker": "D:\\KVMem\\workers\\polystrata\\strata-poly.exe",
        "port": 18200,
        "console_url": "http://127.0.0.1:18199/monitor/#config",
        "openai_base_url": "http://127.0.0.1:18200/v1"
    },
    "hardware": {
        "gpu": "NVIDIA GeForce RTX 4060 Laptop GPU 8188 MiB (Ada, 140W cap, PCIe 4.0 x8)",
        "cpu": "Intel Core i7-12850HX 16C/24T",
        "ram": "16 GB DDR5 single-channel (16.1 GiB visible)",
        "disk": "YMTC PC41Q 512GB NVMe (D:)",
        "driver": "616.64 / CUDA 13.4 (CUDA 12 package branch)"
    },
    "model": {
        "main": "D:/AI/qwen_model/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00001-of-00002.gguf",
        "engram_shard": "D:/AI/qwen_model/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00002-of-00002.gguf",
        "mmproj": "D:/AI/qwen_model/mmproj-BF16.gguf",
        "note": "GSQ-RCO IQ3_XXS 主分片约 14.5 GiB + 00002 Engram/PLE 表约 10.7 GiB；16GB 内存下必须使用 3-bit 量化并保留 NVMe 空间"
    },
    "recommended_profile": "agent-balanced",
    "profiles": {
        "daily-speed": {
            "file": "daily-speed.json",
            "use": "日常聊天、短问答、3-8K 提示词；最大吞吐",
            "verified": "short/code/long 基准；138K tokens 3/3 针召回；252K tokens 仅 2/3（不建议用于 256K）"
        },
        "agent-balanced": {
            "file": "agent-balanced.json",
            "use": "DSH/Agent、12-30K 长系统提示与多轮工具对话；综合默认推荐",
            "verified": "25.6K tokens 3/3 事实召回，首轮 TTFT 31.2s，续轮 TTFT 0.31-0.38s；252K tokens 3/3 针召回（TTFT 241.5s，prefill 1047.1 tok/s）；7K/3K 基准"
        },
        "longdoc-quality": {
            "file": "longdoc-quality.json",
            "use": "长文档/接近 256K 上下文；32K+4K，Prefill=2048",
            "verified": "252K tokens 3/3 针召回，TTFT 210.6s，prefill 1201.9 tok/s，decode 38.2 tok/s；8K/8K 显式保留带反而更慢，已否决"
        }
    },
    "parameters": balanced_c,
    "tuning_summary": {
        "selected": {
            "host_kv_mib": 6144,
            "budget_tokens": 24576,
            "reserve_tokens": 3072,
            "sink_tokens": "auto (1024)",
            "recent_tokens": "auto (1024)",
            "cache_min_tokens": 2048,
            "retained_sessions": 3,
            "prefill_tokens": 1024,
            "block_tokens": 32,
            "mtp_drafts": 3,
            "kv_type": "q8_0",
            "vision": "CPU (manual override; 8GB GPU Overlay reduces expert slots 3450->1832 and post-image text decode 42.8->35.0 tok/s)",
            "worker_extra": ["--ple-direct", "--threads 16", "--expert-swaps 128", "--elastic-headroom-mib 128", "--elastic-physical-reserve-mib 512"]
        },
        "rejected": {
            "sink_recent_explicit": "显式 4K/4K 或 8K/8K 在 252K 下没有提高召回（均 3/3），但把 TTFT 从 241.5s/210.6s 拖到 351.7s/272.8s；统一用 auto 1024/1024",
            "host_1536": "旧 poly1 结论；poly2 下短/中无稳定收益，且 138K 容量不足",
            "prefill_512": "长文 prefill 1197 vs 1350 tok/s，TTFT 6.1s vs 5.4s",
            "prefill_2048_on_speed": "code/long decode 下降约 12-15%，仅长文 prefill 略升",
            "block_64": "code prefill +3-4%，但未在 252K/Agent 全程复验；保留为可选微调",
            "mtp_none": "code decode 64.5 vs 80.8、long 52.3 vs 57.7；MTP3 明确保留",
            "draft_head_q4": "无收益，短对话 decode 明显下降（噪声内但无正向证据）",
            "defer_rank_0": "短对话严重退化（38.7 tok/s），且为近似/有损，默认关闭",
            "elastic_auto": "与显式 128 无稳定差异；保留显式 128 便于复现",
            "overlay_vision": "图片后 expert slots 3450->1832；140s 空闲后仅恢复 3189；文本 decode 42.8(CPU) vs 35.0(overlay)",
            "dmTP": "8GB 显存不在官方自动启用档（>=10GB），未安装/未启用",
            "kv_q4": "前端仅开放 f16/q8_0 供 Qwen4 使用；q8_0 非逐位无损，质量以事实/针召回门验收"
        }
    },
    "verification": {
        "date": "2026-12-17",
        "warmups_per_probe": 2,
        "runs_per_probe": 3,
        "max_tokens": 200,
        "greedy": True,
        "note": "同一配置 greedy 输出也不逐位一致（自适应专家放置/MTP 导致），因此不将输出 SHA 一致作为门；以事实召回、针召回、可用性与性能中位数验收。"
    },
    "usage": {
        "launch": "控制台 http://127.0.0.1:18199/monitor/#config 选内置模板后点“启动服务”；或双击 D:\\kvmem-tuning\\start-agent.bat（start-daily.bat / start-longdoc.bat）。两者都通过控制台托管，监控有数据。",
        "stop": "控制台“停止服务”，或双击 D:\\kvmem-tuning\\stop.bat",
        "monitor": "http://127.0.0.1:18199/monitor/#monitor（或双击 monitor.bat）",
        "health": "http://127.0.0.1:18200/health",
        "api": "http://127.0.0.1:18200/v1/chat/completions",
        "warmup": "启动后先发 1-2 条短请求预热专家/PLE 行缓存，再开始正式任务；首次请求明显更慢。",
        "console_templates": "控制台内置 PolyStrata 模板已替换为：日常均衡（推荐）/ 长文档 256K / 日常极速；旧页面请 Ctrl+F5 刷新，原“我的模板”(localStorage) 不受影响。"
    }
}
save(os.path.join(TD, 'kvmem-qwen4-4060-8g16g.template.json'), template)
print('templates written')
