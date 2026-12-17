# KVMem v0.20.poly2 - PolyStrata (Windows NVIDIA / AMD)

[简体中文](#简体中文) | [English](#english)

---

## 简体中文

**底层跃升至 PolyStrata `v0.2.20-poly.13`：同口径 256K 预填充提速 2.06×–2.54×、长程稳态解码提速 +19.5%–21.6%（64K–256K 四轮总用时减少 47.6%–59.2%）、原生支持 Qwen4 DMTP 投机解码、开箱自动识图与 Agent 工具轮工作集刷新**（6 GB 及以上显存通用，流畅运行 Qwen4-35B-A3B / Inkling 2 Mini / Qwen3.6 MoE / Gemma 4）。

Windows x64 独立预编译版，同时支持 **NVIDIA / AMD** 显卡。解压即用，内置中文控制台、聊天与监控界面及 OpenAI 兼容 API，无需安装 Python、Node.js、CUDA 或 ROCm。

> [!IMPORTANT]
> 请解压到**简短的纯英文目录**（如 `D:\KVMem`），模型路径亦不要含中文。压缩包不含模型权重。

### 下载安装包（按显卡选 1 个）

| 显卡 | 安装包 | 大小 | 驱动要求 |
| --- | --- | ---: | --- |
| **NVIDIA RTX 50 系列** (Blackwell) | `kvmem-v0.20.poly2-windows-x64-nvidia-rtx50-polystrata.zip` | 509.7 MB | CUDA 13 驱动 (>= 580) |
| **NVIDIA GTX 10 / 16 · RTX 20 / 30 / 40 · P100 / P40 / V100** | `kvmem-v0.20.poly2-windows-x64-nvidia-gtx10-16-rtx20-30-40-p100-v100-polystrata.zip` | 793.7 MB | CUDA 12 驱动 (>= 525) |
| **AMD RX 9000 系列** (9070 XT / 9070 / 9060 XT / R9700) | `kvmem-v0.20.poly2-windows-x64-amd-rx9000-polystrata.zip` | 560.7 MB | 最新 Adrenalin 驱动 |
| **AMD RX 7000 & Strix Halo** (7900–7600 / 8060S) | `kvmem-v0.20.poly2-windows-x64-amd-rx7000-polystrata.zip` | 254.0 MB | 最新 Adrenalin 驱动 |
| **AMD RX 6000 系列** (6950–6600 / W6800 / V620) | `kvmem-v0.20.poly2-windows-x64-amd-rx6000-polystrata.zip` | 208.6 MB | 最新 Adrenalin 驱动 |

> [!NOTE]
> *CUDA 12 整合包覆盖 `sm_60 / sm_61 / sm_70 / sm_75 / sm_80 / sm_86 / sm_89 + compute_89 PTX`；其中 Pascal（P100 / GTX 10 / P40）与无物理 Tensor Core 的 GTX 16 系列已合入 PR #467 兼容修复并通过全架构编译、`cuobjdump` 核函数校验与单元测试，因缺少对应实卡属**实验性支持**（`sm_61` FP16 算力较低，预填充速度会明显慢于 RTX 系列）。*

SHA-256 校验值：

```text
8e4e90b3c78a5a90618d8ec974f771df5df5ea976e88b44c79657aff990a3869  kvmem-v0.20.poly2-windows-x64-nvidia-rtx50-polystrata.zip
50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22  kvmem-v0.20.poly2-windows-x64-nvidia-gtx10-16-rtx20-30-40-p100-v100-polystrata.zip
fff49acbc20d65787c3604bd3d82ef989ebd18a11fc973d890623bb0806c43b5  kvmem-v0.20.poly2-windows-x64-amd-rx9000-polystrata.zip
7e0b346898b5b9dc134c3916cf7adeb61223cbd5cdc07d6bc63e2fb498f103c4  kvmem-v0.20.poly2-windows-x64-amd-rx7000-polystrata.zip
9a26edf640156d2e2e4d14c6c4406c53856464db6a28da77b00a4bc78740ee51  kvmem-v0.20.poly2-windows-x64-amd-rx6000-polystrata.zip
```

### 核心更新（相对 `v0.20.poly1`）

* **256K 吞吐与显存利用跃升（Prefill 2.06×–2.54× · 稳态 Decode +19.5%–21.6%）**：底层升级至 PolyStrata **`v0.2.20-poly.13`**；新增解码期预填充暂存显存回收（`two_scratch_`）、自适应 WDDM 显存借用（`auto`）、极速档默认 `MTP=3` 与 `Prefill=1024`（质量档 `2048`），并默认 `STRATA_POLY_MIRROR=0` 消除 Windows 10+ GiB 共享显存锁页与内存抖动。
* **原生 Qwen4 DMTP 投机解码（最高 7 步草稿）与显存感知适配**：原生打通 KVMem + **DMTP**（`window=8`，支持 `nvfp4`/`q8`/`bf16`、`--draft-screen` 与 `--leviathan`），检测到本地 DMTP 权重时 **≥ 10 GB 显存自动开启、6–8 GB 保持 `MTP=3`**（控制台可按需随时切换）；同步支持外部同架构 MTP GGUF 覆盖。
* **Agent 长链路与质量档全面强化**：新增**工具轮工作集刷新**与客户端无关多候选用户锚点保护，长链路工具调用自动召回历史冷 KV；**质量档**升级为 `32K/4K + 8K 首尾保留 + CacheMin=2048 + 3 空闲会话`（仍支持 6 GB+ 显存）。
* **长思考、预设预算与监控台可观测性提升**：极速档默认设 **8K**、质量档默认设 **16K** 思考上限，触发时零回滚精确收口并保留 `generated_history`（告别次轮长思考重算）；支持长 Prefill 滚动检查点取消恢复；监控面板将**纯预填充算力速度**与 **KVMem 耗时**（恢复、换页/驱逐、检查点、召回刷新）拆分展示，同时保留端到端有效速度。
* **开箱即用自动识图（Auto-Vision）**：检测到匹配 `mmproj` 自动启用识图（≥ 8 GB NVIDIA 单卡自动 **`GPU Overlay`** 零闲置显存，6 GB 或 AMD 自动 **`CPU`**，尊重手动开关）；控制台新增后台定期更新检查并支持 Linux 启动。

### 实测性能（Qwen4-35B-A3B · 256K，RTX 5050 Laptop 8 GB · 35 W，以 `UD-Q4_K_M` 为例）

*严格沿用 `v0.20.poly1` 同机同脚本 5 轮递增多轮续读（`32K → 64K → 128K → 192K → 256K`，`Q8_0 KV`，`16K/2K`，`STRATA_POLY_MIRROR=0`，`high` 思考，每轮生成 160 token）+ 第 6 轮 256K 三针精确召回（纯文本、内置 MTP，未启用 DMTP 或视觉）。同机复测 `v0.20.poly1` 正式包 64K–256K 四轮稳态 Decode 为 `40.73 tok/s`（与上版发布视频 `40.53 tok/s` 偏差仅 +0.5%），下表增幅均以本次同机正式包为基准：*

| 指标 | `v0.20.poly1` 正式包 (`P=512, MTP=2, 128 MiB`) | `v0.20.poly2` 同参数 (`P=512, MTP=2, 128 MiB`) | `v0.20.poly2` 极速档默认 (`P=1024, MTP=3, auto`) | 对比提升（同参数 / 极速档） |
| --- | ---: | ---: | ---: | ---: |
| **256K 续读轮 Prefill** | 374.5 tok/s | 772.7 tok/s | **950.8 tok/s** | **2.06× / 2.54×** |
| **64K–256K 四轮稳态 Prefill** | 375.5 tok/s | 729.0 tok/s | **949.7 tok/s** | **1.94× / 2.53×** |
| **64K–256K 四轮稳态 Decode** | 40.73 tok/s | 48.69 tok/s | **49.53 tok/s** | **+19.5% / +21.6%** |
| **32K 首轮冷启动 Decode** | 25.92 tok/s | **45.37 tok/s** | 42.36 tok/s | **+75.0% / +63.4%** |
| **含首轮 5 轮合计 Decode** | 36.56 tok/s | **47.98 tok/s** | 47.91 tok/s | **+31.3% / +31.1%** |
| **64K–256K 四轮总用时** | 10 分 21.9 秒 | 5 分 26.1 秒 | **4 分 13.4 秒** | **-47.6% / -59.2%** |
| **256K 三针精确召回** | 3/3 (TTFT 3.67 s) | **3/3 (TTFT 2.82 s)** | **3/3 (TTFT 2.71 s)** | **全部精准命中** |
| **峰值显存 / 内存抖动 (`ramP`)** | 6.66 GiB / 116 次 | 7.11 GiB / **0 次** | **7.13 GiB / 0 次** | **抖动彻底清零** |

<details>
<summary>展开逐轮原始速度（32K → 256K，每格为 Prefill / Decode，单位 tok/s）</summary>

| 上下文 | `v0.20.poly1` 正式包 | `v0.20.poly2` 同参数 | `v0.20.poly2` 极速档默认 |
| --- | ---: | ---: | ---: |
| 32K 首轮 | 373.6 / 25.92 | 786.4 / 45.37 | 926.4 / 42.36 |
| 64K | 375.0 / 36.36 | 667.2 / 48.27 | 916.9 / 48.12 |
| 128K | 376.4 / 43.21 | 682.3 / 49.59 | 957.3 / 49.41 |
| 192K | 375.7 / 41.54 | 775.3 / 48.73 | 958.3 / 50.89 |
| 256K | 374.5 / 42.57 | 772.7 / 48.18 | 950.8 / 49.77 |
| **64K–256K 四轮合计** | 375.5 / 40.73 | 729.0 / 48.69 | 949.7 / 49.53 |
| **含首轮 5 轮合计** | 375.2 / 36.56 | 735.8 / 47.98 | 946.7 / 47.91 |

</details>

* **关于内置 MTP 与 DMTP**：以上测速均使用内置 MTP（未启用 DMTP 或视觉）。DMTP Q8 草稿模型额外占用约 `458–530 MiB` 显存并减少约 400 个 GPU 常驻专家；在 8–16 GB 显卡的高思考短输出长上下文场景下（如 RTX 5050 8 GB、RTX 3080 Ti 16 GB），内置 `MTP=3` 的稳态生成吞吐往往持平或优于 DMTP，因此控制台默认 6–8 GB 保持 `MTP=3`、≥ 10 GB 检测到本地 DMTP 权重时自动开启，并支持按需随时切换。
* **RTX 5050 质量档与成品包实测**：质量档（`32K/4K, 8K+8K, P=2048, auto headroom, STRATA_POLY_MIRROR=0`）52.3K 驱逐针召回达 **Prefill 1,120.9 tok/s / Decode 37.0 tok/s**（共享显存仅 `572 MiB`），思考预算零回滚截断、GPU Overlay 识图（1.1 s 按需加载）及成品包 clean-PATH 端到端冒烟全部通过。
* **RTX 3080 Ti 16 GB（CUDA 12 成品包 clean-PATH 实测）**：解压成品 ZIP 后通过 5,182 项内部校验、`cuobjdump` 全架构校验与严格 clean-PATH 端到端冒烟（模型体检 6/6 项就绪、19K 驱逐针召回 **Prefill 1,128.0 tok/s / Decode 28.5 tok/s**、GPU Overlay 识图准确通过，峰值显存 `14.1 GiB / 16 GiB` 停止后完整释放）。

### 推荐模型与配套权重下载（以 `Qwen4-35B-A3B` 为例）

| 类别 | 说明 / 推荐文件 | Hugging Face | ModelScope（国内高速） |
| --- | --- | --- | --- |
| **主模型 · Unsloth** | 通用多档量化（`UD-Q3_K_XL` / `UD-Q4_K_M` / `UD-Q4_K_XL` / `Q8_0` 等，分片选 `00001-of-...`） | [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) | [ModelScope](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF) |
| **主模型 · GSQ-RCO** | 低比特高保留量化（`IQ2_S` 12.5G / `Q2_K_XL` 13.5G / `IQ3_XXS` 14.5G / `IQ3_S` 15.5G，主分片更小） | [ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) | [ModelScope](https://modelscope.cn/models/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) |
| **视觉头（`mmproj`）** | 放主模型同目录即**自动开启识图**（`0.84 GiB`，二选一：`mmproj-F16.gguf` / `mmproj-BF16.gguf`） | [Unsloth F16](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/blob/main/mmproj-F16.gguf) · [BF16](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/blob/main/mmproj-BF16.gguf) / [GSQ BF16](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/blob/main/mmproj-Qwen4-35B-A3B-BF16.gguf) | [Unsloth 文件列表](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF/files) · [GSQ 文件列表](https://modelscope.cn/models/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/files) |
| **DMTP 草稿权重** | 可选，整目录下载（含 `config.json` + `model.safetensors`）；≥ 10 GB 显存放同级目录自动启用 | [Piggy12/Qwen4-35B-A3B-dmtp](https://huggingface.co/Piggy12/Qwen4-35B-A3B-dmtp) | [ModelScope](https://modelscope.cn/models/piggyshen/Qwen4_35B_A3B_dmtp) |
| **外部 MTP 头** | 可选，用于覆盖内置 MTP 头（如 `mtp-Qwen4-35B-A3B-Q8_0.gguf`） | [unsloth `MTP/`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/MTP) | [Unsloth 文件列表 `MTP/`](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF/files) |

> *注：Qwen4 的 `00002-of-00002.gguf` 为 n-gram 嵌入表，由 **NVMe SSD 按需读取、不占显存**。下载 **GSQ-RCO** 时需额外从其 `ngram/` 目录下载 `Qwen4-35B-A3B-ngram-Q8_0.gguf`（20.3 GiB）并按仓库 README 说明重命名为对应的 `...-00002-of-00002.gguf`；Unsloth 仓库每个子目录已自带完整双分片。*

#### 显存 / 内存组合选型推荐（`Qwen4-35B-A3B`）

| 显存 + 内存配置 | 推荐量化 | 内存 KV 配额（`HostMiB`） | 投机解码 & 视觉建议 |
| --- | --- | --- | --- |
| **6–8 GB 显存 + 16 GB 内存** | **GSQ-RCO `IQ2_S` / `Q2_K_XL` / `IQ3_XXS`**（主权重 `12.5–14.5 GiB`） | 建议调至 `4–6 GiB` | 保持内置 **`MTP=3`**（不开 DMTP）；8 GB NVIDIA 识图自动 `GPU Overlay`，6 GB 或 AMD 选 `CPU` |
| **6–8 GB 显存 + 32 GB 内存** | 均衡精度选 **Unsloth `UD-Q4_K_M`**（主权重 `22.0 GiB`）；追求更高解码速度选 **GSQ-RCO `IQ3_S`**（`15.5 GiB`） | 保持默认（`12 GiB`） | 保持内置 **`MTP=3`**（8 GB 留显存给专家更稳）；8 GB NVIDIA 自动 `GPU Overlay`，6 GB / AMD 选 `CPU` |
| **12–16 GB 显存 + 32 GB 内存** | 常规首选 **Unsloth `UD-Q4_K_M` / `UD-Q4_K_XL`**；追求近全显存极致速度选 **GSQ-RCO `IQ3_S`**（16 GB 显存可近乎全权重常驻） | 保持默认（`12 GiB`） | 放好 DMTP 目录自动启 **DMTP（最高 7 步）**（短输出高思考场景也可随时切回 `MTP=3`）；NVIDIA 自动 `GPU Overlay`（多图可选 `GPU 常驻`） |
| **16–24 GB+ 显存 + 64 GB+ 内存** | **Unsloth `UD-Q4_K_XL` / `UD-Q5_K_M` / `UD-Q6_K`**（24 GB 显存跑 `UD-Q4` 基本全专家常驻；大内存亦可用 `Q8_0`） | 可按需提高至 `24–32 GiB` 并增加保留会话数 | 推荐开启 **DMTP** + **`GPU Overlay` / `GPU 常驻`** 视觉 |

> *预设选择与显存大小无关（6 GB+ 均通用）：日常追求更高速度用 **极速档**，接入 **Agent（如 WorkBuddy / Qoder / DeepSeek Harness / OpenCode / Cline / Claude Code 等）或长思考场景统一建议选质量档**。*

### 快速上手

1. **启动控制台**：解压后双击 **`START-HERE-CN.bat`**（英文请用 `START-HERE-EN.bat`），回车确认默认端口自动打开浏览器。
2. **选模型与预设**：从上方任选 Unsloth 或 GSQ-RCO 量化主模型（分片选首个 `00001-of-...` 即可）。系统自动适配 `Q8_0` KV、思考分档、自适应 WDDM 显存借用（`auto`）与 `MTP=3`；如在同目录或相邻目录放置视觉头 `mmproj`（自动开启识图）或 `Qwen4-35B-A3B-dmtp` 目录（≥ 10 GB 显存自动开启 DMTP），均零配置开箱即用。
3. **启动使用**：勾选显卡，6 GB+ 显存均可在 **极速档**（`16K/2K, P=1024, 8K 思考上限`）与 **质量档**（`32K/4K, 8K+8K 首尾保留, P=2048, 16K 思考上限`）间自由切换，点击 **检查配置 → 启动服务** 即可使用聊天、监控及 `http://127.0.0.1:18200/v1` API。*(请保持黑色命令行窗口开启；反馈请提 GitHub Issues 或加群 `1040777853`)*

---

## English

**Upgraded to PolyStrata `v0.2.20-poly.13`: 2.06×–2.54× faster 256K prefill, +19.5%–21.6% faster 64K–256K steady decode (47.6%–59.2% lower 4-turn total wall time), native Qwen4 DMTP drafting, Auto-Vision, and Agent tool-turn working-set refresh** (universal across 6 GB+ VRAM GPUs; supports Qwen4-35B-A3B, Inkling 2 Mini, Qwen3.6 MoE, and Gemma 4).

Standalone Windows x64 prebuilt release for **both NVIDIA and AMD GPUs**. Extract and run with bundled console, chat, live monitor, and OpenAI-compatible API — no Python, Node.js, CUDA, or ROCm installation needed.

> [!IMPORTANT]
> Extract to a **short ASCII-only path** (e.g. `D:\KVMem`) and keep model paths ASCII-only. Model weights are not bundled.

### Download (Pick 1 Package for Your GPU)

| GPU | Package | Size | Driver Requirements |
| --- | --- | ---: | --- |
| **NVIDIA RTX 50 series** (Blackwell) | `kvmem-v0.20.poly2-windows-x64-nvidia-rtx50-polystrata.zip` | 509.7 MB | CUDA 13 driver (>= 580) |
| **NVIDIA GTX 10 / 16 · RTX 20 / 30 / 40 · P100 / P40 / V100** | `kvmem-v0.20.poly2-windows-x64-nvidia-gtx10-16-rtx20-30-40-p100-v100-polystrata.zip` | 793.7 MB | CUDA 12 driver (>= 525) |
| **AMD RX 9000 series** (9070 XT / 9070 / 9060 XT / R9700) | `kvmem-v0.20.poly2-windows-x64-amd-rx9000-polystrata.zip` | 560.7 MB | Latest Adrenalin driver |
| **AMD RX 7000 & Strix Halo** (7900–7600 / 8060S) | `kvmem-v0.20.poly2-windows-x64-amd-rx7000-polystrata.zip` | 254.0 MB | Latest Adrenalin driver |
| **AMD RX 6000 series** (6950–6600 / W6800 / V620) | `kvmem-v0.20.poly2-windows-x64-amd-rx6000-polystrata.zip` | 208.6 MB | Latest Adrenalin driver |

> [!NOTE]
> *The CUDA 12 bundle embeds `sm_60 / sm_61 / sm_70 / sm_75 / sm_80 / sm_86 / sm_89 + compute_89 PTX`. Pascal (P100 / GTX 10 / P40) and non-Tensor-Core GTX 16 support (PR #467) are compile-, `cuobjdump`-, and unit-test verified and marked **experimental** without physical 10/16-series hardware qualification (`sm_61` FP16 throughput is limited, so prefill is noticeably slower than RTX GPUs).*

SHA-256 checksums:

```text
8e4e90b3c78a5a90618d8ec974f771df5df5ea976e88b44c79657aff990a3869  kvmem-v0.20.poly2-windows-x64-nvidia-rtx50-polystrata.zip
50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22  kvmem-v0.20.poly2-windows-x64-nvidia-gtx10-16-rtx20-30-40-p100-v100-polystrata.zip
fff49acbc20d65787c3604bd3d82ef989ebd18a11fc973d890623bb0806c43b5  kvmem-v0.20.poly2-windows-x64-amd-rx9000-polystrata.zip
7e0b346898b5b9dc134c3916cf7adeb61223cbd5cdc07d6bc63e2fb498f103c4  kvmem-v0.20.poly2-windows-x64-amd-rx7000-polystrata.zip
9a26edf640156d2e2e4d14c6c4406c53856464db6a28da77b00a4bc78740ee51  kvmem-v0.20.poly2-windows-x64-amd-rx6000-polystrata.zip
```

### What's New (Since `v0.20.poly1`)

* **2.06×–2.54× Faster 256K Prefill & +19.5%–21.6% Steady Decode**: Rebased onto **PolyStrata `v0.2.20-poly.13`** with decode-time prefill scratch reclamation (`two_scratch_`), machine-adaptive WDDM VRAM borrowing (`auto`), default Speed `MTP=3` / `Prefill=1024` (Quality `2048`), and default `STRATA_POLY_MIRROR=0` (eliminating 10+ GiB Windows shared-memory locks and RAM pressure events).
* **Native Qwen4 DMTP Drafting (up to 7 drafts) & VRAM-Aware Auto-Adapt**: Full native KVMem + **DMTP** support (`window=8`, `nvfp4`/`q8`/`bf16`, `--draft-screen`, `--leviathan`). Auto-enables DMTP on **≥ 10 GB GPUs** when local DMTP weights are present while keeping **6–8 GB GPUs on `MTP=3`** (freely switchable in the console); also supports external homogeneous MTP GGUF overrides.
* **Agent Tool-Turn Refresh & Tuned Quality Preset**: Multi-tool Agent loops automatically refresh cold historical KV pages with client-agnostic user anchor protection; **Quality** preset upgraded to `32K/4K + 8K sink / 8K recent + CacheMin=2048 + 3 idle sessions` (still 6 GB+ ready).
* **Long-Thinking Budgets & Split Prefill / KVMem Monitor**: Default thinking caps set to **8K** (Speed) and **16K** (Quality) with zero-rollback wrap-up and `generated_history` preservation (eliminating next-turn re-prefills), plus rolling prefill cancel recovery; the Monitor UI now separates **pure prefill compute speed** from **KVMem management overhead** (restore, paging/eviction, checkpoint, recall/refresh) while keeping end-to-end effective prefill metrics.
* **Out-of-the-Box Auto-Vision**: Automatically enables vision when a compatible `mmproj` is found (**`GPU Overlay`** with 0 idle VRAM on 8 GB+ single NVIDIA GPUs; **`CPU`** on 6 GB or AMD HIP; manual toggles respected), plus periodic console update checks and Linux console support.

### Benchmarks (Qwen4-35B-A3B · 256K, RTX 5050 Laptop 8 GB · 35 W, `UD-Q4_K_M`)

*Exact `v0.20.poly1` replay on the same laptop and script: 5-turn incremental continuation (`32K → 64K → 128K → 192K → 256K`, `Q8_0 KV`, `16K/2K`, `STRATA_POLY_MIRROR=0`, `high` reasoning, 160 tok/turn) + Turn 6 256K 3-Needle exact recall (text-only, built-in MTP, no DMTP or vision). Replaying the `v0.20.poly1` release package reproduces `40.73 tok/s` 64K–256K steady decode (+0.5% vs. `40.53 tok/s` in the `v0.20.poly1` release video); all gains below are measured against this same-machine baseline:*

| Metric | `v0.20.poly1` Release (`P=512, MTP=2, 128 MiB`) | `v0.20.poly2` Same Params (`P=512, MTP=2, 128 MiB`) | `v0.20.poly2` Speed Default (`P=1024, MTP=3, auto`) | Gain (Same / Speed) |
| --- | ---: | ---: | ---: | ---: |
| **256K Continuation Prefill** | 374.5 tok/s | 772.7 tok/s | **950.8 tok/s** | **2.06× / 2.54×** |
| **64K–256K 4-Turn Steady Prefill** | 375.5 tok/s | 729.0 tok/s | **949.7 tok/s** | **1.94× / 2.53×** |
| **64K–256K 4-Turn Steady Decode** | 40.73 tok/s | 48.69 tok/s | **49.53 tok/s** | **+19.5% / +21.6%** |
| **32K Cold-Start Turn-1 Decode** | 25.92 tok/s | **45.37 tok/s** | 42.36 tok/s | **+75.0% / +63.4%** |
| **All-5-Turn Combined Decode** | 36.56 tok/s | **47.98 tok/s** | 47.91 tok/s | **+31.3% / +31.1%** |
| **64K–256K 4-Turn Total Wall Time** | 10m 21.9s | 5m 26.1s | **4m 13.4s** | **-47.6% / -59.2%** |
| **256K 3-Needle Exact Recall** | 3/3 (TTFT 3.67 s) | **3/3 (TTFT 2.82 s)** | **3/3 (TTFT 2.71 s)** | **100% PASS** |
| **Peak VRAM / Host RAM Pressure (`ramP`)** | 6.66 GiB / 116 | 7.11 GiB / **0** | **7.13 GiB / 0** | **Eliminated** |

<details>
<summary>Expand per-turn raw speeds (32K → 256K, Prefill / Decode in tok/s)</summary>

| Context | `v0.20.poly1` Release | `v0.20.poly2` Same Params | `v0.20.poly2` Speed Default |
| --- | ---: | ---: | ---: |
| 32K (Turn 1) | 373.6 / 25.92 | 786.4 / 45.37 | 926.4 / 42.36 |
| 64K | 375.0 / 36.36 | 667.2 / 48.27 | 916.9 / 48.12 |
| 128K | 376.4 / 43.21 | 682.3 / 49.59 | 957.3 / 49.41 |
| 192K | 375.7 / 41.54 | 775.3 / 48.73 | 958.3 / 50.89 |
| 256K | 374.5 / 42.57 | 772.7 / 48.18 | 950.8 / 49.77 |
| **64K–256K (4-Turn Steady)** | 375.5 / 40.73 | 729.0 / 48.69 | 949.7 / 49.53 |
| **32K–256K (All 5 Turns)** | 375.2 / 36.56 | 735.8 / 47.98 | 946.7 / 47.91 |

</details>

* **Built-in MTP vs. DMTP**: The benchmark above uses text-only requests with built-in MTP (no DMTP or vision). Because the Q8 DMTP draft model uses ~`458–530 MiB` of VRAM and reduces resident GPU experts by ~400, built-in `MTP=3` can match or outperform DMTP on short-output, high-reasoning long-context workloads on 8–16 GB GPUs (e.g. RTX 5050 8 GB and RTX 3080 Ti 16 GB). Auto-adaptation therefore keeps 6–8 GB GPUs on `MTP=3` and enables DMTP on ≥ 10 GB GPUs when local DMTP weights are present, with free switching in the console.
* **RTX 5050 Quality preset & clean-PATH package check**: Quality preset (`32K/4K, 8K+8K, P=2048, auto headroom, STRATA_POLY_MIRROR=0`) hits **1,120.9 tok/s prefill / 37.0 tok/s decode** on 52.3K eviction + needle recall (`shared=572 MiB`), with zero-rollback thinking hold, 1.1 s on-demand GPU Overlay vision, and full clean-PATH packaged zip smoke passing.
* **RTX 3080 Ti 16 GB (CUDA 12 clean-PATH package check)**: Extracted zip passes 5,182-entry internal `SHA256SUMS`, `cuobjdump` full-architecture audit, and strict clean-PATH E2E smoke (6/6 model-health features, 19K eviction + needle recall at **1,128.0 tok/s prefill / 28.5 tok/s decode**, and elastic GPU Overlay vision; peak `14.1 GiB / 16 GiB`, cleanly released on stop).

### Recommended Models & Companion Weights (`Qwen4-35B-A3B`)

| Type | Recommended Files & Notes | Hugging Face | ModelScope (China Mirror) |
| --- | --- | --- | --- |
| **Main · Unsloth** | General-purpose quantizations (`UD-Q3_K_XL` / `UD-Q4_K_M` / `UD-Q4_K_XL` / `Q8_0`, pick first shard `00001-of-...`) | [unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) | [ModelScope](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF) |
| **Main · GSQ-RCO** | High-retention low-bit quantizations (`IQ2_S` 12.5G / `Q2_K_XL` 13.5G / `IQ3_XXS` 14.5G / `IQ3_S` 15.5G main shard) | [ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) | [ModelScope](https://modelscope.cn/models/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF) |
| **Vision Projector (`mmproj`)** | Place beside the main GGUF to **auto-enable vision** (`0.84 GiB`, pick one: `mmproj-F16.gguf` or `mmproj-BF16.gguf`) | [Unsloth F16](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/blob/main/mmproj-F16.gguf) · [BF16](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/blob/main/mmproj-BF16.gguf) / [GSQ BF16](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/blob/main/mmproj-Qwen4-35B-A3B-BF16.gguf) | [Unsloth Files](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF/files) · [GSQ Files](https://modelscope.cn/models/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/files) |
| **DMTP Draft Weights** | Optional full folder (`config.json` + `model.safetensors`); auto-enabled on ≥ 10 GB GPUs when placed adjacent | [Piggy12/Qwen4-35B-A3B-dmtp](https://huggingface.co/Piggy12/Qwen4-35B-A3B-dmtp) | [ModelScope](https://modelscope.cn/models/piggyshen/Qwen4_35B_A3B_dmtp) |
| **External MTP Head** | Optional override for embedded MTP (e.g. `mtp-Qwen4-35B-A3B-Q8_0.gguf`) | [unsloth `MTP/`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/main/MTP) | [Unsloth Files `MTP/`](https://modelscope.cn/models/unsloth/Qwen4-35B-A3B-GGUF/files) |

> *Note: Qwen4's `00002-of-00002.gguf` is the n-gram embedding table, streamed on demand from **NVMe SSD without occupying VRAM**. For **GSQ-RCO**, also download `ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf` (20.3 GiB) and rename it to the matching `...-00002-of-00002.gguf` per the repo README; each Unsloth subfolder already ships both shards ready to use.*

#### Recommended Configurations by VRAM / RAM (`Qwen4-35B-A3B`)

| VRAM + Host RAM | Recommended Quantization | Host KV Pool (`HostMiB`) | Speculative Decoding & Vision |
| --- | --- | --- | --- |
| **6–8 GB VRAM + 16 GB RAM** | **GSQ-RCO `IQ2_S` / `Q2_K_XL` / `IQ3_XXS`** (`12.5–14.5 GiB` main shard) | Lower to `4–6 GiB` | Keep built-in **`MTP=3`** (skip DMTP); 8 GB NVIDIA auto `GPU Overlay`, 6 GB / AMD use `CPU` |
| **6–8 GB VRAM + 32 GB RAM** | Best quality: **Unsloth `UD-Q4_K_M`** (`22.0 GiB` main shard); higher decode speed: **GSQ-RCO `IQ3_S`** (`15.5 GiB`) | Keep default (`12 GiB`) | Keep built-in **`MTP=3`** (saves VRAM for GPU experts); 8 GB NVIDIA auto `GPU Overlay`, 6 GB / AMD use `CPU` |
| **12–16 GB VRAM + 32 GB RAM** | General pick: **Unsloth `UD-Q4_K_M` / `UD-Q4_K_XL`**; near-full-VRAM speed: **GSQ-RCO `IQ3_S`** (nearly all weights fit in 16 GB VRAM) | Keep default (`12 GiB`) | Place DMTP folder to auto-enable **DMTP (up to 7 drafts)** (freely switchable to `MTP=3` for short-output high-thinking workloads); NVIDIA auto `GPU Overlay` (or `GPU Resident` for heavy multimodal) |
| **16–24 GB+ VRAM + 64 GB+ RAM** | **Unsloth `UD-Q4_K_XL` / `UD-Q5_K_M` / `UD-Q6_K`** (24 GB VRAM keeps `UD-Q4` nearly 100% resident; `Q8_0` viable with 64 GB+ RAM) | Optionally raise to `24–32 GiB` with more retained sessions | **DMTP** + **`GPU Overlay` / `GPU Resident`** vision recommended |

> *Preset choice depends on workload rather than VRAM tier (both work on 6 GB+ GPUs): pick **Speed** for maximum throughput, or **Quality** for **Agent workflows (WorkBuddy / Qoder / DeepSeek Harness / OpenCode / Cline / Claude Code, etc.) and long-thinking tasks**.*

### Quick Start

1. **Launch**: Extract and double-click **`START-HERE-EN.bat`**, then press Enter to open the browser console.
2. **Pick Model & Preset**: Download any `Qwen4-35B-A3B` GGUF from Unsloth or GSQ-RCO above and select the first shard (`00001-of-...`). `Q8_0` KV, reasoning effort, adaptive WDDM headroom (`auto`), and `MTP=3` auto-adapt automatically; placing an `mmproj` file or the `Qwen4-35B-A3B-dmtp` folder beside the model auto-enables vision and (on ≥ 10 GB GPUs) DMTP with zero extra setup.
3. **Start**: Select your GPU, pick **Speed** (`16K/2K, P=1024, 8K thinking cap`) or **Quality** (`32K/4K, 8K+8K, P=2048, 16K thinking cap`), click **Check configuration → Start service**, and open **Chat**, **Monitor**, or `http://127.0.0.1:18200/v1`. *(Keep the terminal window open; report issues via GitHub Issues or QQ group `1040777853`.)*

