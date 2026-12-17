# KVMem v0.20.poly2 / PolyStrata × Qwen4-35B-A3B 调优实验计划

- 日期：2026-12-17
- 目标机器：RTX 4060 Laptop 8GB（8188 MiB，驱动 616.64 / CUDA 13.4，PCIe 4.0 x8）+ i7-12850HX（16C/24T，8P+8E）+ 16GB DDR5-4800 单通道 + YMTC 512GB NVMe + Windows 11
- 模型：`D:\AI\qwen_model\Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00001-of-00002.gguf`（15.54 GB）+ `...-00002-of-00002.gguf`（11.52 GB，n-gram/PLE 表）+ `mmproj-BF16.gguf`（0.84 GiB）
- 引擎：KVMem **v0.20.poly2**（PolyStrata `v0.2.20-poly.13`，预编译发布包）
- 性质：**只读分析与实验计划**。本文件不启动、不修改 KVMem，不占 GPU，不动模型目录；执行阶段由获授权者按本计划操作。
- 证据级别约定：`[实测-旧]` = 旧 v0.20.poly1 本机同口径；`[发布]` = poly2 发布说明/仓库参考（**非本机实测**）；`[源码]` = 已解出的 poly2 发布包脚本/前端源码；`[待确认]` = 必须从 poly2 包内脚本、启动日志、`--dry-run` 或实机确认；`[设计]` = 本计划方案，未执行。

---

## 0. 结论速览（执行前先看这 12 条）

1. **旧基线不能直接当 poly2 基线**：poly1 是 `HostMiB 1536 + Prefill 512 + Budget 8K/1K + Keep 1K/1K + RetainedSessions 1 + Thinking off + Vision CPU + 无 MIRROR 控制`；poly2 内置预设是 `HostMiB 12288（必须改）+ Budget 16K/2K 或 32K/4K + Prefill 1024/2048 + Keep auto 或 8K/8K + RetainedSessions 2/4 + Thinking on/medium + Auto-Vision overlay + STRATA_POLY_MIRROR=0 + elastic headroom auto`。**每个维度都变了**，必须重冻基线。
2. **最大的未知/最大杠杆：HostMiB**。旧结论 `1536 最快` 是在 poly1 内存布局下、16GB 单通道与 n-gram/PLE 页缓存争抢时得到的（旧发布称启动 0 MiB 预锁页；poly.13 的全量冷专家镜像与 poly2 的 `STRATA_POLY_MIRROR=0` 是新引入的，**不能把旧差异简单归因于 MIRROR**）。poly2 默认 `STRATA_POLY_MIRROR=0` 以消除 Windows 10+ GiB 共享显存锁页与内存抖动，并明确对 6–8GB+16GB 推荐 `HostMiB 4–6 GiB`。**1536 vs 2048 vs 3072 vs 4096 vs 6144 必须作为第一轮实测**，不能直接照抄发布说明，也不能直接沿用 1536；MIRROR=1 仅作高风险对照，不预设为候选。
3. **poly2 内置预设的真实值（源码）**：Speed = `Budget 16384 / Reserve 2048 / Prefill 1024 / RetainedSessions 2 / Thinking 8192 cap / auto Keep(1024+1024) / CacheMin 0 / MTP 自动 3 / Vision 自动`；Quality = `Budget 32768 / Reserve 4096 / Prefill 2048 / Sink 8192 + Recent 8192 / CacheMin 2048 / RetainedSessions 4（3 空闲+当前）/ Thinking 16384 cap / MTP 自动 3`；两者 `HostMiB` 继承 `12288`。**16GB 机器必须显式下调 HostMiB**。
4. **preset 的 SpeculativeMode 写的是 `none`，靠 UI 自动适配成 Qwen4 的 `MTP=3/adaptive`**；Vision 也写 `false`，靠 Auto-Vision 适配成 `overlay`。直接走脚本/API、不做模型体检时，可能**不会自动打开 MTP/视觉**。基线必须用 `--dry-run`/启动日志确认实际 argv 含 `--spec mtp --draft-tokens 3` 等，不能只看预设名字（kit 黄金法则 12）。
5. **Thinking 是口径断点**：旧探针/旧部署是 `Thinking off`；poly2 预设默认 `Thinking on + medium`（8K/16K 上限），发布基准是 `high` 思考。**性能 A/B 统一用 `ThinkingMode=off` 保持与旧口径连续；Agent/质量档的 thinking-on 单独评测**，两者不得混比。
6. **正确性门要改写法**：旧结果里同配置 greedy 的短/长/代码输出长度与 SHA 都不同（例：C1 两次启动 short 129–162 tokens、5 个不同 SHA；code 200 tokens 多 SHA），原因是自适应 CPU/GPU 专家放置改变了数值路径（仓库 32K 性能文档明确说明）。**端到端逐位/SHA 一致不可作为门**；改用「固定输入重复 5 次的输出分布 + 关键事实检查 + 3-needle 召回 + 代码围栏/截断检查 + 有损单独配对」。不得把噪声内的输出差异说成“无损”。
7. **旧结论中必须重测的**：HostMiB 1536 最优；Prefill 1024 否决；Vision overlay 有害；131K/256K 容量与速度；Agent 长程召回；`HostMiB 3072 才够 131K`；`--ram-experts-mib 5120`；`--expert-swaps 256`；`--vram-pool`/`--cold-lut`。**必须新增测试的 worker 新能力**：`--ple-direct`（PLE 表直读 NVMe，直接针对 16GB/PLE 墙）；`--draft-head-q4`（Qwen4 草稿 4-bit head，target head 不动）；可选 `--vram-physical`、`--draft-screen`、`--no-graphs` 负控。**可以保留为强先验的**：`MTP=3` 优于 `draft=2`；`threads=16` 优于 8/12；`q8_0` 是 KVMem 受支持路径下 Qwen4 的实用 KV 档（worker 原生有 q4_0/nvfp4，但 KVMem 前端不开放，见 §1.5）；无 lossy 开关默认关闭。
8. **NInfer 案例不可生搬**：NInfer 是 RTX 4080 SUPER 32GB + 96GB RAM、自研内核/CUDA Graph/DFlash2/全宽验证/rk4v4/有损验证 G；本机是 8GB + 16GB 单通道、预编译 `strata-poly.exe`（C++ 引擎无源码/无编译链）、仅内置 MTP≤3 且 **solo-only**、KVMem 受支持路径 Qwen4 只开 f16/q8_0、无 DFlash2 权重、无损失验证 G。worker 原生虽有 q4_0/nvfp4、BasinKV/lookahead、`--kv-resident`，但 KVMem 前端或保留或写死 0，**本轮不可用**（§1.5）。NInfer 的“内核迭代、验证位、4bit KV、有损投机”在本机**不可直接迁移**；可迁移的是方法（预算账、接受率/盈亏、命中率、会话恢复测法、按硬件冻结流程）。
9. **本机第一瓶颈不是 GPU 算力，而是 16GB 单通道内存 + NVMe 上 10.73GiB PLE 表 + 专家 host 驻留 + Host KV 的争抢**；旧报告 `--cold-lut`（工作集 9.1GB、系统仅剩 338MB）与 `--ram-experts-mib 5120`（长文 decode 腰斩至 26.9）都是这个墙的证据。GPU 峰值红线 7.5GiB，16GB 内存的红线更紧。**`--ple-direct` 是直接针对该墙的新候选**（worker help 实测；KVMem 前端未暴露但可经 WorkerArgs 传入，见 §1.5/E14），必须与 HostMiB 交叉测，不能预设它一定更快（unbuffered NVMe 读可能变慢，但可能释放 RAM/页缓存）。
10. **三档位建议方向（待实验定稿）**：A 日常均衡 = Speed 骨架 + HostMiB 由 E01 定 + `Thinking off` + MTP3 + Vision 按 E09 决定（优先验证 overlay，失败则 CPU/关）；B Agent/长文档 = Quality 骨架（32K/4K + 8K/8K + CacheMin 2048 + RetainedSessions 4）+ HostMiB 4–6G + 131K/256K 容量与 3-needle 召回 + Agent 工具轮；C 视觉 = A/B 骨架 + `Vision overlay` vs `CPU` 对照（旧 overlay 把专家槽 3444→1933 且 20s 不恢复，poly2 改为 120s 空闲自动卸载，必须等足 120s 再测恢复）。**E14 `--ple-direct` 与 E06c `--draft-head-q4` 作为增补项，先验证“是否被接受/是否与 KVMem 兼容”，再决定是否纳入档位**。
11. **现有工具已具备雏形**：工作目录已有 `bench.py`（short/code/long，GPU/RAM 采样、TTFT、hit_rate/pcie_share、SHA）、`agent_bench.py`（3 轮多轮）、`needle.py`（10%/50%/90% 三针）、`engine_ctl.ps1`/`run_engine.ps1`；并已有 `configs\b0_speed_h4096_base.json`、`logs\dryrun_b0.txt`、`logs\stratapoly-poly2-help.txt`（worker `--help` 原文）。**需补丁**：`ram_min_free` 截至本计划写作时用 `max()`（应为 `min()`；若执行者已修补以最新为准）；补采 `prefill_compute_ms`/`kvmem_ms`/`reused`/`prompt_read`/`planned_cached_tokens`/`actual_cached_tokens`/`drafts_offered`/`drafts_accepted`；Agent 增加跨轮 needle 召回；补视觉与长上下文/256K 探针；`--max-tokens` 与 thinking 分开。**当前 b0 是“旧风格安全基线”（Host 4096、Thinking off，另加 Vision true CPU、RetainedSessions 1、headroom 128），不是 Speed 预设原样（Retained 2、auto headroom、Vision 自动/off，且预设 Host 12288/Thinking on）；详见 §5.0，报告不得把它写成“poly2 默认”。**
12. **停止条件**：连续两轮无超过噪声底的收益 → 停该方向；任何配置触发 OOM、驱动重置、整卡 >7.5GiB、系统可用内存 <0.8GiB 持续、或关键质量门失败 → 立即回滚不做候选；所有“推算/发布参考”不得写成实测。4bit KV、BasinKV、layerwise、内核迭代、c8 不在本轮范围（除非前端/源码未来开放）。

---

## 1. 范围、证据与已知事实

### 1.1 已通读的证据源

