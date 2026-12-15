# Static Security Analysis of `libjpeg-turbo 2.0.1` with Clang Static Analyzer

- **Course**: Software Security Analysis — Semester 2026.1 (Hanoi University of Science and Technology)
- **Section**: Static Analysis
- **Target Software**: `libjpeg-turbo 2.0.1` (source archive SHA-256: `dab9f12655d244b9f8e6c88fcedf4b109560b7b2c5429b85e92792008a28954b`); patched reference `libjpeg-turbo 2.0.2`
- **Benchmark Vulnerability**: `CVE-2018-19664` (`wrbmp.c`)
- **Linked Artifacts**: [`README.md`](../README.md) · [`warnings.csv`](../results/static/warnings.csv) · [`scope_and_rubric.md`](../results/static/scope_and_rubric.md)

## Executive Summary

This report documents the static security analysis workflow applied to `libjpeg-turbo 2.0.1` using **Clang Static Analyzer (CSA `18.1.3`)** on `Ubuntu 24.04.5 LTS`, together with cross-verification using **Valgrind `3.22.0` (`Memcheck`)**, **LeakSanitizer (`ASan/LSan`)**, **ESBMC `v8.8.0` (Bounded Model Checking)**, and cross-version comparison against **`libjpeg-turbo 2.0.2`**:

1. **Normalized Build and Full C Source Coverage**: The unified profile `csa_unified` (`-DWITH_SIMD=OFF -DENABLE_STATIC=OFF`) analyzed all `143` Translation Units in `104.91s` (`210.00 MB` peak RSS) and passed `151/151` `CTest` regression checks (shared-only build, equivalent to `302/302` with static libraries enabled).
2. **Full Alert Triage (`547/547`) and Two True API Defects Beyond `djpeg` Fuzzing**: From `794` raw diagnostics in `.plist` files (`459` separate HTML reports plus `88` merged unique diagnostics), deduplication yielded `547` unique alerts with `0` unknown classifications: `2 TP-Security`, `18 TP-Quality`, and `527 FP` (`96.34%`). Both security findings reside in `turbojpeg.c` (`CSA-0404`, CWE-401 classified as a *Latent Defect*; and `CSA-0405`, CWE-457 uninitialized stack leak). Linking the PoC with `-Wl,-z,now` and checking with Valgrind confirmed `97 errors from 14 contexts`, all eliminated by a minimal 3-hunk patch while keeping `151/151` `CTest` passing (`137.88s`).
3. **Controlled Ablation Study (`-91.2%` False-Positive Reduction)**: Disabling C11 Annex K checks on Linux reduced alerts by `81.2%` (`547` to `103`), and adding `__builtin_unreachable()` to `ERREXIT*` macros reduced alerts further to `48` (`-91.2%`), lowering `NullDereference` by `88.5%` (`26` to `3`) and `ArrayBoundV2` by `72.7%` (`33` to `9`) while preserving `2/2 TP-Security` detections.
4. **Detection Boundary, `2.0.2` Diff, and `ESBMC v8.8.0` Comparison**: Controlled 5-case out-of-bounds bug injection demonstrated that CSA detects `3/5` intra-TU cases (`A`, `B1`, and `B2` via a `volatile` function pointer) but misses `C1` (direct cross-TU call) and `C2`, proving that per-TU isolation (`CTU=OFF`) is the primary bottleneck. Scanning `2.0.2` produced `+0` warning delta (`547` to `547`) despite the upstream `CVE-2018-19664` patch, while `ESBMC v8.8.0` solved `5/5` synthetic cases (`0.64–0.70s`) but hit `TIMEOUT` (`45.19s`, `1292.34 MB` RSS) on production `djpeg.c + wrbmp.c`.

## 1. CSA Architecture and Experimental Setup

### 1.1. Theoretical Basis and 5-Stage CSA Pipeline
By **Rice's Theorem (1953)**, all non-trivial semantic properties of Turing-complete programs are undecidable. Static analyzers must therefore balance *soundness* (over-approximating paths to avoid missed bugs at the cost of false positives) against *completeness* (bounding scope and path depth to suppress noise at the risk of false negatives). **Clang Static Analyzer** adopts **path-sensitive symbolic execution** scoped to individual Translation Units (TUs), generating step-by-step execution traces for engineering triage without the cost of whole-program solving.

