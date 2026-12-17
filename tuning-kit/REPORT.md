# Qwen4-35B-A3B × KVMem 0.20.poly2 本机调优报告

> 机器：RTX 4060 Laptop 8GB（8188 MiB）+ i7-12850HX + 16GB DDR5 单通道 + NVMe  
> 模型：`D:\AI\qwen_model\Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated`（GF 两片 + `mmproj-BF16.gguf`）  
> 引擎：**KVMem v0.20.poly2 / PolyStrata v0.2.20-poly.13**，安装于 `D:\KVMem`，端口 `18200`  
> 调优日期：2026-12-17（Asia/Shanghai）· 证据分级：**实测**（本机同口径）/ **推算**（明确标注）/ **设计**（未落地）

---

## 0. 结论摘要（先看这里）

1. **引擎版本按置顶评论升级到 v0.20.poly2**，而不是视频/简介里的 v0.20.poly1。视频、简介、结尾页都是 poly1（2026-12-06）；置顶评论是 12-13 更新到 poly2，明确写“长文本读入 +100%+、Agent 长程召回与推理速度升级”。本次用官方 poly2 包，SHA-256 校验通过。
2. **交付三档模板，默认推荐 `agent-balanced`**：
   - **`agent-balanced`（综合推荐，当前已启动）**：`HostMiB 6144`、`Budget 24576 / Reserve 3072`、auto 首尾保留带（本机生效 1024/1024）、`CacheMin=2048`、`RetainedSessions=3`、`Prefill=1024`、**MTP=3**、`q8_0 KV`、**CPU 视觉**、`--ple-direct`。
     - 25.6K token 长系统提示 Agent：**3/3 事实全对**，首轮 TTFT **31.2s**（prefill 828 tok/s），续轮 TTFT **0.31–0.38s**；252.2K token 3 针：**3/3**，TTFT 241.5s、prefill **1047 tok/s**、decode **34.9 tok/s**。
     - 7.3K 长文：decode **52.1 tok/s**、prefill **1294 tok/s**；3K 代码：decode **77.5**、prefill **873**；短对话 decode **57.6**（3 次中位，噪声 ±10–15%）。
   - **`daily-speed`**：`Budget 16384 / Reserve 2048`，auto 1K/1K，MTP3，Prefill 1024。短/代码/长文 decode **64.9 / 80.8 / 57.7 tok/s**，prefill **149 / 904 / 1359 tok/s**；138K token 3/3；但 **252K token 仅 2/3（中间针漏）**，不要拿它跑 256K。
   - **`longdoc-quality`**：`Budget 32768 / Reserve 4096`、`Prefill=2048`、auto 1K/1K、`CacheMin=2048`、`RetainedSessions=3`。252.2K token **3/3**，TTFT **210.6s**、prefill **1201.9 tok/s**、decode **38.2 tok/s**；但 7K 长文 decode 只有 **42.8**、25.6K Agent 首轮 TTFT **54.9s**，所以只作长文档/近 256K 专用档。
3. **最大杠杆/关键发现**：
   - **MTP3 必须保留**：关掉 MTP 后，短/代码/长文 decode 分别约 **58.8 / 64.5 / 52.3**，相比 MTP3 的 **64.9 / 80.8 / 57.7**，代码下降约 20–25%、长文约 10%。置顶“6/8G 保持内置 MTP3”被实测支持。
   - **显式 4K/4K 或 8K/8K 首尾保留带在本机反而拖慢长上下文，统一改用 auto（1024/1024）**：252K 下 Balanced 4K/4K 从 auto 的 TTFT **241.5s → 351.7s**（prefill 1047→719）；Quality 8K/8K 从 **210.6s → 272.8s**（prefill 1202→927）。两者召回都仍是 3/3，显式带宽只增加搬运、没有换来召回收益。**这与官方 Quality 预设的 8K/8K 不同，是本机 16GB 内存下的实测取舍。**
   - **GPU Overlay 视觉在 8GB 上仍不划算**：图片后专家槽 **3450 → 1832（−47%）**，图片后文本 decode **42.8（CPU）→ 35.0（overlay）**；140s 空闲后槽位只恢复到 **3189**（92.4%）。CPU 视觉图片请求 **7.2s**、槽位不变；选择 **CPU 视觉**，与旧 poly1 报告结论一致。
   - **`--ple-direct` 小幅正收益/无副作用**（H6144：短 64.9 vs 61.7、代码 80.8 vs 78.4、长 57.7 vs 56.9），保留；但不要期待它解决 16GB 内存墙——它只是把 10.73GiB 的 PLE 表从宿主映射改为 NVMe 行直读。
   - **HostMiB**：1.5G 无稳定收益且内存更紧（最低空闲 174MB），3G 噪声大；4–6G 均可用。**6G 被选为上限**，因为 252K 场景需要；官方 6/8G+16G 建议的“4–6G”与实测一致。
   - **不采用**：`Prefill=512`（长文 prefill −12%）、Speed 上 `Prefill=2048`（代码/长文 decode −12–15%）、`--draft-head-q4`（无收益）、`--defer-rank 0`（近似且有损，短对话 38.7 tok/s 严重退化）、`--elastic-headroom-mib auto`（与 128 无稳定差异）、显式首尾保留带、Overlay 视觉。`BlockTokens=64` 有小幅收益（代码 prefill +3–4%、RAM 峰值更低）但未在 252K/Agent 全链路复验，保留为可选微调，不放进默认模板。
4. **重要口径**：
   - 同一配置 greedy 输出也**不逐位一致**（旧 poly1 报告与本轮都复现：同配置 3 次输出 SHA 不同；自适应专家放置/MTP 导致）。因此**不以输出 SHA 相同作为验收门**；验收改为：可用性、不 OOM、3 针 3/3、Agent 事实 3/3、代码/长文边界正确、性能中位数与内存红线。
   - `q8_0` KV 相对 f16 本身“slightly different answers”（worker help 明说），不是逐位无损档；本报告只声称“事实/针召回通过”，不声称逐位等价。
   - 所有读数都是“整形 + 重启”粒度，3 次中位；±10–15% 重启噪声。b1/b2 两轮与视频 ASR 转写重叠，已标注不用于决策。

