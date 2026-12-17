# 实验流水（Experiment Log）

> 机器/引擎/模型见 [REPORT.md](REPORT.md)。时间均为 2026-12-17（Asia/Shanghai）。  
> 基准口径：greedy，每探针 2 预热 + 3 测量，取中位；`dec/pre` 为 `decode tok/s / prefill tok/s`。  
> 原始数据：`results/<tag>.json`；控制台输出：`logs/<tag>_bench.txt`。

## 0. 启动/环境时间线

| 时间 | 事件 |
|---|---|
| 03:33–03:40 | 读取视频元信息、简介、置顶评论；确认视频/简介=poly1，置顶=poly2；下载 GitHub release（经镜像，SHA256 校验通过） |
| 03:44–03:46 | 解压到 `D:\KVMem`（WinRAR；bsdtar 因长路径失败），校验内部 `SHA256SUMS`：非 pycache 全部匹配 |
| 03:47 | b0 基线启动（H4096、Speed 16K+2K、P=1024、MTP3、CPU 视觉、PLE 关） |
| 03:51–04:06 | 远调子代理运行 faster-whisper CPU 转写（b1/b2 与它重叠，已标污染）；同时下载/核对文档 |
| 04:09–05:10 | b3/b4/b5、c1–c8、d5/d2、Agent/针/视觉实验 |
| 05:11 | 发现 `run_engine.ps1` 白名单漏了 `SinkTokens/RecentTokens`：d5/d2 初版实际运行在 auto 保留带；修复并复验显式保留带（d5_truebands/d2_truebands） |
| 05:13–05:26 | 显式保留带 252K 复验：均 3/3，但 TTFT 明显变差 → 模板统一 auto 1K/1K |
| 05:27–05:35 | 生成模板、报告、启动脚本；最终 `agent-balanced` 启动并 smoke |

## 1. 基准实验（`bench.py`）

| Tag | 配置/变量 | short dec/pre | code dec/pre | long dec/pre | GPU峰值 | RAM峰值 | 最低空闲 | 结论 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| b0_speed_h4096_base | H4096，PLE 关，Speed，P=1024，MTP3 | 61.1/136.9 | 77.4/885.2 | 59.5/1345.6 | 7303 | 15802 | ~314* | 旧风格基线；RAM 最小值记录 bug，按峰值估算 |
| b1_speed_h1536 | H1536 | 60.4/131.3 | 82.2/870.4 | 54.2/1349.4 | 7305 | 15940 | 174 | **噪声污染**（ASR 重叠）；无稳定收益/更紧 |
| b2_speed_h3072 | H3072 | 67.0/135.5 | 54.6/514.3 | 52.6/1312.9 | 7319 | 15834 | 280 | **噪声污染**；code 方差极大；不用于决策 |
| b3_speed_h6144 | H6144，PLE 关 | 61.7/133.1 | 78.4/895.0 | 56.9/1352.0 | 7303 | 15615 | 499 | 6G 可行 |
| b4_speed_h4096_pledirect | H4096 + PLE | 67.3/141.1 | 82.2/890.1 | 57.1/1350.8 | 7303 | 15613 | 501 | 4G+PLE 稳 |
| **b5_speed_h6144_pledirect** | **H6144 + PLE** | **64.9/149.0** | **80.8/903.9** | **57.7/1359.0** | **7303** | **15611** | **503** | **daily-speed 选中** |
| c1_speed_prefill512 | P=512 | 67.6/153.2 | 81.4/853.9 | 59.4/1197.1 | 7303 | 15609 | 506 | 长文 prefill −12%；拒绝 |
| c2_speed_prefill2048 | P=2048 | 61.6/132.9 | 71.5/1025.3 | 49.0/1386.4 | 7287 | 15603 | 512 | 解码降 12–15%；Speed 拒绝（Quality 保留 P=2048） |
| c3_speed_block64 | Block=64 | 61.4/138.6 | 82.3/931.5 | 57.2/1367.8 | 7293 | 15477 | 637 | 小胜；未全链路复验；可选微调 |
| c4_speed_mtp_none | MTP 关 | 58.8/158.2 | 64.5/920.2 | 52.3/1345.7 | 7305 | 15558 | 557 | MTP3 必留（代码 +25%） |
| c6_speed_draftheadq4 | `--draft-head-q4` | 51.4/115.8 | 81.3/883.6 | 57.4/1345.9 | 7269 | 15608 | 506 | 无收益；拒绝 |
| c7_speed_elastic_auto | `--elastic-headroom-mib auto` | 67.2/131.7 | 80.1/893.3 | 54.7/1362.6 | 7303 | 15604 | 510 | 与显式 128 无稳定差异；保留显式 |
| c8_speed_defer0 | `--defer-rank 0` | 38.7/72.6 | 82.5/905.1 | 58.8/1358.7 | 7315 | 15511 | 603 | 短对话严重退化 + 近似；拒绝 |
| d5_balanced_h6144 | H6144，24K+3K，P=1024，CacheMin 2048，3 会话，**auto 带** | 57.6/147.6 | 77.5/873.1 | 52.1/1294.4 | 7297 | 15802 | 312 | **agent-balanced 选中** |
| d5_balanced_truebands | 同上 + 显式 4K/4K | 68.4/141.3 | 77.0/880.9 | 56.3/1344.6 | 7297 | 15685 | 429 | 短/长文略好，但 252K 明显变慢（见 §4）；不采用显式带 |
| d2_quality_h6144_pledirect | H6144，32K+4K，P=2048，CacheMin 2048，3 会话，**auto 带** | 66.7/146.1 | 71.1/402.0 | 42.8/1329.5 | 7275 | 15805 | 309 | **longdoc-quality 选中**；code prefill 方差极大，不用于代码 |
| d2_quality_truebands | 同上 + 显式 8K/8K | 未重跑短基准 | — | — | — | — | — | 252K 变慢（见 §4）；不采用 |

