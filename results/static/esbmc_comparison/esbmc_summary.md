# ESBMC (ESBMC version 8.8.0 64-bit x86_64 linux) vs Clang Static Analyzer Comparison

| Target Case | Scope / Purpose | ESBMC Verdict | Wall Time (s) | Max RSS (MB) | Details |
|---|---|---|---:|---:|---|
| Synthetic Case A | Single function OOB write | **VERIFICATION FAILED** | 0.64 | 97.32 | array bounds violated: array `small_buf' upper bound (CWE-121, CWE-125, CWE-129, CWE-131, CWE-193, CWE-787) |
| Synthetic Case B1 | Intra-TU direct call OOB write | **VERIFICATION FAILED** | 0.67 | 97.07 | dereference failure: array bounds violated (CWE-121, CWE-125, CWE-129, CWE-131, CWE-193, CWE-787) |
| Synthetic Case B2 | Intra-TU volatile function pointer OOB write | **VERIFICATION FAILED** | 0.70 | 97.32 | dereference failure: array bounds violated (CWE-121, CWE-125, CWE-129, CWE-131, CWE-193, CWE-787) |
| Synthetic Case C1 | Cross-TU direct call OOB write | **VERIFICATION FAILED** | 0.65 | 97.31 | dereference failure: array bounds violated (CWE-121, CWE-125, CWE-129, CWE-131, CWE-193, CWE-787) |
| Synthetic Case C2 | Cross-TU volatile function pointer OOB write | **VERIFICATION FAILED** | 0.64 | 97.32 | dereference failure: array bounds violated (CWE-121, CWE-125, CWE-129, CWE-131, CWE-193, CWE-787) |
| TurboJPEG Slice CSA-0404 (Unpatched) | Latent early return leaking row_pointer | **VERIFICATION FAILED** | 0.73 | 96.19 | dereference failure: forgotten memory: dynamic_1_array (CWE-401) |
| TurboJPEG Slice CSA-0404 (Patched) | Patched bailout freeing row_pointer | **VERIFICATION SUCCESSFUL** | 0.72 | 96.45 | All checked properties held under BMC bound |
| TurboJPEG Slice CSA-0405 (Unpatched) | Uninitialized stack size read/assign | **VERIFICATION FAILED** | 0.67 | 96.55 | assertion retval == 0 || out_size == 0xDEADBEEFUL |
| TurboJPEG Slice CSA-0405 (Patched) | Guarded *jpegSize with size = 0 | **VERIFICATION SUCCESSFUL** | 0.64 | 96.38 | All checked properties held under BMC bound |
| Real libjpeg-turbo 2.0.1 (djpeg.c + wrbmp.c) | Production multi-file target (--unwind 2 --timeout 45s) | **TIMEOUT** | 45.19 | 1292.34 | Exceeded 45s solver/BMC budget |