| Stage | Component | Role Under `scan-build` Interception |
|---|---|---|
| **1. Build Interception** | `scan-build` / `ccc-analyzer` | Intercepts `CC`/`CXX` environment variables during `cmake`, runs `clang -c` to build artifacts and simultaneously invokes `clang --analyze` with all `-D` macros and `-I` paths intact. *(Note: hardcoding `-DCMAKE_C_COMPILER=clang` disables `scan-build` and yields `0` `.plist` files.)* |
| **2. Clang Frontend** | Preprocessor & Parser | Expands all `#ifdef` directives and macros, constructing the AST and Control-Flow Graph (CFG) per function within each isolated TU. |
| **3. Symbolic Execution** | `ExprEngine` & `ExplodedGraph` | Explores execution paths on an `ExplodedGraph` tracking `Environment` (`SVal`: `Concrete`, `Symbolic`, `UndefinedVal`), `RegionStore` (stack, heap, structs, arrays), and `RangeConstraintManager` (pruning infeasible branches). |
| **4. Modular Checkers** | `14` Active Checkers | Hooks state callbacks (`checkPreCall`, `checkLocation`, `checkBind`, `checkDeadSymbols`) across Default checkers (`core.*`, `unix.Malloc`, `DeadStores`) and `10` added checkers. |
| **5. BugReporter** | BFS Trace Extractor | Extracts shortest paths via BFS from origin to violation, emitting `143` XML `.plist` files and `459` line-by-line HTML reports. |

### 1.2. Environment and Normalized `csa_unified` Build
- **Virtual Machine Environment**: `Ubuntu 24.04.5 LTS` (`x86_64`, `Linux 6.8.0-155-generic`), `4` vCPUs (`12th Gen Intel(R) Core(TM) i7-12700H`), `7.8 GiB` RAM, `Ubuntu clang version 18.1.3`, `/usr/bin/scan-build`, `/usr/lib/llvm-18/libexec/ccc-analyzer`, `cmake version 3.28.3`.
- **Cross-Verification Tools**: `Valgrind 3.22.0` (userspace `dpkg-deb -x` with matching `libc6` + `libc6-dbg` build-ID `2.39-0ubuntu8.13` via `--dynamic-linker` and `.gnu_debuglink`), `ASan/LSan` (`-fsanitize=address`), and `ESBMC version 8.8.0` (`Bitwuzla 0.9.0` solver).
- **Unified Configuration Command**:

```sh
scan-build --use-cc=/usr/bin/clang cmake -S libjpeg-turbo-2.0.1 -B build_unified \
  -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
```

- **Key Build Decisions**:
  1. `-DWITH_SIMD=OFF`: Disables NASM/YASM assembly routines under `simd/`, forcing execution through pure C fallback implementations (`jsimd_none.c`, `jdcolor.c`) visible to CSA.
  2. `-DENABLE_STATIC=OFF`: Prevents compiling every C source file twice for both `libjpeg.a` and `libjpeg.so`; shared-only `CTest` runs `151/151` tests (`47.57s` baseline, equivalent to `302/302` paired static-and-shared runs).
  3. **Unified Profile (`csa_unified`)**: Enables Default checkers plus `10` extended checkers (`optin.portability.UnixAPI`, `security.insecureAPI.DeprecatedOrUnsafeBufferHandling`, `strcpy`, `rand`, `alpha.security.ArrayBoundV2`, `MallocOverflow`, `TaintPropagation`, `alpha.core.SizeofPtr`, `alpha.unix.cstring.OutOfBounds`, `BufferOverlap`). The baseline run finished in `104.91s` (`210.00 MB` peak RSS) across `143` `.plist` files.

![Baseline execution of csa_unified and 151/151 CTest verification on Ubuntu VM](../results/static/screenshots/02_csa_unified_run_summary.png)

## 2. Quantitative Results, Full Triage, and Per-Checker Precision

### 2.1. Reconciliation (`459` vs. `794` vs. `547`) and 3-Tier Distribution
The parser [`scripts/parse_csa_plist.py`](../scripts/parse_csa_plist.py) inspects all `143` raw `.plist` XML files directly rather than relying solely on terminal summary counters:

