# Third-party notices and licenses

This repository is an unofficial tuning patch/template set for KVMem. It keeps
the upstream notices and does not redistribute any binaries or model weights.
The authoritative license texts are in `LICENSE`, `licenses/`, and the upstream
package's `licenses/` / `backends/versions.json`.

## KVMem

- Project: <https://github.com/kvmem/kvmem>
- License: **Apache License 2.0** (`LICENSE` in this repo is the upstream
  license text; upstream README is in `licenses/KVMem-README.md`).
- Upstream release used: `v0.20.poly2` (Windows x64 NVIDIA /
  `windows-x64-nvidia-polystrata` channel), package SHA-256
  `50523ab6b5c8f9181ae575efb0519f5129a99c4803d4155dbae51e7302f57e22`.
- Modifications to `ui/monitor/launcher.js` (+ `ui/dist/monitor/launcher.js`)
  and `scripts/launcher/config.py` are recorded in `MODIFICATIONS.md` and
  `kvmem-patch/diffs/`. Modified files carry change notices in their headers.
- Upstream credits (from `KVMem-README.md`): thanks to PolyStrata, llama.cpp,
  Neroued/ninfer, ninfer-all, Ryan-gsq, kvmem-actkv, and community contributors
  and testers (including melis and redsnow23). Backends, cuBLAS, and weights
  follow their own licenses (upstream `backends/versions.json`).

## PolyStrata

- Project: <https://github.com/simplexai-labs/PolyStrata>
- License: **MIT** (`licenses/PolyStrata-LICENSE.txt`):
  - Copyright (c) 2026 Niko1221 and the Strata contributors
  - Copyright (c) 2026 VecSzn and the PolyStrata contributors
- This repository does not modify or redistribute PolyStrata sources or
  binaries. The tuned profiles invoke the PolyStrata worker inside the official
  KVMem package. The MIT notice is retained for attribution.

## Other KVMem backends / runtimes

- KVMem also integrates other backends and libraries (e.g. llama.cpp, NInfer,
  Radiance, cuBLAS/CUDA). This repository contains none of those binaries and
  does not change them. Their licenses are listed in the upstream package's
  `backends/versions.json` and respective project repositories; review them
  before redistributing a full KVMem package.

## Model weights

- Model used in the measurements (not included in this repository):
  `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-abliterated-00001-of-00002.gguf`,
  `...-00002-of-00002.gguf`, and `mmproj-BF16.gguf`.
- Model weights, quantizations, and abliterated derivatives are governed by
  their respective model cards/licenses (Qwen4, GSQ-RCO quantization author,
  and the derivative author). This repository claims no rights to them and
  does not redistribute them. Users must obtain them separately and comply
  with their licenses.

## Original material in this repository

- Templates, scripts, tuning data/reports, and screenshots created for this
  tuning project are licensed under **Apache-2.0** (same as KVMem), unless a
  file states otherwise. Third-party content retains its original license.
