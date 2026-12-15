# PoC Verification & Minimal Patch for `CSA-0404` and `CSA-0405`

## 1. Objective
Empirically verify the runtime behavior of both `TP-Security` findings identified by CSA in `libjpeg-turbo 2.0.1` (`turbojpeg.c`) and demonstrate that a minimal 3-hunk patch eliminates both defects without regressions across `151/151` `CTest` checks.

## 2. Controlled PoC Mechanism & Results ([`scripts/poc_turbojpeg_csa.c`](../../../scripts/poc_turbojpeg_csa.c))

### `CSA-0405` (`turbojpeg.c:691` — `core.uninitialized.Assign`)
- **Root Cause**: In `tjCompress()`, local variable `unsigned long size;` (line `679`) is declared uninitialized. Passing an invalid `pixelSize = 2` causes `getPixelFormat(2, flags)` to return `-1` (`TJPF_UNKNOWN`), making `tjCompress2()` return `-1` before initializing `*jpegSize`. Line `691` nevertheless executes `*jpegSize = size;` unconditionally, exposing uninitialized stack memory to the caller.
- **Unpatched `2.0.1` Results (linked with `-Wl,-z,now` to disable lazy PLT resolution overwriting the stack)**:
  - Caller sentinel `out_size = 0xdeadbeef` with `0xCAFEBABECAFED00D` poisoned onto the stack frame before `tjCompress()`.
  - `poc_unpatched_norm` output: `[TEST CSA-0405] rc=-1 sentinel=0xdeadbeef out_size=0xcafebabecafed00d modified=YES (UNINIT OVERWRITE)` — uninitialized stack data overwrote `*jpegSize` despite the `-1` error return.
  - **Valgrind `3.22.0 Memcheck`** (`--track-origins=yes --leak-check=full`, `poc_unpatched_vg` with a `16 KB` deep stack spacer below `tjInitCompress()`): reported **`97 errors from 14 contexts`**, flagging **`Use of uninitialised value of size 8`** and **`Conditional jump or move depends on uninitialised value(s)`** at `poc_turbojpeg_csa.c:64` & `:71`.
  - AddressSanitizer (`detect_leaks=1`): no crash or heap leak reported.

### `CSA-0404` (`turbojpeg.c:651` — `unix.Malloc`)
- **Root Cause & Dead-Branch Analysis**: In `tjCompress2()`, `setCompDefaults(...) == -1` executes `return -1;` directly instead of `goto bailout;`, bypassing `free(row_pointer)`. Source inspection of `setCompDefaults()` (`turbojpeg.c:236-302`) shows `retval` remains `0` and all error branches currently exit via `THROW()` (`longjmp` back to `setjmp` at line `632`, which jumps to `bailout`).
- **Unpatched `2.0.1` Results & Classification**:
  - Invoking `tjCompress2()` with `jpegSubsamp = -1` and `jpegQual = 101` under LeakSanitizer (`ASAN_OPTIONS=detect_leaks=1`) and Valgrind `--leak-check=full` yielded `rc=-1` with **0 bytes leaked** (`4 allocs, 4 frees, 7,735 bytes allocated`).
  - **Classification**: **`Latent Defect (Potential: High · Effective Runtime in 2.0.1: Low)`** (*defensive hardening*). Safe at runtime in `2.0.1` only because `setCompDefaults()` relies on `longjmp`; if future maintenance introduces a direct `return -1;` in `setCompDefaults()`, `row_pointer` leaks immediately (confirmed on the control slice by `ESBMC v8.8.0`, `CWE-401`).

## 3. Minimal 3-Hunk Patch ([`turbojpeg_minimal.patch`](turbojpeg_minimal.patch)) & Verification

```diff
-  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1)
-    return -1;
+  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1) {
+    retval = -1;
+    goto bailout;
+  }
...
-  unsigned long size;
+  unsigned long size = 0;
...
-  *jpegSize = size;
+  if (retval == 0) *jpegSize = size;
```

| Verification Metric | Unpatched `2.0.1` | Minimal Patch (Isolated Copy) |
|---|---|---|
| Runtime `CSA-0405` (`out_size`, `-Wl,-z,now`) | `0xdeadbeef -> 0xcafebabecafed00d` (`UNINIT OVERWRITE`) | `0xdeadbeef -> 0xdeadbeef` (`PRESERVED`) |
| Valgrind `3.22.0` (`--track-origins=yes`) | **`97 errors from 14 contexts`** | **`0 errors from 0 contexts`** (`0 bytes leaked`) |
| Runtime `CSA-0404` (LSan `detect_leaks=1`) | `0 bytes leaked` (`Latent Defect`) | `0 bytes leaked` (routed via `goto bailout`) |
| `scan-build` at `turbojpeg.c:651 / 691` | `2` `TP-Security` alerts | **`0` alerts** |
| Regression `CTest` (`-g -O0`) | `151/151 Passed` (`137.27s`) | **`151/151 Passed` (`137.88s`)** |