---

## 1. 依据：视频、简介、置顶评论与调优资料

完整逐字笔记见 [video-notes.md](video-notes.md)（远调子代理产出；含 177s 视频 ASR + 480p 抽帧还原 + 169 条评论）。要点：

| 来源 | 关键内容 | 对本机的作用 |
|---|---|---|
| 视频 BV1ccCwzYEP1（2026-12-06） | 讲 **0.20.poly1**；6G/8G/16G 演示（8G 是 RTX 5050 35W，16G 是 RTX 3080 Ti，**没有 4060 数据**）；8G 极速档 39–43 tok/s、6.32GB 显存；256K 3/3；6G 实占 5.03G；Q4 完整模型需内存/SSD 配合 | 不能用 39–43 直接预期本机 4060 Laptop + 16GB；只能作为量级参考 |
| 简介 | poly1 正式版；6G 起步、A/N 通用；双预设：极速档 16K+2K、质量档 32K+4K；6G 模拟 33.5–37.9、8G 轻薄本 39–43、16G 游戏本 49.6–60.9 tok/s | 预设命名与官方口径；本机按 6/8G 档处理 |
| **置顶评论（2026-12-13，UP 主）** | **0.20.poly2** 正式发布；重点升级 Agent 长程召回与推理速度、长文本读入 +100%+；**6/8G+16G 推荐 GSQ-RCO IQ2_S/Q2_K_XL/IQ3_XXS，内存 KV 配额 4–6G**；6/8G 保持内置 MTP3、不要 DMTP；日常极速档、Agent/复杂/长思考质量档；8G+ 单 N 卡自动 GPU Overlay | 决定：升级 poly2；本机模型正好是 IQ3_XXS；Host 4–6G；MTP3；不装 DMTP；视觉单独复核 |
| UP 评论/热评 | 公式：`显存(6G起)+内存 ≥ 00001 + 4~6G`；本机 8+16=24G vs 15.5+4~6=19.5~21.5G → 能装但紧；Q4_K_M 23.7G 不通过；4060 8G+16G 有 30+ tok/s 实机先例；Q4_K_M 同机只 10 tok/s；00002 是 Engram 表；MTP 是否破坏前缀复用有争议；有人报视觉报错 | 验证目标设为 30+ tok/s 量级；保持 3-bit；关后台；Q8 表/512K/1M 不在本轮范围；MTP 与视觉用本机实测裁决 |
| 截图（NInfer×Qwen4 总结） | 内核搜索、投机解码验证位/复用、CUDA Graph、4-bit KV、分块预取/会话恢复、宿主内存分层、有损投机、按硬件复用流程 | 只迁移原则；KVMem/PolyStrata 可调项不同，逐项映射见 §9 |
| 调优知识库 `D:\AI\engine-tuning-kit-20261216` | 先方法后案例、证据分级、先门后优化、不搬不可比数据；总纲、投机解码、4-bit KV、会话水合、内存分层、内核迭代 | 采用其基线冻结、单变量 A/B、噪声声明、显存/内存预算、验收门、反模式；详细计划见 `tuning-plan.md` |

**版本结论**：视频、简介、结尾页都是 **0.20.poly1**；置顶评论是 12-13 更新的 **0.20.poly2**。置顶比视频新，且明确说“长文本读入 +100%+”。本次以 poly2 为基线，视频中的 poly1 数据只作量级参照。

---

## 2. 硬件、模型、引擎（实测）

| 项目 | 实测 |
|---|---|
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU，8188 MiB（8.0 GiB），140W cap，PCIe 4.0 x8，驱动 616.64 / CUDA 13.4（包为 CUDA 12 分支，sm_89） |
| CPU | Intel Core i7-12850HX，16C/24T（8P+8E），引擎 `--threads 16` |
| 内存 | 16 GB DDR5 单通道，OS 可见 16.1 GiB（16,898,134,016 B）；空闲随 Edge/后台波动 |
| 磁盘 | YMTC PC41Q 512GB NVMe（D:）；C: 剩余约 4GB、D: 约 34GB；模型/引擎都在 D: |
| 模型 | `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00001-of-00002.gguf` 15.54 GB（14.5 GiB）+ `...-00002-of-00002.gguf` 11.52 GB（10.7 GiB）+ `mmproj-BF16.gguf` 0.90 GB（0.84 GiB）；总权重约 25.2 GiB |
| 00002 结构（GGUF 头实测） | 单张量 `per_layer_token_embd.weight`，shape `[128, 160003584]`，类型 **IQ4_NL**，20.48B 参数（10.73 GiB）——即 PLE/Engram 表；稀疏按行访问，走 NVMe |
| 00001 结构 | `qwen4exp`，41 层，256 专家 × top-8，hidden 2048，10 层全注意力 + SSM 混合，原生 MTP/NextN；路由专家约 11.7 GiB |
| 引擎 | `D:\KVMem`，KVMem **0.20.poly2**，PolyStrata **0.2.20-poly.13**；`strata-poly.exe` 449,713,440 B；worker 视图 0.1.66 |
| 下载校验 | 官方 zip 832,295,311 B；SHA-256 `50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22` 与 Release 一致；解压到 `D:\KVMem`（5,183 文件，1.375GB） |
| 内部校验 | `SHA256SUMS` 5,182 条：**0 缺失**；**66 条 `__pycache__` 不一致**（打包后运行时 Python 自行重写字节码缓存）；**5,116 个非 pycache 文件全部匹配** |
| 引擎参数来源 | 所有 `WorkerArgs` 通过 `D:\KVMem\scripts\windows\start-backend.ps1` / `start-polystrata.ps1` 传递；dry-run 核对原生命令行（`logs/dryrun_*.txt`） |

---

## 3. 方法、口径与工具