- **Raw Diagnostics (`794`)**: Shared files (`wrbmp.c`, `cdjpeg.c`, `jerror.c`) are analyzed separately for multiple CMake targets (`jpeg`, `turbojpeg`, `djpeg`, `cjpeg`), producing `794` raw records.
- **Deduplicated Unique Alerts (`547`)**: Deduplicating by `(profile, file, line, col, checker, description)` removes `247` cross-target duplicates, leaving exactly `547` unique diagnostics.
- **HTML Counter Reconciliation (`459 + 88 = 547`)**: XML inspection confirms exactly `459` unique alerts carry `HTMLDiagnostics_files` entries, whereas `88` unique alerts (`73` repeated `DeprecatedOrUnsafeBufferHandling` calls such as `fprintf`/`sscanf` within the same function, `10` `ArrayBoundV2`, `4` `DeadStores`, `1` `NonNullParamChecker`) are merged without separate HTML pages.

| Module Tier | Source Scope | Unique (`547`) | `TP-Sec` | `TP-Qual` | `FP` | Share |
|---|---|---:|---:|---:|---:|---:|
| `Tier1-djpeg` (`8` files) | `djpeg.c`, `wrbmp.c`, `cdjpeg.c`, `rdswitch.c`... | `92` | `0` | `1` | `91` | `16.8%` |
| `Tier2-core-decoder` | `jd*.c`, `jquant*.c`, `jmemmgr.c`, `jerror.c`... | `63` | `0` | `2` | `61` | `11.5%` |
| `Tier3-other` | `turbojpeg.c`, `jc*.c`, `cjpeg.c`, `jpegtran.c`... | `392` | `2` | `15` | `375` | `71.7%` |

### 2.2. Per-Checker Precision (`100%` Triaged, `0` Unknown)
Manual auditing of all `547` unique alerts produced zero uncategorized diagnostics (`2 TP-Security`, `18 TP-Quality`, `527 FP`):

| Checker | Group | Unique | `TP-Sec` | `TP-Qual` | `FP` | Overall TP % |
|---|---|---:|---:|---:|---:|---:|
| `security.insecureAPI.DeprecatedOrUnsafeBufferHandling` | Added | `444` | `0` | `2` | `442` | `0.45%` |
| `alpha.security.ArrayBoundV2` | Added | `33` | `0` | `0` | `33` | `0.00%` |
| `core.NullDereference` | Default | `26` | `0` | `0` | `26` | `0.00%` |
| `deadcode.DeadStores` | Default | `16` | `0` | `16` | `0` | `100.00%` |
| `unix.Malloc` | Default | `1` | `1` | `0` | `0` | `100.00%` |
| `core.uninitialized.Assign` | Default | `1` | `1` | `0` | `0` | `100.00%` |
| `Other 8 checkers` (`MallocOverflow` `9`, `NonNull` `5`, `DivideZero` `3`, `strcpy` `3`, others `6`) | Mixed | `26` | `0` | `0` | `26` | `0.00%` |
| **TOTAL (`14` active checkers)** | **All** | **`547`** | **`2`** | **`18`** | **`527`** | **`3.66%`** |

Both memory-safety checkers (`unix.Malloc` and `core.uninitialized.Assign`) achieved `100.00%` security precision (`1/1`), and `deadcode.DeadStores` achieved `100.00%` code-quality precision (`16/16`). Conversely, `DeprecatedOrUnsafeBufferHandling` accounted for `81.2%` of total alert volume with a `99.55%` false-positive rate.

## 3. Security Findings in `turbojpeg.c`

Both confirmed `TP-Security` issues reside in `turbojpeg.c`, an API module outside the CLI `djpeg` fuzzing target:

1. **`CSA-0404` (`turbojpeg.c:651` — `unix.Malloc`, `70`-step trace, `CWE-401`)**:
   In `tjCompress2()`, heap memory is allocated for `row_pointer` at line `629`, yet lines `650–651` execute `if (setCompDefaults(...) == -1) return -1;`, bypassing `bailout:` cleanup. Inspecting `setCompDefaults()` (lines `236–302`) reveals that it currently retains `retval = 0` and exits on invalid parameters via `THROW()`/`longjmp`. Consequently, `CSA-0404` is classified accurately as a **Latent Defect** (*Potential: High · Effective Runtime Risk in `2.0.1`: Low*), warranting defensive hardening.