| 来源 | 路径 | 用途 |
|---|---|---|
| kit 总纲与反模式 | `D:\AI\engine-tuning-kit-20261216\skills\inference-tuning-playbook\` | 基线、A/B、噪声、门、验收 |
| 投机解码 | `skills\speculative-decoding\` | 接受率/盈亏式、K/min-p、有损档要求 |
| 4-bit KV | `skills\rk4v4-kv-quantization\` | 4bit KV 的适用条件与质量门（本项目用于判断“不可迁移”） |
| 会话水合 | `skills\session-hydration\` | 冷启 vs 水合、命中/重算、SHA、带宽账 |
| 主机内存分层 | `skills\host-memory-tiering\` | 显存账、专家缓存、Host KV、线程、chunk |
| 内核快筛 | `skills\kernel-iteration\` + `tools\kernel-iter\` | 逐位门、快慢筛、probe 协议（本项目用于判断“不可做”） |
| 模板 | `templates\baseline-record.md`、`ab-experiment-log.md`、`vram-budget.md`、`release-checklist.md` | 交付字段清单 |
| 旧 poly1 报告 | `C:\Users\werner\WorkBuddy\spaces\2026_11_17_09-32-06\qwen4_tuning\REPORT.md` | 旧基线、已否决项、噪声与风险 |
| 旧配置/结果 | 同目录 `configs\`、`results\`、`bench.py`、`longctx.py` | 旧实测的原始行与统计 |
| poly2 发布说明 | `reference\poly2_release_notes.md`（= GitHub v0.20.poly2 release body） | poly2 变更、发布基准、推荐 HostMiB |
| poly2 包内源码/脚本 | `scratch\poly2-src\kvmem-v0.20.poly2\`（从 `D:\AI\download\kvmem-v0.20.poly2-nvidia.zip` 选择性解出，只读分析） | 预设真实值、默认值、自动适配、MIRROR、CacheMin、指标字段 |
| 仓库参考文档 | `reference\README.md`、`scripts_windows_*.ps1`、`docs_polystrata-32k-performance-20261024.md`、`docs_graph-recall.md`、`docs_layerwise-recall.md` | 当前 master 的 knob/召回语义；**部分能力可能领先于 poly2，须以包内脚本为准** |

说明：`reference\` 里的 `scripts_windows_*` 是仓库 master 版；包内 `scripts\windows\*` 已单独核对（见 §8），两者在 preset 相关字段上目前一致；凡 master 独有（如 layerwise、DeviceProfile 对 PolyStrata 的暴露）不得直接用于 poly2，必须再确认。

### 1.2 本机与旧基线（[实测-旧]）

| 项 | 数值 |
|---|---|
| 旧引擎 | KVMem v0.20.poly1 / PolyStrata（`D:\kvmem-v0.20.poly1`，现已不在盘上） |
| 旧日常档 | `HostMiB 1536`、线程 16、`Budget 8192 / Reserve 1024`、`Prefill 512`、`MTP=3 adaptive`、`q8_0`、`ThinkingMode off`、`Vision CPU`、`RetainedSessions 1`、`Sink/Recent 1024/1024`、`elastic headroom 128 / physical reserve 512`、`expert-swaps 128` |
| 旧日常实测（C1/C1 repeat，2 预热+5 次，贪心率） | short 55 tok：decode **54.5–63.2**，prefill 107–166，TTFT 0.3–0.5s；code 3033 tok：decode **62.1–68.9**，prefill 574–610，TTFT 5.0–5.3s；long 7287 tok：decode **56.6–59.9**，prefill 766–836，TTFT 8.7–9.5s；整卡峰值 **6.20–6.45 GiB** |
| 旧干净基线 P1（HostMiB 4096） | short/code/long decode 47.1 / 56.4 / 58.0；prefill 88 / 526 / 756；峰值 6.20–6.45 GiB |
| 旧长文 HostMiB 3072 | 131,263 tok prompt：prefill **395.4 tok/s**、TTFT **332.6s**、decode **26.9 tok/s**，开头定位题正确 |
| 旧 52K HostMiB 1536 | 52,326 tok：prefill 442.6、TTFT 118.5s、decode 27.3；HostMiB 1536 在约 127K 被拒（HTTP 400 `KVMem request exceeds Host payload capacity including state and replacement margin`） |
| 旧视觉 | GPU overlay：图片请求 14.7s，专家槽 **3444→1933（−44%）**，等待 20s 未恢复，文本 decode **19.4**；CPU：图片请求 25.7s（视觉预填 18.5s，441 prompt tokens），专家槽 3444 不变，峰值 6.68GB，文本 **54.8** |
| 旧显存/内存 | 整卡峰值 6.20–6.45GiB；expert cache 3943MiB / 3444 槽；`vram_free 58MiB`；进程私有提交 ~7.7GB；空闲系统可用 ~7.8GB；64K 上下文系统占用 9.9–12.1GB；128K prompt 后 ~15.0GB（接近 16GB 上限）；页面文件在 C（~2GB 在用，峰值 4.5GB） |
| 旧噪声 | 同配置两次重启中位数差 short −14%、code −10%、long −6%；重启间 ±10–15%；short prefill 在同一配置内 37–186 tok/s 剧烈波动；greedy 输出长度/SHA 也不稳定（见 §2.4） |
| 旧模型权重构成 | `per_layer_token_embd`（Shard 2）10.73 GiB；路由专家（256×41，top-8）11.70 GiB；attention/SSM/indexer 0.99 GiB；token_embd+output 1.34 GiB；shared/router/norm 0.42 GiB；mmproj 0.84 GiB；合计 25.19 GiB |

### 1.3 poly2 变更与发布基准（[发布]，非本机实测）

- 底层 PolyStrata `v0.2.20-poly.13`；解码期预填充暂存显存回收（`two_scratch_`）；自适应 WDDM 显存借用 `auto`；Speed 默认 `MTP=3 / Prefill=1024`，Quality `Prefill=2048`；默认 `STRATA_POLY_MIRROR=0`（消除 Windows 10+ GiB 共享内存锁页与内存抖动）。
- 发布基准（RTX 5050 Laptop 8GB 35W + `UD-Q4_K_M`，5 轮 32K→256K 续读，Q8_0 KV，16K/2K，`STRATA_POLY_MIRROR=0`，high 思考，每轮 160 tok，第 6 轮 256K 三针）：
  - 256K 续读 prefill **950.8 tok/s**（同参数 772.7 vs poly1 374.5；2.06×–2.54×）；64K–256K 四轮稳态 prefill 949.7；
  - 64K–256K 稳态 decode **49.53 tok/s**（同参数 48.69 vs poly1 40.73，+19.5%–21.6%）；
  - 32K 首轮冷启 decode 42.36（同参数 45.37 vs poly1 25.92，+63.4%–75.0%）；
  - 256K 三针召回 3/3，TTFT 2.71s；峰值显存 **7.13 GiB**，`ramP` 0 次（poly1 6.66 GiB / 116 次）。
- 质量档（`32K/4K, 8K+8K, P=2048, auto headroom, MIRROR=0`）52.3K 驱逐针召回：prefill 1120.9 / decode 37.0；共享显存 572 MiB。
- 6–8GB + 16GB 内存推荐：`GSQ IQ2_S/Q2_K_XL/IQ3_XXS`，**HostMiB 4–6 GiB**；保持内置 `MTP=3`（不开 DMTP）；8GB NVIDIA 自动 `GPU Overlay`，6GB/AMD 自动 `CPU`。
- 发布基准**不是**本机基线：显卡不同（5050 35W vs 4060 Laptop）、量化不同（UD-Q4_K_M 32.8GiB vs GSQ IQ3_XXS 25.2GiB）、thinking 不同（high vs 旧 off）、HostMiB 未明示、驱动/供电不同。只能作方向与上限参考。

### 1.4 poly2 包内实测到的“真实默认值”（[源码]，务必据此设基线）

来自 `scratch\poly2-src\kvmem-v0.20.poly2\ui\dist\monitor\launcher.js` 的内置预设：

| 参数 | Speed（`polystrata-default`） | Quality（`polystrata-quality`） |
|---|---|---|
| Context | 262144 | 262144 |
| Budget / Reserve | 16384 / 2048 | 32768 / 4096 |
| HostMiB | **12288（继承 commonPreset）** | **12288（继承）** |
| Prefill | 1024 | 2048 |
| SinkTokens / RecentTokens | 空 → auto（对 16K/32K Budget 自动算得 1024/1024） | **8192 / 8192（显式）** |
| CacheMinTokens | 0 | **2048** |
| RetainedSessions | 2（1 空闲+当前） | **4（3 空闲+当前）** |
| ThinkingMode / Budget / Effort | on / 8192 / medium | on / 16384 / medium |
| PreserveThinking | true | true |
| SpeculativeMode / DraftTokens / Policy | **none / 0 / fixed** → Qwen4 由 `adaptPolyModelDefaults` 自动改成 **mtp / 3 / adaptive**（DMTP 需 ≥10GB 且本地有 DMTP 权重；本机 8188MiB 不触发） | 同左 |
| Vision / Residency | false / cpu（common）→ Auto-Vision 在 `vision_auto_ready` 且单卡 NVIDIA、VRAM ≥7168MiB 时改成 **true / overlay** | 同左 |
| KvType | q8_0 | q8_0 |
| VramReserveMiB | 256 | 256 |
| WorkerArgs | `--elastic-experts-headroom --elastic-headroom-mib auto --elastic-physical-reserve-mib 512` | 同左 |

自动适配（[源码] `launcher.js`）：`adaptPolyModelDefaults` 仅在控制台体检后运行；它把 qwen4exp 的 `SpeculativeMode` 从 `none` 自动置为 `mtp/3/adaptive`（无 DMTP 权重或 VRAM<10240），把 Vision 自动置为 overlay（VRAM≥7168、单 NVIDIA、非 HIP、worker 支持、`vision_auto_ready`）。**HostMiB 没有自动下调逻辑**；`ThinkingMode` 也不自动改。

其他已确认的启动/运行行为（[源码]）：

- `Prefill` 会被 `Reserve` 截断：`effective = floor(min(Prefill, Reserve)/Block)*Block`（`token-settings.ps1`）。即 `Budget 8K/Reserve 1K` 时无法真正跑 P=2048；测 P 扫参时必须固定并满足 `Reserve ≥ Prefill`。
- `SinkTokens + RecentTokens ≤ Budget`；否则启动报错。`Budget 16K` 下 `8K+8K` 恰好占满、无动态历史，不建议。
- `CacheMinTokens` → `--cache-min-tokens`（PolyStrata）/`--kvmem-cache-min-tokens`，help：**“Minimum complete restorable history to retain; 0 disables filtering”**；Quality 的 2048 用于保留 ≥2048 token 的完整可恢复历史，避免 Claude Code 之类小侧请求/标题摘要把主会话挤掉（仓库 harness 提示 #6463）。**注意**：KVMem 前端把 native `--prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0` 写死，native conversation cache 的 `--conversation-cache-min-tokens`（默认 1024）与 `STRATA_POLY_CONV_DISK_*` 在本路径不生效；`CacheMinTokens` 是 KVMem 自己的 `--kvmem-cache-min-tokens`。见 §1.5。
- `RetainedSessions` help：**“1..16 retained histories including the GPU owner; N>1 requires reuse”**；Quality 的 4 = 3 空闲 + 当前，Speed 的 2 = 1 空闲 + 当前。
- `STRATA_POLY_MIRROR`：`tools\polystrata\server.py` 在子进程 env 里写 `os.environ.get("STRATA_POLY_MIRROR","0")`，注释明确“默认 0 防止 poly.13 全量 pinned 冷专家镜像锁 10+ GiB Windows 共享显存/不可分页内存；显式 =1 仍可 opt in”。**对照实验只需在启动前设环境变量 `STRATA_POLY_MIRROR=1`**。
- `STRATA_FATTN=1`、`STRATA_FDEC=1` 默认写入子进程 env；`STRATA_ROUTE_TAIL_SKIP` 启动默认置 0（关）；`STRATA_ROUTE_TAIL_SKIP=7` 是“跳过冷专家”的有损加速（“answers can change slightly”），默认关，不进入三档默认。
- KV：**受支持的 KVMem 路径**对 Qwen4 只允许 `f16 / q8_0`（`--kv-type` choices；q8_0 的 help 注明“slightly different answers”，旧基线即 q8_0）。worker 原生 `--kv` 支持 `q4_0`（4-bit KV；配 `--kv-resident` 可减 47% Host/PCIe）与 `nvfp4`（Qwen4 CUDA SM80+，576 B/cell，约比 q8_0 少 47% KV VRAM），但 KVMem 前端的 `--kv-type` 不接受、`--kv` 被保留禁止；**4bit KV 在受支持的 KVMem 路径不可用**；直连 worker 需放弃 KVMem 前端/监控，超出本轮。详见 §1.5。
- MTP：drafts 0..3，**solo only**，batch=false，batch 回退普通 decode；`Concurrency>1` 时 MTP 不生效（旧文档亦同）。本机单用户桌面，`Concurrency=1`。
- DMTP：qwen4exp only、1..7、solo、需 `config.json+model.safetensors` 目录；本机无权重且 8GB 不自动开；**不纳入本轮**。
- Vision overlay：单卡 NVIDIA、`--vision-elastic`；服务内部 `elastic_idle_s` 默认 **120s**，到时停止编码器并让 expert cache 收回显存（日志 “the expert cache took its VRAM back”）；CPU 视觉 `CpuVisionIdleSeconds` 默认 300s。
- 监控/指标字段（[源码] `serve\server.py`、`kvmem_monitor.py`）：
  - `/metrics.requests[]` / history：`prompt_tokens`、`prompt_read`、`prompt_total`、`reused`、`planned_cached_tokens`、`actual_cached_tokens`、`cache_source`、`restore_path`、`prompt_ms`、`decode_ms`、**`prefill_compute_ms`**、**`kvmem_ms`**、`kvmem_restore_ms`、`kvmem_paging_ms`、`kvmem_checkpoint_ms`、`kvmem_recall_ms`、`decode_tok_s`、**`hit_rate`（专家缓存命中）**、**`pcie_share`（走 PCIe 的路由专家占比）**、`drafts_offered`、`drafts_accepted`、`finish`、`output_tokens`、`ram_blobs`、`file_blobs`。
  - 日志 `done: N tokens in X s (Y tok/s) ... expert cache Z% hit (+P% of routed experts over PCIe)`。
  - 监控面板把“纯 prefill 计算”与“KVMem 耗时（恢复/换页/驱逐/检查点/召回刷新）”分开显示；仍保留端到端有效 prefill 指标。

### 1.5 worker `--help` 与 KVMem 前端差异（2026-12-17 03:45 实测；必须分清“引擎支持”与“KVMem 路径可用”）

`logs\stratapoly-poly2-help.txt` 是 worker `--help` 原文，`tools\polystrata\server.py` 是 KVMem 前端。**worker 能力 ≠ 本轮可用**；下表是新增的关键判定（其余常规参数见 §8）：

| worker 选项/能力 | worker `--help`（引擎能力） | KVMem 前端（`tools\polystrata\server.py`） | 本轮判定/动作 |
|---|---|---|---|
| `--kv q4_0` / `--kv nvfp4` | 原生支持：q4_0 = 4-bit KV（`--kv-resident` 下 Host/PCIe 足迹小 47%）；nvfp4 = Qwen4 CUDA SM80+，576 B/cell，KV VRAM 约比 q8_0 小 47% | `--kv-type` choices 仅 `f16,q8_0,int8,int8k,fp8`；`--kv` 在 WorkerArgs 保留正则内（`kv(?:=|$)`）→ 传了会报错；前端固定传 `--kv q8_0` | **受支持 KVMem 路径不可用**；不要把 q4/nvfp4 写入配置；直连 worker 超出本轮；若未来前端开放，按有损长文实验（质量/召回/容量/prefill 代价）单列 |
| `--basinkv` / `--kv-sparse`（BasinKV 稀疏 KV 卸载） | 原生支持 qwen4exp：固定 FP16 热 slab（默认 2048 tok/层），全历史卸载到 pinned RAM + GPU block 摘要索引；`--basinkv-qsa` 用模型自身 QSA indexer（eager decode、无 CUDA graph）；host KV int8/wht_int4；含 lookahead prefetch 语义 | **保留**（WorkerArgs 禁止）且未暴露 | **本轮不可用**；KVMem 自己管理 KV/检索；不要试图绕过；在 §9 里作为“引擎有类似能力但 KVMem 路径不开放”的证据 |
| `--kv-resident N` / `--kv-whole` | 原生：attention cache 部分/全部驻留 VRAM，其余从 host RAM 流式读取；`--kv-whole` 启动即占满上下文 | `--kv-resident` **保留**且未暴露；`--kv-whole` 未暴露/未保留（可传但无 KVMem 语义保证） | **不作为候选**；旧报告未测；KVMem 已有 Host KV/检索；不要与 `HostMiB` 混用 |
| `--ple-direct` | 原生 opt-in：qwen4exp 的 PLE n-gram 表按行直接从磁盘读（Direct n-gram row reader；unbuffered、~100MB row cache、SSD keep-alive），替代 host 映射整张 10.73GiB 表 | 未暴露、**不在保留正则** → 可经 `WorkerArgs` 传入 | **高价值新候选 E14**：可能改变 16GB/PLE 页缓存/HostMiB 的最优；必须 dry-run/实测确认被接受且与 KVMem 兼容；与 `HostMiB` 交叉测 |
| `--ple-gguf PATH` | 指定另一个 qwen4exp PLE 表 GGUF | 未暴露、未保留（可传） | 本机 00002 已在；不需要；记录为未用 |
| `--draft-head-q4` | opt-in：qwen4exp DFlash2/MTP 的 4-bit Q4_0 草稿 LM head 副本（target head 不动；CUDA/HIP） | 未暴露、未保留（可传 WorkerArgs） | **候选 E06c**：最接近 NInfer“草稿头压缩”的可迁移项；只影响草稿成本/接受率，不改 target 头；需验证 decode/接受率/峰值 |
| `--draft-screen` | opt-in：通用 2-bit shortlist + exact rescoring draft head（全 248K 词表；DFlash2/DMTP/MTP；target head 不动；**+160MiB VRAM**） | **已暴露**（`DraftScreen` → `--draft-screen`；需 MTP/DMTP） | **可选 E06d**：8GB 上 +160MiB 会挤专家缓存，须看峰值/命中；不确定时不启用 |
| `--mtp-window N` | 1..`--window`；Qwen4 在 `--window>=8` 时默认 8，否则 4；4=legacy rollback | 前端固定 `--window = 1 + DraftTokens`（MTP3 → **4**）、`--lookup 0`；`--mtp-window` 未暴露（可传但有效范围 1..4） | KVMem 下 MTP3 实际 window=4；**无法得到 window=8**；不要把“8 草稿/验证位”写进本机计划；`--lookup 0` 也意味着 n-gram 查表草稿关闭 |
| `--no-graphs` | 逐 kernel 启动；默认按层记录 CUDA graph 并重放（**graph 默认开**） | 未暴露/未保留（可传 WorkerArgs） | 仅作负控（确认 graph 默认收益/排查重捕）；**无“开 graph”开关**；`GraphAlpha` 不是 CUDA graph |
| `--vram-physical` | opt-in：用 NVML 物理空闲 VRAM 定 expert cache/压力保护（而非 Windows DXGI budget，后者在 8GB 上约留 1GB 未用）；**仅建议给不驱动显示的 GPU** | 未暴露/未保留（可传 WorkerArgs） | **高风险可选 E15**：先确认 dGPU 是否驱动显示/是否 hybrid；旧 `--vram-pool` 否决不等于本项；若试，单次 + 峰值/共享显存监控，不默认 |
| `--ram-experts-mib` | N MiB 留给 VRAM 外专家（`-1` 全部；`-2` auto；默认：fit 则全放，否则 free-4GiB） | 前端**自动追加 `--ram-experts-mib -1`**（除非 WorkerArgs 显式给） | 默认就是“全进内存”；旧 E1 5,120 腰斩；E11 可对比 `-1`/`-2`/`5120`；不要以为未写就是 auto |
| `--prompt-cache` / `--conversation-cache-*` / `STRATA_POLY_CONV_DISK_*` | 原生 prompt 检查点（默认 6）/会话缓存（默认 off）/会话 SSD tier | 前端**写死 `--prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0`**；`prompt-cache`/`conversation-cache` 在保留正则内 | **KVMem 路径下 native prompt/conversation cache 全关**；`CacheMinTokens`/`RetainedSessions`/`--kvmem-disk-*` 才是 KVMem 的会话/SSD 层；E10 只测 `DiskPath`+`DiskMiB`（`--kvmem-disk-path/mib`），不测 conversation disk tier |
| `--kvmem-disk-path/mib` | — | 暴露为 `DiskPath`/`DiskMiB` → `--kvmem-disk-path/mib`；默认 `--disk-mib 0`；需 path + positive 同时 | **E10 canonical SSD 唯一入口**；旧模板 `DiskMiB:0`（未启用/旧报告未测）；D: 当前 ~34GB、C: ~4GB |
| `--expert-swaps` / `--threads` / `--stage-mib/ahead/ring/next/read-mib` / `--cpu-share` | `--expert-swaps` 默认 64（最高 256，0=不换）；`--threads` 默认 70% 可用 CPU；`--stage-*`/`--cpu-share` 控制 prefill 专家暂存/CPU 分担 | 均未暴露、未保留（`expert-swaps`/`threads` 旧配置已用；`stage-*` 可传） | `expert-swaps 128`、`threads 16` 沿用旧值并 E06/E11 复核；`stage-*` 仅在有 prefill 证据时细调（E04/E11），不先动 |
| `--hc-fp8` | opt-in Qwen4 row-scaled FP8 Hyper-Connection（SM89+）；加载时量化 eligible HC 权重；默认 off | 未暴露、未保留（可传） | **有损/改精度项**：默认 off；不进入三档；若试需配对质量/长文 |
| `--tail-skip` / `--skip-weight` / `--route-top` / `--cache-bias` / `--defer-rank` / `--cold-q2-lut` / `--cold-lut` / env `STRATA_ROUTE_TAIL_SKIP` | 均为“跳专家/有损/异步/2-bit”等 opt-in；`--cache-bias` 仅 qwen35moe/Inkling；`--defer-rank` 旧称非字节级一致；`--cold-lut` 旧实测 OOM | 部分暴露/可传；默认全关 | **默认全关**；不进入三档；若做，独立 tag + 配对质量 + 默认关闭；`--cold-lut` 不再重复（旧已 OOM） |

**结论**：本轮受支持的调优面是 L1 配置 + L2 运行时 + L3 内存分层（HostMiB、Budget/Reserve、Prefill、Keep、CacheMin、RetainedSessions、elastic、ram-experts、expert-swaps、threads、`--ple-direct`、`--draft-head-q4`、Vision、SSD），不是 4bit KV、不是 BasinKV、不是内核。`--ple-direct` 与 `--draft-head-q4` 是 worker help 新发现、需先验证的高价值项；其余 worker 特性若前端不开放，不在本轮硬试。

---

## 2. 必须遵守的实验口径（从 kit 提炼并适配本机）

### 2.1 基线冻结（kit `inference-tuning-playbook` §0 + `baseline-record`）

- 每次优化前先冻结并落盘：引擎版本/zip SHA/worker SHA；模型两片+mmproj 大小/SHA；KV 格式与容量；全部启动参数；GPU/驱动/CUDA/CPU/内存/磁盘/后台进程；负载探针与采样；红线；是否允许有损。
- **只认实际生效**：以 `describe-launch-json.ps1`/`start-backend.ps1 -DryRun` 的 `effective_parameters`、`native_argv`、启动 banner（`KVMEM_SCORING`/`KVMEM_LIMITS`/`KVMEM_KEEP`/`KVMEM_BLOCKS`/`[strata] ... expert cache ...`/`ready:`/`done:`）为准。标签/预设名不算证据。
- 基线必须是**同卡、同模型、同探针、同 thinking、同采样、同 warmup、同背景**的一组数字；旧报告数字只在“旧口径参照”列出现，不参与新 A/B 的差值。

### 2.2 同口径 A/B（适配“改参数必须重启”的现实）

- 大多数 knob 是启动期参数（HostMiB、Budget、Prefill、MTP、Vision、Mirror、RetainedSessions、CacheMin、Threads…），**无法在同进程内交错 ABBA**。因此采用 **boot 级配对 ABBA**：
  - 筛选：每臂 1 次启动，2 次预热 + 3 次测量/探针；按同配置重复的噪声底判断，只淘汰明显输家，**不封王**。
  - 确认：`A1 → B1 → B2 → A2` 四次启动（每臂 2 次启动），每次 2 预热 + 5–6 测量；端到端建议 2–3 次启动/臂、6 次测量/探针；长上下文/视觉每臂 2–3 次请求。
  - 每臂固定：同一探针顺序、同一 warmup、同一会话状态（新会话/清空状态；旧服务先停；端口独占）、同一后台、同一电源计划/插电、同一时间窗口；记录 GPU 温度/频率（若可得）。
- **同一启动内的 ABBA 只用于请求级变量**（如 thinking on/off 若按请求可调、最大输出长度、needle 位置/轮次）；启动期 knob 不以“同会话”名义混用。
- 统计：
  - 以**启动为单位**汇总（先算每次启动的探针中位数，再跨启动取中位/p10/p90）；同时保留逐请求原始值。
  - 主指标中位数；同时报 p10/p90/min/max；稳健胜 = 候选 p90 < 基线 p10（或等价不重叠），或候选中位 > 基线中位 + 噪声底且至少在 2 次独立启动同向。
  - 配对符号胜率 <0.55 判 `suspect`，加样本；不要用单对 A/B 差值当噪声底。
  - 噪声带内只写“未证明差异”，不写“等价/中性”。
- 记录所有启动（含失败/被中止/OOM）；失败启动也是证据，不能从台账里消失。

### 2.3 噪声与重复

- 先做 P0 噪声底：同一基线配置 2 次独立启动 × 5 次/探针；计算每个指标（short/code/long 的 decode、prefill、TTFT；GPU/RAM 峰值；expert hit；draft 接受率；长文 prefill/decode；needle 通过率）的启动间离散度。
- 旧先验：重启间 ±10–15%；short prefill 37–186（同配置）→ **short 的 prefill tok/s 不作为主判据，用 TTFT + 监控纯 prefill**；code/long 的 decode 相对更稳；长文 decode 旧值 26.9–27.3 在 52K/131K 都很低，须与新值同口径。
- 样本：快筛 n≥3；确认 n≥6；长上下文/视觉 n≥3；Agent 每 session 3 轮 × ≥2 session；有损/质量配对 n≥百题级（若做，见 §2.4）。
- 标记：stall/preempt/后台抢占；若某次启动出现其他进程/编译/系统更新，整次标记 `NOISY` 重跑；>20% 暂停出结论。
- 同配置输出不稳定的处理见 §2.4：先在基线测出“输出分布”，不要把输出 SHA 差异当性能噪声。

### 2.4 正确性/质量门（关键适配）

**事实**：[实测-旧] 同配置 greedy 输出就不逐位一致（C1 两次启动 short 129–162 tokens/5 个 SHA；code 200 tokens 多 SHA；long 68–70 tokens 多 SHA）；[源码/仓库] `docs_polystrata-32k-performance-20261024.md` 明确：“MTP accepted/offered counts and generated output IDs also differ between runs because adaptive CPU/GPU expert placement changes numerical paths.”

因此门分四层，任何一层不过都不算通过：

1. **可用性硬门**：`/health` 200；请求 `finish` 为 `stop` 或期望的 `length`（不是 `error`/`disconnect`）；无 OOM/驱动重置/连续重试；无 “request exceeds Host payload capacity”（除非在测容量边界并记录）；无空输出/NaN/异常截断。
2. **输出质量门（无损语义）**：
   - 固定探针（short/code/long）每条请求记录：长度、SHA、关键事实清单检查（short：3 个原因；code：总体功能+关键步骤+风险；long：3 点主旨；longctx/needle：3/3 精确代号；Agent：指定事实/代号）；任何关键点失败即 fail。
   - 同配置 5 次输出作为“输出分布基线”；候选必须在**同一分布/同一关键点通过率**内；不得用单次 SHA 相等宣称无损，也不得用噪声内差异宣称等价。
   - 代码任务检查：围栏闭合、无中途截断、达到 `max_tokens` 时标明 `length` 并人工/规则检查；不把“答案变短”造成的 decode 虚高当收益。
3. **有损/改数学项单独门**（默认关闭）：**q8_0 KV 本身也不是相对 f16 的无损档**——worker help 明说 q8_0 “slightly different answers”；旧基线全程 q8_0，故本轮以 q8_0 为参照，**不宣称“相对 f16 无损”**；任何 f16 对照单独标“KV 精度变化”。此外 `q4_0`/`nvfp4`（worker 原生支持、KVMem 前端不可用，§1.5）、`--hc-fp8`（Qwen4 HC FP8）、`STRATA_ROUTE_TAIL_SKIP>0`、`--defer-rank`（旧文档称非字节级一致）、`--tail-skip`/`--skip-weight`/`--route-top`/`--cold-q2-lut`、若 future 支持的其他 lossy：必须单独开关、单独 tag、配对质量集（百题级或等价的固定任务集）、记录翻转样本、默认不进三档；关闭时与严格档行为等价需验证。本机旧报告未启用任何此类开关；本轮默认同样全关。`--draft-head-q4`/`--draft-screen` 只动草稿头（target head 不动），仍属“草稿侧改动”，需验证输出/接受率与峰值，不当作 target 无损证据。
4. **确定性/边界**：
   - 同配置重复 5 次：记录 SHA 集合、长度集合、关键点通过次数；确定“哪些探针可做哈希门、哪些只能做质量门”。
   - 边界输入：空/极短 prompt、超长（131K/256K）、重复文本、特殊 token/中文、`max_tokens` 边界；至少验证不崩、不空、不截断错误。
   - 若需要严格逐位：只有在关掉自适应/固定专家放置的确定性模式下才有意义；本机未确认存在该 knob，故不把逐位作为端到端门（不要伪造）。

### 2.5 显存/内存/磁盘预算（红线）

| 资源 | 红线（暂定，P0 后校准） | 口径/说明 |
|---|---|---|
| 整卡显存峰值 | **≤ 7.6 GiB**，目标 ≤ 7.5 GiB（旧峰值 6.20–6.45；红线 7.5；留 ≥0.6–0.8GiB） | `nvidia-smi --query-gpu=memory.used` 0.25–0.5s 采样整卡；同时记录进程口径、`vram_free_mib`、`expert_cache_mib`/`expert_slots`；若 WDDM shared 明显增长或峰值触 7.9–8.0GiB，视为挤爆/换页，fail |
| 系统内存 | 请求期间**可用内存 ≥ 0.8 GiB**（目标 ≥1.0GiB）；空闲可用 ≥1.5GiB；不出现持续硬缺页/页面文件抖动 | `GlobalMemoryStatusEx` 采样；同时记录 `ram_peak_mib`、`ram_min_free_mib`（**必须取 min**）、进程私有提交/工作集、页面文件使用（旧 128K 后系统 ~15.0GB，页面文件峰值 4.5GB） |
| 主机 KV HostMiB | 显式设置；A 档以 E01 定；B 档 4–6G；不得在 16GB 上直接留 12288 默认 | `HostMiB` = 活动+空闲历史共享的原生 KV 硬预算（不含模型/统计索引等，UI 帮助文本） |
| GPU KV Budget/Reserve | 显式；`Reserve ≥ Prefill`；`Sink+Recent ≤ Budget` | Speed 16K/2K；Quality 32K/4K；旧 8K/1K 作为候选 |
| 磁盘 | D: 剩余 ≥2GiB（建议 ≥4GiB）；SSD 缓存预算 ≤2048–4096MiB 且先确认；C: 页面文件余量；不写模型目录 | 旧报告时 D: 余 ~15GB；**本计划写作时实测 D: free ≈34.3GB、C: free ≈4GB**（执行前复测）；`DiskPath` + `DiskMiB` 同时给才会启用；PolyStrata `--disk-mib` 默认 0（旧模板 `DiskMiB:0`，旧最终配置未启用 SSD；旧报告未测） |
| 视觉 | 单独记录 `VisionResidency`、图片请求时峰值、专家槽/缓存变化、空闲卸载后恢复 | overlay 借显存 0 闲置；CPU 走内存；不可只看文本空闲值 |

### 2.6 验收与判定（kit 五阶段 + 正负控/停止规则）

- **先门后优化**：可用性/资源红线/质量门先过，再谈性能；任何性能收益不得抵消质量或红线失败。
- **正负控**（每次测量都要能“变红”）：
  - 正控：已知应胜的对照（例如 `HostMiB 1536` vs `4096` 预期至少不差；或 `MTP=3` vs `MTP=0` 在短输出上应胜；或 `Vision off` vs `overlay 坏档` 在文本上应胜）。
  - 负控：同配置重复（预期无差异）；或已知应无差异的近似参数（例如 `threads 16` 两次启动应落在噪声内）；或故意触发一个已知失败（如 `HostMiB 1536 + 131K` 应被容量拒绝），验证门能变红。
- **可复现**：每个 keep/drop 结论附原始结果 JSON、日志、配置、启动次数、p10/p90、噪声底、代码/配置 hash；结论带条件（模型/显卡/语料/负载/温度）。
- **停止规则**：连续两轮无显著收益停方向；达到红线或质量门失败即停止；未验证/推算项不得写进交付。
- **反模式清单**（kit `anti-patterns`）：不把噪声带内写成收益/等价；不跨会话/跨天直接比绝对值；不混口径（thinking、max_tokens、chunk、冷/暖、KV 精度、并发、语料、投机）；不把里程碑串相加；不把微基准/发布数字当本机实测；不只看首条/单并发；不忽略配置生效；不把推算/模拟当实测；不带条件判否；不在无回滚路径时上线。

---

## 3. 旧 poly1 结论 → poly2 重测清单

| # | 旧结论 [实测-旧] | poly2 变化 | 处置 | 对应实验 | 成功/失败判据 |
|---|---|---|---|---|---|
| 1 | `HostMiB 1536` 最快：short +16–34%、code +10–22%、long 持平；`4096` 慢 | poly2 默认 `MIRROR=0` 是防 poly.13 新冷专家镜像锁 10+GiB（旧 poly1 发布称 0 MiB 预锁页，不是该机制）；6–8GB+16GB 推荐 4–6G；预设默认 12288，必须显式下调 | **必须重测（最高优先）** | E01/E02 | 4/6G 若不劣于 1536 且长文容量更好 → 采用 4/6G；若仍 1536 最优 → 日常 1536、长文单独 4–6G；若 6G 触发 RAM 红线 → 降档并记录 |
| 2 | `HostMiB 1024` 与 1536 持平但 128K 容量不足；`3072` 才够 131K；`262K` 需 ≥4096（推算） | 释放 ~10+GiB RAM；发布 256K 用 16K/2K + `MIRROR=0`；推荐 4–6G | **必须重测** | E01/E07 | 131K/192K/256K 容量与 prefill/decode；记实测/推算；256K 若不稳则交付上限 131K/192K |
| 3 | `Prefill 1024` 否决（decode 降、峰值升）；512 采用 | Speed 默认 1024、Quality 2048；`two_scratch_` 回收、auto headroom；256K prefill 提升主要来自新版本 | **必须重测** | E04/E07 | 在固定 Reserve 下扫 512/1024/2048；看长文 prefill/TTFT 与桌面峰值/decode 取舍；旧“1024 否决”可能已过时 |
| 4 | MTP `draft=2` 不佳；`MTP=3` 最优 | 默认 MTP=3/adaptive；DMTP 本机不可用；solo-only 不变 | 保留先验，**快确认** | E06 | 3 vs 2 vs 0（或 1）；看接受率/tokens/轮/decode；若 3 不胜出再改 |
| 5 | 线程 8/12 均不如 16；16 最优 | 16GB 单通道争抢/内存释放可能随 poly2 改变（不预设 MIRROR 是原因）；预设未改线程 | **保留先验，低优先复测** | E06/E11 | 16 仍优则冻结；若 12 在 4–6G 下更稳，记录条件 |
| 6 | `--vram-pool` 否决（专家槽 3444→3222、更慢） | auto headroom 取代手工 reserve；默认 `--elastic-headroom-mib auto` | **不重复旧法**；改测 auto vs 旧 128/512 | E05 | auto 应 ≥ 旧固定；若旧固定更优，记录并按实测定 |
| 7 | `--ram-experts-mib 5120` 长文 decode 腰斩（26.9） | 4–6G HostMiB 下 RAM 更紧；默认 -1 全进内存 | **不默认启用；仅随 E11 复核** | E11 | 若仍腰斩 → 永久否决；除非 4–6G 下出现反转且有机制解释 |
| 8 | `--cold-lut` 工作集 9.1GB/系统剩 338MB，否决 | 16GB 仍是硬墙；4–6G Host 更不容 | **保持关闭；不做重复冒险** | — | 只有显式安全窗+监控才可试一次；否则永久否决 |
| 9 | `--expert-swaps 256` 不如 128 | 默认可能仍是 128（旧 worker 默认 64） | 低优先复测 | E11 | 128 vs 256 vs 64；看 decode/prefill/峰值 |
| 10 | 视觉 GPU overlay 把专家槽 3444→1933、20s 未恢复、文本 19.4；CPU 视觉 54.8、图片 25.7s | 8GB NVIDIA Auto-Vision 默认 overlay；0 闲置、空闲 **120s** 自动卸载、expert cache 收回；发布 1.1s 按需加载 | **必须重测（高优先）** | E09 | 图片正确；图片后文本 decode ≥ 纯文本 90%；等 120s+ 后专家槽/缓存恢复 ≥95%；峰值 ≤7.5GiB；否则选 CPU |
| 11 | Qwen4 仅 `f16/q8_0`；`q4_0` 不可用；旧未测 Q4 | **worker 原生支持** `--kv q4_0`（4-bit KV，`--kv-resident` 下 Host/PCIe −47%）与 `--kv nvfp4`（Qwen4 SM80+，KV VRAM 约 −47%）；但 KVMem 前端 `--kv-type` choices 仅 f16/q8_0/int8/int8k/fp8，且 `--kv` 被保留禁止（§1.5） | **旧结论对受支持 KVMem 路径仍成立**（不再追 Q4）；新增“worker 有能力但 KVMem 不开放”的确认 | dry-run 传 `--kv q4_0` 应被拒，记录；不直连 worker | 若未来前端开放 q4/nvfp4，另立有损长文实验（质量/召回/容量/prefill 代价）；本轮 q8_0 为基线 |
| 12 | 旧 131K prefill 395.4、TTFT 332.6s、decode 26.9；52K decode 27.3 | 发布 256K prefill 950.8、稳态 decode 49.53（不同机/量化） | **必须重测本机** | E07/E08 | 131K prefill/TTFT/decode 相对旧提升且 3/3 召回；256K 容量；不拿发布数字当本机 |
| 13 | 旧 Agent 只会话日志显示 expert cache 56–79%、decode 45–85（非正式记录） | poly2 新增工具轮工作集刷新、用户锚点保护、CacheMin、8K+8K、3 空闲会话 | **必须建立正式 Agent 探针** | E08 | 跨轮/跨工具轮 recall 3/3；cached tokens/reused 命中；TTFT/轮；wall；RAM |
| 14 | 旧对比为不同重启 A/B、噪声 ±10–15%、无同会话 ABBA、greedy 输出不稳定 | 本计划采用 boot 级 ABBA + 质量门改写 | **改进方法并写进报告** | P0/E12 | 报告明确局限性；不重复旧“单对 A/B”错误 |
| 15 | 旧 256K 未实测；`HostMiB 4096` 仅推算 | 4–6G 推荐、256K 发布基准 | **必须实测或明确标未测** | E07 | 256K 若超时/触红线 → 标“未实测/上限 131K/192K”，不得写成可用 |
| 16 | 旧 HostMiB 1536 优势被归因于与专家/页缓存争抢；PLE 表 10.73GiB 从 NVMe 读 | worker help 新增 `--ple-direct`：PLE 行直读磁盘（~100MB row cache、SSD keep-alive），KVMem 前端未暴露但可经 WorkerArgs 传入 | **新增高优先候选** | E14 | 若 PLE 直读降低 RAM/页缓存争抢且短/中/长文不劣 → 可改变 HostMiB 结论；若 NVMe 读导致 drop → 关并记录；必须 dry-run 确认被接受 |
| 17 | 旧结论：Qwen4 只 f16/q8_0、`q4_0` 不可用 | worker 原生 `--kv` 支持 q4_0/nvfp4；但 KVMem 前端 `--kv-type` 仍只 f16/q8_0，且 `--kv` 被保留禁止 | **旧结论对受支持路径仍成立**；新增“worker 有能力但 KVMem 不开放”的确认 | E14 之外的验证（dry-run 传 `--kv q4_0` 应被拒） | 不在受支持路径尝试；直连 worker 超出本轮；报告写清“未测，非本机路径可用” |
| 18 | 旧 MTP=3/adaptive、draft 2 否决；无草稿头压缩 | worker 新增 `--draft-head-q4`（草稿头 4-bit，target 不动）、`--draft-screen`（+160MiB）、`--mtp-window`；KVMem 下 `--window=4`、`--lookup 0`、`--mtp-window` 有效范围 1..4 | **新增快测候选** | E06c/E06d | 仅当 decode/接受率/峰值有净收益且输出质量不降；`--draft-screen` 若挤压专家缓存则不启用；window=8 不可用 |

---

## 4. 三个交付档位与候选配置

> 说明：以下为**语义参数**；实际 key 已在 poly2 包内源码核对（§1.4 / §8）。所有档位先经 E12 稳定性复测再冻结；未定项用 `TBD-E01` 等占位，禁止拍脑袋。

### 4.1 档位 A：日常均衡（Daily balanced）

**定位**：单用户桌面、短对话/代码/≤8K 文档、低延迟优先；文本为主；视觉可后续按需启用。

| 参数 | 基线 A0（冻结参考；当前执行者 b0 是旧风格变体，见 §5.0） | 候选/扫描 | 依据 |
|---|---|---|---|
| 预设骨架 | PolyStrata Speed | Speed vs 少量旧值 | 内置 `16K/2K`、`Prefill 1024`、MTP 自动 3 |
| `ThinkingMode` | **off**（性能协议；与旧报告一致） | 仅 Agent/质量另测 on | 旧基线 off；避免 200-token 探针只出思考 |
| `MTP` | `mtp / 3 / adaptive`（显式确认；不依赖 UI 自动适配） | 2 / 3 / 0（E06） | 旧 3 最优；发布默认 3 |
| `HostMiB` | **4096**（先安全；也可先 3072） | 1536 / 2048 / 3072 / 4096 / 6144（E01） | 旧 1536 vs 发布 4–6G 冲突；16GB 红线 |
| `Budget / Reserve` | `16384 / 2048`（Speed） | `8192/1024`（旧）、`16384/2048`、`32768/4096`（E03） | 旧 8K/1K vs 新 16K/2K/32K/4K；大 Budget 挤专家缓存 |
| `Prefill` | 1024（Speed；有效=1024） | 512 / 1024 / 2048（E04；固定 Reserve=2048） | 旧 512；发布 1024；旧 E4 的 1024 否决需复核 |
| `Sink/Recent` | 空 → auto（1024/1024） | auto vs 4K/4K（仅 Agent 细调） | Speed 默认；旧 1K/1K |
| `CacheMinTokens` | 0 | 0 或 2048（仅 Agent/细调） | Speed 默认 0 |
| `RetainedSessions` | 2（Speed） | 1（旧） / 2（E11） | 旧 1；Speed 2 |
| `BlockTokens` | 32 | 32（启动固定；64 仅在 E11 有证据时试） | 旧 32；注意 KVMEM_BLOCKS 旧日志显示 64，以实际 dry-run 为准 |
| `VramReserveMiB` | 256 | 256（最小允许） | 旧 256 |
| `WorkerArgs` | `--elastic-experts-headroom --elastic-headroom-mib auto --elastic-physical-reserve-mib 512 --expert-swaps 128 --threads 16`（**`--ple-direct`、`--draft-head-q4` 默认不加，E14/E06c 单独测**） | auto vs `128`（E05）；swaps/threads（E06/E11）；`--ple-direct`（E14）；`--draft-head-q4`（E06c） | 旧 128/512/16；新 auto；worker help |
| `KvType` | q8_0 | q8_0（f16 仅在容量/质量对照时考虑；worker 原生 q4_0/nvfp4 不在 KVMem 前端，§1.5） | 旧/源码 |
| `Vision` | off（纯文本基线） | 按 E09 决定是否 overlay 常开（0 闲置）或 CPU | 旧日常带 CPU 视觉；新可 overlay |
| `Concurrency` | 1 | 1（MTP solo） | 旧/源码 |
| `Context` | 262144 | 262144 | 旧/源码 |

**A 档初选假设**：`HostMiB` 由 E01 定（若 4–6G 不伤短/中且长文更好，取 4–6G；若 1536 仍显著赢短/中，则 A 取 1536 并把 4–6G 留给 B）。`Budget 16K/2K` 或 `8K/1K` 由 E03 定；`Prefill 1024` 由 E04 定；`MTP 3`、`threads 16` 快确认；`Vision` 由 E09 定。**不要**把 A 的 HostMiB 结论直接套到 B。

### 4.2 档位 B：Agent / 长文档（Agent & long-context）

**定位**：Agent 多轮工具调用、长文档问答、长会话/重启续接、131K–256K；质量/召回优先于极致 decode。

| 参数 | 基线 B0（冻结参考） | 候选/扫描 | 依据 |
|---|---|---|---|
| 预设骨架 | **Quality**（`32K/4K` + `8K+8K` + `CacheMin 2048` + `RetainedSessions 4` + `Prefill 2048`） | Quality vs Speed（bundle 对比）；再逐项消融 | 发布“Agent/长思考选质量档” |
| `ThinkingMode` | 性能口径 `off`；体验口径 `on/medium`（16K cap）**分开** | on/off、medium/high（仅体验/质量） | 预设 on/medium；旧 off；不能混比 |
| `MTP` | mtp/3/adaptive | 2 / 3 / 0（E06） | solo-only；长思考短输出发布称 MTP3 常优于 DMTP |
| `HostMiB` | **6144**（先按 4–6G 上界；也测 4096） | 4096 / 6144（E07/E08）；必要时 3072/8192 | 131K/256K 容量；16GB 红线 |
| `Budget / Reserve` | `32768 / 4096` | `16384/2048`（B-lite）、`32768/4096`（E08） | 32K GPU 历史 + 4K 生成预留；8K+8K 需 ≥16K（实际≥32K 才留动态） |
| `Prefill` | 2048（Quality；有效=2048） | 1024 / 2048（E07/E08；需 Reserve≥Prefill） | 长文 prefill；8GB workspace |
| `Sink / Recent` | **8192 / 8192** | 8K/8K vs auto 1K/1K（E08 消融） | 长系统提示/Agent 首尾保留；合计 ≤ Budget |
| `CacheMinTokens` | **2048** | 2048 vs 0（E08 消融） | 最小完整可恢复历史；防小请求挤掉主会话 |
| `RetainedSessions` | 4（3 空闲+当前） | 4 vs 2（E08/E11） | 多会话/并行 Agent；占 Host KV |
| `Context` | 262144 | 262144；目标 131K/256K（E07） | 旧上限；256K 发布基准 |
| `DiskPath / DiskMiB`（canonical SSD = `--kvmem-disk-path/mib`） | 空 / 0（关；基线） | 2048 / 4096（E10）；先确认路径/语义；**native conversation/prompt cache 被 KVMem 前端写死 0，不测 conversation disk tier** | 旧模板 `DiskMiB:0`、旧最终配置未启用（旧报告未测）；SSD 只做恢复/冷层；D: 当前 ~34GB、C: 仅 ~4GB |
| `Vision` | off（文本 Agent 基线） | 若 Agent 需图：E09 结果叠加 | 视觉单独档 |
| `WorkerArgs` | 同 A + auto headroom + swaps 128 + threads 16（`--ple-direct`/`--draft-head-q4` 默认不加） | auto vs 128；swaps；threads；`--ple-direct`（E14）；`--draft-head-q4`（E06c） | 同 A |
| `QueryScorer/ScoreAggregation/GraphAlpha/Lrfu` | page-softmax / mean / 0.2 / false（默认） | 仅当 recall 失败且有证据时再试；不先动 | 旧默认；仓库召回文档（可能领先于 poly2） |
| `RecallStrategy` | legacy（**不选 layerwise**） | — | 仓库文档称 layerwise 仅 NInfer dense Qwen 27B；PolyStrata 未交付；不要碰 |

**B 档初选假设**：B0 = Quality 骨架 + `HostMiB 6144`（或 E07 定）+ `Thinking on/medium` 作为体验档；另跑 `B-perf`（同骨架、`Thinking off`）用于与 A/longctx 的性能对齐。若 Quality 在 8GB/16GB 上过重（RAM/峰值/长文掉速），B-lite = `16K/2K + 4K/4K（或 auto 1K/1K）+ CacheMin 1024 + RetainedSessions 4 + Prefill 1024/2048 + HostMiB 4096`，但必须逐项消融，不能当“预设”直接宣称。

### 4.3 档位 C：视觉（Vision）

**定位**：需要识图；文本性能尽量不被牺牲；图片请求延迟可接受。

| 参数 | 基线 C0 | 候选/扫描 | 依据 |
|---|---|---|---|
| 基础骨架 | 取 A 或 B 的文本最优；优先 A（短图问答） | A+vision、B+vision 各测 | 视觉常与长短文叠加；分别记录 |
| `Vision` | true | true（必须显式；不依赖自动） | Auto-Vision 仅 UI 适配 |
| `VisionResidency` | **overlay**（poly2 8GB 默认/发布方向） | `overlay` vs `cpu` vs `resident`（resident 仅在余量允许时；预计吃紧） | 旧 overlay 坏；新 120s 卸载；CPU 旧 25.7s |
| `CpuVisionIdleSeconds` | 300（CPU 档） | 300（旧）；overlay 内部 `elastic_idle_s` 默认 120（需确认可配） | 旧 CPU 空闲卸载 |
| `VisionTokens` | 1024 | 1024（旧）；512 仅当显存/延迟紧 | 旧 1024；发布 1.1s 按需加载 |
| `HostMiB` | A/B 最优；CPU 视觉需留内存 | 4096（CPU 档可考虑 3072–4096） | 旧 overlay 坏；CPU 需 RAM |
| `Budget/Reserve` | A 骨架 16K/2K；若叠长文用 B 32K/4K | 固定，不单独扫 | 控制变量 |
| `Prefill` | 1024（A）或 2048（B） | 固定 | 控制变量 |
| `Thinking` | off（探针） | off；如用户识图要 thinking 另测 | 与 A/B 一致 |
| 验收重点 | 图片答案正确；**图片后文本 decode**；expert 槽/缓存恢复；峰值；RAM | E09 | 旧 overlay 故障复现/是否修复 |

**C 档决策规则**：若 overlay 满足“图片后文本 decode ≥ 纯文本 90%、等 ≥120s+ 空闲后专家槽/缓存恢复 ≥95%、峰值 ≤7.5GiB”，C = overlay；否则 C = CPU（并记录图片延迟代价），A/B 默认不自动开视觉或明确用 CPU。

---

## 5. 实验计划（顺序：基线 → 最大杠杆 → 细调 → 稳定性 → 冻结）

### 5.0 Phase 0 — 准备、冻结与噪声底（Day 0，约 2–3h）

**P0-1 安全与环境冻结（由执行者获授权后做）**

- 确认无其他 GPU/重内存任务（旧报告：关闭空转 ComfyUI python 与 oopz，空闲物理内存 4.6→9.7GB；**不要杀未知进程**，先记录再与用户确认）；确认电源插电/性能模式；关闭自动更新/同步；记录桌面占用（`nvidia-smi` 空闲、系统可用内存、C/D 剩余、页面文件）。
- 记录硬件指纹：GPU 型号/UUID/驱动/CUDA、CPU、内存条/通道、磁盘、OS、电源计划、BIOS 版本（可选）。
- 确认端口 18200/18199 空闲；旧 `strata-poly.exe`/残留服务先停（`engine_ctl.ps1 -Action stop`）；不修改模型目录。

**P0-2 工件冻结与解压**

- 校验 zip：`D:\AI\download\kvmem-v0.20.poly2-nvidia.zip` 大小 **832,295,311**、SHA-256 **`50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22`**（对 `...gtx10-16-rtx20-30-40-p100-v100...` 资产）；不完整/不匹配不得使用。
- 解压到短 ASCII 路径 **`D:\KVMem`**（发布要求）；不改 `D:\AI\qwen_model`；记录 `VERSION`（0.20.poly2）、`BUILD-INFO.json`、`workers\polystrata\strata-poly.exe`、`strata-vision.exe`、`SHA256SUMS` 校验结果。
- 记录模型两片 + mmproj 的字节数；对两片+mmproj 做一次 SHA-256（27GB，耗时数分钟；可并行/后台，但记录）；**模型路径用 `D:\AI\qwen_model\...`**（旧配置里的 `D:\edge\...` 已过时，不可直接复用）。
- 确认 `00002-of-00002.gguf` 是 n-gram/PLE 表（旧实测 10.73GiB；当前 11.52GB≈10.73GiB）；不替换/不移动；如未来更换 GSQ 的 ngram 文件，需重新冻结模型身份。

**P0-3 生效配置核验（先于任何跑分）**

- 用包内 `scripts\windows\describe-launch-json.ps1 -BackendRoot D:\KVMem -ConfigFile <cfg>`（或 `run_engine.ps1 -DryRun`）输出：`effective_parameters`、`native_argv`、`environment`、`warnings`、`preflight.port_available`。
- 核对：`--kvmem-budget`、`--kvmem-gen-reserve`、`--kvmem-host-mib`、`--kvmem-sessions`、`--kv-type q8_0`、`--mtp-drafts 3`（实际 `--spec mtp`/`--draft-tokens` 或 PolyStrata wrapper 等价 argv）、`--prefill`/`--prefill-chunk`、`--cache-min-tokens`、`--elastic-headroom-mib auto`、`--experts-swaps`、`--threads`、Vision 参数/`--vision-elastic`、`Env.STRATA_POLY_MIRROR=0`。
- **预设陷阱**：Speed/Quality 的 `SpeculativeMode` 在 preset JSON 里是 `none`；若直接脚本启动没有 UI 体检，必须**显式传 `SpeculativeMode=mtp / DraftTokens=3 / DraftPolicy=adaptive`**（或确认 start-backend 自动补）；Vision 同理显式传 `Vision=true` + `VisionResidency`。基线以 dry-run 实际值为准。
- 记录实际线程/headroom 解析值（`auto` 解析成多少 MiB；若日志可见）；记录 `STRATA_FATTN/FDEC`、`STRATA_ROUTE_TAIL_SKIP=0`。

**P0-4 探针与采集工装（基于现有脚本）**

- 现有：`bench.py`（short/code/long；`--runs/--warmups/--max-tokens/--probes/--config`）、`agent_bench.py`、`needle.py`、`engine_ctl.ps1`、`run_engine.ps1`。
- **必改/必补**：
  1. `bench.py` 的 `Sampler.ram_min_free` 目前是 `max(avail)`，改为 `min(avail)`；增加 `ram_min_free_mib`、页面文件使用（可选 `Get-Counter`/`GlobalMemoryStatusEx` 的 pagefile 字段）、GPU `utilization.gpu`/`temperature.gpu`（`nvidia-smi --query-gpu=memory.used,utilization.gpu,temperature.gpu`）。
  2. 每请求记录扩展 `prefill_compute_ms`、`kvmem_ms`、`kvmem_restore_ms`、`kvmem_paging_ms`、`kvmem_checkpoint_ms`、`kvmem_recall_ms`、`reused`/`prompt_read`/`prompt_total`、`planned_cached_tokens`/`actual_cached_tokens`、`cache_source`、`restore_path`、`drafts_offered`/`drafts_accepted`、`finish`、完整 `text_sha256`（非仅 10 位）；同时取 `/metrics.requests[-1]` 与 `/v1/status.last_timings`；保留 `sample_text`/`sample_reasoning`。
  3. 增加 `--max-tokens` 对 short/code/long 独立（或固定 256/512），长上下文/needle 单独 `--max-tokens`（如 96–128）；thinking off 下确保答案不被截断；`code` 需要 200→若截断则记录 `length`。
  4. `agent_bench.py`：在 system 文档首/中/尾埋 needle（或唯一事实），第 1/2/3 轮分别问；记录每轮 `reused`/`cached tokens`、`prefill_compute_ms`、`kvmem_ms`、`hit_rate`、expert 槽、`TTFT`、`wall`、`finish`、答案关键点；增加 4–6 轮工具续接版本（模拟工具轮：大工具结果追加 + 末轮问早期事实）验证“工具轮工作集刷新/用户锚点保护”。
  5. `needle.py`：增加每针独立命中（已有）、输出三行解析、`finish`、`reused`、`prefill_compute`、`kvmem_ms`、`expert hit`、峰值、`ram_min_free`；支持 32K/52K/131K/192K/256K（按 chars 或 token 目标；以实际 prompt_tokens 为准）；记录每针位置（10/50/90% 已覆盖头/中/尾）。
  6. 视觉探针（新增）：一张本地图片+固定问题（答案可判定，如颜色/形状/文字）；记录图片请求 TTFT/wall、视觉编码耗时（若日志）、文本/视觉 token、峰值、专家槽/缓存前后、`hit_rate`、答案正确；随后纯文本探针复测；再等待 ≥120s（overlay）或 300s（CPU）+ 余量后复用探针；记录恢复。
  7. 统一输出 JSON schema 与 `--config` provenance；每轮 `run_engine` 的日志/argv/环境快照归档；所有原始行保留。
- 配置模板：在 `configs\` 建最小可用 JSON（字段同旧 `configs\*.json`，但模型路径改 `D:\AI\qwen_model\...`；增加显式 `SpeculativeMode/DraftTokens/DraftPolicy`、`ThinkingMode=off`、`Vision=false`、`SinkTokens/RecentTokens` 仅在需要时给、`CacheMinTokens` 仅在需要时给、`HostMiB` 显式、`RetainedSessions` 显式、`WorkerArgs` 含 auto headroom/`--expert-swaps 128`/`--threads 16`，并设 `Env` 或启动包装设置 `STRATA_POLY_MIRROR=0`）。**不要直接重用旧 `configs\*.json`**（Model 路径、Budget、HostMiB、Preset 默认、Keep/CacheMin、Thinking、Vision 全不同）。

**当前执行对接（2026-12-17 03:46 实况，执行者已建）**：`configs\b0_speed_h4096_base.json` 已存在，`logs\dryrun_b0.txt` 已产出，`logs\stratapoly-poly2-help.txt` 为 worker `--help` 原文。当前 b0 实际为：`HostMiB 4096 / Budget 16384 / Reserve 2048 / Prefill 1024 / MTP 3 adaptive / q8_0 / BlockTokens 32 / RetainedSessions 1 / ThinkingMode off / Vision true + CPU / CpuVisionIdleSeconds 300 / elastic headroom 128 / physical reserve 512 / expert-swaps 128 / threads 16`；dry-run argv 额外确认 `--window 4 --lookup 0 --prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0 --kv q8_0 --mtp-drafts 3 ... -- --elastic... 128 ...`；`--ram-experts-mib -1` 由前端自动追加（见 `tools\polystrata\server.py` L380-383）。

- **b0 的定位**：这是“**旧风格安全基线**”。相对 poly2 Speed 预设原样，除了**有意固定**的 `HostMiB 4096`（预设 12288，16GB 安全）与 `Thinking off`（预设 on/medium，旧口径）之外，还有 3 个差异：`RetainedSessions 1`（Speed 2）、`elastic headroom 128`（Speed auto）、`Vision true/CPU`（Speed 自动 overlay 或可关）。**报告里不能把 b0 写成“poly2 默认/极速档原样”**；建议在 baseline-record 中明确写“b0 = 旧风格安全基线（Host 4096、Thinking off、固定 128 headroom、Retained 1、CPU vision）”。
- **两条路可接受，但只能选一条作 A0**：
  - 方案 1（推荐，省启动）：直接以 b0 为 A0；E05 测 auto vs 128、E11 测 Retained 2 vs 1、E09 测 Vision overlay/CPU/off；E01 以 b0 的 4096 为锚点，加 1536/2048/3072/6144。这样 b0 的 3 个差异都被实验覆盖，报告注明条件。
  - 方案 2（更纯）：再加一个 `b0p`（Speed 预设原样：Retained 2、headroom auto、Vision off/自动）作为“poly2 预设基线”，仅用来量化预设差异；不要与 b0 混用同一 A/B 的基线列。
- **纯文本基线**：b0 的 Vision true/CPU 是惰性加载（旧实测 CPU 视觉不占专家槽、文本与纯文本一致）；若严格，E09 前加跑一次 `Vision=false` 对照，确认文本无差异；若 b0 的启动/内存因 vision worker/mmproj 有差异，记录并改用 Text-only 配置作 A0。
- **`--ple-direct` 先验证**：在 E01 之前/同时先做一次 dry-run/启动，确认 WorkerArgs 加 `--ple-direct` 不被前端保留正则拒绝、worker 接受、日志有 direct 读迹象；通过后再进 E14，不要直接进基线。

**P0-5 确定性与噪声底（DoD）**

- 在 A0 上跑 2 次独立启动 × 5 次 short/code/long + 1 次 3-needle（32K/52K 各一次可选）；输出：每指标启动间极差/CV/p10/p90；greedy 输出长度/SHA 集合；关键点通过率；expert hit 随 warmup 的变化；startup 时间（冷/热）、空闲内存/GPU。
- 确定：哪些指标可做性能主判据；short prefill 是否弃用（预期弃用，改 TTFT+pure prefill）；是否需要在 5 次输出后改用“关键点 + 长度范围”而非 SHA。
- 写 `baseline-record.md`（P2-B0）与 `vram-budget.md`（初版）；建立 `ab-experiment-log.md` 台账。

### 5.1 Phase 1 — 最大杠杆（Day 1，约 4–6h；以 A 档为主）

| ID | 假设/目的 | 变量（只列 diff） | 固定项 | 探针/主指标 | 判定/停止 | 备注 |
|---|---|---|---|---|---|---|
| **E01** | HostMiB 最优在 poly2 移到 4–6G（或仍 1536） | `HostMiB ∈ {1536, 2048, 3072, 4096, 6144}`（每档 1 次启动筛；2–3 档决赛加启动） | 固定 §5.0 选定的 A0 全部其余项（当前 b0：`Retained 1 / headroom 128 / Vision CPU / swaps 128 / threads 16 / Budget 16K/2K / Prefill 1024 / MTP3 / Thinking off`；若选 Speed 预设：`Retained 2 / auto / Vision off`）；**只变 HostMiB**；`--ple-direct` 默认关（E14 单独测） | short/code/long 的 decode、TTFT、prefill；GPU/RAM 峰值、ram_min_free、expert hit、pcie_share、startup | 若某档在 short/code/long decode 均不劣于 1536 且长文容量更好 → 取之；6G 若 ram_min_free <0.8GiB 或长文掉速/换页 → 排除；把噪声纳入判断 | 第一优先；旧 1536 结论的直接对照；1536 为旧值锚点、4096 为发布推荐下界、6144 为上界；2048/3072 为中间点；**先确认 b0 是旧风格基线而非 preset 原样** |
| **E02** | 量化 `MIRROR=1` 的代价；确认保持默认 0 | `STRATA_POLY_MIRROR=0`（默认） vs `=1`（仅启动 env 改） | E01 暂定最佳 HostMiB（或 4096）与其余 A0 | 同上 + 系统共享显存/不可分页/可用内存、启动时间 | `=1` 若触发 RAM 红线/明显变慢/共享显存涨 → 记录后永久保持 0；若 `=1` 意外持平/更快 → 复测并记录，但不得据此推翻 E01 的 0 档结论；旧 1536 机制由旧报告/E01 解释，不归因于 MIRROR | 高风险：可能锁 10+GiB；单次、监控、随时中止；不把 `=1` 当候选 |
| **E03** | GPU KV 预算应取旧 8K/1K 还是新 16K/2K/32K/4K | `Budget/Reserve ∈ {8K/1K, 16K/2K, 32K/4K}`（`Prefill` 固定 1024；8K/1K 有效 P=1024；32K/4K 也可 P=1024 以对齐） | HostMiB=E01 最佳；A 其余 | short/code/long decode、prefill/TTFT、GPU 峰值、expert 槽/缓存、expert hit、32K 召回（若可） | 大 Budget 若以可测的专家缓存/峰值代价换取长文召回 → 日常选小 Budget、Agent 选大；不得只看 decode | 旧报告未扫 Budget；这是 8GB 关键取舍；`Sink+Recent≤Budget` |
| **E04** | Prefill 1024/2048 在 poly2 是否翻转旧否决 | `Prefill ∈ {512, 1024, 2048}`（固定 `Reserve=2048`；三档有效=512/1024/2048；若需测 2048 与 8K/1K 不兼容则只在 16K/2K 下测） | HostMiB=E01 最佳；Budget=E03 日常、A 其余 | long/code prefill（有效+pure）、TTFT、峰值、decode、expert 槽、short TTFT | 选“长文 prefill/TTFT 改善且 decode 不回退 > 噪声/峰值不越红线”的档；若 1024 仍像旧 E4 那样 decode 降/峰值升 → 回 512 并记录条件 | 旧 E4 是 1536+512 下测 1024；poly2 `two_scratch_`/auto 可能改变；不要跨 Reserve 比 |
| **E05** | 新 `auto` headroom ≥ 旧固定 128/512 | WorkerArgs：`--elastic-headroom-mib auto`（默认） vs `128`（旧） | 其余 A0 + E01/E03 暂定 | short/code/long decode、GPU 峰值、expert 槽/缓存、hit_rate、pcie_share | auto 若 ≥ 旧固定且峰值受控 → 保持 auto；若旧固定显著更优（可能因 auto 过于激进/挤占）→ 记录并复核 | 旧 `--elastic-experts-headroom --elastic-headroom-mib 128 --elastic-physical-reserve-mib 512`；poly2 默认 auto + 512；确认旧参数仍被接受 |
| **E06a** | MTP3 仍优于 2/0 | `DraftTokens ∈ {3, 2, 0}`（关闭时 `SpeculativeMode=none`；`DraftPolicy=adaptive` for >0） | A0 + E01/E03/E04 暂定 | decode、draft 接受率/offered、tokens/轮、TTFT、wall | 3 若不劣于 2/0（decode 或 wall 超噪声）→ 冻结 3；2 若意外胜出需复测并检查接受率/分母 | 旧 E5 是 2 否决；发布默认 3；MTP solo-only；Concurrency=1 |
| **E06b** | 线程 16 仍最优 | `--threads ∈ {16, 12, 8}`（每档 1 启动） | 其余固定 | short/code/long decode、CPU 占用、expert hit、pcie_share、RAM | 16 若 ≥12/8 或噪声内 → 保持 16；若 12 在 4–6G 下显著更稳，记录条件（与 E01 交叉） | 旧 8/12 否决；16GB 单通道可能使最优下移；样本少，先快筛 |
| **E06c** | `--draft-head-q4` 降低 Qwen4 草稿头成本（target head 不动） | WorkerArgs 加 `--draft-head-q4`（on/off） | A0 + MTP3；Host/Budget/Prefill 按 E01/E03/E04；`--draft-screen` 关；`--ple-direct` 关 | decode、draft offered/accepted、tokens/轮、TTFT、峰值、关键点/输出分布；确认生效日志/配置 | 若 decode/接受率/峰值有净收益且输出质量不降（草稿侧改动，strict verify）→ 可保留；若无效或增峰值 → off；不得据此宣称 target 无损 | worker help 新发现；未暴露/未保留，经 WorkerArgs；先 dry-run 确认接受；KVMem 下 window=4 |
| **E06d** | `--draft-screen` 2-bit shortlist 降草稿成本但 +160MiB VRAM | `DraftScreen` true/false（前端已暴露，需 MTP） | 同 E06c；`--draft-head-q4` 关 | decode、接受率、GPU 峰值、专家槽/缓存、hit_rate、输出 | 8GB 上若峰值/专家槽损失抵消收益 → off；仅在 E06c 后有空余时试；默认 off | 非必需；+160MiB 对 8GB 专家缓存不友好；不纳入三档默认 |
| **E07** | 131K/192K/256K 容量、prefill/decode 与 3-needle | 上下文/负载：32K/52K/131K/192K/256K；`HostMiB ∈ {3072, 4096, 6144}`（必要时 8192）；`Prefill ∈ {1024, 2048}`（固定 Reserve=4096 以允许 2048；或 16K/2K 下 P=1024 与 2048 分别） | `Budget 16K/2K`（A 长文）与 `32K/4K`（B）各测；`Thinking off`；MTP3；q8_0；HostMiB 按容量；`Vision off` | prompt_tokens、prefill（有效+pure）、TTFT、稳态 decode（丢弃首段预热并注明）、3-needle 3/3、`kvmem_ms`/restore/paging、GPU/RAM 峰值、宿主容量错误 | 每个长度：3/3 召回且无 OOM/红线才算可用；若 256K 不稳定/触红线 → 交付上限标 131K 或 192K（实测边界）；旧 131K 395/26.9 作为对照锚点；256K 记录是否首次实测 | 最耗时；先 131K，再 192K/256K；至少 2 次启动确认 131K；长 prefill 客户端 timeout ≥1800–2400s；256K 前确认 D: 空间与 RAM |
| **E08** | Agent 质量档（Keep 8K+8K、CacheMin 2048、RetainedSessions 4、Prefill 2048、32K/4K）改善长程/多轮 | bundle：Quality vs Speed；若 Quality 胜，再逐项消融（`Sink/Recent` 8K/8K vs auto；`CacheMin 2048` vs 0；`RetainedSessions 4` vs 2；`Budget 32K/4K` vs 16K/2K；`Prefill 2048` vs 1024） | HostMiB 按 E07；`Thinking off`（性能）+ 另跑 on/medium 体验；MTP3；q8_0；Vision off；Agent 探针（3 轮 + 4–6 轮工具续接 + 跨轮 needle） | 每轮 TTFT/wall/reused/cached tokens、prefill/decode、expert hit、`kvmem_ms`/recall/checkpoint、跨轮 recall 3/3、峰值/RAM | Quality 若在 Agent recall/多轮 wall 上稳健胜且不破红线 → B 采用；若只是更慢/更占 RAM 而无 recall 收益 → B 回到 Speed + 必要单项；thinking on/off 分开报告，不与 off 混比 | bundle 有多变量；**先 bundle 后消融**；每项消融只变 1 变量；不把 bundle 收益归给单 knob |
| **E09** | poly2 overlay 是否修复旧专家槽/恢复问题；CPU 仍是可靠退路 | `VisionResidency ∈ {overlay, cpu}`（`resident` 仅在余量允许时试一次）；`HostMiB` 按 A/B；`CpuVisionIdleSeconds=300`；overlay 空闲 120s | 其余 A0 或 B0；`Thinking off`；`Vision=true` 显式 | 图片请求 TTFT/wall、视觉编码、图片后纯文本 decode、专家槽/缓存（请求后、空闲 120s+ 后）、峰值/RAM、`hit_rate`、答案正确 | overlay 必须：图片答案对 + 图片后文本 decode ≥纯文本 90% + 等待 ≥150s 后专家槽/缓存恢复 ≥95% + 峰值 ≤7.5GiB；任一失败 → C=cpu（并记录 old 25.7s 对照）；若 overlay 胜且恢复好 → C=overlay，A 可考虑按需 overlay | 旧 overlay −44% 槽/20s 未恢复是硬伤；新 `elastic_idle_s=120` 必须等足；不要只看请求后 20s 就判死/判活；CPU 档另测图片延迟 |
| **E10** | KVMem canonical SSD 能否降低重启/续接 TTFT，以及是否值得 D: 空间 | `DiskPath`+`DiskMiB ∈ {0, 2048, 4096}`（= `--kvmem-disk-path/mib`）；多轮/重开同一会话；**native prompt/conversation cache 被前端写死 0，不测 conversation disk tier** | B0（或 A0 长会话）；固定 HostMiB；`RetainedSessions 4`（B） | 冷 TTFT vs 重开/恢复 TTFT、命中/重算 token、输出关键点、镜像/磁盘用量、D: 余量、`kvmem_restore_ms`/`restore_path`/`cache_source` | 仅当恢复显著快于重算且输出一致/关键点全过、D: 余量 ≥2GB 才交付；否则保持 `DiskMiB 0`（默认）并记录；**不把 SSD 当每 token 换页** | 旧模板 `DiskMiB:0`、旧最终配置未启用 SSD（旧报告未测）；poly2 需同时给路径+预算；`CacheMinTokens`/`RetainedSessions` 才是 KVMem 会话层；先确认再开；D: 当前 ~34GB（旧报告时 ~15GB）且与模型同盘，C: 仅 ~4GB |
| **E14** | `--ple-direct` 直读 PLE 表（NVMe）降低 host 映射/页缓存争抢，可能改变 HostMiB 最优 | WorkerArgs 加 `--ple-direct`（on/off）；与 HostMiB ∈ {1536, 4096, 6144} 交叉子集 | A0 其余；MTP3；q8_0；Vision off；Budget/Prefill 按暂定；`--draft-head-q4` 关 | short/code/long/longctx（131K 首轮）decode/prefill/TTFT、RAM min_free/峰值、`pcie_share`、D: 读/缺页（若可得）、PLE/direct 生效日志、关键点/3-needle | 若 on 后短/中不劣（噪声内）且 RAM 余量/长文更好 → 纳入 A/B 候选；若 NVMe 读使 decode/长文显著变慢或 D: 压力 → 关并记录；**先 dry-run 确认 WorkerArgs 不被保留正则拒绝、worker 接受** | **高优先新增**；worker help 新发现、非发布默认；KVMem 前端未暴露但 `--ple-direct` 不在保留正则；与 E01 交叉，可能推翻“1536 最优”或“4–6G 最优” |
| **E15** | `--vram-physical` 使用物理空闲 VRAM（DXGI 约留 1GB 未用）扩专家缓存 | WorkerArgs 加 `--vram-physical`（on/off）；仅在确认 dGPU 不驱动显示/无崩溃风险时 | A0 + E01/E03/E05 暂定；`--vram-pool` 保持关；`--vram-physical` 单独 | decode、GPU 峰值/共享显存、OOM/驱动重置、expert 槽/hit、长文 | 若 dGPU 驱动显示或任何不稳定/峰值越红线 → 不启用并记录；若稳定且峰值受控 → 可作候选；**旧 `--vram-pool` 否决不等于本项** | 高风险可选；worker help 说明仅建议不驱动显示的 GPU；E05/E11 之后；不默认 |
| **E11** | 细调（有证据才做）：swaps/ram-experts/RetainedSessions/BlockTokens/Query 评分/staging/有损 | `--expert-swaps ∈ {128, 64, 256}`；`--ram-experts-mib ∈ {-1, -2, 5120}`（默认前端已追加 -1；-2=auto；5120 仅长文复核）；`RetainedSessions ∈ {2, 4}`（与 b0 的 1 对比）；`BlockTokens ∈ {32, 64}`（若支持；启动固定）；`Sink/Recent`/`CacheMin` 对 Agent；`--stage-mib/ahead/ring/next/read-mib`、`--cpu-share`（仅 prefill 证据）；`QueryScorer/GraphAlpha/Lrfu` 仅在 recall 失败时；`--no-graphs` 仅负控；有损项（`STRATA_ROUTE_TAIL_SKIP=7`、`--defer-rank`、`--tail-skip`/`--route-top`/`--hc-fp8` 等）默认不做，若做必须独立 tag + 配对质量 + 默认关闭 | 对应档位已冻结基线；每次只变 1 项 | 对应档主指标 + 质量/召回/红线 | 只有超过噪声且不破坏质量门才保留；旧否决项（ram-experts 5120、swaps 256、cold-lut）若无机制改变不再重复；有损项不进三档默认 | 低优先；防止“调参过拟合/拍脑袋”；`--defer-rank` 旧文档称非字节级一致；`tail-skip` 发布说明“answers can change slightly”；`--hc-fp8` 改精度 |
| **E12** | 最终稳定性与回归 | 每档最终候选 vs A0/B0（1–2 个主变量）；ABBA 启动（A1→B1→B2→A2，必要时 A3/B3）；长时混合负载 30–60min；重启/重开/空闲卸载/长 prefill | 冻结配置；同一环境 | 启动间中位/p10/p90；逐请求；长时间漂移（内存/显存/hit/decode）；OOM/超时/降速；正负控 | 稳健胜要求；无漂移/泄漏；失败即回滚；未过者标 `suspect`/不交付；写 `ab-experiment-log` 与 `release-checklist` | 必须做，不得用单次跑分交付；长时负载含 short/code/long/agent/vision；记录噪声/NOISY；E14/E06c 若保留须纳入复测 |
| **E13** | 冻结与交付 | 生成 A/B/C 配置、启动脚本、`baseline-record`/`vram-budget`/`release-checklist`、最终报告、回滚说明 | — | 配置/日志/结果/报告一致性；restore/回滚演练 | 只交付已验证项；推算/发布参考单列；明确“不适用/未测”；模板冻结 | 见 §10、§11 |

### 5.2 实验卡片（关键项展开）

#### E01 — HostMiB 扫描（最大杠杆）

- **目的**：解决旧 `1536 最优` 与发布 `4–6G 推荐` 的直接冲突；确认 16GB 单通道 + 10.73GiB PLE 表下，Host KV 与 expert host/页缓存的最优分配。
- **固定**：§5.0 选定的 A0 全部其余项（若用当前 b0：`Retained 1 / headroom 128 / Vision CPU / swaps 128 / threads 16 / Budget 16K/2K / Prefill 1024 / MTP3 / Thinking off / auto keep / Mirror 0 / q8_0 / Context 262144`；若用 Speed 预设：`Retained 2 / auto / Vision off`）。**只变 HostMiB**；`--ple-direct` 默认关（E14 单独测）。**显式**设置 `HostMiB`，不使用 12288 默认。
- **变量**：`HostMiB` 五档（1536/2048/3072/4096/6144）。每档 1 次启动先筛；1536、4096、6144 与筛出最佳档做第 2 次启动确认。
- **步骤**：
  1. dry-run 记录每档 argv/effective；启动前确认旧进程/端口已清；清空/保留相同会话状态（建议每次启动后仅 warmup 2 次，不对同一会话跨档复用；不同启动自然新会话；`RetainedSessions` 固定）。
  2. 每档：`bench.py --tag A_E01_<host> --config ... --runs 3 --warmups 2`（short/code/long）；记录 GPU/RAM 峰值、hit/pcie、outputs。
  3. 选最佳/次佳档加跑 `needle.py`（默认 220K chars ≈ 64K tokens；131K 约 450K chars，以实际 `prompt_tokens` 为准；若容量拒绝则记录）与 52K；加跑第 2 次启动。
- **判定**：主看 short/code/long decode + TTFT + 长文容量/prefill；若 4096/6144 在 short/code 上不劣于 1536（差值在噪声内或更优）且长文更好 → 取 4096/6144；若 1536 显著赢短期（超出噪声且跨启动成立）→ A 取 1536、B 取 4096/6144；若 6144 触发 RAM 红线 → 排除并记录“4G 可行/6G 不可行”。
- **停止**：某档 OOM/驱动重置/`ram_min_free < 0.8GiB`/长时间换页 → 标记失败并停该档；不要继续加 HostMiB。
- **风险**：1536 档在 131K 会被拒（旧实测）；不要把容量失败当性能失败；6G 可能与 PLE 页缓存冲突（观察 disk read 与 decode 长文）。

#### E02 — MIRROR 对照（高风险）

- **目的**：量化 `STRATA_POLY_MIRROR=1` 的代价与保持默认 0 的必要性；不把 `=1` 当候选，也不假设它是旧 1536 的原因（旧 poly1 发布称 0 MiB 预锁页，poly.13 才引入全量冷专家镜像）。
- **固定**：E01 暂定最佳 HostMiB（建议 4096；若 E01 显示 6144 亦可用，但不与 `=1` 叠太高）与 A0 其余；`HostMiB` 固定。
- **变量**：启动 env `STRATA_POLY_MIRROR=0`（默认） vs `=1`（`tools\polystrata\server.py` 读取 `os.environ`，显式 =1 才 opt-in）。
- **步骤**：先 0（若 E01 已有数据可复用）；再 1（单次启动，实时监控 `nvidia-smi` 共享显存/系统可用内存/页面文件）；跑 short/code/long（各 2 warmup+3 runs）；若 `=1` 启动阶段就掉内存/报错，立即中止并记录。
- **判定**：`=1` 若 RAM 峰值/最小可用超红线或 decode 明显掉 → 永久保持 0，并在报告中说明 poly.13 镜像的代价；若 `=1` 无显著差异 → 说明本机 MIRROR 不是差异主因，E01 结论按 0 档实测；不得用 `=1` 数据替代 0 基线。
- **风险**：可能锁 10+GiB 不可分页内存导致系统抖动；**必须**在无人使用/可随时停机的窗口做；不要与长文/视觉/ComfyUI 并发。

#### E03 — Budget/Reserve（GPU 历史预算）

- **目的**：8GB 上 GPU KV 预算（8K/1K、16K/2K、32K/4K）与 expert cache/专家槽的取舍；旧 8K/1K 是否仍适合日常。
- **固定**：HostMiB=E01 最佳；`Prefill` 固定 1024（三档均有效 1024）；`Thinking off`；MTP3；q8_0；A0 其余（按 §5.0；若用 b0：`Retained 1 / headroom 128 / Vision CPU / auto keep`）。
- **变量**：`Budget/Reserve` 三档；每档 1–2 启动。
- **测量**：short/code/long decode/TTFT/prefill；GPU 峰值/专家槽/`expert_cache_mib`；expert hit/pcie；32K 简单问答（验证 8K/1K 下 32K 会驱逐但功能正常）。
- **判定**：日常若 8K/1K 的 decode≥16K/2K 且 32K 内体验可接受 → 选小 Budget 释放显存给专家；若 16K/2K 在长文/多轮显著更好 → 日常 16K/2K；32K/4K 留给 B（Agent）并确认专家槽损失/峰值可接受。
- **注意**：`Reserve` 同时限制 `Prefill`，所以此轮固定 Prefill 1024 才可跨 8K/1K 比较；不要把 32K/4K + Prefill 2048 与 8K/1K + 512 混比。

#### E04 — Prefill 扫描

- **目的**：poly2 `two_scratch_`/auto 是否让 P=1024/2048 优于旧 P=512；长文 prefill 与 decode/峰值取舍。
- **固定**：`HostMiB`=E01 最佳；`Budget/Reserve`=16K/2K（或 E03 选的 B 档若含 32K/4K 则单独一轮）；`Reserve=2048` 固定；`Prefill ∈ {512, 1024, 2048}`；`Thinking off`；MTP3；q8_0；A0 其余（按 §5.0；若用 b0：Vision CPU/Retained 1/headroom 128）。
- **测量**：code/long 的 effective prefill、纯 `prefill_compute_ms`、`kvmem_ms`、TTFT、decode、峰值、专家槽；short TTFT（噪声大，仅参考）。
- **判定**：优先看 `prefill_compute_ms`/长文 prefill/TTFT；若 P=1024 或 2048 使长文 prefill 明显提升且 decode 无 >噪声回退、峰值在红线内 → 采用；若仍像旧 E4 那样 decode 降/峰值升 → 退 512 并说明 poly2 下旧结论仍成立。
- **注意**：P=2048 需要 Reserve≥2048；`two_scratch_` 是否让 P=2048 的峰值不再明显上升，需要实测；longctx 时另行 E07。

#### E05 — auto headroom vs 旧固定

- **目的**：旧 128/512 固定是否应保留；新 auto 的解析值与效果。
- **固定**：E01/E03/E04 暂定；其余 A0。
- **变量**：`--elastic-headroom-mib auto`（默认） vs `128`（旧 `--elastic-experts-headroom --elastic-headroom-mib 128 --elastic-physical-reserve-mib 512`）；`--elastic-physical-reserve-mib 512` 两臂保持相同；确认 auto 是否接受为值（源码 preset 用 `auto`）。
- **测量**：decode、峰值、专家槽/缓存、expert hit、pcie_share、启动日志解析值；长文是否更稳。
- **判定**：auto ≥ 旧固定（噪声外）且峰值不越线 → 保持 auto；若旧固定显著更优 → 记录为“poly2 auto 在 16GB/8GB 下过激”，回归固定值（需再确认 worker 支持与日志）。
- **注意**：这是旧报告“8GB 核心机制”的延续；worker help 确认 `--elastic-headroom-mib auto` 有效（范围 0..1024 或 auto；默认 128），`--elastic-physical-reserve-mib` 默认 512（范围 256..4096）；当前 b0 用 128（旧风格），E05 是 auto vs 128 的直接对照。不要与 `--ram-experts-mib`/HostMiB 同时改。

#### E06 — MTP 与线程（快确认）

- **E06a MTP**：`DraftTokens 3 vs 2 vs 0`；固定 A0 其余（`SpeculativeMode=mtp`，`DraftPolicy=adaptive`；关闭臂 `none/0/fixed`）；记录 `drafts_offered/accepted`、tokens/轮、decode/wall、TTFT。3 若胜/平 → 冻结；2 若胜需复核样本与接受率分母（旧 bug 提醒：分母用 drafted extents）。
- **E06b 线程**：`--threads 16 vs 12 vs 8`；固定其余；记录 decode、CPU 占用、expert hit/pcie、RAM；16 若胜/平 → 冻结；若 12 在 4–6G 下显著更稳，记录为条件结论（不直接改默认）。
- **注意**：MTP 只在 solo；确保 `Concurrency=1`；`MTP=0` 时输出可能不同/更短（不是质量退化，但需同输出上限下比较）；`DraftPolicy` 固定/自适应只对 MTP 有影响，按预设 adaptive。**KVMem 前端把 `--window` 固定为 `1+DraftTokens`（MTP3→4）、`--lookup 0`**；worker 的 `--mtp-window` 只能 1..window，所以**本机 MTP3 的 window 就是 4，无法得到 8**；n-gram 查表草稿关闭；不要按发布/DMTP 的 8 窗口设计实验。E06c/E06d 见下。

#### E06c / E06d — 草稿头压缩（`--draft-head-q4` / `--draft-screen`，可选）

- **目的**：worker help 新发现的最接近 NInfer“草稿侧头压缩/短名单”的能力；只改草稿侧（target head 不动），验证能否降低每轮草稿成本/提高接受率而不伤 target 输出。
- **E06c（优先）**：WorkerArgs 加 `--draft-head-q4`（on/off）；固定 A0 + MTP3 + 其他暂定；测 decode、draft offered/accepted、tokens/轮、TTFT、峰值、关键点/输出分布；先 dry-run 确认前端不保留、worker 接受；若无效/增峰值则 off。
- **E06d（可选）**：`DraftScreen=true`（前端已暴露；+160MiB VRAM）；仅在 E06c 后且峰值有余量时试；测专家槽/命中/峰值/decode；8GB 上若挤专家缓存则 off。
- **判定**：草稿侧改动不进入“target 无损”声明；以 decode/接受率/峰值/关键点为判据；默认关，不纳入三档默认，除非收益显著且不破红线。

#### E14 — `--ple-direct`（高优先新增：PLE 表直读 NVMe）

- **目的**：旧 16GB 墙中 10.73GiB PLE 表是最大页缓存/内存竞争者；worker 的 `--ple-direct` 用 unbuffered 行读 + ~100MB row cache + SSD keep-alive 替代整张 host 映射。可能与 HostMiB 4–6G 形成互补或冲突。
- **前置确认**：dry-run/启动确认 `--ple-direct` 经 WorkerArgs 传入不被前端保留正则拒绝、worker 接受、日志/行为有 direct 读迹象；若不接受 → 记录并跳过 E14（不要绕过前端）。
- **固定**：A0（b0 或 Speed 预设，按 §5.0 选定）其余；MTP3；q8_0；Vision off；Budget/Prefill 暂定；`--draft-head-q4` 关。
- **变量**：`--ple-direct` on/off；与 `HostMiB ∈ {1536, 4096, 6144}` 做 2×3 子集（至少 on/off × {1536, 4096, 6144}；每格 1 启动，关键格 2 启动）。一次只把 `--ple-direct` 当主变量，HostMiB 交叉用于找拐点。
- **测量**：short/code/long decode/prefill/TTFT；131K 首轮 longctx prefill/TTFT/decode（若时间允许）；RAM 峰值/min_free、页缓存/可用内存、`pcie_share`、D: 读/剩余、PLE/direct 日志；关键点/3-needle；失败/OOM/超时。
- **判定**：若 on 后短/中不劣（噪声内）且 RAM 余量增加/长文更好/允许更高 HostMiB → 可纳入 A/B；若 NVMe unbuffered 读导致 decode/长文显著变慢或 D: 压力/超时 → off 并记录（仍是有价值结论）；不预设一定更快。
- **风险**：NVMe 读放大/SSD keep-alive 与 KVMem disk/视觉争 D:；长文 prefill 可能更慢；与 `--ram-experts-mib -1`/页缓存交互复杂；与 HostMiB 交叉时不要一次改两项以上。

#### E15 — `--vram-physical`（高风险可选）

- **前置**：确认 RTX 4060 Laptop 是否驱动显示（若 dGPU 驱动显示，按 worker help 不建议；若是 hybrid/仅计算，才考虑一次）。
- **变量**：WorkerArgs `--vram-physical` on/off；固定 A0 + E01/E03/E05 暂定；`--vram-pool` 保持关。测 decode、峰值/共享显存、OOM/驱动重置、专家槽/hit、长文。
- **判定**：任何不稳定/峰值越红线/共享显存增长 → off 并记录；若稳定且专家缓存/命中显著改善 → 可作候选，但需 E12 复测。**旧 `--vram-pool` 否决（专家槽 3444→3222、更慢）不等于本项；不要混称**。

#### E07 — 长上下文容量与 3-needle

- **目的**：重建本机 32K/52K/131K/192K/256K 曲线，验证 poly2 长文提升与 4–6G HostMiB；回答旧“256K 未测”。
- **固定**：`q8_0`、MTP3、`Thinking off`、Vision off；`Context=262144`；`Prefill` 按档（建议 1024 与 2048 各在 131K 对比）；`HostMiB` 按容量（3072/4096/6144）；`Budget` 16K/2K 与 32K/4K 各一轮（长文 EV 用 16K/2K 与 32K/4K 均可，需记录）；`Sink/Recent` auto vs 8K/8K（B 档）。**不要**同时变 HostMiB+P 除非容量边界需要并明确标注。
- **探针**：`needle.py`（三针 10/50/90%，约 131K/192K/256K）；`longctx.py`（旧开头定位题）可作辅助；记录实际 `prompt_tokens`（不是 chars）；每长度 ≥2 次（若时间允许 3 次），首段 decode 预热单列/丢弃（复现发布口径与旧报告“首段偏低”）。
- **指标**：`prefill`（有效+pure）、`prefill_compute_ms`、`kvmem_ms`（restore/paging/checkpoint/recall）、TTFT、稳态 decode（丢首段）、3-needle 3/3、峰值 GPU/RAM/min_free、`finish`、容量错误、cache/source、expert hit。
- **判定**：
  - 131K：≥旧 395 tok/s prefill、TTFT ≤332.6s、decode ≥26.9（预期显著更好），3/3；否则查 HostMiB/keep/召回。
  - 192K/256K：3/3 且无 OOM/红线才算可用；256K 若可，记录 prefill/TTFT/decode 与 max HostMiB；若不可，交付上限 131K（或 192K）并写明“256K 未通过/未测”。
  - HostMiB：131K 下 3072/4096/6144 对比；256K 下 4096 与 6144（必要时 8192，但 16GB 风险高，先算账再试）；不要把 256K 的成功建立在系统可用 <0.8GiB 上。
- **风险**：131K/256K prefill 数分钟；客户端 timeout 要足够；长 prefill 期间页面文件/磁盘可能抖动；不要在此时运行其他重任务；记录启动后第一次 vs 第二次的差异；256K 失败也是结论。

#### E08 — Agent / Quality 档

- **目的**：验证 poly2 质量档/Agent 刷新是否真的改善长程召回/多轮 wall，而不只是更占内存。
- **固定**：`HostMiB` 按 E07；`MTP3`、`q8_0`、`Vision off`、`Concurrency=1`；`Thinking off` 为性能主对比；另设 `Thinking on/medium`（16K cap）体验对比（单独 tag、单独结论）。`RetainedSessions`、`Sink/Recent`、`CacheMin`、`Budget/Reserve`、`Prefill` 按 bundle/消融。
- **探针**：
  - `agent_bench.py`（现有 3 轮，18K chars 参考资料）；需增强：跨轮 needle（首轮资料中埋 3 个代号，第 2/3 轮询问/复述）、每轮 `reused`/cached tokens、`kvmem_ms`/recall、TTFT/wall、答案关键点；
  - 工具轮版本：4–6 轮，每轮追加约 2–8K 工具结果，最后问首轮/中段事实；验证“工具轮工作集刷新/用户锚点保护”；记录 `recall_ms`、`restore_path`、`cache_source`、expert hit。
- **bundle 对比**：Quality（32K/4K+8K/8K+CacheMin 2048+RetainedSessions 4+Prefill 2048）vs Speed（16K/2K+auto keep+CacheMin 0+RetainedSessions 2+Prefill 1024）；两者均 `Thinking off`、同 HostMiB、同 MTP3。
- **消融（仅当 bundle 有收益/必要时）**：每次只改 1 项：
  - Keep 8K/8K → auto 1K/1K（同 Budget 32K/4K）；
  - CacheMin 2048 → 0；
  - RetainedSessions 4 → 2；
  - Budget 32K/4K → 16K/2K（注意 8K/8K 需 ≤ Budget，若保留 8K/8K 则 16K 恰好占满，最好同时改 keep 为 4K/4K 或 auto，并标 2 变量）；
  - Prefill 2048 → 1024（Reserve 4096 保持；或按有效）。
- **判定**：Agent 档的“必须项”：跨轮 recall 关键代号全对；长会话 `reused` 命中合理、无反复全量重算；TTFT/轮与 wall 在可接受范围；RAM/峰值不越线。若 Quality 只增加开销而无 recall 收益 → B 回到 Speed + 只保留有证据的单项（如 CacheMin/RetainedSessions）。若 `Thinking on` 使输出/质量改善但 wall 大增 → 作为体验档，不与 off 的性能数字混比。
- **风险**：多轮上下文增长可能触发 Host 容量/驱逐；Agent 轮次多、单轮长；保留 `RetainedSessions=4` 占 Host；小侧请求（标题/摘要）可能挤占——CacheMin 2048 的意义在此，需用“主会话 + 小请求”场景验证。

#### E09 — 视觉（overlay vs CPU）

- **目的**：验证 poly2 overlay 是否修复旧“专家槽减半且不恢复”；决定 C 档与 A/B 是否可常开视觉。
- **固定**：A0（或 B0，视使用）；`Vision=true` 显式；`Mmproj=D:\AI\qwen_model\mmproj-BF16.gguf`；`VisionTokens=1024`；`Thinking off`；其余按 A/B；`HostMiB` 按 A/B。
- **变量**：`VisionResidency=overlay` vs `cpu`；`resident` 仅在峰值允许时试 1 次（预计挤占专家/峰值，仅作边界参考）。
- **步骤**：
  1. 纯文本基线（Vision off 或 Vision on 但未发图）short/code 各 3 次；记录专家槽/缓存、峰值、hit。
  2. 发 1 张可判定图片（如 896×896 三色图形/文字；答案明确）；记录图片请求 TTFT/wall、视觉 token/耗时（若日志）、答案正确、峰值、专家槽/缓存、hit。
  3. 立刻再发文本 short（不等待）：记录“图片后文本 decode/峰值/专家槽”。
  4. 等待 **overlay ≥150s**（`elastic_idle_s=120` + 余量；CPU ≥ 300s + 余量）后，检查日志“image encoder stopped.../expert cache took its VRAM back”；再发文本 short，记录专家槽/缓存恢复与 decode；连续 2 次文本。
  5. CPU 档重复（图片编码较慢；记录图片延迟与 CPU/RAM 峰值）。
- **判定**：见 §4.3；旧 overlay 数据（19.4/54.8=35%）作为负控；若 poly2 overlay 仍 <90% 或 150s 后槽未恢复 → C=cpu，A/B 默认 Vision off 或 CPU；若 overlay 达标 → C=overlay；记录首次图片加载耗时与后续（是否缓存图像嵌入）差异。
- **注意**：不要只看 20s 就判 overlay；poly2 120s 才卸载；等待期间不要发图；记录 `--vision-elastic`/`elastic_idle_s` 实际值；CPU 视觉需额外 RAM（旧 0.84GiB 模型 + 激活），HostMiB 4–6G 时更紧，注意 RAM 红线。

#### E10 — 会话/SSD（可选但重要）

- **目的**：评估 KVMem canonical SSD（`DiskPath`+`DiskMiB` = `--kvmem-disk-path/mib`）对“重启/重开长会话”的 TTFT 改善，以及 D: 空间代价。**native prompt cache / conversation cache 被前端写死 0（`--prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0`），`STRATA_POLY_CONV_DISK_*`/conversation disk tier 在 KVMem 路径不生效**（§1.5）；`CacheMinTokens`/`RetainedSessions` 是 KVMem 会话层。不要测 conversation disk tier。
- **固定**：B0（或长会话 A）；`HostMiB` 4–6G；`RetainedSessions` 4；其余不变。
- **变量**：`DiskPath`+`DiskMiB`：关（0） vs 2048 vs 4096；**不要**同时改 `RetainedSessions`/`CacheMin`/HostMiB；一次只变 SSD 预算（路径固定到新建的短 ASCII 目录，如 `D:\KVMem\ssd-cache`；不要指向模型目录/旧目录）。先 dry-run 确认 `--kvmem-disk-path`/`--kvmem-disk-mib` 与 D: 写入。
- **探针**：同一 131K 会话：冷启动（无镜像/缓存）TTFT；保存/重开（或重启后同一 session）TTFT；命中/重算 token（`reused`/`prompt_read`/`prompt_total`）；输出关键点/3-needle；`restore_path`/`cache_source`/`kvmem_restore_ms`；D: 剩余；写放大/耗时。
- **判定**：恢复显著快于冷重算（如 ≥2× 或省 ≥30s）且输出/召回一致、D: 余量 ≥2GB、无抖动 → 可交付（作为 B 可选）；否则默认关（`DiskMiB 0`），不为了“可能的水合”牺牲 D: 和稳定性。**不要**把 SSD 当每 token KV 层；旧报告已否决每 token 换页思路。
- **注意**：旧模板 `DiskMiB:0`、旧最终配置未启用 SSD（旧报告未测）；poly2 需 path+positive 同时；先确认是否影响 `RetainedSessions`/canonical cache 语义与 D: 写入量；测试后清理缓存并记录大小。

#### E11 — 细调与有损边界（低优先）

- 只在 E01–E09 有稳定结论后做；每项 1 变量；不重复已被机制解释的旧否决项。
- 候选：`--expert-swaps 64/128/256`（worker 默认 64，旧/当前 128）；`--ram-experts-mib -1/-2/5120`（前端默认已追加 `-1`；`-2`=auto；`5120` 仅长文复核，若仍掉速则永久否决）；`RetainedSessions 2/4`（与 b0 的 1 对比）；`BlockTokens 32/64`（workbench 确认；worker 默认 32 启动固定；preset 可能 32）；`Sink/Recent`、`CacheMin`、`Prefill` 在 B 档的单变量消融；`QueryScorer/ScoreAggregation/GraphAlpha/Lrfu` 仅在 recall 失败且有具体假设时；`Thinking on/medium|high` 体验档；`--stage-mib/ahead/ring/next/read-mib`、`--cpu-share` 仅在 prefill 有明确证据时（WorkerArgs 可传；影响专家暂存/VRAM/CPU 分担）；`--no-graphs` 仅负控（确认 graph 默认收益/重捕；默认保持 graph 开）；`--hc-fp8` 为改精度，默认 off、不进三档。
- **有损/非严格项（默认全关，不进三档）**：`STRATA_ROUTE_TAIL_SKIP=7`（发布/源码：跳过冷专家，答案会变）；`--defer-rank 0`（旧：非字节级一致）；`--tail-skip`/`--skip-weight`/`--route-top`/`--cold-q2-lut`（旧：改答案/有损）；`--cache-bias`（仅 qwen35moe/Inkling，对 qwen4exp 空操作）；`--cold-lut`（旧：内存耗尽，保持关闭）；`--vram-pool`（旧：更慢，保持关闭）；`--hc-fp8`（Qwen4 HC 权重 FP8，改精度）。若做，必须：独立 tag、独立开关、配对质量集、默认关闭、报告标注“有损/非严格”，且不与 A/B 无损档混算。
- **判定**：任何有损项若净收益 < 噪声或质量翻转不可接受 → 否决；优先保证三档“严格/默认关”。

#### E12 — 稳定性复测

- **目的**：把筛选候选变为可交付；验证噪声、漂移、边界、回滚。
- **方法**：
  - ABBA 启动：`A1 → B1 → B2 → A2`（A=基线，B=候选；如需 `A3/B3`）；每启动 2 预热 + 5–6 测量/探针；端到端至少 2 次启动/臂；长文/视觉 2–3 次。
  - 混合长跑：30–60min 循环 short/code/long/agent/vision/longctx 子集；每 10min 记录 GPU/RAM/hit/decode；观察漂移/泄漏/降速；空闲 5min 后看恢复。
  - 边界：131K/256K（按交付）、长输出（max_tokens 上限/思考 off）、空/极短 prompt、连续重复请求、重启/重开、overlay 空闲卸载、长 prefill 取消/恢复（如可用）、视觉后文本。
  - 正负控：正控（E01 选出的 Host 档 vs 旧 1536；或 MTP3 vs 0）；负控（同配置两次启动；或 `threads` 近似；或故意容量错误）；确认仪器/门能变红。
- **指标**：跨启动中位/p10/p90、逐请求、启动时间、峰值、min free、hit/pcie、draft 接受、输出关键点、漂移、失败计数。
- **判定**：稳健胜（p90<基线 p10 或中位提升超噪声且 2 次启动同向）；无泄漏/漂移/红线；失败/NOISY 记录；未过者不交付；形成 `ab-experiment-log` 与 `release-checklist`；冻结。

### 5.3 时间盒（可压缩）

| 阶段 | 内容 | 预计 |
|---|---|---|
| Day 0 | P0 环境/工件/工装/基线/噪声/确定性；写 baseline-record/vram-budget 初版 | 2–3h |
| Day 1 | E01 HostMiB → E14 `--ple-direct` 预检/交叉（若接受）→ E02 Mirror → E03 Budget → E04 Prefill → E05 headroom → E06 MTP/threads/E06c | 5–7h |
| Day 2 | E07 长上下文（131K→192K→256K）→ E08 Agent/Quality → E09 Vision | 4–6h |
| Day 3 | E10 会话/SSD（可选）→ E11 细调（含 E15 可选）→ E12 稳定性/长跑 | 3–5h |
| Day 4 | E13 冻结、模板、最终报告、回滚演练 | 2h |

**最小可行集（时间不足时）**：P0 + E01 + E14 预检 + E03 + E04 + E07（至少 131K/256K）+ E09 + E12；E02/E05/E06/E06c/E08/E10/E11/E15 可缩为“快筛 + 记录未做/未测”，但不得省略基线、噪声、正确性/红线门与稳定性复测。**E14 若前端不接受 `--ple-direct`，记录后跳过，不要绕过 KVMem 前端。**

---

## 6. 指标与采集口径

### 6.1 探针定义（固定，不随档位改）

| 探针 | 输入 | 输出上限 | 采样 | 主指标 |
|---|---|---|---|---|
| `short` | 旧 55-token 中文问答（冬天静电 3 原因，300 字内） | 200 | greedy（T=0, top_p=1, top_k=1, presence/frequency=0） | short decode、TTFT、关键点（3 原因）；short prefill 仅参考 |
| `code` | 旧 3033-token：`probes\build_longform_wf.py` 6500 字符 + 三问（总体/步骤/风险，200 字内） | 200 | greedy | code decode、prefill、TTFT、关键点/围栏、长度=200 时标 `length` |
| `long` | 旧 7287-token：`probes\2019年408真题详解.md` 11000 字符 + 三点主旨（200 字内） | 200 | greedy | long decode、prefill、TTFT、3 点关键 |
| `longctx` | 32K/52K/131K/192K/256K 中文资料 + 开头问题（旧 `longctx.py`）或 3-needle | 64–96 | greedy | prefill（有效+pure）、TTFT、稳态 decode（丢首段）、关键点/3-needle、峰值、容量 |
| `needle` | 10%/50%/90% 三针 `K1/K2/K3` + 只输出三行 | 96 | greedy | 3/3 命中、prefill/TTFT/decode、`kvmem_ms`、峰值、RAM |
| `agent` | 18K 字符系统资料 + 3 轮；增强版 4–6 轮工具续接 + 跨轮 needle | 160/轮 | greedy | 每轮 TTFT/wall、reused/cached、decode、`recall_ms`、跨轮 recall、hit、峰值/RAM |
| `vision` | 1 张可判定图 + 问题；随后文本 short；等待 idle 后文本 short | 200 | greedy | 图片请求 TTFT/wall、视觉编码、图片后文本 decode、专家槽/缓存恢复、峰值/RAM、答案正确 |
| `determinism` | short + 1 个 longctx/needle，同配置 5 次 | 同探针 | greedy | SHA/长度集合、关键点通过率、是否可做哈希门 |

**字符→token 校准（必须执行前核对）**：旧实测 `185,000 chars → 52,326 tokens`、`450,000 chars → 131,263 tokens`，约 **3.43 chars/token**（中文资料）。因此 `needle.py` 默认 `--chars 220000` ≈ **64K tokens**，不是 131K；131K 约需 **450K chars**，192K ≈ **660K chars**，256K ≈ **880K chars**。每轮以 `usage.prompt_tokens` 为准，不要用 chars 当 tokens；`agent_bench.py` 的 18K chars 系统资料约 5K tokens，不是 18K tokens。探针长度分档目标：32K/52K/131K/192K/256K（按实际 `prompt_tokens` 归档）。

### 6.2 每请求/每次启动必录字段

- 请求：`prompt_tokens`、`prompt_read`、`prompt_total`、`reused`、`planned_cached_tokens`、`actual_cached_tokens`、`cache_source`、`restore_path`、`output_tokens`、`finish`（stop/length/error/disconnect）、`ttft_s`、`wall_s`、`prompt_ms`、`decode_ms`、**`prefill_compute_ms`**、**`kvmem_ms`**、`kvmem_restore_ms`/`kvmem_paging_ms`/`kvmem_checkpoint_ms`/`kvmem_recall_ms`、`decode_tok_s`（`predicted_per_second`/`decode_tok_s` 两套口径都记）、`prefill_tok_s`（`prompt_per_second` 与 `prompt_read*1000/prefill_compute_ms`（纯计算）两套都记）、`drafts_offered`/`drafts_accepted`、`hit_rate`（expert cache hit）、`pcie_share`、`ram_blobs`/`file_blobs`；输出：`text_sha256`、`text_len`、分析用 `text` 前 2000、`reasoning` 前 500、关键点布尔。
- 资源：整卡峰值 `gpu_peak_mib`、GPU 利用率/温度（若采）、`vram_free_mib`、`expert_cache_mib`/`expert_slots`、`ram_peak_mib`（total-avail）、`ram_min_free_mib`（**min**）、页面文件使用、进程私有提交/工作集（可选 `Get-Process`/`Get-Counter`）、D:/C: 剩余、共享显存（若可得）。
- 启动：配置 hash、`effective_parameters`、`native_argv`、`environment`（脱敏 ApiKey）、启动耗时、空闲 GPU/RAM、版本/worker hash、时间/温度/后台、`NOISY` 标记；**生效状态字段**：`ram_experts_mib`（前端默认 `-1`）、`window`（=1+DraftTokens=4）、`lookup`（0）、`prompt_cache`（0）、`conversation_cache`（0）、`kv`（q8_0）、`ple_direct`（on/off）、`draft_head_q4`、`draft_screen`、`vram_physical`、`no_graphs`、`stage_*`、`cache_min_tokens`、`sink/recent`（auto/explicit）。
- 汇总：每次启动每探针中位/p10/p90/min/max、跨启动中位/p10/p90、稳健胜/符号、失败/NOISY 计数、输出 SHA 集合。

### 6.3 采集实现要点

- 用现有 `bench.py` 扩展；`/v1/status.last_timings` 与 `/metrics.requests[-1]` 同时取，缺字段显式写 `null`（不要用 0 伪造）；`finish=length` 与 `stop` 分开统计。
- 采样：`nvidia-smi --query-gpu=memory.used,utilization.gpu,temperature.gpu --format=csv,noheader,nounits` 0.25–0.5s；RAM 采样同频；长文/视觉可用 0.5s；记录启停采样窗口。
- 度量隔离：测量驱动只走 API；不在被测服务内做 profiling；不与被测服务共用计时；每请求间隔 ≥0.4–0.8s；每探针 warmups 固定 2（short/code/long）、长文/视觉按 1–2；丢弃冷启动首个样本（长文首段 decode 单列）。
- `decode` 口径：优先 `predicted_per_second`（/v1/status）与 `requests[].decode_tok_s`（/metrics）中与旧 `predicted_per_second` 一致者；记录两者；同时报 wall；不把“答案变短”带来的 decode 升高当收益。
- `prefill` 口径：有效 = `prompt_read*1000/prompt_ms`（旧 `prompt_per_second`）；纯计算 = `prompt_read*1000/prefill_compute_ms`；KVMem 开销 = `kvmem_ms`（恢复/换页/检查点/召回）；同时报；短 prompt 固定开销大，以 TTFT 为主。
- `hit_rate` = `hits/lookups`（expert cache）；`pcie_share` = `offloaded/routed`；两者一起看；专家缓存命中率必须在相同 warmup/输出长度/探针下比较；记录 warmup 后的稳态值。
- 输出/日志：每启动保存 `logs\<tag>.log/.err.log`、`results\<tag>.json`、`configs\<tag>.json`、`ab` 台账；保留失败日志；原始日志与汇总分离。

---

## 7. 验收门槛（按档位）

> 初始阈值在 P0 噪声底出来后校准；下表为“不得突破”的硬门 + “稳健胜”的性能门。若与噪声冲突，以实测噪声为准；不得为了达标放宽质量/红线。

### 7.1 通用硬门（三档共用）

- [ ] `/health` 200；启动在超时内（冷启动首次可 5min，热启动 2–3min）；无 OOM/驱动重置/异常重启。
- [ ] 请求 `finish` 正常（`stop`，或 `code` 在 `max_tokens` 时 `length` 且内容完整）；无 `error`/`disconnect`；无空/NaN/截断异常。
- [ ] 质量关键点全过；longctx/needle 3/3（目标长度）；Agent 跨轮关键事实全对；视觉答案正确；代码围栏闭合。
- [ ] GPU 整卡峰值 ≤7.6GiB（目标 ≤7.5GiB）；无共享显存持续增长；`vram_free`/专家槽可解释。
- [ ] 请求期间系统可用内存 ≥0.8GiB（目标 ≥1.0GiB）；无持续硬缺页/页面文件抖动；空闲可用 ≥1.5GiB。
- [ ] D: 剩余 ≥2GiB（目标 ≥4GiB）；不写模型目录；SSD 缓存按预算；C: 页面文件不失控。
- [ ] 有损/非严格开关全关（除独立有损实验 tag）；开关状态与启动日志可审计。
- [ ] 配置生效已由 dry-run/日志确认；与交付 config 一致。
- [ ] 失败条件/回滚路径已写；回滚已验证到旧配置（可启动/可推理）。

### 7.2 档位性能门（初定，P0 后校准）

| 档位 | 主指标 | 必须满足 | 取舍规则 |
|---|---|---|---|
| A 日常 | short decode、code decode、TTFT；long prefill/TTFT | 相对 A0：候选在 short/code decode 至少一项稳健胜且另一项不回退 > 噪声；TTFT 不回退 > 噪声；long prefill/TTFT 不回退 > 噪声；GPU/RAM 红线；质量关键点全过 | 若“长文更快/短中变慢”超过噪声 → 不强行一档，A 偏短中、B 偏长文；decode 优先于 prefill；若 HostMiB 4–6G 仅长文赢而 short/code 掉 >10% → A 用较低 HostMiB，B 用 4–6G |
| B Agent/长文档 | 131K/256K prefill（pure+有效）、TTFT、稳态 decode、3-needle、跨轮 recall、Agent wall/reused | 131K（及 256K 若交付）3/3；prefill/TTFT 相对旧 395/332.6s 改善或至少不差；稳态 decode ≥ 旧 26.9 且相对 A0 不崩；跨轮关键事实全对；RAM/GPU 红线；Quality vs Speed 若只慢无 recall 收益 → 不采用 Quality bundle | 长文 prefill/TTFT、召回优先于极限 decode；若 Quality 使 decode 掉 >20% 且 recall 无提升 → 回 Speed；若 thinking on 改善质量但 wall 大增 → 作体验档，不混比；256K 若不稳 → 交付上限 131K/192K 并写明 |
| C 视觉 | 图片请求 TTFT/wall、图片后文本 decode、专家槽/缓存恢复、答案正确 | 图片答案正确；图片后文本 decode ≥ 纯文本 90%；overlay 空闲 ≥150s 后专家槽/缓存恢复 ≥95%；峰值 ≤7.5GiB；RAM 红线；CPU 档图片延迟/内存可接受 | overlay 达标 → 用 overlay；否则 CPU；不使用 old 的“20s 未恢复”作为唯一依据（poly2 120s 卸载）；A/B 不默认开视觉（除非 overlay 已证明 0 影响） |

### 7.3 判定与记录

- `keep`：硬门全过 + 主指标稳健胜或明确无损取舍 + 至少 2 次启动同向 + 回滚可行。
- `drop`：硬门失败，或主指标回退超噪声，或收益<噪声且成本更高；记录原因与条件。
- `suspect`：中位改善但符号/启动不一致 → 加样本（n≥3 启动/≥6 测量）；仍不稳则 `pause`，不交付。
- `pause`：NOISY/环境异常/资源红线边缘 → 清理后重跑；不写结论。
- 每个结论必须带：档位、模型、GPU/驱动、配置、探针、n、中位/p10/p90、噪声底、质量结果、红线、证据位置、回滚。

---

## 8. 需要从 poly2 源码/配置/启动日志确认的 knob（不拍脑袋）

> 状态：以下多数已从 poly2 包内源码核对；标 `[待确认]` 的必须在 P0 用 dry-run/`--help`/日志/实机确认。参考路径均为 `scratch\poly2-src\kvmem-v0.20.poly2\...`。

### 8.1 必须确认（P0 清单）

| # | 项 | 为什么 | 怎么确认 | 若确认错误的影响 |
|---|---|---|---|---|
| 1 | zip/worker 身份与哈希、`VERSION`、`BUILD-INFO` | 旧/新混用会得出假结论 | 校验 SHA-256；记录 `VERSION`/`BUILD-INFO`/`strata-poly.exe` SHA；`SHA256SUMS` | 所有结论作废 |
| 2 | **实际 preset 值**（Speed/Quality） | preset JSON 与发布文字有差异（`SpeculativeMode:none`、`Vision:false`、`HostMiB:12288`、`Thinking on`） | 读 `ui/dist/monitor/launcher.js`（已核对）；以 dry-run 的 `effective_parameters` 为准 | 基线错、MTP/视觉没开 |
| 3 | **Qwen4 MTP 自动适配是否触发** | preset 写 `none`，靠 `adaptPolyModelDefaults`；脚本/API 不经 UI 体检可能不触发 | dry-run/启动日志确认 `--spec mtp`/`--draft-tokens 3`/`--draft-policy adaptive`；或显式传 `SpeculativeMode=mtp` 等 | 误以为 MTP 开、实际未开 |
| 4 | **Auto-Vision 是否触发 / 实际 residency** | preset `Vision:false`；只有 UI 适配或显式传参才开 | dry-run 确认 `Vision`/`VisionResidency`/`--vision-elastic`；`mmproj` 路径；启动日志 `images: ...` | 文本基线被视觉常驻/不常驻混淆 |
| 5 | **HostMiB 默认 12288 无自动下调** | 16GB 上可能直接 RAM 压力 | 读 `commonPreset`/dry-run；显式设 `HostMiB`；观察是否自动改 | 静默 OOM/换页 |
| 6 | **Prefill 有效值受 Reserve 截断** | `min(Prefill,Reserve)`；旧 E4 与 poly2 默认可能混比 | 读 `token-settings.ps1`；dry-run `effective`；日志/KVMEM 参数 | 误以为测了 P=2048 |
| 7 | **`STRATA_POLY_MIRROR` 默认 0、显式 =1 可覆写** | 量化 poly.13 镜像代价；不解释旧 1536（旧版无此机制）；高风险对照 | 读 `tools/polystrata/server.py`（已确认）；启动 env 注入；日志/内存观察 | 误判旧结论/新机制 |
| 8 | **`--elastic-headroom-mib auto` 接受与解析值** | 旧用 128；preset 用 auto；`auto` 可能在不同 RAM/GPU 下不同 | dry-run/启动日志看解析；`--help`/worker 日志；E05 | 旧固定值是否要保留 |
| 9 | **`--expert-swaps`、`--threads`、`--ram-experts-mib`、`--cold-lut`、`--defer-rank`、`--tail-skip`、`--route-top`、`--cache-bias`、`--vram-pool` 在 poly2 是否仍有效/适用** | 已从 `logs\stratapoly-poly2-help.txt` 确认存在：`--expert-swaps` 默认 64、`--threads` 默认 70%、`--ram-experts-mib` 默认自动但前端强制 `-1`、`--cold-lut`、`--defer-rank`、`--tail-skip`/`--skip-weight`、`--route-top`、`--cache-bias`（仅 qwen35moe/Inkling）、`--vram-pool`、`--vram-physical`；`--tail-skip` 可由 `STRATA_ROUTE_TAIL_SKIP` 替代 | 读 `logs\stratapoly-poly2-help.txt`/`tools\polystrata\server.py`（已核对）；dry-run 确认生效；不支持的不得写入配置 | 配了空操作/启动失败 |
| 10 | **`CacheMinTokens` 语义与 Effective** | preset 2048；`--cache-min-tokens` → `--kvmem-cache-min-tokens`；help“Minimum complete restorable history to retain; 0 disables filtering” | 读 `tools/polystrata/server.py`（已核对）；E08 消融 | 误以为保护小请求/主会话 |
| 11 | **`RetainedSessions` 语义/数量** | Quality 4 = 3 空闲+当前；Speed 2；旧 1 | 读 `start-backend`/`start-polystrata`/`tools`（已核对）；日志/多会话测试 | 会话被过早驱逐/占 Host |
| 12 | **`SinkTokens/RecentTokens` auto 值与显式 8K/8K** | auto 计算（Budget 16K/32K→1024/1024）；8K/8K 需 ≤ Budget | 读 `token-settings.ps1`/`launcher.js`（已核对）；dry-run；E08 | 8K+8K 在 16K Budget 下占满/报错 |
| 13 | **Vision overlay 的 `elastic_idle_s`（120s）与 CPU `CpuVisionIdleSeconds`（300s）实际值/可否改** | 旧 overlay 20s 未恢复 vs 新 120s 卸载；恢复测试必须等足 | 读 `serve/server.py`（已确认默认 120）；启动日志 `images: ... 120 s`；E09 | 误判恢复失败/成功 |
| 14 | **canonical SSD 与 conversation disk tier 的字段/语义** | 已核对：KVMem 前端写死 `--prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0`；只有 `DiskPath`+`DiskMiB` → `--kvmem-disk-path/mib` 可用；conversation disk tier 在 KVMem 路径不生效 | 读 `tools\polystrata\server.py` L386（已核对）；dry-run；E10 先小预算 | 误开/写爆 D:；水合结论错 |
| 15 | **指标字段与口径** | 需区分纯 prefill/有效 prefill/KVMem 开销/expert hit/pcie_share | 读 `serve/server.py`/`kvmem_monitor.py`（已核对）；P0 实测 `/metrics`、`/v1/status` 字段 | 采集错、结论误 |
| 16 | **Thinking 默认与自动行为** | preset on/medium；旧 off；`thinking_mode on` 默认 effort 对 qwen4exp 为 high（无显式 effort 时） | 读 `tools/polystrata/server.py`（已核对）；dry-run/日志；性能协议显式 `ThinkingMode=off` | 口径断点/200-token 只出思考 |
| 17 | **`--conversation-cache-min-tokens` 默认 1024 与 preset `CacheMinTokens` 是否同一层** | 已核对：两者不同层；KVMem 前端把 conversation cache 写死 0，故 `--conversation-cache-min-tokens` 在本路径不生效；preset 的 CacheMin 走 `--kvmem-cache-min-tokens` | 读 `tools`/`serve`（已核对）；启动 argv/日志；E08/E10 | 误归因 |
| 18 | **引擎是否可调 CUDA Graph / 内核** | `GraphAlpha` 是图召回评分，不是 CUDA Graph；worker 默认按层录 CUDA graph、`--no-graphs` 可关闭（无“开 graph”开关）；C++ 引擎为预编译 exe，zip 只含 wrapper Python/JS + 预编译 worker（无 C++/CUDA 源；只检出一个 `serve/_fast_stream.c` 小扩展） | 读 `logs\stratapoly-poly2-help.txt`（已核对）+ 检查 zip（无 C++/构建链）；`--no-graphs` 仅负控；确认无源码构建路径 | 浪费在不可行内核迭代；误设 `GraphAlpha` |
| 19 | **`STRATA_FATTN`/`STRATA_FDEC` 默认 1；是否可关/是否影响 Qwen4** | 默认引擎加速；改动可能影响正确性/性能 | 读 `tools`（已核对默认 1）；是否适用 qwen4exp/是否需测；非必要不动 | 干扰/误解 |
| 20 | **`STRATA_ROUTE_TAIL_SKIP` 默认 0、=7 有损；`STRATA_KVA`/`STRATA_ROUTE_PRIOR` 适用性** | 发布/源码称 tail-skip 改答案；KVA/ROUTE_PRIOR 主要 Flash-Next/12GB，不适用 qwen4exp；worker help 另有 `--tail-skip`/`--skip-weight`/`--route-top`/`--hc-fp8`；`--cache-bias` 仅 qwen35moe/Inkling | 读 `speed_switches.py` + worker help（已核对）；dry-run env；默认保持 0；有损单列 | 误开有损/无效开关 |
| 21 | **`BlockTokens` 32/64** | 默认 32，启动固定；旧日志 KVMEM_BLOCKS 可能 64；不属于常规调参 | dry-run/启动日志 `KVMEM_BLOCKS`；E11 仅在必要时试 64 | 误把分块差异当收益 |
| 22 | **`--vision-tokens`/图片上限、`mmproj` 路径、视觉缓存** | 影响图片延迟/峰值；首次与后续不同 | dry-run/日志；E09 首次 vs 第二次 | 图片延迟/峰值归因错 |
| 23 | **启动端口/旧进程/控制台 18199/18200 关系** | 旧服务/控制台并存会抢端口/显存 | `engine_ctl.ps1`/`Get-NetTCPConnection`；确认 18200/18199 空闲；控制台可不开（API 直连） | 端口冲突/双服务 |
| 24 | **是否有“固定专家放置/确定性模式”** | 关系到能否做逐位门 | 仓库 32K 文档称功能测试冻结专家放置、吞吐测试不冻结；找 `--help`/文档是否暴露；当前未见用户 knob | 若没有，坚持“输出分布+关键点/召回”门，不伪造逐位 |
| 25 | **`--defer-rank`/`--tail-skip` 等旧 worker 参数在新版的位置** | 旧 README 有；poly2 可能改为 env/移除 | `--help`/strings/启动日志；不支持的不要配 | 空操作/启动失败 |

### 8.2 已确认可直接用的参数映射（来自包内脚本）

- `HostMiB` → `--host-mib`（PolyStrata wrapper）→ 原生 `--kvmem-host-mib`；`Budget` → `--budget`/`--kvmem-budget`；`Reserve` → `--reserve`/`--kvmem-gen-reserve`；`Context` → `--context`；`MaxTokens` → `--max-tokens`；`Prefill` → `--prefill`/`--prefill-chunk`（受 Reserve 截断）；`BlockTokens` → `--kvmem-block-tokens`（32/64）；`VramReserveMiB` → `--vram-reserve-mib`；`SinkTokens`/`RecentTokens` → `--sink-tokens`/`--recent-tokens`（空=auto）；`CacheMinTokens` → `--cache-min-tokens`（→ `--kvmem-cache-min-tokens`）；`RetainedSessions` → `--retained-sessions`/`--kvmem-sessions`；`KvType` → `--kv-type`；`MtpDrafts`/`DraftTokens` → `--mtp-drafts`/`--draft-tokens`；`SpeculativeMode` → `--spec`（none/mtp/dmtp/guess）；`DraftPolicy` → adaptive/fixed；`Concurrency` → `--max-concurrency`/`--concurrency`；`ThinkingMode`/`ThinkingBudget`/`ReasoningEffort`；`Vision`/`VisionResidency`/`VisionTokens`/`CpuVisionIdleSeconds`/`Mmproj`；`DiskPath`/`DiskMiB`；`WorkerArgs` 追加在 `--` 之后（如 `--elastic-experts-headroom --elastic-headroom-mib auto --elastic-physical-reserve-mib 512 --expert-swaps 128 --threads 16`）；`STRATA_POLY_MIRROR` 走环境变量（默认 0）。
- 不要用：`GraphAlpha` 当 CUDA Graph；`RecallStrategy=layerwise`（PolyStrata 未交付，仓库文档称仅 NInfer dense Qwen 27B）；`NgramDrafts`/`FastPrefill`/`DeviceProfile` 对 PolyStrata（`start-polystrata.ps1` 明确抛错）；`--vram-pool`/`--cold-lut` 旧法（除非重新有证据且安全）。

### 8.3 由 worker `--help` 新确认/新增的条目（2026-12-17 03:45；详见 §1.5）

| 项 | 结论 | 依据 | 动作 |
|---|---|---|---|
| `--kv q4_0` / `--kv nvfp4` | worker 原生支持；KVMem 前端 `--kv-type` 不接受、`--kv` 被保留 → **受支持路径不可用** | `logs\stratapoly-poly2-help.txt`；`tools\polystrata\server.py` L149/L373/L393 | 不写进配置；dry-run 验证 `--kv q4_0` 被拒并记录；不作本轮实验 |
| `--basinkv`/`--kv-sparse`/`--kv-resident` | worker 有（BasinKV 稀疏 KV 卸载 + lookahead prefetch；`--kv-resident`）；KVMem 前端保留/不暴露 → **本轮不可用** | worker help；`tools\polystrata\server.py` L373 | 不试；仅作为“引擎有能力但 KVMem 不开放”证据 |
| `--ple-direct` | worker 有（qwen4exp PLE 行直读 NVMe）；前端未保留/未暴露 → **可经 WorkerArgs** | worker help；`tools\polystrata\server.py` L373（不在保留正则） | **E14 高优先**；先 dry-run/启动验证；与 HostMiB 交叉 |
| `--draft-head-q4` | worker 有（Qwen4 草稿头 Q4_0，target head 不动）；前端未保留 → **可经 WorkerArgs** | worker help | **E06c**；先验证；默认关 |
| `--draft-screen` | worker 有（2-bit shortlist + exact rescoring；+160MiB）；前端已暴露（`DraftScreen`） | worker help；`tools\polystrata\server.py` L165/L433 | E06d 可选；8GB 峰值敏感 |
| `--mtp-window` / `--window` / `--lookup` | KVMem 前端固定 `--window = 1+DraftTokens`（MTP3→4）、`--lookup 0`；`--mtp-window` 有效 1..4；**window=8 不可用** | `tools\polystrata\server.py` L385；worker help | 不设计 window 8/验证位 8 实验；E06 仅 MTP3/2/0 |
| `--vram-physical` | worker 有（物理空闲 VRAM；DXGI 约留 1GB；仅建议不驱动显示的 GPU）；前端未保留 → 可经 WorkerArgs | worker help | **E15 高风险可选**；先确认 dGPU 显示状态；不默认 |
| `--ram-experts-mib` 默认 | 前端自动追加 `-1`（全进内存）；`-2`=auto；旧 5120 仍可显式；除非 WorkerArgs 显式给 | `tools\polystrata\server.py` L380-383；worker help | 记录 effective；E11 对比 `-1/-2/5120` |
| native prompt/conversation cache | 前端写死 `--prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0`；`CacheMinTokens`/`RetainedSessions`/`--kvmem-disk-*` 是 KVMem 层 | `tools\polystrata\server.py` L386 | 不测 conversation disk tier；E10 只测 KVMem disk |
| `--expert-swaps` / `--threads` / `--stage-*` / `--cpu-share` | worker 默认 swaps 64、threads 70%；stage/cpu-share 可调；前端未保留（可传 WorkerArgs） | worker help | E06/E11；stage 仅 prefill 有证据时 |
| `--no-graphs` | 默认 graph 开；可关；前端未保留（可传 WorkerArgs） | worker help | 仅负控；默认保持开 |
| `--hc-fp8` | Qwen4 HC FP8（SM89+），改精度；默认 off；前端未保留 | worker help | 有损单列；不默认 |

---

## 9. NInfer 思路：哪些能迁移、哪些不能迁移（防止生搬硬套）

### 9.1 先看差异（为什么 NInfer 结论不能直接搬）

| 维度 | NInfer 案例（kit `case-ninfer-4080s`） | 本机 KVMem/PolyStrata |
|---|---|---|
| GPU/显存 | RTX 4080 SUPER **32GB** | RTX 4060 Laptop **8GB**（8188MiB） |
| 系统内存 | **96GB** | **16GB DDR5 单通道** |
| 模型/量化 | Qwen4-35B-A3B，IQ3_S，256 专家 top-8 | Qwen4-35B-A3B GSQ-RCO IQ3_XXS，两片 25.19GiB；256 专家 top-8；41 层；**10.73GiB n-gram/PLE 表从 NVMe 按需读**；10 层注意力 + SSM/GDN 混合 |
| 引擎 | NInfer，自研 CUDA 内核、CUDA Graph、DFlash2、65K 提案头、ngram/suffix copy、全宽验证、有损验证 G | KVMem + PolyStrata `strata-poly.exe` **预编译**；包内仅 wrapper Python/JS + 预编译 worker + `BUILD-INFO` 的 patches 元数据（无 C++/CUDA 源与构建链）；MTP≤3 **solo-only**；无 DFlash2 权重；无 min-p/验证宽度/有损 G 用户 knob。worker 原生有 q4_0/nvfp4、BasinKV、`--kv-resident`、`--ple-direct`、`--draft-head-q4`，但 KVMem 前端只开放其中一部分（§1.5） |
| KV | rk4v4 4.375b（K Hadamard+Lloyd-Max；V INT4），bf16 的 1/3.7；131K 省 1.85GiB | KVMem 受支持路径 Qwen4 **仅 f16/q8_0**；worker 原生 q4_0/nvfp4 被前端挡住；q8_0 是下限；Host KV 是容量层 |
| 并发 | c1/c8（8 路 full-width） | 单用户桌面；MTP solo；`Concurrency>1` 失 MTP；8GB/16GB 不适合 c8 |
| 瓶颈 | GPU 97% 忙（decode）/94%（prefill）；MoE 算力与带宽；DFlash2 草稿/验证位利用率；权重带宽 | **16GB RAM + NVMe PLE 表 + 专家 host 驻留 + Host KV 争抢**；GPU 常等 host/PCIe/页缓存；专家缓存仅 ~3.4–3.9GiB；显存/内存墙先于算力墙 |
| 启动/恢复 | 131K 冷 32.2s → 水合 1.48s；2GiB 主机预算 | 旧 131K prefill TTFT 332.6s；SSD/会话恢复可选；D: 旧报告 ~15GB/当前 ~34GB、C: 仅 ~4GB；旧 52K/131K 全量 prefill |
| 小卡数据 | 8/12/16GB 是**同一张 32GB 卡按显存预算模拟**（100.4/263/366 tok/s） | 实体 8GB 卡；旧实测 55–69 tok/s（日常）/26.9（131K）；发布 5050 8GB 40–50 tok/s（不同机/量化） |
| 有损 | 宽松验证 G=0.5：+6.8%，2 新错/3 新对；G=4 风险更高；默认关 | 无 lossy G；`tail-skip`/`defer-rank` 等是另一类“跳专家/异步”；默认全关；用户三档不应含 lossy |

### 9.2 迁移矩阵（逐条）

| NInfer 思路 | 在本机是否可迁移 | 判定/替代动作 |
|---|---|---|
| **内核迭代/快筛**（931 版本；MoE up/down、Q8_0 shared、BF16 GEMV；GPU 97% 忙） | **不可直接迁移** | 引擎是预编译 exe；无 C++/CUDA 源码与构建链（`workers/polystrata/strata-poly.exe`；zip 仅 wrapper/预编译 worker/patches 元数据）。且本机瓶颈在 RAM/NVMe/expert host，不在 kernel launch/GPU 算力。**替代**：先测 GPU 利用率、`expert hit`、`pcie_share`、`prefill_compute_ms` vs `kvmem_ms`；若确实 GPU 算力占比高再谈源码/上游；不要做微基准“胜利”。**可迁移的方法**只有“快筛+逐位门+台账”，前提是可编译；当前不成立。 |
| **投机验证位/全宽验证**（64 列；c8 599→647；c1 多验 4 列反而慢 22%） | **不可迁移** | PolyStrata MTP 仅 solo，drafts 0..3，无验证宽度/min-p/全宽/DFlash2/65K 头；`Concurrency>1` 反而失 MTP；KVMem 下 `--window=4`、`--lookup 0`，`--mtp-window` 最大 4，**没有 window 8/验证位 8**；worker 的 `--draft-head-q4`/`--draft-screen` 只是草稿头压缩/短名单，不是全宽验证。**替代**：固定 `Concurrency=1`；测 `MTP 3 vs 2 vs 0` 的接受率/offered、tokens/轮、decode/wall；E06c/E06d 测草稿头；用盈亏式只在有成本拆分时用；不要“加长草稿”。 |
| **CUDA Graph / 一形状一张图**（599→647；launch 3592→1973） | **不可直接迁移（默认已开，无增益开关）** | worker 默认按层录 CUDA graph 并重放；只有 `--no-graphs` 可关（负控），无“开 graph”开关；`GraphAlpha` 是图召回评分（`QueryScorer/GraphAlpha`），**不是** CUDA Graph；不要误设。**替代**：`--no-graphs` 仅作负控确认 graph 默认收益/排查重捕；用 `prefill_compute_ms`/`kvmem_ms`、监控、TTFT 观察调度/空等；不要指望通过参数拿 2×。 |
| **4-bit KV（rk4v4）**（4.375b、1/3.7、131K decode +25.5%、prefill −10.6%、PPL/NIAH 门） | **不可迁移（受支持路径）** | KVMem 前端 Qwen4 仅 f16/q8_0；worker 原生 `--kv q4_0`（4-bit KV，`--kv-resident` 下 Host/PCIe −47%）与 `--kv nvfp4`（Qwen4 SM80+，KV VRAM 约 −47%）**存在但前端 `--kv-type` 不接受、`--kv` 保留禁止**；直连 worker 超出本轮。无 rk4v4 路径。**替代**：q8_0 + HostMiB/keep/CacheMin/长上下文容量；若未来前端开放 q4/nvfp4，按有损长文实验（PPL/needle/代码配对、prefill 代价）单列，不能默认。**可迁移原则**：KV 每 token 字节账、长文质量门、prefill 代价。 |
| **分块预取/会话恢复**（131K 32.2s→1.48s；262K 26.9→4.0；4KiB/lookahead/三级） | **部分可迁移** | KVMem 路径只有：`--kvmem-disk-path/mib`（canonical SSD）、`RetainedSessions`、`CacheMinTokens`、长 prefill 滚动检查点/取消恢复、Agent 工具轮刷新；**native prompt/conversation cache 被前端写死 0**；worker 的 BasinKV（稀疏 KV 卸载 + lookahead prefetch）与 `--kv-resident` **被前端保留/不开放**（§1.5）；没有 MFlashKV 的 4KiB/lookahead/独占 NVMe 外壳；SSD 不能做每 token 换页。**替代**：E10 测冷/热/重开 TTFT、命中/重算、输出关键点、D: 空间；只把 SSD 当恢复/冷层；先算带宽账；不要复制 32GB 水合数字。 |
| **内存卸载/主机分层**（KV 进内存 + 专家进内存；专家缓存 0/2/4/6G→32.4/110.5/192.1/235；CPU 线程 6 最优；8GB 模拟 100.4） | **直接可迁移（方法），数字不可搬** | 这是本机核心：`HostMiB`、`--ram-experts-mib`（前端默认 `-1`）、`--elastic-*`、`--expert-swaps`、`--threads`、Prefill workspace、Host KV vs PLE 页缓存；**新增 `--ple-direct`（PLE 行直读 NVMe）可经 WorkerArgs**，直接针对 10.73GiB PLE 墙。但 NInfer 是 96GB/32GB、6 线程最优；本机 16GB 单通道、旧 16 线程最优、旧 `--ram-experts-mib 5120` 腰斩、旧 `--cold-lut` OOM。**替代**：E01 HostMiB 扫描、E14 `--ple-direct`、E05 headroom、E06 线程、E11 ram-experts/swaps；用 VRAM/RAM 账与 hit_rate/pcie_share，不用 NInfer 拟合“+1pp ≈ +2.1%”直接预测。 |
| **有损投机/宽松验证**（G=0.5 +6.8%，2 新错/3 新对；G=4 6/7；默认关） | **不可直接迁移；原则保留** | 无 lossy G；相关但不同的是 `STRATA_ROUTE_TAIL_SKIP=7`（跳冷专家，答案会变）、`--defer-rank`（旧非字节级一致）、`tail-skip`/`route-top`/`cold-q2-lut`。**替代**：默认全关；不在三档加入；若实验，独立 tag + 配对质量 + 默认关闭 + 报告翻转；不追 +6.8% 这类小收益冒质量风险。 |
| **按硬件复用流程**（8/12/16GB 模拟、每档配方、按硬件选） | **可迁移** | 本机 8GB+16GB 是独立档；发布 5050/UD-Q4 的数字不可当本机；poly2 自动适配（6–8GB MTP3、≥10GB DMTP、8GB NVIDIA overlay、auto headroom）是按硬件分层。**替代**：A/B/C 三档 = 按负载/硬件冻结的配方；记录硬件指纹；驱动/引擎/模型变化后复测（`presets.py` 的 identity/staleness 思路可借用）；不要照抄 32GB/96GB 配方。 |
| **c8/多路聚合/全宽** | **不适用** | 单用户桌面；MTP solo；8GB/16GB；旧报告未做并发。**替代**：`Concurrency=1`；若 Agent 多子代理并发，先串行/队列，不期望 c8 MTP；如需并发另立项目并注意 MTP 失效/专家缓存抖动。 |
| **PPL/NIAH/质量评测**（32K PPL +0.15%、88K NIAH 2/2、HumanEval-164） | **部分可迁移** | PolyStrata API 未确认 logprobs/PPL；有 3-needle/关键点/代码；无现成百题评测。**替代**：用 needle（10/50/90%）、Agent 跨轮、代码围栏/关键点、输出分布；若需要 PPL/百题，先确认 API/外部工具，不要伪造；不把 NInfer 的 PPL 阈值当本机门。 |

### 9.3 必须避免的 8 个误用

1. 把 NInfer 的 32GB/96GB 数据、8/12/16GB 模拟档、632/1394 tok/s 当本机目标或基线。
2. 在 8GB/16GB 上开 c8/full-width/多草稿/DFlash2（无权重/无 knob/MTP solo）。
3. 把 `GraphAlpha` 当 CUDA Graph，或把图召回调参当图捕获优化。
4. 以为有 4bit KV/rk4v4 可开，或把 `q4_0` 当作 KVMem 路径可用（Qwen4 在 KVMem 受支持路径只 f16/q8_0；worker 原生 q4_0/nvfp4 被前端挡住，直连 worker 超出本轮）。
5. 把“+6.8% 有损投机”或“跳专家 tail-skip”当年化/默认收益；在 200-token 短输出上测有损，忽略 wall/答案变短。
6. 照抄 NInfer CPU 线程 6 / 专家缓存 6G / Host 12G；本机相反证据（16 线程、4–6G Host、旧 ram-experts 5120 腰斩）。
7. 用发布基准（5050/UD-Q4/high/16K/2K）与本机（4060/GSQ IQ3_XXS/thinking off）直接做百分比结论。
8. 忽略 16GB 单通道/10.73GiB PLE NVMe 表的真实墙，去追 GPU 利用率/内核微基准。

---

## 10. 最终报告与模板字段清单（对照 kit 模板）

> 交付物建议放在 `D:\desktop\work\10月\kvmem-tuning-20261217\`：`tuning-plan.md`（本文）、`baseline-record.md`、`vram-budget.md`、`ab-experiment-log.md`（或按实验分文件）、`release-checklist.md`、`REPORT.md`、`configs\`、`results\`、`logs\`、`probes\`、`reference\`。

### 10.1 `baseline-record.md` 必须字段（kit + KVMem 特化）

- 基本信息：日期/负责人/档位（A/B/C）；**引擎版本 `0.20.poly2` / PolyStrata `v0.2.20-poly.13`**；zip 文件名/大小/SHA-256；`strata-poly.exe`/`strata-vision.exe` SHA-256；`VERSION`/`BUILD-INFO`；解压路径 `D:\KVMem`；config hash；启动时间；是否插电/性能模式。
- 模型：`00001-of-00002`、`00002-of-00002`、`mmproj-BF16` 的路径/字节/SHA-256；是否确认 00002 为 n-gram/PLE；模型不在 D: 之外/不复制；路径纯 ASCII。
- 运行配置：Backend、Context、**Budget/Reserve**、**HostMiB**、**Prefill（请求值与有效值）**、MaxTokens、KvType（q8_0/f16；注明 worker 原生 q4_0/nvfp4 不可用）、BlockTokens、VramReserveMiB、MTP（SpeculativeMode/DraftTokens/DraftPolicy；注明 KVMem 下 `--window=1+DraftTokens`=4、`--lookup 0`）、Concurrency、RetainedSessions、Sink/Recent（auto/explicit 值）、CacheMinTokens、ThinkingMode/Budget/ReasoningEffort/PreserveThinking、Vision/VisionResidency/VisionTokens/CpuVisionIdleSeconds、Mmproj、DiskPath/DiskMiB、WorkerArgs（弹性 headroom/auto/physical reserve/expert-swaps/threads/**`--ple-direct`/`--draft-head-q4`/`--draft-screen`/`--vram-physical`/`--ram-experts-mib`/`--no-graphs`/`--stage-*` 实际是否传**）、**环境 `STRATA_POLY_MIRROR`/`STRATA_FATTN`/`STRATA_FDEC`/`STRATA_ROUTE_TAIL_SKIP`**、实际 argv/effective（dry-run 输出，特别是 `--ram-experts-mib -1`、`--prompt-cache 0`、`--conversation-cache* 0`、`--kv q8_0`、`--window 4`、`--lookup 0`）。
- 平台：GPU 型号/UUID/显存/驱动/CUDA/PCIe；CPU/核数/线程；内存容量/通道/频率；磁盘/剩余；OS/电源计划；桌面/后台进程（含关闭的 ComfyUI/oopz 等）；是否有共享/远程会话。
- 负载：探针（short/code/long/needle/agent/vision）的输入字符/token、输出上限、采样（greedy/temp）、并发、冷/暖、每探针 warmups/runs；语料文件 hash。
- 红线：GPU 峰值、RAM 最小可用/峰值、D: 余量、允许有损（否/是+开关）、质量门。
- 基线指标（每探针）：decode（中位/p10/p90/逐次）、prefill（有效+pure）、TTFT、wall、GPU 峰值、RAM 峰值/min_free、expert hit、pcie_share、draft 接受/offered、输出长度/SHA/关键点、长文 3-needle、Agent 跨轮、视觉；口径/备注。
- 噪声与复现：同配置重复启动结果、噪声底（每指标）、已知干扰、输出确定性、NOISY/失败记录、可复现命令。
- 目标与红线/回滚：本次档位目标、红线、回滚配置路径。

### 10.2 `ab-experiment-log.md` 必须字段（kit + KVMem 特化）

- 实验编号/日期/档位/执行人；假设与解决的问题；杠杆层级（L1 配置/L2 调度/L3 数据与内存/L4 算子；本机仅 L1–L3，L4 不可做）；预期收益/占比/停止条件。
- 变更内容：**只列 diff**（1–2 变量；列出 `field: old→new`）；基线版本/候选版本（config hash、worker hash、模型 hash）；是否涉及 bundle/消融说明。
- 固定项/测试负载/口径：探针、prompt/output、并发、冷/暖、采样、thinking、KV 精度、HostMiB/Budget/Prefill/Keep/MTP/Vision、warmup、n、启动次数、顺序（ABBA）、后台/环境、时间窗口。
- 测量（boot 级）：
  - 每次启动一行/每探针：中位、p10/p90、min/max、逐次原始行（或指向 results JSON）；A1/B1/B2/A2；
  - 表：decode、prefill（有效/pure）、TTFT、wall、GPU 峰值、共享显存、RAM 峰值/min_free、页面文件、hit_rate、pcie_share、draft offered/accepted、tokens/轮、输出长度/SHA/关键点、3-needle、Agent recall、图片/视觉、D: 余量；
  - 差值/比值/置信/是否稳健胜；噪声底（同配置重复，非单对差值）；p10/p90 非重叠；符号胜率；stall/NOISY；失败/中止记录；
  - **配置是否生效**：dry-run/argv/日志/banner 证据；`effective_parameters` 关键字段；MTP/Vision/Mirror/headroom 实际值。
- 正确性/质量门：无损关键点/3-needle/代码围栏/输出分布/边界；有损（若有）配对质量/翻转/默认关；
- 结论：`keep/drop/suspect/pause`；判定条件与适用范围（模型/GPU/驱动/语料/并发/thinking）；成本/取舍（decode vs prefill、RAM/VRAM、HostMiB 容量）；是否可回滚/回滚方式；后续动作；证据级别（实测/推算/发布参考/设计）。

### 10.3 `vram-budget.md` 必须字段（kit + 本机双预算）

- **GPU 账单**（MiB）：总 8188；桌面/驱动/其他进程；设备常驻权重/共享/注意力；expert cache（`expert_cache_mib`/`expert_slots`/`expert_cache_full_mib`）；GPU KV（Budget/Reserve × 每 token 字节；注明 q8_0；实测/推算）；workspace（Prefill/验证宽度/视觉 overlay/编码器）；运行时/库；`VramReserveMiB`/elastic/physical reserve；合计峰值；红线 7.5–7.6GiB；余量；实测整卡 vs 进程口径；共享显存。
- **主机内存账单**（MiB/GiB）：总 16.1GB；OS/后台；进程私有提交/工作集；expert host 驻留（`--ram-experts-mib`/模型映射/专家）；Host KV（HostMiB 活动+空闲共享硬预算）；PLE/n-gram 页缓存/映射；视觉（CPU 时 mmproj/激活/缓存）；共享内存/MIRROR；可用/最小可用；页面文件；红线（min_free ≥0.8–1.0GiB；无持续硬缺页）；备注“HostMiB 不含模型/统计索引等”。
- **磁盘账单**：D: 总量/剩余；模型 25.19GiB；SSD 缓存预算（`DiskMiB`）与路径；C: 页面文件；写放大；红线 D: ≥2–4GiB。
- 扫描记录表：配置名、上下文、HostMiB、Budget/Reserve、Prefill（有效）、Keep、CacheMin、RetainedSessions、MTP、Vision、线程/headroom、整卡峰值、专家槽/缓存、hit/pcie、decode、prefill（pure/有效）、TTFT、RAM min_free、备注（冷/暖、启动次数、是否失败）。
- 结论：选定配置/理由；余量（峰值 vs 红线）；失效边界（短 prompt/长文/256K/高并发/视觉/Agent 多会话）；是否模拟/推算；未实测项；回滚。

### 10.4 `release-checklist.md` 必须项（kit + KVMem 特化）

- 基线与文档：每档 baseline 完整（版本/SHA/配置/平台/探针/口径）；优化项逐条有证据并标 `实测/推算/发布参考/设计`；未验证/发布参考不写成实测；适用范围/不适用（A/B/C、131K/256K 上限、thinking、vision）；回滚方式与默认开关（lossy 全关、Mirror/默认、Vision/默认、Disk/默认）写明。
- 正确性与质量：无损项按“输出分布+关键点/3-needle/围栏”通过；有损项（若有）配对质量/翻转/默认关；边界（空/极短/超长/特殊 token/max_tokens/取消/恢复）；多轮/重开/视觉后文本；同配置确定性已记录。
- 性能与资源：boot 级 A/B 样本量/噪声/stall；decode/prefill（pure+有效）/TTFT 分列；GPU 峰值/共享显存/RAM min_free/页面文件/D: 余量；131K/256K/视觉/Agent 长跑通过；小卡/模拟/推算标注；HostMiB 4–6G vs 1536 的取舍写明。
- 稳定性：30–60min 混合长跑无泄漏/漂移/降速；重启/重开/空闲卸载/长 prefill 取消恢复；持久化/恢复（若启用）损坏/不匹配回退；错误处理/日志能确认配置生效；失败/NOISY 记录。
- 发布口径：A/B/C 三档配置/启动脚本/README；不把“接近”写“无损”；不混发布/旧/新/不同探针；不把里程碑相加；声明 16GB 单通道/8GB 红线/不适用项；外部依赖与边界（模型、驱动、包、可选 DMTP 无权重/不启用；**worker 原生 q4_0/nvfp4/BasinKV/`--kv-resident` 存在但 KVMem 前端不开放**；`--ple-direct`/`--draft-head-q4` 是否实测及结果；layerwise 不适用；b0 与 Speed 预设原样的差异）；未来换硬件/驱动/引擎/模型后的复测要求；配置身份（硬件/模型/引擎 hash）与 preset 复用流程（可借用 poly2 的 identity/staleness 思路）。

### 10.5 最终 `REPORT.md` 结构

1. 结论摘要（三档最终配置、关键数字、取舍、推荐使用场景；一页内）。
2. 平台/工件/方法（硬件、模型、引擎、探针、ABBA 方法、噪声、确定性、质量门）。
3. 基线（P2-B0，A/B/C；含旧基线对照，明确口径断点）。
4. 重测旧结论清单（§3 的结果表；每条 keep/drop/条件）。
5. 关键实验（E01–E12）结果：表 + 每次启动；保留失败（`--ram-experts 5120`/`cold-lut`/overlay 若失败/6G 若红线）。
6. 三档最终配置与启动方式（config JSON/命令、实际 argv、生效证据、回滚）。
7. 显存/内存/磁盘预算与余量（§10.3 摘要）。
8. 正确性/质量/召回/视觉结果；有损（若有）单独一节；默认关闭声明。
9. NInfer 迁移说明（§9 摘要）+ 本机局限/未测项（256K 若未测、DMTP、q4/nvfp4、BasinKV、kernel、PPL、c8、`--ple-direct`/`--draft-head-q4`/`--vram-physical` 若未测等）。
10. 复现方法（`engine_ctl`/`bench`/`needle`/`agent_bench`、配置路径、raw data 路径）。
11. 后续建议（如加第二条 16GB 内存/双通道、等待前端开放 q4/nvfp4 或上游内核、是否值得试 DMTP、是否重试 `--ple-direct`/`--vram-physical`）。
12. 证据索引（每个数字对应 results/log/config/命令；实测/推算/发布参考/设计标签；`case-ninfer` 引用；kit 口径引用）。

### 10.6 证据与原始数据

- `results\<tag>.json`：原始行+summary+config；`logs\<tag>.log/.err.log`：启动/请求；`configs\<tag>.json`：实际配置；`tuning-plan.md`、`baseline-record.md`、`vram-budget.md`、`ab-experiment-log.md`、`release-checklist.md`、`REPORT.md`。
- 每个结论可追溯到上述文件；发布说明/旧报告/仓库参考明确标 `发布参考/旧实测`，不混入本机 `实测`；推算（如 256K 容量外推）必须注明公式/锚点。
- 原始数据保留（不覆盖）；失败/被中止启动保留；config/worker/model hash 与时间戳绑定。

---

## 11. 风险、安全与回滚

1. **16GB RAM OOM/换页**（最高）：4–6G HostMiB + 专家 host + 10.73GiB PLE 页缓存 + 视觉 CPU + Agent 多会话；旧 128K 系统已 ~15.0GB，旧 cold-lut 只剩 338MB。→ 监控 `ram_min_free`，<0.8GiB 停；HostMiB 逐档升；不同时开 Agent+视觉+长文；关闭 ComfyUI 等；记录页面文件。`--ple-direct` 可能改变该墙（E14），不预设一定缓解。
2. **HostMiB 默认 12288**：直接点 Speed/Quality 在 16GB 上可能出问题；**必须显式设置**；E01 前先设 4096 安全值；不要用“默认预设”跑 16GB。
3. **MIRROR=1 对照 / `--vram-physical`**：MIRROR=1 可能锁 10+GiB 不可分页内存；`--vram-physical` 依赖物理空闲 VRAM 且只建议给不驱动显示的 GPU，可能触发 OOM/驱动重置/共享显存增长；二者都仅在可控窗口单次做，监控，随时中止，不默认、不当候选（除非稳定且过红线）。
4. **视觉 overlay 旧故障复现**：专家槽可能被砍、文本掉速、不恢复；必须等 ≥150s（`elastic_idle_s=120`）再判；若更差立即停/回 CPU；不要让 A/B 默认带 overlay 未验证。
5. **长上下文/256K 超时/磁盘/内存**：131K/256K prefill 数分钟；客户端 timeout ≥1800–2400s；不要中途取消除非在测取消恢复；长 prefill 前后不要跑其他重任务；D: 当前 ~34GB（旧报告时 ~15GB）、C: 仅 ~4GB 余量，SSD 缓存前先算账；不要写模型目录。
6. **greedy 输出不确定/质量误判**：同一配置输出长度/SHA 不同是引擎自适应专家放置所致；不要用 SHA 相等当无损；用关键点/3-needle/代码围栏/输出分布；有损单独配对；不要用答案变短造成的 decode 虚高。
7. **预设/自动适配未生效**：preset 写 `none/false`、auto 仅在 UI 体检；直接用脚本可能 MTP/视觉没开；必须 dry-run/日志确认；`HostMiB`/`Thinking` 需显式。
8. **旧参数失效/空操作**：`--vram-pool`、`--cold-lut`、`--defer-rank`、`--tail-skip`、`--route-top`、`--cache-bias`、`--ram-experts-mib`、`--expert-swaps` 等在 poly2 是否支持/改名未全确认；不支持的不得写入；`GraphAlpha` 不是 CUDA Graph；`NgramDrafts`/`FastPrefill`/`DeviceProfile` 对 PolyStrata 被拒；`layerwise` 不适用。
9. **数据口径/发布参考误导**：发布 5050/UD-Q4/high 与本机 4060/GSQ IQ3_XXS/off 不可直接比；旧 1536 与 poly2 4–6G 是不同版本/机制；不得混表；不得把 256K 发布数据当本机实测。
10. **后台/端口/旧服务**：旧控制台 18199/引擎 18200、`strata-poly.exe` 残留；先 `engine_ctl stop`/端口检查；不要在跑分时开控制台自动更新/浏览器重任务；记录 `NOISY`。
11. **安全与许可**：本文件不启动/不改 KVMem/不占 GPU；执行阶段由用户/lead 授权；关闭应用/杀进程前确认（不要动用户未知程序）；不写模型目录；不改原 poly1 文件（若备份仍在）；解压到 D:\KVMem 不覆盖已有目录。
12. **回滚**：保留旧 A0/B0 配置与日志；每档最终 config 独立文件；失败时 `engine_ctl stop` → 用旧 config 启动 → 核验 `/health` 与短探针；不删旧结果；配置/脚本可回滚；SSD 缓存可清理；不修改包内脚本（除必要的本地副本/包装）。
13. **worker 有能力但 KVMem 前端不开放/保留**：q4_0/nvfp4（`--kv` 保留）、BasinKV/`--kv-resident`/`--kv-sparse`（保留）、native prompt/conversation cache（写死 0）、`--window`/`--lookup`（固定）、`--layer-split`/`--draft-model` 等（保留）。**不要硬塞 WorkerArgs**（会被拒或产生未定义行为）；不要把“worker help 有”写成“本机路径可用”；dry-run 被拒也是有效结论，记录。直连 worker 会绕开 KVMem 前端/监控/API，超出本轮。
14. **`--ple-direct` 的 NVMe 代价**：unbuffered 行读 + SSD keep-alive 可能增加 D: 读/延迟，长 prefill/并发 Agent 可能变慢或与 KVMem disk/视觉争 D:；必须同口径 on/off 与 HostMiB 交叉测；若慢/超时/质量异常 → 关；不要把它当“必然更快”。同时注意 `--ple-direct` 不是 KVMem 前端公开项，升级/换包后可能被保留，需重验。
15. **b0 标签误用**：当前 `b0_speed_h4096_base.json` 是旧风格安全基线（Retained 1、headroom 128、Vision CPU），不是 Speed 预设原样（Retained 2、auto、Vision 自动/off）；报告/配置名不得写成“poly2 默认”；若要宣称预设收益，另跑 `b0p`。
16. **草稿头压缩的边界**：`--draft-head-q4`/`--draft-screen` 只改草稿侧、target head 不动，但 `--draft-screen` 多 160MiB、可能挤压专家缓存；`--draft-head-q4` 可能无收益/影响接受率。两者须独立 A/B、看峰值/接受率/decode；默认关，不当作 target 无损证据。

---

## 12. 最小可执行清单（给执行者，按时间裁剪）

1. 校验 zip SHA/大小；解压 `D:\KVMem`；记录版本/worker/model hash。
2. 记录硬件/模型/磁盘/后台；停旧服务；确认 18200/18199 空闲。
3. dry-run：确认 Speed/Quality 的 effective（MTP3、HostMiB、Prefill、Keep、CacheMin、Vision、Mirror、elastic auto）；同时确认 `--window 4 --lookup 0 --prompt-cache 0 --conversation-cache-mib 0 --conversation-cache-slots 0 --ram-experts-mib -1`；验证 `--ple-direct`、`--draft-head-q4` 经 WorkerArgs 是否被接受（以及 `--kv q4_0` 被拒，记录）。
4. 选 A0 并显式写配置：若用当前 b0（`HostMiB 4096 / Thinking off / MTP3 / Vision true CPU / Budget 16K/2K / Prefill 1024 / RetainedSessions 1 / headroom 128 / swaps 128 / threads 16 / auto keep`），写明“旧风格安全基线”；若要 Speed 预设原样，另建 b0p（Retained 2 / auto / Vision off 或自动）。不要混用基线。
5. 补丁 `bench.py`（ram_min_free=min、prefill_compute/kvmem/reused 等）；跑 P0 噪声/确定性/输出分布。
6. 写 `baseline-record.md`/`vram-budget.md` 初版；记录旧基线对照列。
7. E01 HostMiB 五档（1536/2048/3072/4096/6144）→ 定 A/B HostMiB 候选；注意 6G 红线。
7b. E14 `--ple-direct` 预检/交叉：确认被接受后，on/off × HostMiB {1536,4096,6144} 子集；看 RAM/页缓存/长文；不行则关并记录（不绕前端）。
8. E02 MIRROR=0 vs 1（单次/可控/监控）→ 量化镜像代价；不把 =1 当候选，不把旧 1536 归因于 MIRROR。
9. E03 Budget/Reserve（8K/1K、16K/2K、32K/4K）→ 定 A/B。
10. E04 Prefill（512/1024/2048；固定 Reserve）→ 定 A/B。
11. E05 auto vs 128 headroom；E06 MTP 3/2/0 + threads 16/12/8（快确认）；E06c `--draft-head-q4`（可选）、E06d `--draft-screen`（可选）。
12. E07 长文：131K（Host 3072/4096/6144）→ 192K → 256K（4–6G；红线）；3-needle；记录容量错误/未测；若 E14 有效则带 `--ple-direct` 复测 131K。
13. E08 Agent：Quality vs Speed；Keep/CacheMin/RetainedSessions/Budget/Prefill 消融；跨轮/工具轮 recall；thinking off 性能 + on/medium 体验分开。
14. E09 Vision：overlay vs CPU（先纯文本→图片→图片后文本→等 ≥150s/≥300s→恢复文本）；记录专家槽/缓存/峰值/答案。
15. E10（可选）：`DiskPath`+`DiskMiB`（`--kvmem-disk-path/mib`）0/2048/4096 冷/热/重开；D: 余量；不行则关；不测 conversation disk tier。
16. E11（可选）：swaps/ram-experts(-1/-2/5120)/RetainedSessions/BlockTokens/Query 评分/staging；E15 `--vram-physical`（可选高风险）；有损项默认不做。
17. E12：ABBA 启动 + 30–60min 混合 + 边界/重启/卸载/长 prefill 取消恢复；正负控；写 `ab-experiment-log`。
18. 更新 `baseline-record`/`vram-budget`/`release-checklist`；冻结 A/B/C 配置与启动脚本。
19. 写 `REPORT.md`：三档、数字、失败/未测、NInfer 迁移、复现、回滚；标注实测/推算/发布参考/设计。
20. 交付前复核：红线/质量门/回滚/配置生效/证据链齐全；清理临时进程；释放显存；保留原始数据。

---

## 附录 A：旧实测关键数据（[实测-旧]，用于对照与负控）

| 配置 | HostMiB | 线程 | 变动 | short decode/prefill | code decode/prefill | long decode/prefill | GPU 峰值 | 结论 |
|---|---:|---:|---|---|---|---|---|---|
| P0b 极速（未清后台） | 4096 | 16 | 原始弹性 | 56.9 / 131 | 56.7 / 464 | 46.0 / 634 | 6440 | 有 ComfyUI 混杂 |
| P1 基线（干净） | 4096 | 16 | 同 P0b | 47.1 / 88 | 56.4 / 526 | 58.0 / 756 | 6453 | 旧基线 |
| **C1** | **1536** | 16 | 只改 HostMiB | **63.2 / 166** | **68.9 / 610** | **59.9 / 836** | 6453 | 采用 |
| C1 repeat | 1536 | 16 | 同 C1 | 54.5 / 107 | 62.1 / 574 | 56.6 / 766 | 6453 | 噪声参照 |
| D1 | 1024 | 16 | HostMiB 再降 | 61.0 / 146 | 67.2 / 618 | 58.2 / 838 | 6453 | 与 1536 持平；128K 容量不足 |
| D2 | 1536 | 8 | 线程减半 | 55.7 / 125 | 62.3 / 623 | 65.8 / 804 | 6395 | 短/中变慢 |
| E6 | 1536 | 12 | 线程 12 | 52.3 / 123 | 64.7 / 617 | 53.5 / 602 | 6453 | 否 |
| B 满显存 | 4096 | 16 | `--vram-pool` | 43.7 / 59 | 49.8 / 412 | 50.8 / 697 | 6169 | 专家槽 3444→3222，否 |
| E1 | 1536 | 16 | `--ram-experts-mib 5120` | 52.8 / 112 | 47.0 / 552 | **26.9** / 716 | 6449 | 长文 decode 腰斩，否 |
| E3 | 1536 | 16 | `--expert-swaps 256` | 44.2 / 104 | 56.4 / 573 | 53.2 / 771 | 6453 | 否 |
| E4 | 1536 | 16 | `Prefill 1024` | 57.1 / 128 | 58.6 / 541 | 52.8 / 852 | 6529 | decode 降/峰值升，否（待重测） |
| E5 | 1536 | 16 | `MTP draft 2` | 45.6 / 117 | 60.7 / 616 | 52.9 / 744 | 6451 | 否 |
| D4 | 1536 | 16 | `--cold-lut` | — | — | — | — | WS 9.1GB/剩余 338MB，中止否决 |
| F2 overlay | 1536 | 16 | 视觉 overlay | 19.4 / 74 | — | — | 6414 | 专家槽 3444→1933，否 |
| F3 CPU vision | 1536 | 16 | 视觉 CPU | 54.8 / 127 | — | — | 6201 | 采用（旧） |
| 长文 52K | 1536 | 16 | 开头定位 | — | — | prefill 442.6 / decode 27.3 / TTFT 118.5s | — | 成功 |
| 长文 131K | 3072 | 16 | 开头定位 | — | — | prefill 395.4 / decode 26.9 / TTFT 332.6s | — | 成功；1536 在 ~127K 被拒 |
| 长文 256K | — | — | — | — | — | — | — | **未测**（旧推算 Host≥4096） |

## 附录 B：poly2 发布数字（[发布]，非本机实测；仅方向参考）

| 指标 | poly1 包 | poly2 同参数 | poly2 极速档默认 | 备注 |
|---|---:|---:|---:|---|
| 256K 续读 prefill | 374.5 | 772.7 | **950.8** | 2.06×/2.54× |
| 64K–256K 四轮稳态 prefill | 375.5 | 729.0 | 949.7 | 1.94×/2.53× |
| 64K–256K 四轮稳态 decode | 40.73 | 48.69 | **49.53** | +19.5%/+21.6% |
| 32K 首轮冷启 decode | 25.92 | 45.37 | 42.36 | +75.0%/+63.4% |
| 64K–256K 四轮总用时 | 10m21.9s | 5m26.1s | **4m13.4s** | −47.6%/−59.2% |
| 256K 三针召回 | 3/3（TTFT 3.67s） | 3/3（2.82s） | 3/3（2.71s） | 100% |
| 峰值显存 / ramP | 6.66GiB / 116 | 7.11GiB / 0 | **7.13GiB / 0** | 测试机 RTX 5050 8GB 35W + UD-Q4_K_M |

> 本机口径完全不同（4060 Laptop 8GB、GSQ IQ3_XXS、thinking off、16GB 单通道、HostMiB 未定）；**不得**把上表当本机预期或验收线，只能用来设计探针（5 轮递增、三针、纯 prefill/有效 prefill 分离、ramP）。

## 附录 C：本计划用到的 poly2 包内源码位置（便于复核）

- 内置预设与自动适配：`scratch\poly2-src\kvmem-v0.20.poly2\ui\dist\monitor\launcher.js`（`commonPreset`、`polystrata-default`、`polystrata-quality`、`adaptPolyModelDefaults`、`polyVisionOverlayAllowed`、`POLY_DMTP_MIN_VRAM_MIB=10240`、`POLY_VISION_OVERLAY_MIN_VRAM_MIB=7168`）。
- 启动参数/截断/Keep：`scripts\windows\start-backend.ps1`、`start-polystrata.ps1`、`token-settings.ps1`、`describe-launch-json.ps1`；旧参考副本在 `reference\scripts_windows_*`。
- **worker 能力/保留项**：`logs\stratapoly-poly2-help.txt`（`--kv q4_0/nvfp4`、`--basinkv`/`--kv-resident`、`--ple-direct`、`--draft-head-q4`/`--draft-screen`/`--mtp-window`/`--lookup`、`--vram-physical`、`--ram-experts-mib` 默认、`--expert-swaps` 默认 64、`--threads` 默认 70%、`--no-graphs`、`--stage-*`/`--cpu-share`、`--hc-fp8`、有损项等）。
- **KVMem 前端限制/映射**：`tools\polystrata\server.py`（`--kv-type` choices L149；保留正则 L373 含 `--kv`/`--basinkv`/`--kv-resident`/`--draft-screen`/`--leviathan`/`--prompt-cache`/`--conversation-cache`/`--window`/`--lookup` 等；`--window=1+DraftTokens`、`--lookup 0`、`--prompt-cache 0`、`--conversation-cache* 0`、`--ram-experts-mib -1` 自动追加；`--draft-screen`/`--leviathan`/`--disk-path` 暴露）。
- MIRROR/FATTN/FDEC/ROUTE_TAIL_SKIP：`tools\polystrata\server.py`（默认 env）、`backends\polystrata\strata_control\speed_switches.py`。
- CacheMin/Disk：`tools\polystrata\server.py`（`--cache-min-tokens`、`--disk-mib`、`--disk-path` → `--kvmem-disk-*`）；`Serve\server.py`（native `--conversation-cache-min-tokens` 默认 1024，但 KVMem 前端把 conversation cache 写死 0）；`backends\polystrata\serve\runconfig.py`（`conversation_cache_disk_*`，KVMem 路径不测）。
- 指标/监控：`backends\polystrata\serve\server.py`（history 字段、`hit_rate`/`pcie_share`、`prefill_compute_ms`/`kvmem_ms`、`done:` 日志）、`kvmem_monitor.py`、`core.py`。
- 视觉：`backends\polystrata\serve\server.py`（`elastic_idle_s` 默认 120、`expert cache keeps ... free`/`took its VRAM back` 日志）、`start-polystrata.ps1`（`--vision-elastic`/`--cpu-vision-idle-seconds`）。
- 版本/补丁：`BUILD-INFO.json`（`v0.20.poly2`、`PolyStrata v0.2.20-poly.13`、patches、prefill/kvmem timing 等）。
- 当前执行产物：`configs\b0_speed_h4096_base.json`（旧风格安全基线）、`logs\dryrun_b0.txt`（UTF-16LE；实际 argv/effective）、`logs\stratapoly-poly2-help.txt`（worker `--help`）、`bench.py`/`agent_bench.py`/`needle.py`/`engine_ctl.ps1`/`run_engine.ps1`。
- 仓库参考（可能领先于包）：`reference\docs_polystrata-32k-performance-20261024.md`（专家放置导致输出/接受率差异、CUDA graphs、FATTN/FDEC）、`docs_graph-recall.md`、`docs_layerwise-recall.md`（layerwise 仅 NInfer dense Qwen 27B）。

## 附录 D：一页纸执行优先级（若只做 3 天）

- Day 0：P0 + 基线 + 噪声/确定性 + 工装修补。
- Day 1：E01（HostMiB 5 档）+ E14 预检/交叉（PLE-direct）+ E02（Mirror 单次）+ E03（Budget）+ E04（Prefill）+ E09（Vision overlay/CPU）。
- Day 2：E07（131K/256K/3-needle）+ E08（Quality/Agent 关键项）+ E12（候选 ABBA 启动）。
- Day 3：E12 长跑/边界 + E13 冻结 + 报告/模板；其余 E05/E06/E06c/E10/E11/E15 只做快筛并标“未做/未测”，不阻塞交付。
- 交付底线：A/B/C 各一套已复测配置；明确 131K/256K 上限；视觉 overlay 是否可用；HostMiB 取舍；噪声/确定性/红线；失败项与回滚；未测项列表。

---

*本计划以“先冻结、后改动；先门后优化；同口径、可复现；不拿发布/旧机/模拟数字当本机实测”为硬约束。所有标 `TBD-E*` 的取值在对应实验完成前不得写入最终配置。*