- **基线冻结**：固定模型、mmproj、KV `q8_0`、Context 262144、MaxTokens 8192、greedy 采样、`ThinkingMode=off`、`PreserveThinking=true`、CPU 视觉、`--threads 16`、`--expert-swaps 128`、`--elastic-experts-headroom`（headroom 128 / physical reserve 512）、`VramReserveMiB=256`、页面 `page-softmax` / `mean` / `GraphAlpha 0.2` / 无 LRFU、`QueryMaxTokens 512 / Replay 2048`，只变 1–2 个参数。
- **探针**（[bench.py](bench.py)，探针文件在 [probes/](probes/)，与旧 poly1 报告同源）：
  - `short`：55 prompt tokens，约 130–160 输出；短对话/首 token 与 decode。
  - `code`：3,033 prompt tokens（`build_longform_wf.py` 前 6500 字符），200 输出；prefill、代码阅读、长输出 decode。
  - `long`：7,287 prompt tokens（`2019年408真题详解.md` 约 11K 字符），约 60–100 输出；长文 prefill/decode。
  - 每探针 **2 次预热 + 3 次测量**，取中位数；`max_tokens=200`；记录 TTFT、引擎 `prompt_per_second` / `predicted_per_second`（解码段）、整卡 nvidia-smi 显存峰值、系统已用/最低空闲内存、专家命中率、draft 接受率、输出哈希。
- **Agent 探针**（[agent_bench.py](agent_bench.py) / [agent_needle.py](agent_needle.py)）：
  - 12K system：`2019年408真题详解.md` 18,000 字符 + 3 轮追问；测首轮 prefill、续轮 TTFT/前缀复用、事实正确性。
  - 25.6K 长系统 + 3 事实（K1/K2/K3 埋入 10%/50%/90%）：首轮要求列代号；第 2 轮再确认；第 3 轮问主旨。测长系统提示下 Agent 的召回与多轮复用。
  - 首轮前有 1–2 条无关短请求预热（否则首轮会把“模型/PLE 行缓存/专家缓存冷启动”算进去；实测冷启动首轮 50.2s vs 预热后 10.6s，务必预热）。
- **长上下文探针**（[needle.py](needle.py)）：把 3 个唯一代号（K1=KV-7Q3-A9F、K2=KV-4M8-B2D、K3=KV-9X1-E6C）分别埋入 30%/50%/90% 位置，要求只输出 3 行；`chars=220000` → 138,477 tokens；`chars=400000` → 252,203 tokens（接近 256K 上限 262,144）。验证 3/3。
- **视觉探针**（[vision_probe.py](vision_probe.py)）：生成 640×480 图片（红圆、蓝方、绿三角），走 OpenAI image_url/data URL；记录图片请求耗时、3 个形状/颜色全对、图片前后专家槽位、显存、图片后文本 decode；Overlay 另等 140s 看空闲回收。
- **控制脚本**：`engine_ctl.ps1`（start/stop/wait/status，按端口与进程树管理）、`run_engine.ps1`（读 JSON/模板 → start-backend 参数；支持 `parameters` 包装）、`make_*.py`、`summarize.py`。
- **验收门**：
  1. 可用：`/health` 200；无 OOM/崩溃；256K 级请求能完成。
  2. 质量：3 针全中；Agent 3 事实全中；短/代码/长文输出完整（`finish=stop` 或 `length` 符合 max_tokens）；代码/长文关键点正确。
  3. 资源：显存峰值 ≤ 7.5 GiB（本机整卡 8 GiB，目标留 ~0.7 GiB）；系统不严重换页（最低空闲不低于 ~0.1–0.3 GiB；长期 252K 建议关重后台）。
  4. 性能：同口径 3 次中位；有效提升需超过 ±10–15% 重启噪声；不能只靠冷启动/单次。
- **噪声与污染**：
  - 同配置重启 ±10–15%；短 prompt decode 噪声更大。
  - b1/b2 两轮与远调子代理的 faster-whisper CPU 转写重叠，已标“噪声污染”，**不用于选型**；b0 在其前，b3/b4/b5 与 c*/d* 在其后（ASR 已于 4:06 前结束）。
  - 未做同会话 ABBA（改 worker 参数必须重启），结论为“重启粒度 A/B”。

---

## 4. 结果

### 4.1 HostMiB 与 `--ple-direct`（Speed 16K+2K，MTP3，P=1024）

数值为 3 次中位：`short/code/long = decode tok/s / prefill tok/s`。

| 配置 | HostMiB | PLE direct | short dec/pre | code dec/pre | long dec/pre | GPU峰值 | RAM峰值 | 最低空闲 | 备注 |
|---|---:|---|---|---|---|---:|---:|---:|---|
| b0 基线 | 4096 | 否 | 61.1 / 136.9 | 77.4 / 885.2 | 59.5 / 1345.6 | 7303 | 15802 | ~314* | 旧风格；b0 的 RAM 最小值记录有 bug，按峰值估算 |
| b1 | 1536 | 否 | 60.4 / 131.3 | 82.2 / 870.4 | 54.2 / 1349.4 | 7305 | 15940 | 174 | **噪声污染**（ASR 重叠）；无稳定收益且更紧 |
| b2 | 3072 | 否 | 67.0 / 135.5 | 54.6 / 514.3 | 52.6 / 1312.9 | 7319 | 15834 | 280 | **噪声污染**（ASR 重叠），code 方差极大；不用于决策 |
| b3 | 6144 | 否 | 61.7 / 133.1 | 78.4 / 895.0 | 56.9 / 1352.0 | 7303 | 15615 | 499 | 6G 可行 |
| b4 | 4096 | 是 | 67.3 / 141.1 | 82.2 / 890.1 | 57.1 / 1350.8 | 7303 | 15613 | 501 | 4G+PLE 也稳 |
| **b5（daily-speed）** | **6144** | **是** | **64.9 / 149.0** | **80.8 / 903.9** | **57.7 / 1359.0** | **7303** | **15611** | **503** | **选中为日常档** |

