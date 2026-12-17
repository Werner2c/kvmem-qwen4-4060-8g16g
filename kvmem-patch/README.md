# kvmem-patch — 对 KVMem v0.20.poly2 的修改

本目录只包含**修改过的 KVMem 文件**、相对官方原文件的 diff、官方原文件（用于回滚）、以及三档模板；不包含完整 KVMem 运行包、二进制或模型权重。

## 文件

| 路径 | 说明 |
|---|---|
| `apply-kvmem-patch.ps1` | 一键应用/回滚（自动备份当前文件） |
| `files/ui/monitor/launcher.js` | 修改后：三档内置 PolyStrata 模板（均衡/长文档/极速） |
| `files/ui/dist/monitor/launcher.js` | 同上（包内两份相同副本） |
| `files/scripts/launcher/config.py` | 修改后：`NATIVE_SWITCHES['polystrata']` 增加 `--ple-direct` |
| `diffs/launcher.js.diff`、`diffs/config.py.diff` | 相对官方原文件的 unified diff |
| `upstream-orig/launcher.js`、`upstream-orig/config.py` | 官方 v0.20.poly2 原文件（回滚用） |
| `launch-templates/*.json` | 三档模板 + 完整总模板 |
| `engine-info/` | 上游 `VERSION`、`BUILD-INFO.json` |

## 应用

前置：已从官方 Release 安装 KVMem `v0.20.poly2` 到 `D:\KVMem`（或任意 ASCII 路径），并准备模型与 `D:\AI\qwen_model` 路径（或改模板）。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kvmem-patch\apply-kvmem-patch.ps1 -InstallDir D:\KVMem
```

脚本会：

1. 校验 `$InstallDir\scripts\local-console.py` 存在；
2. 把将被覆盖的 3 个文件备份到 `$InstallDir\backup-kvmem-tuning-<时间戳>\`；
3. 覆盖 `ui\monitor\launcher.js`、`ui\dist\monitor\launcher.js`、`scripts\launcher\config.py`；
4. 把 `launch-templates\*.json` 复制到 `$InstallDir\launch-templates\`。

然后**完全关闭**旧的控制台窗口（或结束 18199 上的 `local-console.py`），重新运行 `D:\KVMem\START-HERE-CN.bat`，浏览器 **Ctrl+F5**。

## 手动应用（等价）

```powershell
Copy-Item .\kvmem-patch\files\ui\monitor\launcher.js      D:\KVMem\ui\monitor\launcher.js -Force
Copy-Item .\kvmem-patch\files\ui\dist\monitor\launcher.js D:\KVMem\ui\dist\monitor\launcher.js -Force
Copy-Item .\kvmem-patch\files\scripts\launcher\config.py  D:\KVMem\scripts\launcher\config.py -Force
New-Item -ItemType Directory -Force D:\KVMem\launch-templates | Out-Null
Copy-Item .\kvmem-patch\launch-templates\*.json D:\KVMem\launch-templates\ -Force
```

## 回滚

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kvmem-patch\apply-kvmem-patch.ps1 -InstallDir D:\KVMem -Revert
```

或手动把 `upstream-orig\launcher.js` 复制回 `ui\monitor\launcher.js` 与 `ui\dist\monitor\launcher.js`，`upstream-orig\config.py` 复制回 `scripts\launcher\config.py`。`launch-templates` 不会被自动删除。应用/回滚后均需重启控制台并 Ctrl+F5。

## 验证

```powershell
node --check D:\KVMem\ui\monitor\launcher.js
& D:\KVMem\runtime\python\python.exe -m py_compile D:\KVMem\scripts\launcher\config.py
```

启动控制台后，`/api/launcher/preview`（或界面「检查配置」）应显示 Balanced 的 `Budget 24576 / Reserve 3072 / Host 6144 / sessions 3 / cache-min 2048 / auto 1024+1024 / MTP 3 / CPU vision / --ple-direct`。完整验证记录见 `../tuning-kit/REPORT.md` §5.1。

## 注意

- 只改这 3 个文件；不改 KVMem 核心、PolyStrata 二进制、后端或模型。
- 覆盖升级 KVMem 后补丁会丢失，需重跑本脚本（或按 `diffs/` 手动重做）。
- 若不想改 `config.py`，可从模板 `WorkerArgs` 去掉 `--ple-direct`（控制台会接受；实测约损失 1–3%）。
- 修改文件头含变更说明；`../MODIFICATIONS.md`、`../NOTICE` 记录 Apache-2.0 §4(b) 声明；许可证见 `../LICENSE` 与 `../licenses/`。
