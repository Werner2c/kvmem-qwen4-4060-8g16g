# KVMem × Qwen4-35B-A3B 本机调优：使用说明

> 机器：RTX 4060 Laptop 8GB + i7-12850HX + 16GB 内存 + NVMe  
> 引擎：KVMem v0.20.poly2（PolyStrata），装在 `D:\KVMem`，推理端口 `18200`，控制台端口 `18199`  
> 模型：`D:\AI\qwen_model`（GSQ-RCO IQ3_XXS 两片 + mmproj-BF16）  
> 完整依据、数据与限制：见 [REPORT.md](REPORT.md)；视频/简介/置顶评论整理：[video-notes.md](video-notes.md)

## 现在就能用

**三档模板已替换进 KVMem 控制台的「启动模板 → 内置模板」**，并且当前已用 **agent-balanced（推荐）** 启动，由控制台托管：

- 配置 / 监控：<http://127.0.0.1:18199/monitor/#config>
- 监控（实时数据）：<http://127.0.0.1:18199/monitor/#monitor>
- 聊天：<http://127.0.0.1:18199/chat/>
- OpenAI 兼容 API：`http://127.0.0.1:18200/v1/chat/completions`
- 健康检查：`http://127.0.0.1:18200/health`

控制台页面若还显示旧的三个模板（极速档/质量档/Inkling），请按 **Ctrl+F5** 强制刷新。运行时配置会被锁定（「当前启动参数」）；要切换模板或改参数，先点「停止服务」，再点模板，再「启动服务」。**不要用旧的 `engine_ctl` 手启后再看控制台监控**——那会绕过控制台，监控仍显示未启动。

第一次使用前先发 1–2 条短请求预热（例如“你好”），再开始长任务；冷启动首轮可能慢 3–5 倍。

## 控制台内置的三档模板

| 场景 | 控制台模板 | 批处理 | 关键参数 | 实测（3 次中位） |
|---|---|---|---|---|
| **DSH/Agent、长系统提示、多轮工具、综合默认** | **PolyStrata · 日常均衡（推荐）** | `start-best.bat` / `start-agent.bat` | 24K+3K，auto 1K/1K，CacheMin 2048，3 会话（2 空闲），P=1024，MTP3，CPU 视觉 | 25.6K 提示词 3/3、首轮 TTFT 31.2s、续轮 0.31–0.38s；252K 3/3（TTFT 241.5s，prefill 1047）；7.3K decode 52.1 |
| 日常聊天/短问答/代码，追求最大吞吐 | **PolyStrata · 日常极速** | `start-daily.bat` | 16K+2K，auto 1K/1K，1 会话，P=1024，MTP3，CPU 视觉 | 短/代码/长文 decode 64.9/80.8/57.7，prefill 149/904/1359；138K 3/3；**252K 仅 2/3** |
| 长文档、接近 256K 上下文 | **PolyStrata · 长文档 256K** | `start-longdoc.bat` | 32K+4K，auto 1K/1K，CacheMin 2048，3 会话，P=2048，MTP3，CPU 视觉 | 252K 3/3，TTFT 210.6s，prefill 1201.9，decode 38.2；7.3K decode 42.8（较慢） |

- **界面启动**：控制台 →「启动配置」→ 右侧选模板 →「启动服务」。启动后右侧显示「服务已就绪」，监控页出现 GPU/显存/CPU/请求/token 速度。
- **批处理启动**：双击对应 `start-*.bat`。脚本现在会**通过控制台 API 启动**（必要时先拉起 18199 控制台），所以监控同样有数据；成功后提示监控/聊天地址。
- **停止**：`stop.bat` 或界面「停止服务」。**状态**：`status.bat`。**打开监控**：`monitor.bat`。
- 当前全部测试为 **ThinkingMode=off**、`MaxTokens=8192`；要开思考请自行单独测延迟与内存。
- 模板文件在 [templates/](templates/)：`agent-balanced.json`、`daily-speed.json`、`longdoc-quality.json`；总模板 `kvmem-qwen4-4060-8g16g.template.json` 含完整参数/实测/拒绝项。