- Host 1536 并未复现旧 poly1 报告里“短对话 +16–34%”的收益；poly2 下短/代码/长文均在噪声内，且最低空闲仅 174MB、容量风险更大。旧 1536 结论不可直接搬到 poly2。
- 4G 与 6G 在 3–7K 提示词下性能在噪声内；6G 被选中是为 252K 留容量（252K 已实测通过）。
- `--ple-direct` 在 H6144 上相对 b3：短 +5%、代码 +3%、长 +1.4%（短/代码在噪声内）；H4096 上 b4 相对 b0 也略好。没有发现副作用，保留。
- b5 的保留带为 auto（Budget 16384 → 1024/1024）；`RetainedSessions=1`，`CacheMin=0`。

### 4.2 参数筛选（在 b5 基线上，Speed 16K+2K）

| 实验 | 变更 | short dec/pre | code dec/pre | long dec/pre | GPU/RAM峰值 | 结论 |
|---|---|---|---:|---:|---:|---|
| c1 | `Prefill=512` | 67.6 / 153.2 | 81.4 / 853.9 | 59.4 / 1197.1 | 7303 / 15609 | 长文 prefill −12%、TTFT 6.1s（vs 5.4s）；拒绝 |
| c2 | `Prefill=2048` | 61.6 / 132.9 | 71.5 / 1025.3 | 49.0 / 1386.4 | 7287 / 15603 | 代码 prefill +13%、长文 +2%，但代码 decode −12%、长文 −15%；Speed 拒绝（Quality 档保留 P=2048 作长文专用） |
| c3 | `BlockTokens=64` | 61.4 / 138.6 | 82.3 / 931.5 | 57.2 / 1367.8 | 7293 / 15477 | 代码 prefill +3–4%、长文 +1%，RAM 峰值 −134MB；小胜，但未在 252K/Agent 全链路复验 → 可选微调，默认仍 32 |
| c4 | `SpeculativeMode=none` | 58.8 / 158.2 | 64.5 / 920.2 | 52.3 / 1345.7 | 7305 / 15558 | MTP3 对代码 +25%、长文 +10%、短 +10%；**保留 MTP3** |
| c7 | `--elastic-headroom-mib auto` | 67.2 / 131.7 | 80.1 / 893.3 | 54.7 / 1362.6 | 7303 / 15604 | 与显式 128 无稳定差异；保留显式 128 便于复现 |
| c6 | `--draft-head-q4` | 51.4 / 115.8 | 81.3 / 883.6 | 57.4 / 1345.9 | 7269 / 15608 | 无收益，短对话更差（噪声内但无正向证据）；拒绝 |
| c8 | `--defer-rank 0` | 38.7 / 72.6 | 82.5 / 905.1 | 58.8 / 1358.7 | 7315 / 15511 | 短对话严重退化；且为近似/有损；拒绝 |

未做/不适用：`--window`、`--prompt-cache`、`--conversation-cache*`、`--kv`、`--basinkv`、`--kv-resident` 被 `tools/polystrata/server.py` 保留正则拦截，无法经 WorkerArgs 覆盖；`--mtp-window` 受 `--window=4` 限制；`--kv q4_0/nvfp4` 未被前端开放（Qwen4 仅 f16/q8_0）。`--stage-ring/--stage-next` 未做（时间与风险；默认 auto 已给出 903/1359 tok/s）。

### 4.3 三档模板基准（均为 auto 1K/1K 保留带）

| 档位 | Budget/Reserve | Retained/CacheMin | Prefill | short dec/pre | code dec/pre | long dec/pre | GPU峰值 | RAM峰值 | 定位 |
|---|---|---:|---:|---|---|---|---:|---:|---|
| **daily-speed** | 16384/2048 | 1 / 0 | 1024 | 64.9 / 149.0 | 80.8 / 903.9 | 57.7 / 1359.0 | 7303 | 15611 | 日常短/中提示词最大吞吐 |
| **agent-balanced** | 24576/3072 | 3 / 2048 | 1024 | 57.6 / 147.6 | 77.5 / 873.1 | 52.1 / 1294.4 | 7297 | 15802 | 综合默认；12–30K Agent/长系统提示 |
| **longdoc-quality** | 32768/4096 | 3 / 2048 | 2048 | 66.7 / 146.1 | 71.1 / **402.0**（252/402/944，方差极大） | 42.8 / 1329.5 | 7275 | 15805 | 252K 长文档；不建议代码/短对话 |

- Quality 的代码 prefill 不稳定（3 次 252/402/944），且长文 decode 明显低于 Speed/Balanced；其价值只在 252K 级长上下文（TTFT 210.6s、prefill 1201.9，为三档最好）。因此代码/日常不用 Quality。
- Balanced 与 Speed 的短/代码/长文差距约 5–10%（噪声内到略低）；换来的是 25.6K Agent 首轮 31.2s vs 76.0s、续轮 0.38s vs 1.56s，以及 252K 3/3（Speed 2/3）。

### 4.4 Agent 多轮与长系统提示（实测）

**12K system、3 轮（预热后）**

| 配置 | Turn1 TTFT | Turn1 有效 prefill | Turn2 TTFT | Turn2 decode | Turn3 TTFT | Turn3 decode |
|---|---:|---:|---:|---:|---:|---:|
| daily-speed（11,846 tok） | 10.63s | 1118 tok/s | **0.303s** | 65.0 | 0.285s | 62.0 |
| longdoc-quality（11,846 tok） | 9.44s | 1262 tok/s | 0.329s | 56.3 | 0.374s | 57.0 |

- 两档前缀复用均正常；MTP3 下续轮 TTFT **0.30–0.37s**。没有复现评论中“MTP 破坏前缀复用”的问题（本测试 3 轮；更长工具轮未测）。
- **冷启动注意**：Speed 未预热时 Turn1 TTFT **50.17s**（prefill 237 tok/s）；预热后 10.63s。启动后务必先发 1–2 条短请求。

**25.6K 长系统 + 3 事实（K1/K2/K3 埋入 10%/50%/90%）**

| 配置 | 事实 | Turn1 TTFT | Turn1 prefill | Turn2 TTFT | Turn2 decode | Turn3 TTFT | Turn3 decode |
|---|---|---:|---:|---:|---:|---:|---:|
| daily-speed | 3/3 | 75.99s | 338.5 | 1.56s | 49.4 | 1.074s | 47.7 |
| **agent-balanced** | **3/3** | **31.17s** | **828.2** | **0.379s** | **93.8** | **0.309s** | **64.5** |
| longdoc-quality | 3/3 | 54.95s | 467.8 | 2.391s | 45.3 | 0.609s | 39.3 |

