# Verification of `CVE-2018-19664` with Clang Static Analyzer (`wrbmp.c`)

- **Benchmark Vulnerability**: `CVE-2018-19664` — Heap-based buffer over-read (`CWE-125`) in `put_pixel_rows()` (`wrbmp.c`), triggered by `djpeg -bmp -colors 256 -outfile /dev/null <input.jpg>`.
- **CSA Finding (`csa_unified` & both ablation runs)**: **0 alerts related to `CVE-2018-19664`**, even though [`compile_commands.json`](csa_unified/compile_commands.json) confirms `-DBMP_SUPPORTED` is active during `wrbmp.c` analysis.

---

## 1. Alerts Along the `CVE-2018-19664` Execution Path

Verified against [`warnings.csv`](warnings.csv) (`csa_unified`):

| Source File | Alerts (`csa_unified`) | Triage Breakdown | Related to `CVE-2018-19664`? |
|---|---:|---|---|
| `wrbmp.c` | **6** | All 6 are C11 `memcpy`/`memset` warnings at lines `124, 196, 261, 262, 332, 333` (`FP`) | **No** (`0` warnings at lines `142–148` and `509–532`) |
| `djpeg.c` | **64** | `CSA-0058` dead store (`638`, `TP-Quality`), `CSA-0059` null deref (`676`, `FP`), `62` C11 `fprintf`/`sscanf` warnings (`FP`) | **No** |
| `jdmaster.c` | **3** | `3` C11 `memset`/`memcpy` warnings at lines `432, 441, 443` (`FP`) | **No** |

---

## 2. Three-File Vulnerability Chain & Why CSA Misses It

1. **Bug Chain in `libjpeg-turbo 2.0.1`**: `djpeg.c:239–240` (`-colors 256` sets `quantize_colors = TRUE`) → `wrbmp.c:509–511` (`JCS_CMYK` branch assigns `put_pixel_rows` without checking `quantize_colors`) → `jdmaster.c:368–369` (`output_components = 1`) → `wrbmp.c:529–532` (allocates `1 byte/pixel` row buffer) → `wrbmp.c:142–148` (`put_pixel_rows` reads `4 bytes/pixel` from `inptr` → Over-read `CWE-125`).
2. **Root Causes of the False Negative in CSA**:
   - **Per-Translation-Unit Isolation (`CTU=OFF`)**: `cinfo` state is configured across three separate `.c` Translation Units.
   - **Custom Allocator Dispatch**: The row buffer is allocated indirectly via `(*cinfo->mem->alloc_sarray)` implemented in `jmemmgr.c`.
   - **Indirect Function-Pointer Callback**: `djpeg.c:762` invokes `(*dest_mgr->put_pixel_rows)`, decoupling `put_pixel_rows` from the allocation site in `jinit_write_bmp`.

---

## 3. Contrast With Real Intra-TU Findings

Within the same `csa_unified` run, CSA reliably detected intra-TU API vulnerabilities in `turbojpeg.c`:
- **`CSA-0404` (`TP-Security`, High)** — `turbojpeg.c:651` (`unix.Malloc`, `CWE-401`): Potential leak of `row_pointer` when `setCompDefaults() == -1` returns `-1` instead of branching to `goto bailout;`.
- **`CSA-0405` (`TP-Security`, Medium)** — `turbojpeg.c:691` (`core.uninitialized.Assign`, `CWE-457`): Unconditional `*jpegSize = size;` leaks uninitialized stack memory when `tjCompress2()` returns `-1` early.
