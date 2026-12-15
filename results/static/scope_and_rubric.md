# Scan Scope & Alert Triage Rubric

- **Target Software**: `libjpeg-turbo 2.0.1` (cross-checked against `2.0.2`)
- **Primary Analyzer**: Clang Static Analyzer (`scan-build` / `clang 18.1.3`)
- **Cross-Verification Tools**: `Valgrind 3.22.0` (`Memcheck`), `ASan/LSan`, `ESBMC v8.8.0`

---

## 1. Three-Tier Scan Scope

When compiled on `x86_64` Linux (`Ubuntu 24.04.5 LTS`) with `-DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF` (`151/151` shared `CTest` checks, avoiding duplicate static-library target builds that yield `302/302` paired runs), all C Translation Units (TUs) are grouped into three triage tiers covering **100% (`547/547`)** of unique alerts:

| Tier | Source Scope | Purpose & Triage Outcome |
|---|---|---|
| **Tier 1 (`Tier1-djpeg`)** | `djpeg.c`, `wrbmp.c`, `cdjpeg.c`, `rdcolmap.c`, `rdswitch.c`, `wrgif.c`, `wrppm.c`, `wrtarga.c` (`8` files) | Directly matches the `djpeg -bmp -colors 256` target and `CVE-2018-19664` scope. 100% triaged (`92` unique alerts → `0 TP-Security`, `1 TP-Quality`, `91 FP`). |
| **Tier 2 (`Tier2-core-decoder`)** | `jd*.c` (`jdmarker.c`, `jdmaster.c`, `jdhuff.c`, `jdphuff.c`, `jdarith.c`, `jdcolor.c`, `jdcoefct.c`, `jdsample.c`, ...), `jquant1.c`, `jquant2.c`, `jidct*.c`, `jmemmgr.c`, `jmemnobs.c`, `jerror.c`, `jutils.c`, `jaricom.c`, `jcomapi.c`, `jsimd_none.c`, `jstdhuff.c` | Handles untrusted JPEG bitstream parsing and internal memory management. 100% triaged (`63` unique alerts → `0 TP-Security`, `2 TP-Quality` at `jerror.c:192,194`, `61 FP`). |
| **Tier 3 (`Tier3-other`)** | Compression core (`jc*.c`, `jfdct*.c`), `cjpeg` (`cjpeg.c`, `rdbmp.c`, `rdtarga.c`, `rdppm.c`, `rdgif.c`), `jpegtran` (`jpegtran.c`, `transupp.c`), `turbojpeg.c`, `rdjpgcom.c`, `wrjpgcom.c`, test/benchmark suites (`tjunittest.c`, `tjbench.c`, `tjexample.c`, `jcstest.c`, `md5/*`) | Full codebase coverage (notably `turbojpeg.c` and `rdtarga.c`). 100% triaged (`392` unique alerts → `2 TP-Security` in `turbojpeg.c`, `15 TP-Quality`, `375 FP`). |

### Out-of-Scope Components (Excluded by Design)
- **`simd/` (NASM/YASM assembly and architecture-specific SIMD intrinsics)**: CSA analyzes C/C++ only. Passing `-DWITH_SIMD=OFF` forces execution through pure C fallback paths (`jsimd_none.c`, standard C color/IDCT routines) so no source coverage is lost.
- **`java/` (`turbojpeg-jni.c`, Java wrapper)**: `-DWITH_JAVA=ON` is disabled because the evaluation scope targets the native C library and `djpeg` CLI.
- **`rdrle.c`, `wrrle.c`**: Excluded from the default Linux CMake build configuration.

---

## 2. Unified Profile (`csa_unified`), `.plist` Parsing, and Deduplication

All baseline measurements use a single unified profile combining `scan-build` default checkers with 10 security/alpha checkers:

| Profile | CMake Flags | Enabled Checkers | Measurement Goal |
|---|---|---|---|
| **`csa_unified`** | `-DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF` | Default checkers (`core.*`, `unix.Malloc`, `deadcode.DeadStores`, `security.insecureAPI.UncheckedReturn`, ...) + **10 added checkers**: `optin.portability.UnixAPI`, `security.insecureAPI.DeprecatedOrUnsafeBufferHandling`, `security.insecureAPI.strcpy`, `security.insecureAPI.rand`, `alpha.security.ArrayBoundV2`, `alpha.security.MallocOverflow`, `alpha.security.taint.TaintPropagation`, `alpha.core.SizeofPtr`, `alpha.unix.cstring.OutOfBounds`, `alpha.unix.cstring.BufferOverlap` | Measure memory/taint bug detection coverage, false-positive cost, runtime memory/time footprint, and multi-version repeatability. |

**Reconciling `459` vs. `794` vs. `547`**:
- `scan-build` generated **`143` `.plist` files** containing **`794` raw diagnostics** ([`warnings_raw.csv`](warnings_raw.csv)).
- [`scripts/parse_csa_plist.py`](../../scripts/parse_csa_plist.py) deduplicates by `(profile, file, line, col, checker, description)`, producing **`547` unique alerts** ([`warnings.csv`](warnings.csv)) after removing `247` cross-target duplicates.
- The terminal summary (`459 bugs found`) counts only diagnostics carrying `HTMLDiagnostics_files` (`459` individual HTML reports); the remaining **`88` unique alerts** (`73` repeated `DeprecatedOrUnsafeBufferHandling` calls within the same function such as `fprintf`/`sscanf`, `10` `ArrayBoundV2`, `4` `DeadStores`, `1` `NonNullParamChecker`) are merged by `scan-build` without emitting separate HTML pages (`459 + 88 = 547`).