* b0 的 `ram_min_free` 因早期 Sampler 记录为 max（bug）不可用；按 `total 16116 MiB - peak 15802 MiB` 估算约 314 MiB。基准脚本随后已修复为 min。

**未运行/不适用**：c5（window 8，被 `--window` 保留正则拦截）；c9（stage-ring，时间/风险）；`--prompt-cache`/`--conversation-cache*`（被 server 保留正则拦截）；`--kv q4_0/nvfp4`（Qwen4 前端仅 f16/q8_0）；DMTP（8GB 不适用）；`--cold-lut`/`--ram-experts-mib`（旧 poly1 已否决，本轮未再试）。

## 2. Agent 多轮（`agent_bench.py`）

| Tag | 配置 | 预热 | Turn1 TTFT / prefill | Turn2 TTFT / decode | Turn3 TTFT / decode | 备注 |
|---|---|---|---:|---:|---:|---|
| b5_speed_agent | Speed 12K | 无 | 50.17s / 237 | 0.527s / 47.5 | 0.536s / 47.5 | **冷启动未预热**；不用于对比 |
| b5_speed_agent_warm | Speed 12K | 2 | 10.63s / 1118 | 0.303s / 65.0 | 0.285s / 62.0 | 预热后正常 |
| d2_quality_agent | Quality 12K | 引擎已热 | 9.44s / 1262 | 0.329s / 56.3 | 0.374s / 57.0 | 前缀复用正常 |

## 3. Agent 长系统 25.6K（`agent_needle.py`，3 事实 K1/K2/K3）

| Tag | 配置 | 事实 | Turn1 TTFT / prefill | Turn2 TTFT / decode | Turn3 TTFT / decode |
|---|---|---:|---:|---:|---:|
| b5_speed_agentneedle | Speed 16K+2K | 3/3 | 75.99s / 338.5 | 1.56s / 49.4 | 1.074s / 47.7 |
| **d5_balanced_agentneedle** | Balanced 24K+3K auto | **3/3** | **31.17s / 828.2** | **0.379s / 93.8** | **0.309s / 64.5** |
| d2_quality_agentneedle | Quality 32K+4K auto | 3/3 | 54.95s / 467.8 | 2.391s / 45.3 | 0.609s / 39.3 |
| d5_balanced_truebands_agentneedle | Balanced + 4K/4K | 3/3 | 31.20s / 826.5 | 0.439s / 78.4 | 0.339s / 67.0 |

## 4. 长上下文三针（`needle.py`）

| Tag | 配置 | tokens | 结果 | TTFT | prefill | decode | GPU峰值 | RAM峰值 |
|---|---|---:|---|---:|---:|---:|---:|---:|
| b5_speed_needle138k | Speed 16K+2K | 138,477 | 3/3 | 146.3s | 948.7 | 33.6 | 7299 | 16057 |
| d2_quality_needle220k | Quality 32K+4K | 138,477 | 3/3 | 174.4s | 796.7 | 26.6 | 7275 | 16028 |
| b5_speed_needle252k | Speed 16K+2K | 252,203 | **2/3（K2 漏）** | 257.7s | 981.4 | 40.4 | 6703 | 15759 |
| d5_balanced_needle252k | Balanced 24K+3K auto | 252,203 | **3/3** | 241.5s | 1047.1 | 34.9 | 6715 | 15800 |
| d2_quality_needle252k | Quality 32K+4K auto | 252,203 | **3/3** | **210.6s** | **1201.9** | **38.2** | 6645 | 15950 |
| d5_balanced_truebands_needle252k | Balanced + 4K/4K | 252,203 | 3/3 | 351.7s | 719.0 | 28.0 | 6722 | 15811 |
| d2_quality_truebands_needle252k | Quality + 8K/8K | 252,203 | 3/3 | 272.8s | 926.9 | 28.6 | 6645 | 16059 |

**结论**：显式保留带只增加搬运，不提高召回；auto 为最优。252K 下 Speed 漏针，Balanced/Quality 3/3；Quality 最快但只适合长文。

## 5. 视觉（`vision_probe.py`）