2. **`CSA-0405` (`turbojpeg.c:691` — `core.uninitialized.Assign`, `23`-step trace, `CWE-457`)**:
   In `tjCompress()`, local variable `unsigned long size;` at line `679` is uninitialized. When `tjCompress2(..., &size, ...)` returns `-1` prior to line `647` (e.g., invalid `pixelSize = 2`), `size` remains unwritten while line `691` unconditionally assigns `*jpegSize = size;`, leaking uninitialized stack contents to the caller.
3. **`TP-Quality` Findings (`18` Alerts)**:
   Sixteen alerts are genuine redundant assignments (`deadcode.DeadStores` across `djpeg.c:638`, `cjpeg.c:646`, `jpegtran.c:560`, `jcdctmgr.c:106`, `jcparam.c:526,537`, `turbojpeg.c:1261(x2),1606(x2)`, and `jcarith.c:491,494,625,628,634,637`). The remaining two alerts (`jerror.c:192,194` inside `format_message()`) invoke `sprintf`; inspection of `jpeglib.h` confirms `buffer` size `JMSG_LENGTH_MAX = 200` bytes and string parameter limit `JMSG_STR_PARM_MAX = 80` bytes (or up to eight `int` arguments at line `194`), bounding output below `200` bytes and making these Low-severity `snprintf` hardening items.

![CSA-0404 execution trace at turbojpeg.c:629-651 showing bypassed bailout](../results/static/screenshots/06_finding_tp_turbojpeg_leak.png)

![CSA-0405 execution trace at turbojpeg.c:679-691 showing uninitialized stack assignment](../results/static/screenshots/06b_finding_tp_turbojpeg_uninit.png)

## 4. Dynamic PoC, Valgrind `3.22.0`, and Minimal Patch Verification

### 4.1. Lazy PLT Binding Discovery (`-Wl,-z,now`) and Valgrind / LSan Checks
To verify runtime behavior on isolated working copies (`tmp_poc_unpatched` and `tmp_poc_patched`, keeping the baseline `2.0.1` tree untouched), the controlled harness [`scripts/poc_turbojpeg_csa.c`](../scripts/poc_turbojpeg_csa.c) was implemented:

- Under default lazy PLT binding, initial runs showed `out_size` overwritten to `0x0` because `_dl_runtime_resolve` ran on the poisoned stack frame during the first `tjCompress@plt` resolution and cleared the `0xCAFEBABECAFED00D` poison pattern.
- Linking with **`-Wl,-z,now`** (eager symbol binding) and wrapping the call in `invoke_tjcompress_fresh_stack()` (`16 KB` fresh stack buffer) reproduced the uninitialized stack leak cleanly: calling `tjCompress(..., pixelSize=2, ...)` returned `rc = -1` and overwrote caller sentinel `out_size = 0xdeadbeef` with `0xcafebabecafed00d`.
- **Valgrind `3.22.0` (`--track-origins=yes --leak-check=full`)** reported **`97 errors from 14 contexts`** (`Use of uninitialised value of size 8` and `Conditional jump or move depends on uninitialised value(s)` at `poc_turbojpeg_csa.c:64, 71`). For `CSA-0404`, calling `tjCompress2()` with `jpegSubsamp = -1` and `jpegQual = 101` under both LeakSanitizer (`ASAN_OPTIONS=detect_leaks=1`) and Valgrind confirmed `0 bytes leaked`, consistent with its *Latent Defect* classification.

### 4.2. Minimal 3-Hunk Patch and Regression Verification

```diff
--- unpatched/turbojpeg.c
+++ patched/turbojpeg.c
@@ -648,8 +648,10 @@
   }
   jpeg_mem_dest_tj(cinfo, jpegBuf, jpegSize, alloc);
-  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1)
-    return -1;
+  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1) {
+    retval = -1;
+    goto bailout;
+  }
@@ -676,7 +678,7 @@
   int retval = 0;
-  unsigned long size;
+  unsigned long size = 0;
@@ -688,7 +690,7 @@
   }
-  *jpegSize = size;
+  if (retval == 0) *jpegSize = size;
   return retval;
```