## 为什么之前监控读不到数据

KVMem 控制台（18199）只管理**由它自己启动的服务**。之前 `start-*.bat` 直接调 `start-backend.ps1` 启动 18200，控制台不知道这个进程，所以「当前运行服务」显示未启动、监控无数据。  
现在调优脚本改为通过控制台 API（`console_ctl.py`）启动：控制台记录进程/配置，监控即可读到数据；也可以直接在界面点模板 +「启动服务」。两种方式最终都是同一个托管服务。

## 本次对 KVMem 原包做的改动（可回滚）

| 文件 | 改动 | 备份 |
|---|---|---|
| `D:\KVMem\ui\monitor\launcher.js` 和 `ui\dist\monitor\launcher.js` | 用本机调优的三个模板替换了原「PolyStrata · 极速档 / 质量档 / Inkling 2 Mini · 16GB 加速版」内置模板 | `D:\kvmem-tuning\backup\kvmem-orig\launcher.js` |
| `D:\KVMem\scripts\launcher\config.py` | `NATIVE_SWITCHES['polystrata']` 加入 `--ple-direct`；否则控制台校验报 `Unsupported or incomplete native option: --ple-direct` | `D:\kvmem-tuning\backup\kvmem-orig\config.py` 及 `config.py.bak-20261217-kvmem-tuning` |
| `D:\KVMem\launch-templates\` | 三档 JSON + 完整总模板 + 说明（供脚本/手工复查，控制台内置模板不读这里） | — |

- 模板不含 `CpuVisionIdleSeconds`（控制台不识别该字段；`start-backend` 缺省即 300s，行为不变）。
- **「我的模板」不会自动改**：它是浏览器 localStorage 里的个人模板，旧模板仍在；需要时在界面里删除。内置模板已替换。
- 若以后升级/覆盖 KVMem：`launcher.js` 的模板替换和 `config.py` 的 `--ple-direct` 白名单需要重做；或者从模板 `WorkerArgs` 去掉 `--ple-direct`（实测只损失约 1–3%，功能不受影响）。
- 回滚：把 `backup\kvmem-orig\launcher.js` 复制回 `D:\KVMem\ui\monitor\launcher.js` 和 `ui\dist\monitor\launcher.js`，`config.py` 复制回 `D:\KVMem\scripts\launcher\config.py`，刷新控制台（必要时重启控制台）。

## 几个重要提醒（都是本机实测）

1. **不要用 daily-speed 跑 256K**：252,203 tokens 三针测试漏了中间那针（2/3）；要用 `longdoc-quality` 或 `agent-balanced`（两者均 3/3）。
2. **跑 252K 前关掉浏览器/重后台**：252K 时系统已用内存约 15.8–16.1 GiB（总 16.1 GiB）；RAM 很紧。252K 是接近 256K 的实测（不是完整 262,144）。
3. **不要套用官方 Quality 的 8K/8K 保留带**：本机实测显式 8K/8K/4K/4K 没有提高召回，反而把 252K TTFT 拉长 30–46%；模板统一用 auto（生效 1024/1024）。
4. **视觉固定 CPU**：8GB 上 GPU Overlay 会把专家槽 3450→1832、图片后文本 decode 42.8→35.0；CPU 视觉图片 7.2s、槽位不变。模板已显式覆盖自动 Overlay。
5. **MTP3 保留**：关掉后代码 decode 从 80.8 降到 64.5、长文 57.7→52.3。
6. **不要用输出 SHA 判断一致性**：同配置 greedy 也不逐位一致（自适应专家放置/MTP）；用事实/针召回/边界/性能验收。
7. **不要跑 Q4_K_M + 16GB**：本机模型是 GSQ-RCO IQ3_XXS（15.5G 主分片 + 11.5G PLE 表），正好在官方 6/8G+16G 推荐内；完整 Q4 需要 32G 内存档。
8. **当前模型/引擎路径**：`D:\AI\qwen_model`、`D:\KVMem`；模板/脚本在 `D:\kvmem-tuning`。不要移动 `D:\KVMem` 或模型目录，否则要同步改模板。
9. **DMTP 不装**：8GB 不在官方 ≥10GB 自动启用档；保持内置 MTP3。
10. **有损/近似开关默认全关**（`--defer-rank`、`route-top`、`tail-skip`、`cache-bias` 等）；`q8_0` KV 也不是逐位无损，但本机事实/针测试通过。

## 复测

```powershell
# 通过控制台启动（推荐；监控有数据）
powershell -NoProfile -ExecutionPolicy Bypass -File D:\kvmem-tuning\console_launch.ps1 -Template D:\kvmem-tuning\templates\agent-balanced.json -Tag myrun
# 或双击 start-*.bat；停止：stop.bat / console_ctl.py stop

