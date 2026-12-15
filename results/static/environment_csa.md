# Clang Static Analyzer Execution Environment & Configuration (`csa_unified` + Ablation)

This document records the execution environment, build flags, reproducibility commands, and resource usage for the unified `csa_unified` baseline and controlled false-positive ablation runs on `libjpeg-turbo 2.0.1`.

---

## 1. Hardware & Operating System Metadata (`run_metadata.txt`)

| Component | Recorded Value |
|---|---|
| **Baseline Timestamp (UTC)** | `2026-12-06T15:55:34+00:00` |
| **Host Environment** | Linux VirtualBox VM (`x86_64`) |
| **Operating System** | `Ubuntu 24.04.5 LTS` (`VERSION_ID="24.04"`) |
| **Kernel** | `Linux 6.8.0-155-generic #155-Ubuntu SMP PREEMPT_DYNAMIC x86_64` |
| **CPU** | `12th Gen Intel(R) Core(TM) i7-12700H` (`4` vCPUs) |
| **Memory** | `7.8 GiB` total (`7.3 GiB` available, `0B` swap) |

---

## 2. Toolchain & Source Integrity

| Tool / Target | Version / Path / SHA-256 |
|---|---|
| **Target Archive** | `libjpeg-turbo-2.0.1.zip` |
| **Archive SHA-256** | `dab9f12655d244b9f8e6c88fcedf4b109560b7b2c5429b85e92792008a28954b` |
| **Compiler / CSA** | `Ubuntu clang version 18.1.3 (1ubuntu1)` (`x86_64-pc-linux-gnu`) |
| **`scan-build` / `ccc-analyzer`** | `/usr/bin/scan-build` · `/usr/lib/llvm-18/libexec/ccc-analyzer` |
| **CMake** | `cmake version 3.28.3` |

---

## 3. Reproducibility Commands

Packaged in [`scripts/run_csa.sh`](../../scripts/run_csa.sh) and [`scripts/run_ablation.sh`](../../scripts/run_ablation.sh) (with `WORK_DIR="${HOME}/csa_work"`):

```sh
scan-build --use-cc=/usr/bin/clang cmake -S "${WORK_DIR}/libjpeg-turbo-2.0.1" \
  -B "${WORK_DIR}/build_unified" -G "Unix Makefiles" \
  -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

/usr/bin/time -v -o results/static/csa_unified/time.log \
  scan-build --use-cc=/usr/bin/clang -o results/static/csa_unified/reports -plist-html \
  -enable-checker optin.portability.UnixAPI \
  -enable-checker security.insecureAPI.DeprecatedOrUnsafeBufferHandling \
  -enable-checker security.insecureAPI.strcpy \
  -enable-checker security.insecureAPI.rand \
  -enable-checker alpha.security.ArrayBoundV2 \
  -enable-checker alpha.security.MallocOverflow \
  -enable-checker alpha.security.taint.TaintPropagation \
  -enable-checker alpha.core.SizeofPtr \
  -enable-checker alpha.unix.cstring.OutOfBounds \
  -enable-checker alpha.unix.cstring.BufferOverlap \
  cmake --build "${WORK_DIR}/build_unified" --parallel 4
```

- **Smoke test (`djpeg`)**: `djpeg -bmp -colors 256 -outfile /dev/null testimages/testorig.jpg` → **Exit 0**.
- **`CTest` (`build_unified`)**: **151/151 tests passed** (`100% tests passed, 0 tests failed`, `47.57 sec`).

---

## 4. Baseline & Ablation Summary

| Configuration | Elapsed | Max RSS | `.plist` / HTML | Raw → Unique | `TP-Sec` | `TP-Qual` | `FP` | Overall TP % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`csa_unified`** | `104.91s` | `210.00 MB` | `143` / `459` | `794 → 547` | **2** | 18 | 527 | 3.66% |
| **`ablation_noc11`** | `95.75s` | `209.70 MB` | `143` / `88` | `178 → 103` | **2** | 16 | 85 | 17.48% |
| **`ablation_noc11_noreturn`** | `80.00s` | `209.71 MB` | `143` / `44` | `74 → 48` | **2** | 16 | 30 | **37.50%** |