- 25.6K 已超过 Speed 的 16K budget：Speed 虽然 3/3 仍能靠 Query 选择找回，但首轮 76s、续轮 1.56s，明显慢；Balanced 24K 几乎容纳全提示词，首轮 31.2s、续轮 0.31–0.38s，是 Agent 场景最优。
- Quality 32K 在 25.6K 反而比 Balanced 慢（54.9s vs 31.2s，续轮 2.39s vs 0.38s）；推测与 P=2048、更大 budget/保留带、3 会话下的内存/专家缓存压力有关；实测结论：**12–30K Agent 用 Balanced，不用 Quality**。

### 4.5 长上下文与 3 针召回（实测）

| 配置 | 提示词 tokens | 针位置（10/50/90%） | 结果 | TTFT | prefill | decode | GPU峰值 | RAM峰值 |
|---|---:|---|---|---:|---:|---:|---:|---:|
| daily-speed | 138,477 | K1/K2/K3 | **3/3** | 146.3s | 948.7 | 33.6 | 7299 | 16057 |
| longdoc-quality | 138,477 | K1/K2/K3 | **3/3** | 174.4s | 796.7 | 26.6 | 7275 | 16028 |
| daily-speed | 252,203 | K1/K2/K3 | **2/3（K2 漏）** | 257.7s | 981.4 | 40.4 | 6703 | 15759 |
| **agent-balanced (auto)** | 252,203 | K1/K2/K3 | **3/3** | 241.5s | 1047.1 | 34.9 | 6715 | 15800 |
| **longdoc-quality (auto)** | 252,203 | K1/K2/K3 | **3/3** | **210.6s** | **1201.9** | **38.2** | 6645 | 15950 |
| balanced + 显式 4K/4K | 252,203 | K1/K2/K3 | 3/3 | 351.7s | 719.0 | 28.0 | 6722 | 15811 |
| quality + 显式 8K/8K | 252,203 | K1/K2/K3 | 3/3 | 272.8s | 926.9 | 28.6 | 6645 | 16059 |

- **近 256K（252,203 tokens）**：Quality auto 最快（TTFT 210.6s、prefill 1201.9、decode 38.2），Balanced auto 次之（241.5s、1047.1、34.9）且同样 3/3；Speed 漏中间针（2/3），**不能用于 256K**。
- 138K 三档都 3/3；但 252K 才暴露 Speed 的预算不足（16K budget + 1K 保留带）。
- 显式保留带（Balanced 4K/4K、Quality 8K/8K）在 252K 下仍 3/3，但 TTFT 分别拉长 46%/30%，prefill 下降 31%/23%；**auto 是更优解**。
- 252K 时系统 RAM 已到 15.76–16.06 GiB（总 16.1 GiB），GPU 峰值 6.6–6.7 GiB（部分专家缓存让位给 KV/上下文）；**跑 252K 前应关闭浏览器等重后台**。
- 与旧 poly1 对比：旧报告 131K TTFT 332.6s、prefill 395.4、decode 26.9（Host 3072）；本轮 Quality 252K 为 210.6s/1202/38.2，**长文本 prefill 提速约 2–3 倍**，与 poly2 发布说明“+100%以上”一致；但模型/主机/版本不同，只作量级对照。

### 4.6 视觉：CPU vs GPU Overlay（8GB 单 N 卡）

| 模式 | 图片请求 | 3 形状/颜色 | 图片后专家槽 | 图片后文本 decode | 140s 空闲后 |
|---|---|---:|---:|---:|---|
| **CPU（选用）** | 7.215s / TTFT 6.945s，350 prompt tokens，12 out | **全对** | **3450 → 3450（不变）** | 42.8 tok/s | 无变化 |
| GPU Overlay | 8.801s / TTFT 8.428s，350 prompt tokens，12 out | 全对 | **3450 → 1832（−47%）** | **35.0 tok/s** | 槽位恢复到 3189（92.4%），文本 decode 72.6（不同请求，不能与 42.8 直接比） |

- 本机 8GB + 16GB 下，CPU 视觉图片延迟更低（7.2s vs 8.8s）、不占专家槽、图片后文本 decode 更高（42.8 vs 35.0）；Overlay 的 120s 空闲回收只恢复到 92.4%，未完全回到 3450。
- 因此三档模板都显式 `VisionResidency=cpu`，覆盖 poly2 的“8G+ 自动 Overlay”默认；若未来只看图、不跑长文本，可再评估 Overlay。图片测试是简单几何/颜色，不是 OCR/复杂截图；复杂图片延迟可能更高。

---

## 5. 最终模板与使用

模板目录：[templates/](templates/)

| 文件 | 说明 |
|---|---|
| **`kvmem-qwen4-4060-8g16g.template.json`** | 完整模板：硬件、模型、引擎、推荐档、三档清单、所有实测结论、拒绝项、验收、使用方法；`parameters` 为当前推荐的 Balanced 参数，可直接被 `run_engine.ps1` 读取 |
| `agent-balanced.json` | 综合默认：24K+3K、auto 1K/1K、CacheMin 2048、3 会话、P=1024、MTP3、CPU 视觉 |
| `daily-speed.json` | 日常最快：16K+2K、auto 1K/1K、1 会话、P=1024、MTP3、CPU 视觉 |
| `longdoc-quality.json` | 长文档/近 256K：32K+4K、auto 1K/1K、CacheMin 2048、3 会话、P=2048、MTP3、CPU 视觉 |

### 5.1 控制台集成（2026-12-17 追加，解决监控无数据）

用户反馈“用模板能跑，但控制台监控读不到数据”。定位原因：KVMem 控制台（`127.0.0.1:18199`）只管理**由它自己启动的服务**；旧 `start-*.bat` 直调 `start-backend.ps1` 在 18200 起的进程不在控制台状态里，所以「当前运行服务」显示未启动、监控无数据。

