# Static Security Analysis of `libjpeg-turbo 2.0.1`

Empirical static security analysis, false-positive ablation, runtime proof-of-concept validation, detection-boundary isolation, cross-version diffing (`2.0.1` vs. `2.0.2`), and Bounded Model Checking (`ESBMC v8.8.0`) on `libjpeg-turbo 2.0.1`, centered around `CVE-2018-19664` (`wrbmp.c`) and the TurboJPEG C API.

- **Full Technical Report**: [`report/Static_Analysis_Report.md`](report/Static_Analysis_Report.md) · [`report/Static_Analysis_Report.docx`](report/Static_Analysis_Report.docx)
- **Build & Setup Guide**: [`README_setup.md`](README_setup.md)
- **Vietnamese Companion Guide**: [`README_static.md`](README_static.md)

---

## Key Experimental Findings

| Experiment | Verified Outcome | Evidence |
|---|---|---|
| **Baseline `csa_unified` (`2.0.1`)** | `794` raw diagnostics across `143` `.plist` files (`459` individual HTML reports + `88` merged) → **`547`** unique alerts (`104.91s`, `210.00 MB` max RSS); **`151/151`** `CTest` passed (`47.57s`, shared-only equivalent to `302/302` static+shared) | [`summary_stats.md`](results/static/summary_stats.md) |
| **100% Alert Triage & Precision** | `547/547` triaged (`0` unknown): `2 TP-Security`, `18 TP-Quality`, `527 FP` (`96.34%`). `unix.Malloc` (`1/1`) and `core.uninitialized.Assign` (`1/1`) achieved `100%` security precision; `deadcode.DeadStores` achieved `100%` code-quality precision (`16/16`) | [`per_checker_precision.md`](results/static/per_checker_precision.md) |
| **Dynamic PoC, Valgrind & Patch** | `CSA-0405` (`turbojpeg.c:691`) leaked uninitialized stack data (`0xdeadbeef -> 0xcafebabecafed00d`) under `-Wl,-z,now`; Valgrind `3.22.0` reported **`97 errors from 14 contexts`**. `CSA-0404` (`turbojpeg.c:651`) verified as a **`Latent Defect`** (*Potential: High · Runtime 2.0.1: Low*). Minimal 3-hunk patch cleared both alerts (`0` errors, `151/151` `CTest` passed in `137.88s`) | [`poc_summary.md`](results/static/poc_verification/poc_summary.md) |
| **Controlled FP Ablation** | `547` → `103` (`-81.2%` disabling C11 Annex K) → **`48`** (**`-91.2%`** adding `__builtin_unreachable()` to `ERREXIT*` macros); overall precision rose from `3.66%` to **`37.50%`** while keeping `2/2` `TP-Security` | [`ablation_summary.md`](results/static/ablation_summary.md) |
| **Synthetic 5-Case Boundary** | **`3/5` (`60.0%`)** detected (`ArrayBoundV2`): intra-function (`A`), intra-TU direct (`B1`), and intra-TU `volatile` callback (`B2`) detected; cross-TU direct (`C1`) and cross-TU callback (`C2`) missed — confirming per-TU isolation (`CTU=OFF`) as the primary bottleneck explaining `0` CSA alerts for `CVE-2018-19664` | [`injection_results.md`](results/static/synthetic_injection/injection_results.md) |
| **Cross-Version `2.0.1` vs `2.0.2`** | Scanning `2.0.2` produced `+0` delta (`794` raw → `547` unique, `wrbmp.c` `6 -> 6`; `CSA-0404/0405` shifted to lines `668/708`). 3-run `--parallel 4` benchmark: `2.0.1` min `268.13s` (median `354.74s`) vs `2.0.2` min `268.70s` (median `270.20s`), `151/151` `CTest` passed (`139.08s` vs `135.61s`) | [`diff_201_202.md`](results/static/v202_comparison/diff_201_202.md) · [`walltime_benchmark_3x.md`](results/static/v202_comparison/walltime_benchmark_3x.md) |
| **`ESBMC v8.8.0` vs CSA** | Solved **`5/5`** synthetic cases (`0.64–0.70s`, `~97 MB` RSS) and verified both `turbojpeg` patch slices (`0.64–0.73s`); hit **`TIMEOUT`** (`45.19s`, `1292.34 MB` RSS, `882/2,505` VCCs unsolved) on production `djpeg.c + wrbmp.c` | [`esbmc_summary.md`](results/static/esbmc_comparison/esbmc_summary.md) |

---

## Repository Structure

