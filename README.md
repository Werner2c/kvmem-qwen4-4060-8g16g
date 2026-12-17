# 4060 8G+16G · Qwen4-35B-A3B · KVMem 0.20.poly2

## 稳定 80 tok/s 最快方案（非官方调优补丁 + 模板）

> **非官方项目 / Unofficial**：与 KVMem、PolyStrata 作者无隶属或背书关系。  
> 本仓库**不包含** KVMem 完整运行包（约 1.37 GB）、第三方二进制或模型权重；只包含**对 KVMem 的修改文件、补丁、三档启动模板，以及完整调优资料**。完整引擎请从 [KVMem 官方 Release](https://github.com/kvmem/kvmem/releases/tag/v0.20.poly2) 获取，再应用本仓库补丁。  
> 开源协议见 [License & Attribution](#license--attribution开源协议与归属)；KVMem 为 Apache-2.0，PolyStrata 为 MIT。

![KVMem 监控页：71–73K 上下文档 5 条请求，平均生成 63.2–94.3 tok/s，均值约 79.4](screenshots/ui-monitor-80toks-72k.png)

*本机追加监控实测（Host 6 GiB，71–73K 上下文档；2026-12-17 11:10–11:12）：5 条请求平均生成 **75.8 / 94.3 / 89.0 / 63.2 / 74.8 tok/s**（均值 **79.4**，约 80；区间 63.2–94.3），prefill 96–199 tok/s，KVMem 耗时 0.30–0.57s，输出 278–421 tokens；GPU 7.5/8.0 GiB、57°C、19.2W；系统内存 14.8/15.7 GiB、可用 0.95 GiB；RAM 历史缓存 3.8/6.0 GiB。**这说明 ~72K 上下文档也能维持约 80 tok/s 档**；252K 长文仍是 34.9–38.2 tok/s（见下表）。*

<details>
<summary>另一张：控制台模板替换 + 监控接入验证（短请求 29 输入 / 3 输出，仅验证界面/数据链路）</summary>

![KVMem 监控页：24,576/3,072 配置、RTX 4060 Laptop](screenshots/ui-monitor-final.png)

*短请求冒烟：29 输入 / 3 输出，平均生成 39.7 tok/s（仅验证模板、监控与数据链路，不作为性能依据）。*

</details>

---

## ⚠️ “稳定 80 tok/s 最快方案”的实测口径（先看，避免误解）

**80 tok/s 的实测依据有两组**：① 本机 `daily-speed` 代码/中短上下文探针 **80.8 tok/s**（3 次中位）；② 上方 **71–73K 上下文档 5 条请求：63.2–94.3 tok/s，均值 79.4（约 80）**。它不是所有场景、所有上下文长度、所有 16GB 机器的保证。完整口径：

| 场景 | `daily-speed`（最快档） | `agent-balanced`（推荐默认） | `longdoc-quality`（长文档） |
|---|---:|---:|---:|
| 短对话（55 prompt tokens）decode | **64.9 tok/s** | 57.6 tok/s | 66.7 tok/s |
| 代码（3,033 prompt tokens）decode | **80.8 tok/s** | 77.5 tok/s | 71.1 tok/s |
| 长文（7,287 prompt tokens）decode | 57.7 tok/s | 52.1 tok/s | 42.8 tok/s |
| 25.6K 长系统提示 Agent（3 事实） | 3/3，首轮 TTFT 76.0s | **3/3，首轮 TTFT 31.2s；续轮 0.31–0.38s** | 3/3，首轮 TTFT 54.9s |
| 138K 三针召回 | 3/3（TTFT 146.3s） | 未单独测（252K 已测） | 3/3（TTFT 174.4s） |
| 252K（252,203 tokens）三针召回 | **2/3（漏中间针，不推荐）** | **3/3**（TTFT 241.5s，prefill 1047，decode 34.9） | **3/3**（TTFT 210.6s，prefill 1202，decode 38.2） |

- **80 tok/s 档** = 代码探针 80.8（daily）/ 77.5（balanced），以及 71–73K 上下文档 5 条请求均值 79.4（区间 63.2–94.3）；短对话 57.6–64.9、7.3K 长文 42.8–57.7、252K 长文 34.9–38.2。**256K 长文不是 80 tok/s。**
- **“稳定”** = 每探针 2 次预热 + 3 次测量取中位；多轮重启复测；追加 71–73K 上下文 5 条连续请求 63.2–94.3 tok/s（均值 79.4）；25.6K 事实 3/3；252K 三针 3/3（Balanced/Quality）；不是 24×7 压力测试，也不保证所有机器/后台环境。
- **“最快”** = 在本机 17 组配置/参数 A/B、30+ 次启动/基准运行中综合最快、最稳；不与其他显卡、模型量化或未测试方案比较。
- **“4060 8+16G”** = 实测机：RTX 4060 Laptop 8GB（8188 MiB）+ i7-12850HX + 16GB DDR5 **单通道** + NVMe；模型为 **Qwen4-35B-A3B GSQ-RCO IQ3_XXS abliterated**（两片 GGUF + mmproj-BF16，主分片 14.5 GiB，00002 为 10.73 GiB IQ4_NL PLE/Engram 表）。**不是** `UD-Q4_K_M`。
- **“稳定”的硬件前提**：252K 时系统已用内存 15.8–16.1 GiB / 16.1 GiB；跑 252K 前关闭浏览器等重后台。单通道 16GB 是硬约束；32GB/双通道或 16GB 显存机器的结论会变。

> 结论：日常/代码/中短上下文追求最快 → `daily-speed`（80.8 tok/s 档）；DSH/Agent/多轮/252K 综合默认 → **`agent-balanced`**；接近 256K 长文档 → `longdoc-quality`。标题“稳定 80 tok/s”对应代码探针 80.8 与 71–73K 上下文档均值 79.4；252K 长文为 34.9–38.2 tok/s。三档均已内置到 KVMem 控制台「启动模板 → 内置模板」。

---

## 本机实测环境

| 项目 | 值 |
|---|---|
| GPU | NVIDIA GeForce RTX 4060 Laptop GPU，8188 MiB（8.0 GiB），140W cap，PCIe 4.0 x8，驱动 616.64 / CUDA 13.4（CUDA 12 包分支，sm_89） |
| CPU / RAM | Intel Core i7-12850HX 16C/24T；16GB DDR5 单通道（OS 可见 16.1 GiB）；引擎 `--threads 16` |
| 磁盘 | YMTC PC41Q 512GB NVMe（D:） |
| 引擎 | **KVMem v0.20.poly2** / **PolyStrata v0.2.20-poly.13**；外置包 SHA-256 `50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22`；解压到 `D:\KVMem` |
| 模型 | `D:\AI\qwen_model\Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00001-of-00002.gguf` + `-00002-of-00002.gguf`（`per_layer_token_embd`，IQ4_NL，20.48B 参数 / 10.73 GiB）+ `mmproj-BF16.gguf` |
| 端口 | 控制台 `18199`；推理 `18200`；OpenAI API `http://127.0.0.1:18200/v1/chat/completions` |
| 测量 | greedy；短/代码/长文每探针 2 预热 + 3 次取中位；2 次独立重启复核；同配置 greedy 输出也不逐位一致（自适应专家放置/MTP），故不拿输出 SHA 当验收门 |

---

## 最终三档配置

三档共同固定项：`Context 262144`、`MaxTokens 8192`、`KvType q8_0`、`BlockTokens 32`、`VramReserveMiB 256`、`Concurrency 1`、`SpeculativeMode mtp`、`DraftTokens 3`、`DraftPolicy adaptive`、`ThinkingMode off`、`PreserveThinking true`、`QueryScorer page-softmax`、`ScoreAggregation mean`、`GraphAlpha 0.2`、`Lrfu false`、`QueryMaxTokens 512`、`QueryReplayMaxTokens 2048`、`Vision true`、`VisionResidency cpu`、`VisionTokens 1024`。

`WorkerArgs`（三档一致）：

```json
["--elastic-experts-headroom","--elastic-headroom-mib","128","--elastic-physical-reserve-mib","512","--expert-swaps","128","--threads","16","--ple-direct"]
```

| 档位 | 文件 | Budget / Reserve | HostMiB | RetainedSessions（总/空闲） | CacheMin | Prefill | 定位 |
|---|---|---:|---:|---|---:|---:|---|
| **日常均衡（推荐默认）** | `agent-balanced.json` | 24576 / 3072 | 6144 | 3（2 空闲） | 2048 | 1024 | DSH/Agent、长系统提示、多轮、综合；25.6K Agent 最快且 252K 3/3 |
| **日常极速** | `daily-speed.json` | 16384 / 2048 | 6144 | 1（0 空闲） | 0 | 1024 | 短/中提示词最大吞吐；code 80.8 tok/s；138K 3/3；**252K 不推荐** |
| **长文档 256K** | `longdoc-quality.json` | 32768 / 4096 | 6144 | 3（2 空闲） | 2048 | 2048 | 203–252K 长文档；252K 3/3 且 TTFT 最快（210.6s）；短/代码较慢 |

- **首尾保留带统一用 auto（生效 1024/1024）**。实测显式 4K/4K、8K/8K 并不提高 252K 召回（仍 3/3），但把 TTFT 从 241.5s/210.6s 拖到 351.7s/272.8s；这是本机 16GB 内存下与官方 Quality 预设（8K/8K）不同的关键取舍。
- **MTP3 保留**：关掉 MTP 后代码 decode 80.8→64.5、长文 57.7→52.3。未装 DMTP（8GB 不在官方 ≥10GB 自动启用档）。
- **视觉固定 CPU**：8GB 上 GPU Overlay 会把专家槽 3450→1832、图片后文本 decode 42.8→35.0；CPU 视觉图片请求 7.2s、槽位不变。模板显式覆盖自动 Overlay。
- **`--ple-direct`**：把 10.73GiB PLE 表改为 NVMe 行直读；实测小幅正收益（H6144：短 64.9 vs 61.7、代码 80.8 vs 78.4、长 57.7 vs 56.9），保留。
- **`HostMiB 6144`**：官方 6/8G+16G 建议 4–6G；4G 也稳，但 6G 为 252K 留容量（252K 已实测通过）。
- **代码/短/长文基准的 Temperature 0、max_tokens 200；Agent/针/视觉按各自探针。完整数据与置信边界见 [tuning-kit/REPORT.md](tuning-kit/REPORT.md)。**

---

## 快速开始（本机/同硬件）

> 仓库内脚本按本机路径编写：`D:\KVMem`、`D:\kvmem-tuning`、模型 `D:\AI\qwen_model`、GPU UUID `GPU-7f85d5cb-8739-d436-970c-3739855bad00`。换机器请改 `kvmem-patch/launch-templates/*.json` 的 `Model`/`Mmproj`/`Gpu` 以及脚本中的路径。

### 1. 准备官方引擎与模型

1. 从 [KVMem v0.20.poly2 Release](https://github.com/kvmem/kvmem/releases/tag/v0.20.poly2) 下载 Windows x64 NVIDIA 包（文件名 `kvmem-v0.20.poly2-windows-x64-nvidia-gtx10-16-rtx20-30-40-p100-v100-polystrata.zip`，832,295,311 B；SHA-256 见上）。
2. 校验后解压到 **ASCII 短路径** `D:\KVMem`（完整包约 1.37 GB，5,183 文件；不要用 bsdtar，长路径会失败，WinRAR/7-Zip 可）。
3. 模型放入 `D:\AI\qwen_model\`（模型不随仓库分发；须自备同一模型/量化，或改模板路径）。`mmproj-BF16.gguf` 用于视觉。

### 2. 应用本仓库的 KVMem 修改（补丁）

```powershell
git clone https://github.com/Werner2c/kvmem-qwen4-4060-8g16g.git
cd kvmem-qwen4-4060-8g16g

# 应用：备份当前文件 → 覆盖 2 个文件（ui/monitor + ui/dist/monitor 各一份 launcher.js）→ 复制模板到 D:\KVMem\launch-templates
powershell -NoProfile -ExecutionPolicy Bypass -File .\kvmem-patch\apply-kvmem-patch.ps1 -InstallDir D:\KVMem

# 回滚到官方 v0.20.poly2 原文件
powershell -NoProfile -ExecutionPolicy Bypass -File .\kvmem-patch\apply-kvmem-patch.ps1 -InstallDir D:\KVMem -Revert
```

补丁只改 3 处文件：`ui/monitor/launcher.js`、`ui/dist/monitor/launcher.js`（相同内容）、`scripts/launcher/config.py`；不改 KVMem 核心、PolyStrata 二进制、后端或模型。差异见 [kvmem-patch/diffs](kvmem-patch/diffs)。

### 3. 启动

**方式 A（推荐，控制台托管 + 监控有数据）**：双击 `D:\KVMem\START-HERE-CN.bat` 打开 <http://127.0.0.1:18199/monitor/#config>（若已开请 **Ctrl+F5**）→ 右侧「启动模板 → 内置模板」应显示三个本机模板 → 选 **PolyStrata · 日常均衡（推荐）** →「启动服务」。运行中配置会锁定；切换档位先「停止服务」。

**方式 B（批处理，仍走控制台 API，监控有数据）**：把 `tuning-kit/` 复制到 `D:\kvmem-tuning\`，双击 `start-best.bat` / `start-daily.bat` / `start-longdoc.bat`；`monitor.bat` 打开监控，`stop.bat` 停止，`status.bat` 查看。脚本会先停旧服务、必要时拉起 18199 控制台，再通过 `/api/launcher/start` 启动。

**方式 C（纯 UI 手动）**：如果不应用补丁，直接下官方包后手动在界面选模型、填参数：按上表填入 Budget/Reserve/HostMiB/Prefill/RetainedSessions/CacheMin、关闭思考、选 CPU 视觉、Speculative MTP 3、原生参数加入 `WorkerArgs`。不应用 `config.py` 补丁时请去掉 `--ple-direct`（控制台会拒绝未知原生参数；损失约 1–3%）。

启动后**先发 1–2 条短请求预热**（冷启动首轮可慢 3–5 倍），再开始正式任务/长上下文。

- 监控：<http://127.0.0.1:18199/monitor/#monitor>
- 聊天：<http://127.0.0.1:18199/chat/>
- API：`http://127.0.0.1:18200/v1/chat/completions`（模型名 `kvmem-polystrata-qwen4`）

> **为什么之前监控读不到数据**：KVMem 控制台只管理**由它自己启动的服务**。早期脚本直接调 `start-backend.ps1` 在 18200 起进程，控制台状态是「未启动」，监控无数据。本次把 `start-*.bat` 改为通过控制台 API（`console_ctl.py` / `console_launch.ps1`）启动；面板或批处理启动都能让监控读到 GPU/显存/KV/请求/token 统计。若用 `engine_ctl.ps1` 绕开控制台手启，监控不跟踪，属预期行为。

---

## 对 KVMem 的改动（相对官方 v0.20.poly2）

| 文件 | 改动 | 原因 |
|---|---|---|
| `ui/monitor/launcher.js`（及 `ui/dist/monitor/launcher.js`） | 新增 `tunedPolystrataPreset`；把原「PolyStrata · 极速档」改为 **日常均衡（推荐）**；原「质量档」改为 **长文档 256K**；原「Inkling 2 Mini · 16GB 加速版」改为 **日常极速** | 让控制台内置模板直接对应本机实测最优三档；避免旧模板的 `MTP none`、思考开启、`Vision false`、`HostMiB 12288` 等与本机 16GB 冲突的默认 |
| `scripts/launcher/config.py` | `NATIVE_SWITCHES['polystrata']` 加入 `--ple-direct` | 控制台原生参数白名单原本不含该开关；否则预览/启动报 `Unsupported or incomplete native option: --ple-direct` |
| `tuning-kit/`（新增） | 三档 JSON、启动脚本、监控/控制台驱动、探针、全部原始数据/日志/报告、界面/监控截图 | 可复现、可审计、可回滚 |

- 修改文件头已加日期/说明注释；`NOTICE`、`MODIFICATIONS.md`、`kvmem-patch/diffs/` 记录改动；保留 KVMem 上游 `LICENSE`（Apache-2.0）与 PolyStrata `licenses/PolyStrata-LICENSE.txt`（MIT）。
- **未修改**：KVMem 核心 C++/PolyStrata 二进制、`strata-poly.exe`、`strata-vision.exe`、模型权重；**未重新分发**完整运行包。
- 如果以后覆盖升级 KVMem：重跑 `apply-kvmem-patch.ps1`（配置/模板会被新包覆盖）；或手动按 `kvmem-patch/diffs` 重做。

---

## 仓库结构

```
.
├─ README.md                      本文件（方案、实测、快速开始、协议）
├─ LICENSE                        Apache-2.0（KVMem 上游许可证；本仓库同样 Apache-2.0）
├─ NOTICE                         Apache-2.0 归属/修改声明
├─ MODIFICATIONS.md               对 KVMem 的修改清单与日期（Apache-2.0 §4(b)）
├─ THIRD-PARTY-NOTICES.md         KVMem / PolyStrata / 其他后端与模型许可说明
├─ kvmem-patch/
│  ├─ README.md                   补丁说明、手动/回滚步骤
│  ├─ apply-kvmem-patch.ps1       一键应用到 KVMem（含备份/回滚）
│  ├─ files/                      修改后的完整文件（ui/monitor、ui/dist/monitor、scripts/launcher）
│  ├─ diffs/                      相对官方原文件的 unified diff
│  ├─ upstream-orig/              官方 v0.20.poly2 的 launcher.js / config.py（回滚用）
│  ├─ launch-templates/           三档 JSON + 完整模板
│  └─ engine-info/                VERSION、BUILD-INFO.json（上游包元数据）
├─ tuning-kit/                    完整调优资料（报告、实验流水、结果 JSON、日志、探针、脚本、截图）
│  ├─ REPORT.md                   完整调优报告（方法、30+ 实验表、决策、限制、NInfer/Kit 对照）
│  ├─ README-使用说明.md          本机使用说明
│  ├─ experiment-log.md           按 tag 的实验流水与污染/异常记录
│  ├─ templates/ configs/ results/ logs/ probes/ reference/ screenshots/
│  ├─ start-*.bat / stop.bat / status.bat / monitor.bat / console_*.py / console_launch.ps1
│  └─ bench.py / agent_bench.py / agent_needle.py / needle.py / vision_probe.py / ...
├─ screenshots/                   界面与监控证据（ui-monitor-80toks-72k.png、ui-config.png、ui-monitor-final.png 等）
└─ licenses/                      PolyStrata MIT 许可证、KVMem 上游 README
```

三档模板与完整模板：`kvmem-patch/launch-templates/`（也复制在 `tuning-kit/templates/`）。

- `agent-balanced.json` — 推荐默认
- `daily-speed.json` — 日常极速（80 tok/s 档）
- `longdoc-quality.json` — 长文档 252K/256K
- `kvmem-qwen4-4060-8g16g.template.json` — 含硬件、模型、三档、实测摘要、拒绝项、验收、限制的总模板

---

## 关键发现与反直觉结论

1. **显式首尾保留带不是召回保险**：4K/4K、8K/8K 在 252K 仍 3/3，但 TTFT 比 auto 1K/1K 慢 30–46%；统一 auto。
2. **MTP3 必留**：关闭后代码 decode 80.8→64.5、长文 57.7→52.3。
3. **8GB 上 CPU 视觉优于自动 GPU Overlay**：Overlay 使专家槽 3450→1832、图片后文本 decode 42.8→35.0；CPU 视觉 7.2s、槽位不变。
4. **HostMiB 1.5G 无稳定收益**且最低空闲 174MB；4–6G 均可，6G 选为 252K 上限。`--ple-direct` 小幅正收益、无副作用。
5. **Prefill 512 拖慢长文 prefill 12%**；Speed 上 Prefill 2048 使代码/长文 decode 降 12–15%；Quality 保留 2048 换 252K prefill 1201.9。`BlockTokens=64` 有小幅收益但未在 252K/Agent 全链路复验，默认仍 32。
6. **`--defer-rank 0` 短对话严重退化**（38.7 tok/s）且带近似；`--draft-head-q4`、`--elastic-headroom-mib auto` 无净收益；均未进模板。`q4_0/nvfp4` KV 前端对 Qwen4 不开放；q8_0 非逐位无损，但本机事实/针测试通过。
7. **贪心输出不逐位可复现**（同配置也不同）；验收用事实/三针/边界/性能中位数，不用输出 SHA。
8. **daily-speed 不能跑 256K**：252K 漏中间针（2/3）；要 256K 用 `longdoc-quality` 或 `agent-balanced`（3/3）。
9. **长文全程一致性未测**：3 针/事实通过 ≠ 256K 全文翻译/引用一致；评论中“单点检索≠长文全程可靠”的担忧本轮未做全程评测。
10. **未测试**：DMTP（8GB 不适用）、q4/nvfp4 KV、512K/1M、并发>1、长思考质量、10+ 轮工具、真正 262,144 满窗（实测最大 252,203 tokens）、更多模型/硬件。

完整证据与限制见 [tuning-kit/REPORT.md](tuning-kit/REPORT.md) §7。

---

## License & Attribution（开源协议与归属）

本仓库**遵循 KVMem 本身的开源协议**，并保留第三方许可与归属：

| 组件 | 许可 | 说明 |
|---|---|---|
| **KVMem**（代码与文档） | **Apache License 2.0** | 上游：<https://github.com/kvmem/kvmem>（Release `v0.20.poly2`）。`LICENSE` 为上游 Apache-2.0 全文；本仓库对 KVMem 的修改文件、调优模板、脚本与文档同样按 Apache-2.0 提供；`NOTICE`、`MODIFICATIONS.md` 记录修改；未使用官方商标暗示背书。 |
| **PolyStrata** | **MIT** | 版权：Copyright (c) 2026 Niko1221 and the Strata contributors；Copyright (c) 2026 VecSzn and the PolyStrata contributors。见 `licenses/PolyStrata-LICENSE.txt`。本仓库不分发/不修改 PolyStrata 二进制，仅通过 KVMem 官方包调用。 |
| **KVMem 的其他后端 / cuBLAS / 模型权重** | 各自许可 | 上游 `backends/versions.json` 与各模型/量化发布页为准；本仓库**不包含**任何二进制、cuBLAS 或模型权重。 |
| **本仓库原创的模板、脚本、报告** | Apache-2.0 | 与 KVMem 兼容；可自由使用、修改、再分发，保留版权与许可声明即可。 |

- **非官方声明**：本仓库是社区调优补丁/配置，不是 KVMem 或 PolyStrata 官方发布；问题请先对照上游文档，涉及本仓库补丁的可在本仓库开 Issue。
- **修改文件标识**：`ui/monitor/launcher.js` 与 `scripts/launcher/config.py` 头部含修改日期/说明；完整差异在 `kvmem-patch/diffs/`；对应 Apache-2.0 §4(b)。
- **不包含上游完整包**：官方 1.37GB 运行包含第三方二进制，不适合也不必要放入 Git 仓库；请从官方 Release 下载并用 SHA-256 校验后应用补丁。
- **模型**：`Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated` 及其 `mmproj-BF16.gguf` 不随仓库分发；请遵循 Qwen4 / GSQ-RCO 量化作者与 abliterated 衍生版的模型卡/许可。本仓库不声称拥有模型权利。

---

## 复现与数据

```powershell
# 示例：通过控制台启动（需先应用补丁并准备 D:\kvmem-tuning）
powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\console_launch.ps1 -Template D:\kvmem-tuning\templates\agent-balanced.json -Tag myrun

# 短/代码/长文基准（2 预热 + 3 次）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\bench.py --tag myrun --runs 3 --warmups 2 --max-tokens 200 --config D:\kvmem-tuning\templates\agent-balanced.json

# 25.6K Agent（3 事实）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\agent_needle.py --tag myrun-agent --chars 40000 --warmups 1 --config D:\kvmem-tuning\templates\agent-balanced.json

# 252K 三针
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\needle.py --tag myrun-252k --chars 400000 --max-tokens 96 --config D:\kvmem-tuning\templates\agent-balanced.json
```

原始数据：`tuning-kit/results/*.json`（含每次运行的 TTFT、decode/prefill、显存、RAM、draft 接受率、文本片段）；汇总：`tuning-kit/results/summary.csv`；实验流水：`tuning-kit/experiment-log.md`。  
完整调优方法、17 组配置/参数 A/B、为什么否决其他方案，见 [tuning-kit/REPORT.md](tuning-kit/REPORT.md)。调优依据还包括 KVMem 官方 v0.20.poly2 发布说明、B 站 [BV1ccCwzYEP1](https://www.bilibili.com/video/BV1ccCwzYEP1) 及置顶评论（0.20.poly2、IQ3_XXS、4–6G、MTP3、8G+ Overlay 等）；逐字笔记在 `tuning-kit/video-notes.md`。

---

## English summary

**Unofficial tuning patch + templates for Qwen4-35B-A3B on KVMem v0.20.poly2 / PolyStrata v0.2.20-poly.13, measured on an RTX 4060 Laptop 8GB + 16GB RAM (single-channel) machine.**

- Headline “stable 80 tok/s” is backed by two measurements: **80.8 tok/s decode** in the code/mid-short-context probe with `daily-speed` (3-run median), and **63.2–94.3 tok/s (mean 79.4)** across five 71–73K-context requests in the monitor (screenshot above, Host 6 GiB profile). Short chat 64.9, 7.3K long text 57.7, Agent 25.6K 3/3 with 31.2s TTFT (`agent-balanced`), 252K 3/3 with 34.9–38.2 tok/s (`agent-balanced`/`longdoc-quality`). **Not an all-scenario guarantee; 256K long-context decode is not 80 tok/s.**
- Three tuned profiles replace the built-in PolyStrata recipes: `agent-balanced` (default), `daily-speed` (fastest), `longdoc-quality` (252K). MTP3 kept; auto 1K/1K keep bands beat explicit 4K/8K; CPU vision beats GPU overlay on 8GB; `--ple-direct` enabled.
- The repo contains the **modified KVMem files (patch)**, templates, and full tuning evidence. It does **not** redistribute the 1.37GB engine package, third-party binaries, or model weights; download official KVMem v0.20.poly2 and apply `kvmem-patch/apply-kvmem-patch.ps1`.
- License: **Apache-2.0** (following KVMem upstream; our templates/scripts/docs also Apache-2.0); **PolyStrata MIT** notice retained; third-party backends and model weights follow their own licenses. Not affiliated with or endorsed by the KVMem or PolyStrata projects.

---

## 参考

- KVMem 上游：<https://github.com/kvmem/kvmem> · Release v0.20.poly2：<https://github.com/kvmem/kvmem/releases/tag/v0.20.poly2>
- PolyStrata：<https://github.com/simplexai-labs/PolyStrata>
- 调优依据视频：<https://www.bilibili.com/video/BV1ccCwzYEP1> 及置顶评论
- 本仓库：<https://github.com/Werner2c/kvmem-qwen4-4060-8g16g>