已完成的集成与验证：

1. **三档模板替换进控制台内置模板**：修改 `D:\KVMem\ui\monitor\launcher.js` 与 `ui\dist\monitor\launcher.js`，用「日常均衡（推荐）/ 长文档 256K / 日常极速」替换原「PolyStrata · 极速档 / 质量档 / Inkling 2 Mini · 16GB 加速版」；原文件备份在 `backup\kvmem-orig\launcher.js`。
2. **放行 `--ple-direct`**：在 `D:\KVMem\scripts\launcher\config.py` 的 `NATIVE_SWITCHES['polystrata']` 加入 `--ple-direct`；否则控制台预览/启动会报 `Unsupported or incomplete native option: --ple-direct`。备份：`backup\kvmem-orig\config.py`、`config.py.bak-20261217-kvmem-tuning`。`CpuVisionIdleSeconds` 在模板中去掉（控制台不识别；`start-backend` 缺省 300s，行为不变）。
3. **启动脚本改走控制台 API**：新增 `console_ctl.py`（GET `/api/launcher/info` 取 token → 保存草稿 → `POST /api/launcher/start` → 轮询 `/api/launcher/status` → 读 `/api/monitor/snapshot`）与 `console_launch.ps1`（必要时拉起 18199 控制台；先停旧服务；`engine_ctl.ps1` 的 stop 匹配已收窄，不再误杀控制台）。`start-best/agent/daily/longdoc.bat` 全部改走该路径；`stop.bat`/`status.bat` 同步；新增 `monitor.bat` 直接打开监控。
4. **实测验证（headless Edge + 控制台 API）**：
   - 点内置模板「日常均衡（推荐）」后，控制台草稿 `D:\KVMem\build\local-console\launch-draft.json` 精确为：Budget 24576、Reserve 3072、HostMiB 6144、CacheMin 2048、RetainedSessions 3、Prefill 1024、ThinkingMode off、Vision CPU、MTP3、`WorkerArgs` 含 `--ple-direct`；Context 262144、Block 32、MaxTokens 8192。
   - 界面点「启动服务」→ 约 14–16s 进入 `ready`；`/api/monitor/snapshot` 返回硬件（GPU 6.8/8.0 GiB、温度/功耗/CPU/RAM）、`kvmem` 预算（host 6.0 GiB）、`active`/`recent`/`queued`；监控页显示「服务已连接」、GPU 0–100% 负载、整卡显存 6.8/8.0 GiB、CPU 及请求表。
   - 通过 `start-*.bat` 同一路径启动后，`console_ctl.py status` 为 `ready`，监控快照可用。截图：`logs\ui-config.png`（模板已替换 + 服务就绪）、`logs\ui-monitor-e2e.png`（监控已连接）；旧版对比见 `logs\ui-monitor.png`（数据页）。
   - 监控页在启动后无请求时显示 GPU/显存/CPU/预算；发一条消息后 `recent`/`active` 出现该请求的输入/输出/prefill/decode 统计。`ui-monitor.png` 中 4 条请求的统计表正常出现；最终实例 `ui-monitor-final.png` 显示本轮 29 输入 / 3 输出、prefill 27 tok/s、KVMem 0.09s、平均生成 39.7 tok/s、上下文 32/262,144、配置 24,576/3,072/Prefill 1,024/MTP、GPU 6.8/8.0 GiB、系统内存 15.1/15.7 GiB 可用 0.65 GiB、RAM 历史缓存 6.0 GiB。

**启动方式（D:\kvmem-tuning 下）**
- **界面**：打开 <http://127.0.0.1:18199/monitor/#config>（Ctrl+F5 刷新）→ 选模板 →「启动服务」。运行时配置锁定；切换档位先「停止服务」。
- 双击 `start-best.bat` / `start-agent.bat`：通过控制台启动综合默认。
- 双击 `start-daily.bat`：日常极速；`start-longdoc.bat`：长文档/256K。
- 双击 `stop.bat`：停止；`status.bat`：查看；`monitor.bat`：打开监控。
- 启动后先发 1–2 条短请求预热，再开始正式任务/长上下文。
- 控制台：`http://127.0.0.1:18199/monitor/`；聊天：`http://127.0.0.1:18199/chat/`；OpenAI API：`http://127.0.0.1:18200/v1/chat/completions`（模型名 `kvmem-polystrata-qwen4`）。
- 若需改思考：当前全部测试为 `ThinkingMode=off`；打开思考会改变延迟/显存/输出，请单独复测。模板 `MaxTokens=8192`。
- 回滚/升级：见 `README-使用说明.md` 的改动表；升级 KVMem 会覆盖 `launcher.js`/`config.py`，需重做替换与白名单，或从 `WorkerArgs` 去掉 `--ple-direct`（约损失 1–3%）。

**当前运行状态**：`agent-balanced` 由控制台托管运行（`ready`，18200）；监控/聊天入口在 18199；`/health` 已就绪。验证时服务实例为 `5cc7b8eb0abc8ddb8d290ea7`（重启会变），配置为 24K+3K/auto 1K/Host 6144/CPU vision/MTP3/PLE direct。

---

## 6. 关键发现与反模式

