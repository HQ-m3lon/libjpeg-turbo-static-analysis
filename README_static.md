# Hướng dẫn Phân tích Tĩnh (Clang Static Analyzer) — `libjpeg-turbo 2.0.1` vs `2.0.2`

> **English Documentation**: See [`README.md`](README.md) and the canonical technical report [`report/Static_Analysis_Report.md`](report/Static_Analysis_Report.md) ([DOCX](report/Static_Analysis_Report.docx)).

Tài liệu này tổng hợp cấu trúc thư mục, số liệu thực nghiệm và hướng dẫn tái lập toàn bộ các lượt chạy **Clang Static Analyzer (CSA)**, **Valgrind Memcheck**, **LeakSanitizer** và **ESBMC Bounded Model Checking** trong đồ án *Software Security Analysis* (HUST 2026.1).

---

## 1. Cấu trúc Thư mục Gọn Sạch

| Đường dẫn | Vai trò |
|---|---|
| `libjpeg-turbo-2.0.1/` *(ignored in Git)* | Mã nguồn gốc đối tượng phân tích (giữ nguyên không chỉnh sửa; SHA-256 zip: `dab9f12655d244b9f8e6c88fcedf4b109560b7b2c5429b85e92792008a28954b`) |
| [`scripts/run_csa.sh`](scripts/run_csa.sh) | Chạy hồ sơ chuẩn hợp nhất `csa_unified` (default + 10 security/alpha checkers) trên `2.0.1` + `CTest` |
| [`scripts/parse_csa_plist.py`](scripts/parse_csa_plist.py) | Phân tích 143 `.plist`, khử trùng lặp và xuất `warnings_raw.csv`, `warnings.csv`, `summary_stats.*`, `per_checker_precision.*` |
| [`scripts/run_ablation.sh`](scripts/run_ablation.sh), [`scripts/analyze_ablation.py`](scripts/analyze_ablation.py) | Thực nghiệm Ablation định lượng mức giảm FP (`csa_unified` → `noc11` → `noc11_noreturn`) |
| [`scripts/poc_turbojpeg_csa.c`](scripts/poc_turbojpeg_csa.c), [`scripts/run_poc_and_patch.sh`](scripts/run_poc_and_patch.sh) | Kiểm chứng runtime (`-Wl,-z,now` sentinel + `Valgrind 3.22.0` + `ASan/LSan`) và bản vá tối thiểu cho `CSA-0404` & `CSA-0405` |
| [`scripts/run_csa_202.sh`](scripts/run_csa_202.sh), [`scripts/run_walltime_3x.sh`](scripts/run_walltime_3x.sh), [`scripts/compare_201_202.py`](scripts/compare_201_202.py) | Quét đối chứng `2.0.2`, benchmark thời gian thực thi 3 vòng xen kẽ và so sánh sai khác |
| [`scripts/run_synthetic_injection.sh`](scripts/run_synthetic_injection.sh), [`scripts/analyze_synthetic.py`](scripts/analyze_synthetic.py) | Cài 5 lỗi OOB có kiểm soát (`A, B1, B2, C1, C2`) tách ranh giới Cross-TU và `volatile` callback |
| [`scripts/run_esbmc_comparison.sh`](scripts/run_esbmc_comparison.sh), [`scripts/analyze_esbmc.py`](scripts/analyze_esbmc.py) | Đối chứng Bounded Model Checking bằng `ESBMC v8.8.0` trên 5 case tổng hợp, lát cắt `turbojpeg` và `djpeg.c + wrbmp.c` thực tế |
| [`results/static/`](results/static/summary_stats.md) | Dữ liệu kết quả đã xác minh (`warnings.csv`, `per_checker_precision.*`, `ablation_summary.*`, `poc_verification/`, `v202_comparison/`, `synthetic_injection/`, `esbmc_comparison/`, `screenshots/`) |
| [`report/Static_Analysis_Report.md`](report/Static_Analysis_Report.md) | Báo cáo kỹ thuật hợp nhất cuối kỳ (bản Markdown và [`Static_Analysis_Report.docx`](report/Static_Analysis_Report.docx)) |

---

## 2. Kết quả Tổng hợp Đã Xác minh

