# Per-Checker Precision & False Positive Rate (`csa_unified`, 100% Triaged)

| Checker | Group | Unique | TP-Security | TP-Quality | FP | Security Precision | Overall TP Rate | FP Rate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `security.insecureAPI.DeprecatedOrUnsafeBufferHandling` | Added (Extended) | 444 | 0 | 2 | 442 | 0.00% | 0.45% | 99.55% |
| `alpha.security.ArrayBoundV2` | Added (Extended) | 33 | 0 | 0 | 33 | 0.00% | 0.00% | 100.00% |
| `core.NullDereference` | Default Baseline | 26 | 0 | 0 | 26 | 0.00% | 0.00% | 100.00% |
| `deadcode.DeadStores` | Default Baseline | 16 | 0 | 16 | 0 | 0.00% | 100.00% | 0.00% |
| `alpha.security.MallocOverflow` | Added (Extended) | 9 | 0 | 0 | 9 | 0.00% | 0.00% | 100.00% |
| `core.NonNullParamChecker` | Default Baseline | 5 | 0 | 0 | 5 | 0.00% | 0.00% | 100.00% |
| `core.DivideZero` | Default Baseline | 3 | 0 | 0 | 3 | 0.00% | 0.00% | 100.00% |
| `security.insecureAPI.strcpy` | Added (Extended) | 3 | 0 | 0 | 3 | 0.00% | 0.00% | 100.00% |
| `core.BitwiseShift` | Default Baseline | 2 | 0 | 0 | 2 | 0.00% | 0.00% | 100.00% |
| `core.UndefinedBinaryOperatorResult` | Default Baseline | 2 | 0 | 0 | 2 | 0.00% | 0.00% | 100.00% |
| `core.uninitialized.Assign` | Default Baseline | 1 | 1 | 0 | 0 | 100.00% | 100.00% | 0.00% |
| `core.uninitialized.Branch` | Default Baseline | 1 | 0 | 0 | 1 | 0.00% | 0.00% | 100.00% |
| `unix.Malloc` | Default Baseline | 1 | 1 | 0 | 0 | 100.00% | 100.00% | 0.00% |
| `unix.StdCLibraryFunctions` | Default Baseline | 1 | 0 | 0 | 1 | 0.00% | 0.00% | 100.00% |
| **TOTAL (`14` active checkers)** | **All** | **547** | **2** | **18** | **527** | **0.37%** | **3.66%** | **96.34%** |
