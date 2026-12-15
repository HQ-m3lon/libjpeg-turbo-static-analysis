# Controlled 3-Run Median Wall-Time Benchmark (`2.0.1` vs `2.0.2`, `--parallel 4`)

| Version | Run | Wall Time (s) | User (s) | Sys (s) | %CPU | Max RSS (MB) | Invol. Ctx Switches | Plist |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `2.0.1` | Run 1 | 412.54 | 1474.39 | 121.25 | 386% | 209.84 | 114,852 | 143 |
| `2.0.1` | Run 2 | 354.74 | 1261.35 | 94.97 | 382% | 210.16 | 101,764 | 143 |
| `2.0.1` | Run 3 | 268.13 | 966.52 | 62.18 | 383% | 210.25 | 82,134 | 143 |
| `2.0.2` | Run 1 | 429.31 | 1509.30 | 128.43 | 381% | 210.25 | 116,518 | 143 |
| `2.0.2` | Run 2 | 268.70 | 959.77 | 59.67 | 379% | 210.25 | 81,537 | 143 |
| `2.0.2` | Run 3 | 270.20 | 965.87 | 61.80 | 380% | 210.09 | 81,408 | 143 |

## Summary (Median / Min-Max)

| Metric | `libjpeg-turbo 2.0.1` | `libjpeg-turbo 2.0.2` |
|---|---:|---:|
| Median Wall Time (s) | 354.74 | 270.20 |
| Min-Max Wall Time (s) | 268.13 - 412.54 | 268.70 - 429.31 |
| Median User Time (s) | 1261.35 | 965.87 |
| Median %CPU (4 vCPU) | 383% | 380% |
| Median Max RSS (MB) | 210.16 | 210.25 |
| Median Invol. Ctx Switches | 101,764 | 81,537 |

## Back-to-Back CTest (151 shared tests)

- `2.0.1`: `100% tests passed, 0 tests failed out of 151` (wall=139.08s, CTest real=139.04s)
- `2.0.2`: `100% tests passed, 0 tests failed out of 151` (wall=135.61s, CTest real=135.59s)

## Note on Earlier Single-Run Outlier (`354.80s`)
- Baseline initial single run: `2.0.1` took `104.91s` (`3,966` involuntary ctx switches) while initial `2.0.2` single run hit `354.8s` (`124,090` involuntary ctx switches — 31.3x preemption during host load) despite identical RSS (`215,032 KB` vs `215,036 KB`). Repeating 3x on idle VM isolates true analyzer throughput.
