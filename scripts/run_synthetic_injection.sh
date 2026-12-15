#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
ZIP_FILE="${WORK_DIR}/libjpeg-turbo-2.0.1.zip"
SYN_SRC="${WORK_DIR}/tmp_src_synthetic"
SYN_BUILD="${WORK_DIR}/tmp_build_synthetic"
OUT_DIR="${WORK_DIR}/results/static/synthetic_injection"
REP_DIR="${OUT_DIR}/reports"

mkdir -p "${OUT_DIR}" "${REP_DIR}"

if [ ! -f "${ZIP_FILE}" ]; then
  echo "ERROR: Missing ${ZIP_FILE}" >&2
  exit 1
fi

rm -rf "${SYN_SRC}" "${SYN_BUILD}" "${REP_DIR}"
mkdir -p "${REP_DIR}"
unzip -q "${ZIP_FILE}" -d "${SYN_SRC}_wrap"
mv "${SYN_SRC}_wrap/libjpeg-turbo-2.0.1" "${SYN_SRC}"
rm -rf "${SYN_SRC}_wrap"

# Inject 5 controlled synthetic bugs separating intra-TU indirect vs cross-TU direct vs cross-TU indirect
python3 - "${SYN_SRC}/wrbmp.c" "${SYN_SRC}/djpeg.c" << 'PYEOF'
import sys
from pathlib import Path

wrbmp_p = Path(sys.argv[1])
djpeg_p = Path(sys.argv[2])

wrbmp_txt = wrbmp_p.read_text(encoding="utf-8")
anchor_w = "#endif /* BMP_SUPPORTED */\n"
assert anchor_w in wrbmp_txt, "Anchor in wrbmp.c not found!"

inj_w = """
/* === [SYNTHETIC BENCHMARK INJECTION FOR CSA BOUNDARY TESTING (5 CASES)] === */
/* Case A: Intra-function 1-byte OOB write via constant index */
void wrbmp_syn_case_a(unsigned char cond) {
  unsigned char small_buf[1];
  small_buf[0] = cond;
  small_buf[1] = 0xAA; /* Known intra-function OOB write */
}

/* Case B1: Intra-TU direct 2-function OOB write within wrbmp.c */
static void wrbmp_syn_b1_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xB1; /* Known intra-TU direct 2-function OOB write */
}

void wrbmp_syn_case_b1(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x01;
  wrbmp_syn_b1_callee(small_buf, 1);
}

/* Case B2: Intra-TU indirect callback (volatile ptr) OOB write within wrbmp.c */
static void wrbmp_syn_b2_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xB2; /* Invoked inside same TU via volatile pointer */
}

void wrbmp_syn_case_b2(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x02;
  void (*volatile cb)(unsigned char *, int) = wrbmp_syn_b2_callee;
  cb(small_buf, 1);
}

/* Case C1 (callee in wrbmp.c): Cross-TU direct call OOB write */
void wrbmp_syn_c1_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xC1; /* Invoked directly from djpeg.c across TU boundary */
}

/* Case C2 (callee in wrbmp.c): Cross-TU + indirect callback OOB write */
void wrbmp_syn_c2_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xC2; /* Invoked from djpeg.c via volatile function pointer */
}

#endif /* BMP_SUPPORTED */
"""

wrbmp_txt = wrbmp_txt.replace(anchor_w, inj_w, 1)
wrbmp_p.write_text(wrbmp_txt, encoding="utf-8")

djpeg_txt = djpeg_p.read_text(encoding="utf-8")
inj_d = """
/* === [SYNTHETIC BENCHMARK CALLERS IN djpeg.c FOR CASES C1 & C2] === */
extern void wrbmp_syn_c1_callee(unsigned char *ptr, int offset);
extern void wrbmp_syn_c2_callee(unsigned char *ptr, int offset);

void djpeg_syn_case_c1_caller(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x03;
  wrbmp_syn_c1_callee(small_buf, 1);
}

void djpeg_syn_case_c2_caller(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x04;
  void (*volatile cb)(unsigned char *, int) = wrbmp_syn_c2_callee;
  cb(small_buf, 1);
}
"""
djpeg_txt = djpeg_txt + inj_d
djpeg_p.write_text(djpeg_txt, encoding="utf-8")
print("Injected 5 cases (A, B1, B2 in wrbmp.c; C1, C2 djpeg.c -> wrbmp.c) successfully.")
PYEOF

diff -u "${WORK_DIR}/libjpeg-turbo-2.0.1/wrbmp.c" "${SYN_SRC}/wrbmp.c" > "${OUT_DIR}/synthetic_wrbmp.diff" || true
diff -u "${WORK_DIR}/libjpeg-turbo-2.0.1/djpeg.c" "${SYN_SRC}/djpeg.c" > "${OUT_DIR}/synthetic_djpeg.diff" || true

CHECKERS=(
  -enable-checker optin.portability.UnixAPI
  -enable-checker security.insecureAPI.DeprecatedOrUnsafeBufferHandling
  -enable-checker security.insecureAPI.strcpy
  -enable-checker security.insecureAPI.rand
  -enable-checker alpha.security.ArrayBoundV2
  -enable-checker alpha.security.MallocOverflow
  -enable-checker alpha.security.taint.TaintPropagation
  -enable-checker alpha.core.SizeofPtr
  -enable-checker alpha.unix.cstring.OutOfBounds
  -enable-checker alpha.unix.cstring.BufferOverlap
)

{
  echo "=== CSA SCAN: Synthetic Bug Injection Benchmark ==="
  echo "Start: $(date -Iseconds)"
  scan-build --use-cc=/usr/bin/clang cmake -S "${SYN_SRC}" -B "${SYN_BUILD}" \
    -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF
  scan-build --use-cc=/usr/bin/clang -o "${REP_DIR}" -plist-html "${CHECKERS[@]}" \
    cmake --build "${SYN_BUILD}" --target djpeg --parallel "$(nproc)"
  echo "Build/Analyze Exit Code: $?"
  echo "End: $(date -Iseconds)"
} > "${OUT_DIR}/scan_build.log" 2>&1

rm -rf "${SYN_SRC}" "${SYN_BUILD}"
echo "[*] Gói 1.3 scan completed. plist=$(find "${REP_DIR}" -name '*.plist' | wc -l)"
