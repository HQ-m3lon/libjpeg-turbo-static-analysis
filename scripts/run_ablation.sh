#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
SRC_ORIG="${WORK_DIR}/libjpeg-turbo-2.0.1"
ABL_ROOT="${WORK_DIR}/results/static/ablation"
TMP_SRC="${WORK_DIR}/src_ablation_noreturn"

CHECKERS_NOC11=(
  -enable-checker optin.portability.UnixAPI
  -disable-checker security.insecureAPI.DeprecatedOrUnsafeBufferHandling
  -enable-checker security.insecureAPI.strcpy
  -enable-checker security.insecureAPI.rand
  -enable-checker alpha.security.ArrayBoundV2
  -enable-checker alpha.security.MallocOverflow
  -enable-checker alpha.security.taint.TaintPropagation
  -enable-checker alpha.core.SizeofPtr
  -enable-checker alpha.unix.cstring.OutOfBounds
  -enable-checker alpha.unix.cstring.BufferOverlap
)

# ==============================================================================
# ABLATION 1: Disable DeprecatedOrUnsafeBufferHandling (C11 Annex K on glibc)
# ==============================================================================
echo "[*] Running Ablation 1: ablation_noc11 ($(date -Iseconds))"
ABL1_DIR="${ABL_ROOT}/ablation_noc11"
BUILD1="${WORK_DIR}/build_ablation_noc11"
rm -rf "${BUILD1}" "${ABL1_DIR}"
mkdir -p "${ABL1_DIR}/reports"

{
  echo "=== ABLATION 1: ablation_noc11 ==="
  echo "Start: $(date -Iseconds)"
  scan-build --use-cc=/usr/bin/clang cmake -S "${SRC_ORIG}" -B "${BUILD1}" \
    -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF
  /usr/bin/time -v -o "${ABL1_DIR}/time.log" \
    scan-build --use-cc=/usr/bin/clang \
      -o "${ABL1_DIR}/reports" \
      -plist-html \
      "${CHECKERS_NOC11[@]}" \
      cmake --build "${BUILD1}" --parallel "$(nproc)"
  echo "Build/Analyze Exit Code: $?"
  echo "End: $(date -Iseconds)"
} > "${ABL1_DIR}/scan_build.log" 2>&1

grep -E "scan-build:|Exit Code:" "${ABL1_DIR}/scan_build.log" || true

# ==============================================================================
# ABLATION 2: No-C11 + __builtin_unreachable() hint for ERREXIT* in jerror.h
#             (Runs on an isolated copy; original source remains untouched)
# ==============================================================================
echo "[*] Preparing isolated copy for Ablation 2: ablation_noc11_noreturn..."
rm -rf "${TMP_SRC}"
cp -a "${SRC_ORIG}" "${TMP_SRC}"

python3 - "${TMP_SRC}/jerror.h" <<'PYEOF'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
txt = p.read_text(encoding="utf-8", errors="replace")

old_block = """#define ERREXIT(cinfo, code) \\
  ((cinfo)->err->msg_code = (code), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))
#define ERREXIT1(cinfo, code, p1) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))
#define ERREXIT2(cinfo, code, p1, p2) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))
#define ERREXIT3(cinfo, code, p1, p2, p3) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   (cinfo)->err->msg_parm.i[2] = (p3), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))
#define ERREXIT4(cinfo, code, p1, p2, p3, p4) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   (cinfo)->err->msg_parm.i[2] = (p3), \\
   (cinfo)->err->msg_parm.i[3] = (p4), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))
#define ERREXITS(cinfo, code, str) \\
  ((cinfo)->err->msg_code = (code), \\
   strncpy((cinfo)->err->msg_parm.s, (str), JMSG_STR_PARM_MAX), \\
   (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)))"""

new_block = """#ifdef __clang_analyzer__
#define _JERR_CALL_NORETURN(cinfo) \\
  ((*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo)), __builtin_unreachable())
#else
#define _JERR_CALL_NORETURN(cinfo) \\
  (*(cinfo)->err->error_exit) ((j_common_ptr)(cinfo))
#endif

#define ERREXIT(cinfo, code) \\
  ((cinfo)->err->msg_code = (code), \\
   _JERR_CALL_NORETURN(cinfo))
#define ERREXIT1(cinfo, code, p1) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   _JERR_CALL_NORETURN(cinfo))
#define ERREXIT2(cinfo, code, p1, p2) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   _JERR_CALL_NORETURN(cinfo))
#define ERREXIT3(cinfo, code, p1, p2, p3) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   (cinfo)->err->msg_parm.i[2] = (p3), \\
   _JERR_CALL_NORETURN(cinfo))
#define ERREXIT4(cinfo, code, p1, p2, p3, p4) \\
  ((cinfo)->err->msg_code = (code), \\
   (cinfo)->err->msg_parm.i[0] = (p1), \\
   (cinfo)->err->msg_parm.i[1] = (p2), \\
   (cinfo)->err->msg_parm.i[2] = (p3), \\
   (cinfo)->err->msg_parm.i[3] = (p4), \\
   _JERR_CALL_NORETURN(cinfo))
#define ERREXITS(cinfo, code, str) \\
  ((cinfo)->err->msg_code = (code), \\
   strncpy((cinfo)->err->msg_parm.s, (str), JMSG_STR_PARM_MAX), \\
   _JERR_CALL_NORETURN(cinfo))"""

assert old_block in txt, "ERREXIT block not matched in jerror.h!"
p.write_text(txt.replace(old_block, new_block, 1), encoding="utf-8")
print("[+] Patched isolated jerror.h successfully")
PYEOF

echo "[*] Running Ablation 2: ablation_noc11_noreturn ($(date -Iseconds))"
ABL2_DIR="${ABL_ROOT}/ablation_noc11_noreturn"
BUILD2="${WORK_DIR}/build_ablation_noreturn"
rm -rf "${BUILD2}" "${ABL2_DIR}"
mkdir -p "${ABL2_DIR}/reports"

{
  echo "=== ABLATION 2: ablation_noc11_noreturn ==="
  echo "Start: $(date -Iseconds)"
  scan-build --use-cc=/usr/bin/clang cmake -S "${TMP_SRC}" -B "${BUILD2}" \
    -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF
  /usr/bin/time -v -o "${ABL2_DIR}/time.log" \
    scan-build --use-cc=/usr/bin/clang \
      -o "${ABL2_DIR}/reports" \
      -plist-html \
      "${CHECKERS_NOC11[@]}" \
      cmake --build "${BUILD2}" --parallel "$(nproc)"
  echo "Build/Analyze Exit Code: $?"
  echo "End: $(date -Iseconds)"
} > "${ABL2_DIR}/scan_build.log" 2>&1

grep -E "scan-build:|Exit Code:" "${ABL2_DIR}/scan_build.log" || true

# Clean temporary build and copied source directories on VM
rm -rf "${TMP_SRC}" "${BUILD1}" "${BUILD2}"
echo "[*] Ablation runs finished and temp directories cleaned."