1. **不要用视频/评论的 39–43 tok/s 预期 4060 Laptop + 16GB**：视频 8G 是 RTX 5050 35W、`UD-Q4_K_M`，且按 UP 公式属 32GB 内存档；本机 16GB + IQ3_XXS 是另一条路径。本机实测 57–81 tok/s 短/中对话（3 次中位），高于视频 8G 档，主要因为模型更小（IQ3_XXS vs Q4_K_M）与主机/核心不同；不能反过来把本机数字套到别人机器。
2. **HostMiB 不是越大越好，也不是越小越快**：1.5G 没有复现旧收益且更紧；4–6G 均可用，6G 为 252K 留容量；内存墙在 16GB 单通道 + 10.7GiB PLE 表，关后台很重要。
3. **显式首尾保留带 ≠ 召回保险**：本机 252K 3/3 是 auto 1K/1K 达到的；4K/4K、8K/8K 只增加 KV 搬运，没有提高召回，反而拖慢 TTFT 30–46%。这是本轮最重要的“反官方预设直觉”的发现；但只在 16GB + 本模型 + 该 3 针测试成立。
4. **MTP3 值得保留**：关 MTP 使代码 decode 从 80.8 降到 64.5；置顶正确。没有在本轮 3 轮测试中观察到前缀复用被破坏；更长工具轮/多会话仍建议用 `agent-balanced` 的 3 会话与 `CacheMin=2048`。
5. **8GB 上视觉要在 CPU/Overlay 间做显式选择**：自动 Overlay 会砍专家槽；CPU 视觉延迟相近且不伤文本。三档均显式 CPU。
6. **冷启动/预热**：首轮 50.2s vs 预热后 10.6s；Agent 探针必须先预热，日常使用也要先发短请求。
7. **有损/近似项默认关**：`--defer-rank 0` 短对话严重退化；`q8_0` 本身非逐位无损；`q4_0/nvfp4` KV 前端不开放；因此不交付有损档。若未来愿意用有损换速度，应单独开档并做质量评估。
8. **greedy 不逐位可复现**：不要以输出 SHA 相同验收；本报告用事实/针/边界/性能中位数。旧 poly1 报告也如此。
9. **监控只认控制台托管服务**：直调 `start-backend.ps1` 起的 18200 进程不会出现在控制台「当前运行服务」，监控也就没有数据；要监控就用控制台模板/「启动服务」或 `start-*.bat`（现均走控制台 API）。另外控制台的原生参数白名单默认不含 `--ple-direct`，已在本机加上；升级覆盖后需重做或从 `WorkerArgs` 去掉该开关。

---

## 7. 限制与未决项