---

## 3. Triage Rubric (`triage_label`) and False-Positive Root Causes

### Triage Categories (`547/547` Complete)
1. **`TP-Security`** *(True Positive — Security Risk, `2/547`)*: Verified memory/API defects backed by source review, PoC/Valgrind/LSan, and ESBMC slices: **`CSA-0404`** (`turbojpeg.c:651` — *Latent Defect (Potential: High · Effective Runtime in 2.0.1: Low)*) and **`CSA-0405`** (`turbojpeg.c:691` — uninitialized stack overwrite of `*jpegSize`).
2. **`TP-Quality`** *(True Positive — Code Quality / Hardening, `18/547`)*: `16` genuine redundant assignments (`deadcode.DeadStores`) plus `2` internal `sprintf` calls (`jerror.c:192,194` — `CSA-0138`, `CSA-0139`, statically bounded below `200` bytes).
3. **`FP`** *(False Positive, `527/547`)*: Over-approximation across unmodeled `ERREXIT*`/`longjmp`, Linux `glibc` `<ctype.h>` + taint, or C11 Annex K `*_s` mismatch.

### Root-Cause Summary Across All `14` Active Checkers

| Checker Group (`14` active checkers, total `547`) | Count | Representative Locations | Technical Triage Basis |
|---|---:|---|---|
| `security.insecureAPI.DeprecatedOrUnsafeBufferHandling` | `444` (`442 FP`, `2 TP-Quality`) | `jerror.c:192,194`, `djpeg.c`, `turbojpeg.c`, `rdswitch.c` | Enforces C11 Annex K (`*_s`), unsupported natively on GNU `glibc`. Exception `jerror.c:192,194` (`CSA-0138`, `CSA-0139`): `jpeglib.h` bounds `buffer` to `JMSG_LENGTH_MAX = 200` bytes and `msg_parm.s` to `JMSG_STR_PARM_MAX = 80` bytes (`<= 199` bytes written), classified as `TP-Quality (Low)`. |
| `alpha.security.ArrayBoundV2` | `33` (`33 FP`) | `rdswitch.c:56`, `rdjpgcom.c:254`, `jchuff.c`, `jdphuff.c` | Conservative index reasoning on loops or `<ctype.h>` macros (`(*__ctype_b_loc())[ch]`) combined with `TaintPropagation` even after `ch == EOF` checks. |
| `core.NullDereference` | `26` (`26 FP`) | `djpeg.c:676`, `jmemmgr.c`, `jdapistd.c`, `jdicc.c` | Execution continues past indirect `ERREXIT*` / `longjmp` error handlers lacking `noreturn` annotations (`ablation_noc11_noreturn` confirms `26 -> 3`, `-88.5%`). |
| `deadcode.DeadStores` | `16` (`16 TP-Quality`, `0 FP`) | `djpeg.c:638`, `jcdctmgr.c:106`, `turbojpeg.c:1261,1606`, `jcarith.c` | All `16/16` (`100%`) are unread value assignments (non-security code-quality defects). |
| `alpha.security.MallocOverflow` | `9` (`9 FP`) | `turbojpeg.c:629,765,785,801,989,1271,1432,1450,1638` | Flags integer multiplication before `malloc(n * sizeof(...))` despite prior dimension checks (`width, height > 0`) on 64-bit `LP64` `size_t`. |
| `core.NonNullParamChecker` / `DivideZero` / `strcpy` / `BitwiseShift` / `UndefinedBinaryOperatorResult` / `uninitialized.Branch` / `StdCLibraryFunctions` | `17` (`17 FP`: `5+3+3+2+2+1+1`) | `jdhuff.c:462,585`, `jcparam.c`, `cjpeg.c`, `wrjpgcom.c` | Protected by Huffman bit-length invariants (`<= 15`), fixed string constants, or `ERREXIT*` exits. |
| `unix.Malloc` & `core.uninitialized.Assign` | `2` (`2 TP-Security`, `0 FP`) | **`turbojpeg.c:651` (`CSA-0404`)**, **`turbojpeg.c:691` (`CSA-0405`)** | `100%` security precision: `CSA-0404` (`Latent Defect: Potential High / Runtime 2.0.1 Low`), `CSA-0405` (confirmed runtime stack leak `0xdeadbeef -> 0xcafebabecafed00d`). |

### Severity Scale
- **`High`**: Potential memory leak or invalid memory access along a source-level branch (`CSA-0404`, *Potential High* structurally while *Effective Runtime Risk* in `2.0.1` is *Low*).
- **`Medium`**: Uninitialized stack data exposed via output pointer on error return (`CSA-0405`).
- **`Low`**: Defensive hardening items (`jerror.c:192,194` bounded `sprintf`, `DeadStores`).
- **`Info`**: False positives (`FP`) with no runtime safety impact.
