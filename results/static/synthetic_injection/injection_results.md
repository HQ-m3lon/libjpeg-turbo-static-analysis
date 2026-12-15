# Controlled Synthetic Bug Injection Results (5-Case CSA Detection Boundary)

| Case | Scope | Location | CSA Result | Checker / Details |
|---|---|---|---|---|
| Case A (Intra-function OOB) | Single function (direct index) | `wrbmp.c:wrbmp_syn_case_a()` | **DETECTED** | alpha.security.ArrayBoundV2: Out of bound access to memory after the end of 'small_buf' |
| Case B1 (Intra-TU direct call OOB) | Cross-function direct call (same TU) | `wrbmp.c:wrbmp_syn_case_b1() -> wrbmp_syn_b1_callee()` | **DETECTED** | alpha.security.ArrayBoundV2: Out of bound access to memory after the end of 'small_buf' |
| Case B2 (Intra-TU indirect callback OOB) | Intra-TU via volatile function pointer | `wrbmp.c:wrbmp_syn_case_b2() -> (*cb)() -> wrbmp_syn_b2_callee()` | **DETECTED** | alpha.security.ArrayBoundV2: Out of bound access to memory after the end of 'small_buf' |
| Case C1 (Cross-TU direct call OOB) | Cross-TU direct call (djpeg.c -> wrbmp.c) | `djpeg.c:djpeg_syn_case_c1_caller() -> wrbmp.c:wrbmp_syn_c1_callee()` | **MISSED** | No diagnostic emitted (default per-TU scan-build boundary) |
| Case C2 (Cross-TU indirect callback OOB) | Cross-TU via volatile function pointer | `djpeg.c:djpeg_syn_case_c2_caller() -> (*cb)() -> wrbmp.c:wrbmp_syn_c2_callee()` | **MISSED** | No diagnostic emitted (cross-TU + opaque callback boundary) |