# 短/代码/长文基准（2 预热 + 3 次，greedy）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\bench.py --tag myrun --runs 3 --warmups 2 --max-tokens 200 --config D:\kvmem-tuning\templates\agent-balanced.json

# Agent 长系统 25.6K（3 事实）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\agent_needle.py --tag myrun-agent --chars 40000 --warmups 1 --config D:\kvmem-tuning\templates\agent-balanced.json

# 252K 三针
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\needle.py --tag myrun-252k --chars 400000 --max-tokens 96 --config D:\kvmem-tuning\templates\agent-balanced.json

# 视觉（需引擎运行；CPU/Overlay 由模板决定）
& D:\KVMem\runtime\python\python.exe -u D:\kvmem-tuning\vision_probe.py --tag myrun-vision --warmups 1
```

> 必须用引擎自带 Python：`D:\KVMem\runtime\python\python.exe`（系统 PATH 的 `python` 是 WindowsApps 存根）。  
> 如需完全绕过控制台手工复现，仍可用 `engine_ctl.ps1 start`（`run_engine.ps1` 直启）；但此时控制台监控不会跟踪该进程，属预期行为。

## 文件

- [REPORT.md](REPORT.md)：完整调优报告（依据、方法、全部实验表、决策、限制、复现、NInfer/Kit 对照，以及本次 UI/监控集成记录）。
- [experiment-log.md](experiment-log.md)：按 tag 的实验流水与异常/污染记录。
- [templates/](templates/)：三档 + 总模板。
- `configs/`、`results/`、`logs/`、`probes/`：所有配置、原始数据、日志、探针；`logs\ui-config.png`（模板替换+服务就绪）、`logs\ui-monitor-final.png`（监控有请求数据）、`logs\ui-monitor-e2e.png` 为本次界面/监控验证截图。
- `bench.py`、`agent_bench.py`、`agent_needle.py`、`needle.py`、`vision_probe.py`：测速/召回/视觉探针。
- `engine_ctl.ps1`、`run_engine.ps1`、`console_ctl.py`、`console_launch.ps1`、`start-*.bat`、`stop.bat`、`status.bat`、`monitor.bat`：启动/停止/状态；`monitor.bat` 可直接打开控制台监控。
- `video-notes.md`、`tuning-plan.md`：视频/简介/置顶评论与调优方法论；`reference/`：poly2 发布说明与启动脚本参考；`backup/kvmem-orig/`：原版 launcher.js、config.py。
- `D:\KVMem\launch-templates\`：模板副本与集成说明。

如有异常：先看 `D:\kvmem-tuning\logs\console-*.log` 和 `D:\KVMem\build\local-console\service.log`；`stop.bat` 后重试；仍失败请把日志与 `nvidia-smi` 贴出。
