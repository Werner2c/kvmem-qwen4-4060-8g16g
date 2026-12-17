# KVMem 控制台集成补丁（本机 2026-12-17）

目的：让 KVMem 控制台（18199）的内置启动模板变成三档调优模板，并让监控页能读到由控制台托管的服务数据。

## 改动清单

| 文件 | 改动 |
|---|---|
| `D:\KVMem\ui\monitor\launcher.js`、`D:\KVMem\ui\dist\monitor\launcher.js` | 新增 `tunedPolystrataPreset`；把 `polystrata-default`（原极速档）改为「日常均衡（推荐）」、`polystrata-quality`（原质量档）改为「长文档 256K」、`polystrata-inkling2-16gb` 替换为 `polystrata-daily`「日常极速」 |
| `D:\KVMem\scripts\launcher\config.py` | `NATIVE_SWITCHES['polystrata']` 加入 `--ple-direct`（否则控制台报 `Unsupported or incomplete native option: --ple-direct`） |
| `D:\KVMem\build\local-console\launch-draft.json` | 运行时由控制台保存的草稿；本次点模板后已写入 Balanced 参数，可随时被 UI 覆盖 |

## 应用方式

已应用到 `D:\KVMem`，无需再执行；文件差异见同目录 `launcher.js.diff`、`config.py.diff`。

如需在覆盖升级 KVMem 后重新应用：

1. 把 `D:\KVMem\ui\monitor\launcher.js` 备份后，将 `backup\kvmem-orig\launcher.js` 的预设区替换为 `ui-patch\launcher.js.diff` 的新增内容（或直接参考 `D:\kvmem-tuning\backup\kvmem-orig\` 与当前文件 diff）。
2. 在 `D:\KVMem\scripts\launcher\config.py` 搜 `NATIVE_SWITCHES`，在 `polystrata` 集合加入 `'--ple-direct'`。
3. 把 `ui/monitor/launcher.js` 复制到 `ui/dist/monitor/launcher.js`。
4. 重启控制台（关闭 18199 窗口后重新运行 `START-HERE-CN.bat`），浏览器 Ctrl+F5。

## 回滚

```powershell
Copy-Item 'D:\kvmem-tuning\backup\kvmem-orig\launcher.js' 'D:\KVMem\ui\monitor\launcher.js' -Force
Copy-Item 'D:\kvmem-tuning\backup\kvmem-orig\launcher.js' 'D:\KVMem\ui\dist\monitor\launcher.js' -Force
Copy-Item 'D:\kvmem-tuning\backup\kvmem-orig\config.py' 'D:\KVMem\scripts\launcher\config.py' -Force
# 重启控制台并 Ctrl+F5
```

## 与监控的关系

监控只认控制台托管服务。补丁本身不改变这一点；`D:\kvmem-tuning\start-*.bat` 已改为通过控制台 API 启动（`console_launch.ps1` + `console_ctl.py`），所以批处理启动也有监控数据。若用 `engine_ctl.ps1 start` 手工直启，监控仍不会显示，属控制台设计行为。