| Verification Metric | Unpatched `2.0.1` | Minimal 3-Hunk Patch (Isolated Copy) |
|---|---|---|
| Sentinel `out_size` (`-Wl,-z,now`) | `0xdeadbeef -> 0xcafebabecafed00d` (stack leak) | `0xdeadbeef -> 0xdeadbeef` (preserved) |
| Valgrind `3.22.0` (`--track-origins=yes`) | `97 errors from 14 contexts` | `0 errors from 0 contexts` (`0 bytes leaked`) |
| `CSA-0404` under LSan (`detect_leaks=1`) | `0 bytes leaked` (Latent Defect) | `0 bytes leaked` (routed via `bailout:`) |
| `scan-build` at `turbojpeg.c:651, 691` | `2` `TP-Security` alerts | `0` alerts |
| Regression `CTest` (`-g -O0`) | `151/151 Passed` (`137.27s`) | `151/151 Passed` (`137.88s`) |

![Dynamic PoC sentinel leak, Valgrind Memcheck output, and 151/151 CTest verification](../results/static/screenshots/09_poc_turbojpeg_verification.png)

## 5. False-Positive Root Causes and Controlled Ablation Study

### 5.1. Four Systematic Root Causes (`n = 527`)
1. **C11 Annex K Standard Mismatch on Linux (`442/444` FPs)**: `DeprecatedOrUnsafeBufferHandling` flags `fprintf`, `snprintf`, `memcpy`, and `sscanf` in favor of `*_s` bounds-checked functions not natively supported by GNU `glibc`.
2. **Missing `noreturn` Semantics on `ERREXIT*` / `longjmp` (`CSA-0059` at `djpeg.c:676`)**: Because CSA cannot deduce that indirect calls via `(*cinfo->err->error_exit)` terminate control flow, symbolic execution continues past error exits, accounting for `23/26` `NullDereference` and `24/33` `ArrayBoundV2` FPs.
3. **`<ctype.h>` Macros Combined with `TaintPropagation` (`CSA-0065` at `rdswitch.c:56`)**: On Ubuntu `glibc`, `isspace(ch)` expands into `(*__ctype_b_loc())[ch]`; even after `ch == EOF` is filtered at line `52`, residual taint from `getc()` triggers out-of-bounds array warnings.
4. **64-Bit `LP64` and Loop Bounds Invariants (`MallocOverflow`: `9`, `BitwiseShift`: `2`)**: Width and height checks precede `sizeof(...) * height` multiplications on 64-bit `size_t`, and `jdhuff.c:462, 585` caps bit-shift lengths at `<= 15`.

![False positive at djpeg.c:676 caused by missing noreturn hint on ERREXIT](../results/static/screenshots/07_finding_fp_djpeg_errexit.png)

### 5.2. Controlled Ablation Results (`-91.2%` Noise Reduction)
Executed on isolated source copies via [`scripts/run_ablation.sh`](../scripts/run_ablation.sh), adding `#ifdef __clang_analyzer__ __builtin_unreachable()` to `ERREXIT*` macros in `jerror.h` for the third run:

| Configuration | Time | RAM | Uniq | Drop | `Sec` | `Qual` | `FP` | TP % | `NullD` | `ArrB` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `1. csa_unified` | `104.91s` | `210.0 MB` | `547` | `—` | `2` | `18` | `527` | `3.66%` | `26` | `33` |
| `2. ablation_noc11` | `95.75s` | `209.7 MB` | `103` | `-81.2%` | `2` | `16` | `85` | `17.48%` | `26` | `33` |
| `3. ablation_noc11_noreturn` | `80.00s` | `209.71 MB` | `48` | `-91.2%` | `2` | `16` | `30` | `37.50%` | `3` | `9` |

Disabling C11 Annex K and annotating `ERREXIT*` macros eliminated `91.2%` of alerts (`NullDereference` fell `88.5%` from `26` to `3`; `ArrayBoundV2` fell `72.7%` from `33` to `9`), increasing overall precision more than tenfold (`3.66%` to `37.50%`) while preserving `2/2` security true positives.