```text
.
├── README.md                          # Project overview, key findings, and reproducibility guide
├── README_setup.md                    # Standalone Linux CMake + ASan build instructions
├── README_static.md                   # Vietnamese companion summary and reproduction guide
├── report/
│   ├── Static_Analysis_Report.md      # Canonical technical report (Markdown)
│   └── Static_Analysis_Report.docx    # Minimalist academic A4 Word export
├── scripts/
│   ├── run_csa.sh                     # Unified CSA baseline (2.0.1) + CTest
│   ├── run_ablation.sh                # 2-step FP ablation (no-C11, ERREXIT noreturn)
│   ├── run_poc_and_patch.sh           # -Wl,-z,now PoC + Valgrind + ASan/LSan + patch + CTest
│   ├── run_csa_202.sh                 # Cross-version CSA scan on 2.0.2
│   ├── run_walltime_3x.sh             # Alternating 3-run --parallel 4 wall-time benchmark
│   ├── run_synthetic_injection.sh     # 5-case OOB injection (A, B1, B2, C1, C2)
│   ├── run_esbmc_comparison.sh        # ESBMC v8.8.0 vs CSA verification harness
│   ├── poc_turbojpeg_csa.c            # Controlled C PoC for CSA-0404 and CSA-0405
│   ├── parse_csa_plist.py             # XML .plist parser, deduplication, and CSV/MD export
│   ├── analyze_ablation.py            # Ablation aggregator
│   ├── compare_201_202.py             # Cross-version diff & wall-time parser
│   ├── analyze_synthetic.py           # Synthetic 5-case .plist parser
│   ├── analyze_esbmc.py               # ESBMC log parser
│   └── export_report_docx.py          # Markdown-to-DOCX generator
└── results/static/
    ├── scope_and_rubric.md            # 3-tier scan scope & 100% triage rubric
    ├── environment_csa.md             # Toolchain, CMake flags, and hardware metadata
    ├── cve_2018_19664_csa_check.md    # Root-cause trace for CSA miss on CVE-2018-19664
    ├── warnings.csv                   # Deduplicated 547 alerts with full triage labels
    ├── warnings_raw.csv               # All 794 raw .plist diagnostics
    ├── csa_unified/                   # 143 .plist outputs, compile_commands.json, logs
    ├── ablation/                      # Ablation .plist outputs and logs
    ├── poc_verification/              # turbojpeg_minimal.patch, Valgrind/ASan/CTest logs
    ├── v202_comparison/               # 2.0.2 .plist outputs, source diffs, 3-run timing logs
    ├── synthetic_injection/           # Synthetic OOB diffs and .plist results
    ├── esbmc_comparison/              # ESBMC v8.8.0 logs and JSON/Markdown summary
    └── screenshots/                   # Verification screenshots embedded in the report
```

*Note*: Upstream third-party source archives (`libjpeg-turbo-2.0.1.zip`, `libjpeg-turbo-2.0.2.tar.gz`), unpacked `libjpeg-turbo-2.0.1/`, compiled Linux ELF binaries, and auto-generated `scan-build` `report-*.html` dumps (`~374 MB`) are excluded via [`.gitignore`](.gitignore). The `.plist` XML files and `index.html` manifests are preserved so all Python analysis scripts run offline without re-scanning.

---

## Reproducibility

### 1. Target Source Verification
Place clean upstream archives of `libjpeg-turbo` in `${HOME}/csa_work/` and verify SHA-256 digests:
- `libjpeg-turbo-2.0.1.zip`: `dab9f12655d244b9f8e6c88fcedf4b109560b7b2c5429b85e92792008a28954b`
- `libjpeg-turbo-2.0.2.tar.gz`: `b45255bd476c19c7c6b198c07c0487e8b8536373b82f2b38346b32b4fa7bb942`

### 2. Prerequisites (Linux x86_64)
- `Ubuntu 24.04` (or compatible x86_64 Linux), `clang 18.1.3`, `scan-build`, `cmake 3.28+`, `make`, `python3`, `valgrind 3.22.0` (with matching `libc6-dbg`), and `esbmc 8.8.0` placed at `${HOME}/csa_work/tools/esbmc/bin/esbmc`.

### 3. Execute Analysis Pipeline
Copy `scripts/` to `${HOME}/csa_work/scripts/` and run:

```bash
sed -i 's/\r$//' "${HOME}/csa_work/scripts/"*.sh
bash "${HOME}/csa_work/scripts/run_csa.sh"
bash "${HOME}/csa_work/scripts/run_ablation.sh"
bash "${HOME}/csa_work/scripts/run_poc_and_patch.sh"
bash "${HOME}/csa_work/scripts/run_csa_202.sh"
bash "${HOME}/csa_work/scripts/run_walltime_3x.sh"
bash "${HOME}/csa_work/scripts/run_synthetic_injection.sh"
bash "${HOME}/csa_work/scripts/run_esbmc_comparison.sh"
```

### 4. Re-parse Stored `.plist` and Log Artifacts (No VM Required)
From the repository root (Python 3.10+):

```bash
python scripts/parse_csa_plist.py
python scripts/analyze_ablation.py
python scripts/compare_201_202.py
python scripts/analyze_synthetic.py
python scripts/analyze_esbmc.py
```

---

## Academic & Responsible Use Note

All experiments evaluate the historical `libjpeg-turbo 2.0.1` release for academic software security analysis. `CVE-2018-19664` was patched upstream in `libjpeg-turbo 2.0.2`; the controlled PoC harness (`poc_turbojpeg_csa.c`) and synthetic injection diffs are strictly intended for defensive verification and static analyzer benchmarking in isolated environments.
