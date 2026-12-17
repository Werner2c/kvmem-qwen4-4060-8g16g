# Modifications to KVMem (Apache-2.0 §4(b) notice)

**Date:** 2026-12-17  
**Upstream:** KVMem `v0.20.poly2` (PolyStrata `v0.2.20-poly.13`), Windows x64 NVIDIA package  
**Upstream package SHA-256:** `50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22`  
**Upstream project:** <https://github.com/kvmem/kvmem> · Release: <https://github.com/kvmem/kvmem/releases/tag/v0.20.poly2>

This file records the modifications made to KVMem source files in this
repository, as required by Section 4(b) of the Apache License 2.0 ("You must
cause any modified files to carry prominent notices stating that You changed
the files"). The modified files also carry a short change notice in their
headers.

## Modified files (3 paths, 2 distinct contents)

| Path in KVMem install | Change | Upstream file available in repo |
|---|---|---|
| `ui/monitor/launcher.js` | Added `tunedPolystrataPreset` and replaced the three built-in PolyStrata launch templates (`polystrata-default`, `polystrata-quality`, `polystrata-inkling2-16gb`) with the measured profiles: **PolyStrata · 日常均衡（推荐）**, **PolyStrata · 长文档 256K**, **PolyStrata · 日常极速** (`polystrata-daily`). Added header change notice. | `kvmem-patch/upstream-orig/launcher.js` |
| `ui/dist/monitor/launcher.js` | Identical copy of the modified `ui/monitor/launcher.js` (the package ships two identical copies). | `kvmem-patch/upstream-orig/launcher.js` |
| `scripts/launcher/config.py` | Added `'--ple-direct'` to `NATIVE_SWITCHES['polystrata']` so the local console accepts the tuned worker switch. Added header change notice. | `kvmem-patch/upstream-orig/config.py` |

Exact unified diffs: `kvmem-patch/diffs/launcher.js.diff`,
`kvmem-patch/diffs/config.py.diff`.

## Not modified

- KVMem core/runtime code, `tools/polystrata/server.py`, `scripts/windows/*`,
  `scripts/local-console.py`, `scripts/console_*.py`.
- PolyStrata binaries or sources (`workers/polystrata/*`, `backends/polystrata/*`).
- Other backends, cuBLAS/CUDA libraries, or model weights.
- `backends/versions.json`, `BUILD-INFO.json`, `VERSION`.

No files were removed from the upstream package. The full upstream package is
not redistributed here.

## Why these changes

1. **Built-in templates**: the stock PolyStrata templates target the upstream
   Qwen4 `UD-Q4_K_M` + 32GB RAM recipe and use `MTP none`, thinking on,
   `Vision false`, `HostMiB 12288`, and 8K+8K keep bands. On this 16GB
   single-channel machine with the GSQ-RCO IQ3_XXS model, the measured optimum
   is different: MTP3, thinking off, CPU vision, HostMiB 6144, auto 1K/1K keep
   bands, and three profiles (balanced / daily / long-doc). Replacing the
   built-ins lets the console apply and launch the tuned profiles directly.
2. **`--ple-direct`**: the launcher's native-option allowlist rejected this
   valid PolyStrata switch (`Unsupported or incomplete native option:
   --ple-direct`). Adding it is a one-token allowlist change; no engine
   behavior is modified.

## Verification

- `node --check ui/monitor/launcher.js` → exit 0.
- `python -m py_compile scripts/launcher/config.py` → exit 0.
- Console preview of the applied patch (through `/api/launcher/preview`) yields
  the intended native arguments and token plan (`Budget 24576 / Reserve 3072 /
  Host 6144 / sessions 3 / cache-min 2048 / auto 1024+1024 / MTP 3 / CPU vision
  / --ple-direct`), see `tuning-kit/REPORT.md` §5.1.
- End-to-end UI test: headless Edge clicked the built-in template, clicked
  "Start service", reached `ready` in ~15s, and the monitor page showed GPU,
  VRAM, RAM, KV budget, and request statistics
  (`tuning-kit/logs/ui-config.png`, `ui-monitor-final.png`).

## Rollback

See `kvmem-patch/README.md` or run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\kvmem-patch\apply-kvmem-patch.ps1 -InstallDir D:\KVMem -Revert
```

Restore the upstream files manually if needed:

- `kvmem-patch/upstream-orig/launcher.js` → `D:\KVMem\ui\monitor\launcher.js` and `D:\KVMem\ui\dist\monitor\launcher.js`
- `kvmem-patch/upstream-orig/config.py` → `D:\KVMem\scripts\launcher\config.py`

Restart the local console and force-refresh the browser (Ctrl+F5) after any
apply/rollback.