| Tag | 模式 | 图片请求 | 3 形状/颜色 | 专家槽 before→after | 图片后文本 decode | 140s 空闲后 |
|---|---|---|---:|---|---:|---|
| b5_vision_cpu | CPU | 7.215s / TTFT 6.945s / 350 tokens / 12 out | 全对 | 3450 → 3450 | 42.8 | 无变化 |
| v1_overlay_vision | GPU Overlay | 8.801s / TTFT 8.428s / 350 tokens / 12 out | 全对 | 3450 → **1832** | **35.0** | 槽位 3189（92.4%），文本 72.6* |

* 空闲后文本 decode 与图片后不是同一请求，不能直接比较；关键看槽位恢复与图片后即时 decode。

## 6. 最终 smoke

| Tag | 配置 | 结果 |
|---|---|---|
| final_agent_smoke | `templates/agent-balanced.json` | `/health` ready 17.3s；expert_slots 3352 / cache 3855 MiB；短对话 1 次 decode 40.6、prefill 51.5（仅 1 warmup，仅作可用性冒烟，不作性能定论） |

## 7. 异常/修复记录

1. **`run_engine.ps1` 白名单缺 `SinkTokens/RecentTokens`**：初版 d5/d2 未传显式保留带，实际为 auto；发现后修复并做 truebands 复验；最终模板明确不用显式带。
2. **`bench.py` 的 `ram_min_free`**：初版用了 max（bug），已改为 min；b0 早期值改按峰值估算，其余 b1 之后均为 min。
3. **`agent_bench.py` 输出编码**：GBK 控制台打印 Unicode 负号崩溃；已 `sys.stdout.reconfigure(utf-8)` 并保存文本片段。
4. **`engine_ctl.ps1` 进程匹配**：最初按 `kvmem` 字符串匹配会误伤远调子代理的 ASR Python；已收窄为 `D:\KVMem\` 与引擎进程名。
5. **中文路径**：PowerShell 5.1 对 UTF-8 无 BOM 的中文脚本/路径会乱码；调优工作目录改用 ASCII `D:\kvmem-tuning`，交付文档再复制回中文工作区。
6. **tar 长路径提取失败**：zip 内 Python 运行时路径超 260 字符，bsdtar 无法建父目录；改用 WinRAR 解压成功。
7. **GitHub 直连限速**：官方 zip 直连降到 ~0.3–0.5 MB/s；改用镜像并做 SHA256 校验（与官方一致）。

## 8. 控制台集成与监控修复（06:25–06:55 追加）

用户反馈：模板能跑，但控制台监控（`127.0.0.1:18199/monitor/`）读不到数据。定位：控制台只管理自己启动的服务；旧 `start-*.bat` 直调 `start-backend.ps1` 的进程不在控制台状态里。

| 时间 | 动作 | 结果 |
|---|---|---|
| 06:28 | 确认 18199 控制台进程（`local-console.py`），18200 无监听；截图显示「当前运行服务 未启动」 | 监控无数据原因确认 |
| 06:30 | 备份并修改 `D:\KVMem\scripts\launcher\config.py`：`NATIVE_SWITCHES['polystrata']` 加入 `--ple-direct` | 控制台预览通过：native args 与调优模板完全一致（Budget 24576/Reserve 3072/Host 6144/sessions 3/cache-min 2048/auto 1024/MTP3/CPU vision/`--ple-direct`） |
| 06:31 | 替换 `ui\monitor\launcher.js` 和 `ui\dist\monitor\launcher.js` 内置 PolyStrata 模板为三档（均衡/长文档/极速） | Node `--check` 通过；原文件备份 `backup\kvmem-orig\launcher.js` |
| 06:32 | 重启控制台（18199）；`console_ctl.py start` 用 Balanced 模板启动 | 14s `ready`；`/api/monitor/snapshot` 返回硬件/kvmem/active/recent；监控页「服务已连接」、GPU 6.8/8.0GiB、CPU、请求表 |
| 06:35 | `console_launch.ps1` 全流程测试（停旧→确保控制台→控制台 API 启动） | 16s `ready`；控制台仍存活；监控快照正常 |
| 06:46 | headless Edge 打开 `#config` | 截图/可访问性显示：模板已替换为「日常均衡（推荐）/ 长文档 256K / 日常极速」；服务就绪；参数锁定显示 Budget 24576、Reserve 3072、Host 6144、Context 262144 |
| 06:49 | 停止服务后，headless Edge 点击「日常均衡（推荐）」模板 | 草稿 `launch-draft.json` 精确为调优参数（含 ThinkingMode off、Vision CPU、MTP3、`--ple-direct`）；界面显示「模板已填入编辑区」 |
| 06:50 | headless Edge 点击「启动服务」，等待后切到 `#monitor` | 约 16s `ready`；监控页「服务已连接」，显示 GPU 6.8/8.0GiB、CPU、显存、请求表（0 请求时提示发送消息后显示统计） |
| 06:52 | 提取原版 `launcher.js`/`config.py` 到 `backup\kvmem-orig\` 作回滚 | 完成 |

**产物**：`logs\ui-config.png`（模板已替换+服务就绪）、`logs\ui-monitor.png`（4 条请求的监控数据页）、`logs\ui-monitor-e2e.png`（点击启动后监控页）、`logs\ui-applied.png`（模板已套用）、`logs\console-snapshot-*.json`、`logs\console-*.log`。