![Controlled false-positive ablation results showing 91.2% reduction](../results/static/screenshots/03_ablation_experiment_summary.png)

## 6. CSA Detection Boundary: Synthetic 5-Case Injection

To isolate whether CSA misses cross-file defects primarily because of crossing `.c` Translation Units or because of `volatile` function pointers, five controlled 1-byte out-of-bounds writes (`small_buf[1]`) were injected into target `djpeg` (`60` `.plist` files) using [`scripts/run_synthetic_injection.sh`](../scripts/run_synthetic_injection.sh):

| Case | Injection Scope | CSA (`ArrayBoundV2`) | Technical Interpretation |
|---|---|---|---|
| `Case A` | Intra-function (`wrbmp_syn_case_a()`) | `DETECTED` (`2` steps) | Directly observed within a single-function CFG |
| `Case B1` | Direct intra-TU (`wrbmp_syn_case_b1 -> wrbmp_syn_b1_callee`) | `DETECTED` (`5` steps) | Inlining succeeds when caller and callee share `wrbmp.c` |
| `Case B2` | `volatile` callback intra-TU (`(*cb)() -> wrbmp_syn_b2_callee`) | `DETECTED` (`5` steps) | CSA resolves the local pointer assignment within the same TU |
| `Case C1` | Direct cross-TU (`djpeg.c -> wrbmp.c`, no pointer) | `MISSED` (`0`) | Trace stops at the `.c` TU boundary under default mode |
| `Case C2` | Cross-TU + `volatile` callback (`djpeg.c -> (*cb)() -> wrbmp.c`) | `MISSED` (`0`) | Lost across both TU boundary and indirect dispatch |

Detecting `Case B2` while missing direct `Case C1` (`3/5` or `60.0%` recall) demonstrates experimentally that **default per-TU isolation (`CTU=OFF`)**—rather than `volatile` function pointers alone—is the primary bottleneck. This directly explains why [`compile_commands.json`](../results/static/csa_unified/compile_commands.json) confirms `-DBMP_SUPPORTED` is active during `wrbmp.c` analysis, yet CSA reports `0` alerts for the cross-TU `CVE-2018-19664` flaw (`6` C11 FPs only).

![Synthetic 5-case OOB injection verification (3/5 detected) on isolated djpeg copy](../results/static/screenshots/11_synthetic_injection_boundary.png)

## 7. Cross-Version Diff (`2.0.2`) and Bounded Model Checking (`ESBMC v8.8.0`)

### 7.1. Cross-Version Comparison: `libjpeg-turbo 2.0.1` vs. `2.0.2`
Re-scanning upstream release `2.0.2` (which patches `CVE-2018-19664` in `wrbmp.c`) under identical `csa_unified` flags and an alternating 3-round wall-time benchmark yielded:

| Metric | `libjpeg-turbo 2.0.1` | `libjpeg-turbo 2.0.2` | Delta |
|---|---|---|---|
| Raw / Unique Warnings | `794 / 547` | `794 / 547` | `+0` (`Disappeared = 0`, `New = 0`) |
| `wrbmp.c` Alerts | `6` (C11 FPs) | `6` (C11 FPs) | `+0` (blind to CVE patch) |
| `CSA-0404` / `CSA-0405` (`turbojpeg.c`) | Line `651` / `691` | Line `668` / `708` | Unfixed in `2.0.2` |
| 3-Run Min Wall / Median RSS | `268.13s` / `210.16 MB` | `268.70s` / `210.25 MB` | `+0.57s` (~`380%` CPU) |
| `CTest` (`151` shared-only) | `151/151` (`139.08s`) | `151/151` (`135.61s`) | `0` failures |

CSA remained completely invariant (`+0` delta) to the `!cinfo->quantize_colors` guard added in `2.0.2`, while both API defects identified in `turbojpeg.c` persisted unpatched in `2.0.2` (shifted 17 lines downward).

### 7.2. Bounded Model Checking Comparison: `ESBMC v8.8.0` vs. CSA
Evaluated via [`scripts/run_esbmc_comparison.sh`](../scripts/run_esbmc_comparison.sh) (`--memory-leak-check --timeout 45s`, `Bitwuzla 0.9.0`):