| Hạng mục | Số liệu thực tế | Tệp chứng cứ chính |
|---|---|---|
| **Baseline `csa_unified` (`2.0.1`)** | `794` raw (`459` báo cáo HTML + `88` bị gộp = **`547`** unique: `TP-Sec=2`, `TP-Qual=18`, `FP=527`), `104.91s`, `210.00 MB`, `CTest 151/151` shared (`47.57s`, tương đương `302/302` nếu bật cả static+shared) | [`results/static/summary_stats.md`](results/static/summary_stats.md) |
| **Triage 100% & Precision** | `unix.Malloc` & `core.uninitialized.Assign` đạt **`100%`** Security Precision; `DeadStores` đạt **`100%`** TP-Quality (`16/16`); `jerror.c:192,194` xếp `TP-Quality (Low)` (`JMSG_LENGTH_MAX=200`, `JMSG_STR_PARM_MAX=80`) | [`results/static/per_checker_precision.md`](results/static/per_checker_precision.md) |
| **Ablation FP Reduction** | `547` → `103` (`-81.2%` khi tắt C11) → **`48`** (**`-91.2%`** khi thêm `ERREXIT noreturn`, nâng Overall TP `3.66% -> 37.50%`, giữ nguyên `2/2` TP-Sec) | [`results/static/ablation_summary.md`](results/static/ablation_summary.md) |
| **PoC, Valgrind `3.22.0` & Patch** | `CSA-0405` ghi đè `0xdeadbeef -> 0xcafebabecafed00d` (`-Wl,-z,now`), Valgrind bắt **`97 errors from 14 contexts`**; `CSA-0404` xác nhận **`Latent Defect`** (*Potential: High · Runtime 2.0.1: Low*). Sau vá: giữ `0xdeadbeef`, Valgrind **`0 errors`**, `0` CSA alerts tại `651/691`, `CTest 151/151 passed` (`137.88s`) | [`results/static/poc_verification/poc_summary.md`](results/static/poc_verification/poc_summary.md) |
| **Đối chứng `2.0.1` vs `2.0.2` (3-Run)** | `2.0.2` cho **`794` raw → `547` unique** (`+0`), `wrbmp.c 6 -> 6`; `CSA-0404/0405` còn ở `668/708`. Đo 3 vòng `--parallel 4` (`143` `.plist`/lượt): bản `2.0.1` đạt Min `268.13s` (Median `354.74s`), `2.0.2` đạt Min `268.70s` (Median `270.20s`), CTest back-to-back `139.08s` vs `135.61s` (`151/151`) | [`results/static/v202_comparison/walltime_benchmark_3x.md`](results/static/v202_comparison/walltime_benchmark_3x.md) |
| **Synthetic Injection (5 Case)** | **`3/5` (`60.0%`)**: Case `A` (nội hàm), Case `B1` (liên hàm trực tiếp cùng TU), Case `B2` (con trỏ `volatile` cùng TU) đều **DETECTED** (`ArrayBoundV2`); Case `C1` (gọi trực tiếp xuyên TU) và `C2` (xuyên TU + callback) đều **MISSED** | [`results/static/synthetic_injection/injection_results.md`](results/static/synthetic_injection/injection_results.md) |
| **ESBMC `v8.8.0` vs CSA** | ESBMC bắt **`5/5`** case tổng hợp (`0.64–0.70s`, `~97 MB`), bắt `CSA-0404` (`CWE-401`, `0.73s`) và `CSA-0405` với hậu điều kiện `assert` (`0.67s`); nhưng **`TIMEOUT`** (`45.19s`, `1292.34 MB`) trên `djpeg.c + wrbmp.c` thực tế (`882` VCC chưa giải xong + mất target callback `*dest_mgr->put_pixel_rows`) | [`results/static/esbmc_comparison/esbmc_summary.md`](results/static/esbmc_comparison/esbmc_summary.md) |

---

## 3. Hướng dẫn Tái lập Thực nghiệm trên Linux (`x86_64`)

### Môi trường yêu cầu
- `Ubuntu 24.04.5 LTS` (`x86_64`), `clang 18.1.3`, `scan-build`, `cmake 3.28.3`, `python3`, `time`, cộng `valgrind 3.22.0` (kèm `libc6-dbg`) và `esbmc 8.8.0` trong `${HOME}/csa_work/tools/`.
- Đảm bảo thư mục làm việc là `${HOME}/csa_work/` (không chứa dấu cách) và đã đặt sẵn `libjpeg-turbo-2.0.1.zip` cùng `libjpeg-turbo-2.0.2.tar.gz`.

### Các bước chạy lại
```bash
sed -i 's/\r$//' "${HOME}/csa_work/scripts/"*.sh
bash "${HOME}/csa_work/scripts/run_csa.sh"                 # Baseline csa_unified (2.0.1)
bash "${HOME}/csa_work/scripts/run_ablation.sh"            # 2 phép thử Ablation giảm FP
bash "${HOME}/csa_work/scripts/run_poc_and_patch.sh"       # -Wl,-z,now + Valgrind + ASan/LSan + patch + CTest
bash "${HOME}/csa_work/scripts/run_csa_202.sh"             # Quét bản 2.0.2 + CTest
bash "${HOME}/csa_work/scripts/run_walltime_3x.sh"         # Benchmark 3 vòng xen kẽ 2.0.1 vs 2.0.2
bash "${HOME}/csa_work/scripts/run_synthetic_injection.sh" # Cài 5 lỗi OOB (A, B1, B2, C1, C2)
bash "${HOME}/csa_work/scripts/run_esbmc_comparison.sh"    # So sánh ESBMC v8.8.0
```

```sh
# Tổng hợp lại các bảng kết quả từ tệp .plist và log đã lưu:
python scripts/parse_csa_plist.py
python scripts/analyze_ablation.py
python scripts/compare_201_202.py
python scripts/analyze_synthetic.py
python scripts/analyze_esbmc.py
```
