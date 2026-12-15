# Controlled FP Ablation Study (`csa_unified` Sensitivity Analysis)

| Configuration | Time | RAM | Unique | Reduction | TP-Sec | TP-Qual | FP | Overall TP % | NullDeref | ArrayBoundV2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1. Unified Profile (All Checkers) | 104.91s | 210.0 MB | 547 | -0.0% | 2 | 18 | 527 | 3.66% | 26 | 33 |
| 2. - Disable C11 Annex K (*_s) | 95.75s | 209.7 MB | 103 | -81.2% | 2 | 16 | 85 | 17.48% | 26 | 33 |
| 3. - Disable C11 + ERREXIT noreturn | 80.0s | 209.71 MB | 48 | -91.2% | 2 | 16 | 30 | 37.50% | 3 | 9 |