| Verification Target | CSA | `ESBMC v8.8.0` Result | Cost (Wall / RSS) |
|---|---|---|---|
| Synthetic `A..C2` (`syn_wrbmp.c + syn_djpeg.c`) | `3/5` | `VERIFICATION FAILED` (`5/5`, `CWE-121..787`) | `0.64–0.70s` / `~97.3 MB` |
| Slice `CSA-0404` (`turbojpeg.c:622-671`) | Leak | Unpatched: `FAILED` (`CWE-401`) -> Patched: `SUCCESSFUL` | `0.73s` / `96.2 MB` |
| Slice `CSA-0405` (`size` uninitialized) | Uninit | `0` default VCCs; with `assert()`: `FAILED` (`0xFF..FF`) -> `SUCCESSFUL` | `0.67s` / `96.5 MB` |
| Production `djpeg.c + wrbmp.c` (`--unwind 2`) | Full TU | `TIMEOUT` (`2,505` VCCs, `882` unsolved, lost `*dest_mgr->put_pixel_rows`) | `45.19s` / `1292.34 MB` |

Because ESBMC links multiple `.c` inputs into a unified whole-program GOTO model, it caught all `5/5` synthetic cases—including cross-TU `C1` and `C2`—in under `0.7s` and formally verified the `turbojpeg` patch slices once an explicit post-condition assertion was supplied for `CSA-0405`. On production `djpeg.c + wrbmp.c`, however, solver state explosion exhausted the `45s` timeout at `1.29 GB` RAM and failed to resolve indirect vtable dispatch `*dest_mgr->put_pixel_rows`. Consequently, ESBMC cannot substitute for codebase-wide CSA scanning, but serves effectively as a precision verifier for small API patches.

![ESBMC v8.8.0 comparison across synthetic 5-case, TurboJPEG slices, and real djpeg+wrbmp](../results/static/screenshots/12_esbmc_vs_csa_comparison.png)

## 8. Conclusion and References

### 8.1. Conclusion
Empirical evaluation shows that Clang Static Analyzer cannot replace dynamic fuzzing and sanitizers for cross-TU buffer overflows dispatched through function-pointer tables such as `CVE-2018-19664`. Nevertheless, CSA remains essential for lightweight codebase-wide auditing (`210 MB` RSS), pinpointing real API defects outside CLI fuzzing harnesses (`CSA-0404` and `CSA-0405` in `turbojpeg.c`), enabling a regression-safe 3-hunk fix verified across `151/151` `CTest` cases, cutting false-positive noise by `91.2%` when tuned for Linux/`glibc`, and pairing naturally with `ESBMC` slice proofs on critical patches.

### 8.2. References
1. LLVM Project — Clang Static Analyzer Official Documentation: *Checker Developer Manual & Available Checkers*, https://clang-analyzer.llvm.org/available_checks.html.
2. libjpeg-turbo Security Advisories & Issue Tracker: `CVE-2018-19664` (*Heap buffer over-read in `put_pixel_rows` (`wrbmp.c`) when `-bmp -colors 256` on CMYK JPEG*), GitHub commit history between tags `2.0.1` and `2.0.2`, https://github.com/libjpeg-turbo/libjpeg-turbo.
3. NIST National Vulnerability Database: *CVE-2018-19664 Entry*, https://nvd.nist.gov/vuln/detail/CVE-2018-19664.
4. Rice, H. G. (1953): *"Classes of Recursively Enumerable Sets and Their Decision Problems"*, Transactions of the American Mathematical Society, Vol. 74, pp. 358–366.
5. Seward, J. & Nethercote, N. (2005): *Using Valgrind to detect undefined value errors with bit-precision*, USENIX Annual Technical Conference (`Memcheck` 3.22.0).
6. Gadelha, M. R. et al. — ESBMC Project (`v8.8.0`): *Efficient SMT-Based Context-Bounded Model Checker for C/C++ Programs*, https://github.com/esbmc/esbmc.
7. MITRE CWE Database: `CWE-125` (Out-of-bounds Read), `CWE-401` (Missing Release of Memory after Effective Lifetime), `CWE-457` (Use of Uninitialized Variable), `CWE-787` (Out-of-bounds Write).