- **252K 不是完整 262,144**：实测最大 252,203 prompt + 36 output = 252,239；未压到 262,144 边界。Host 6144 在 252K 已接近 RAM 上限（15.75–16.06 GiB / 16.1 GiB）；262K 满打满算可能失败或严重换页；需要时建议关后台或提高 Host/减少保留带（但 8GB+16GB 不建议 512K/1M）。
- **每配置 3 次中位**，未做 5 次/同会话 ABBA；±10–15% 重启噪声；短对话 3 次差异较大（如 b2/c6/c8）。关键结论依赖大效应（MTP、Agent 25.6K、252K 3/3、显式保留带）而非噪声内小差。
- **b1/b2 受 ASR 转写污染**：不用于选型；b0 的 RAM 最小值记录 bug 已按峰值估算（~314MB）。
- **Quality 代码 prefill 方差极大**（252/402/944），未定位根因（可能与 P=2048、专家缓存/内存压力、MTP 自适应有关）；不推荐 Quality 跑代码。
- **视觉仅简单几何图**：不覆盖 OCR、多图、复杂截图、视频；Overlay 只等 140s，未做更长时间/多次图片；CPU 视觉图片延迟 7.2s 也可能因图片大小而变。
- **未测试**：DMTP（8GB 不适用）、`--kv q4_0/nvfp4`（前端不开放）、512K/1M、Concurrency>1/批处理、LoRA、Thinking 高/质量评测、更多模型/量化、多轮工具 20+ 轮、真正 262K、Q8 ngram 表。`--mtp-window` 受 `--window=4` 限制无法验证新窗口；`--stage-*` 未调。
- **Agent 能力**：本轮仅验证“长系统提示事实召回 + 多轮前缀复用 + 简短问答”，不是完整工具调用/代码修改基准；评论中“35B MoE Agent 弱于稠密 27B”的争议未裁决。大项目/高稳定任务建议按 UP 建议用云模型或更高规格本地硬件。
- **硬件差异**：本机是单通道 16GB；若加第二根 16GB（32GB 双通道），Host、专家缓存、Q4 量化与 256K 结论都会变；本模板不要直接套到 32GB/16GB 显存机器。
- **输出质量**：模型是 abliterated 自定义 GSQ-RCO IQ3_XXS；3 针/事实通过不等于通用质量/长文一致性；评论中有“256K 单点检索≠长文全程可靠”的担忧，本轮未做长文全程翻译/引用一致性评测。
- **内部 SHA256SUMS**：66 个 `__pycache__` 文件因运行 Python 重写而不同；非 pycache 5,116 个全匹配；外层 zip SHA 与官方一致。
- **控制台集成只针对本机/本版本**：改动了 `ui\monitor\launcher.js` 与 `scripts\launcher\config.py`；覆盖升级会丢失，需要重做（备份见 `backup\kvmem-orig\`）。「我的模板」是浏览器 localStorage，本次无法/没有清理；旧个人模板可能仍显示在「我的模板」页，需手动删除。监控只跟踪控制台托管服务；用 `engine_ctl.ps1` 手工直启时监控不显示，属设计行为。
- **界面模板验证范围**：headless Edge 验证了「点模板 → 参数落入控制台草稿 → 启动 → ready → 监控有数据」；未在用户现有 Edge 的旧页面/旧 localStorage 草稿上做迁移（需 Ctrl+F5；若旧草稿残留，点一次内置模板覆盖即可）。

---

## 8. 文件清单与复现

**D:\kvmem-tuning（ASCII 工作目录，建议保留）**
- `templates/`：三档 + 总模板（见 §5）。
- `start-best.bat` / `start-agent.bat` / `start-daily.bat` / `start-longdoc.bat` / `stop.bat` / `status.bat` / `monitor.bat`（现全部走控制台托管；`monitor.bat` 直接打开 18199 监控）。
- `console_ctl.py` / `console_launch.ps1`：控制台 API 驱动（保存草稿→启动→等待 ready→抓监控快照；必要时拉起 18199）；`launch-templates` 副本在 `D:\KVMem\launch-templates\`。
- `REPORT.md`（本文件）、`README-使用说明.md`、`experiment-log.md`、`video-notes.md`、`tuning-plan.md`。
- `bench.py` / `agent_bench.py` / `agent_needle.py` / `needle.py` / `vision_probe.py` / `engine_ctl.ps1` / `run_engine.ps1` / `make_*.py` / `summarize.py`。
- `configs/`：所有实验配置（含每天/平衡/质量、truebands 复验、c* 筛选）；`results/`：原始 JSON + `summary.csv`；`logs/`：dry-run、bench 输出、help、控制台启动/监控快照（`console-*.log`、`console-snapshot-*.json`）与界面截图（`ui-config.png`、`ui-monitor.png`、`ui-monitor-e2e.png`、`ui-monitor-final.png`）。
- `probes/`：短/代码/长文/视觉探针文件。
- `reference/`：poly2 发布说明摘录、启动脚本/文档参考；`verify_engine.py`；`backup/kvmem-orig/`：原版 `launcher.js`、`config.py`（回滚用）。
- `D:\KVMem`：KVMem 0.20.poly2 安装（勿改名/移动，除非同步改模板/脚本）；已改 `ui\monitor\launcher.js`、`ui\dist\monitor\launcher.js`、`scripts\launcher\config.py`，新增 `launch-templates\`；`D:\AI\qwen_model`：模型（未改动）。

**复现单配置**
```powershell
# 通过控制台启动（推荐；监控有数据），或直接双击 start-*.bat
powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\console_launch.ps1 -Template D:\kvmem-tuning\templates\agent-balanced.json -Tag myrun
# 如需完全绕过控制台（监控不跟踪）：
# powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\engine_ctl.ps1 -Action stop
# powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\engine_ctl.ps1 -Action start -ConfigPath D:\kvmem-tuning\templates\agent-balanced.json -Tag myrun
# powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\engine_ctl.ps1 -Action wait -ReadyTimeoutSec 300
# 基准（预热 2 + 3 次）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\bench.py --tag myrun --runs 3 --warmups 2 --max-tokens 200 --config D:\kvmem-tuning\templates\agent-balanced.json
# Agent / 长上下文
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\agent_needle.py --tag myrun-agent --chars 40000 --warmups 1
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\needle.py --tag myrun-252k --chars 400000 --max-tokens 96
```
> Python 用引擎自带 `D:\KVMem\runtime\python\python.exe`（系统 PATH 的 `python` 是 WindowsApps 存根，不能直接用）。

**实验记录**：`experiment-log.md` 按时间列出每个 tag 的配置、结果、污染/异常与结论；`results/<tag>.json` 保存完整单次数据（含 config、每 run 的 TTFT/decode/prefill/显存/RAM/draft 接受率/文本片段）。

---

## 9. NInfer 截图与调优 Kit 的迁移对照

| 截图/Kit 思路 | 是否迁移到 KVMem/PolyStrata | 本轮落地 |
|---|---|---|
| 专用内核搜索/内核迭代（931 内核、小时级） | **不迁移**：KVMem 是预编译二进制，不开放内核源码/编译器；只开放启动/运行时 knob | 改为对开放 knob 做 A/B（Host/PLE/Prefill/Block/MTP/elastic/draft 头/defer/保留带/视觉） |
| 投机解码 + 验证位 + CUDA Graph + 隐藏等待 | **部分迁移**：KVMem 有内置 MTP3 与 CUDA Graph（默认开）；`--window`/`--mtp-window` 被 wrapper 固定/限制；无自研草稿器/验证位；DMTP 需 ≥10GB 且本机不适用 | MTP3 vs none 实测（保留 MTP3）；未做 draft 头/窗口新特性（q4 头无收益；window 被限制） |
| 4-bit KV 压缩（降 75%、decode +25%、prefill −10%） | **不迁移**：KVMem 前端对 Qwen4 只允许 f16/q8_0，`q4_0/nvfp4` 被拦截；KV 用 q8_0 | q8_0 为基线；未做 q4；质量按事实/针门验收，不声称逐位无损 |
| 分块预取/会话恢复（4KB 块、prefix cache、重算 128s→5.9s） | **部分迁移**：KVMem 用 `--kvmem-history-reuse`、`CacheMin`、`RetainedSessions`、`prompt-cache`/`conversation-cache`（后两者被 wrapper 写死 0，不可调）；块预取由 PolyStrata 内部处理 | Agent 3 轮前缀复用实测 0.3–0.4s；`RetainedSessions=3` + `CacheMin=2048`；未调 `--stage-*`/prompt-cache（被拦） |
| 4-bit KV / 分块预取带来的 256K 长上下文 | **部分迁移**：KVMem 的 Host KV + PLE 行直读 + KVMem 选择 | Host 4–6G、`--ple-direct`、252K 3/3；显式 8K/8K 反而慢，auto 胜出 |
| 显存不足时专家/KV 放主机内存、按需调入 | **核心迁移**：HostMiB、expert cache、elastic headroom、expert swaps、`--ram-experts-mib`、`--ple-direct`；`--cold-lut`/`--cold-q2-lut` 旧报告已否决（内存耗尽），本轮未再试 | Host 1.5/4/6G、PLE direct、elastic 128/512、swaps 128；6G 选为上限；`--ram-experts-mib` 保持默认 -1 |
| 有损投机/有损解码（+6.8%，答案不一致） | **不迁移**：默认全关；`--defer-rank` 为近似且短对话退化；`route-top/tail-skip/cache-bias` 未启用 | 未启用任何改答案开关；模板默认无损/质量门 |
| 按硬件复用调优流程（先方案→工具集→逐项→适配） | **完整迁移**：先读视频/简介/置顶，再按本机基线逐项 A/B，最后冻结模板/报告 | 本轮 30+ 次启动/基准/长上下文/Agent/视觉实验；见 `experiment-log.md` |

**Kit 方法论落地**：基线冻结（b0/b5）、单变量（c1–c8、d5/d2/d*truebands）、同口径探针（bench.py）、噪声与污染声明（b1/b2 排除）、资源红线（GPU 7.3GiB、RAM 15.6–16.1GiB）、验收门（3 针、Agent 事实、无 OOM）、反模式（不搬 NInfer 数据、不用冷启动、不以 SHA 为门、不用有损默认）。

---

*报告结束。所有原始数据与复现脚本在 `D:\kvmem-tuning`；建议先读 `README-使用说明.md` 再启动。*
