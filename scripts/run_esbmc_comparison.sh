#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
ZIP_FILE="${WORK_DIR}/libjpeg-turbo-2.0.1.zip"
ESBMC_BIN="${WORK_DIR}/tools/esbmc/bin/esbmc"
OUT_DIR="${WORK_DIR}/results/static/esbmc_comparison"
TMP_DIR="${WORK_DIR}/tmp_esbmc"

if [ ! -x "${ESBMC_BIN}" ]; then
  echo "ERROR: Missing ESBMC binary at ${ESBMC_BIN}" >&2
  exit 1
fi

rm -rf "${OUT_DIR}" "${TMP_DIR}"
mkdir -p "${OUT_DIR}/logs" "${TMP_DIR}"

"${ESBMC_BIN}" --version > "${OUT_DIR}/esbmc_version.txt" 2>&1 || true

# --- 1. Multi-file C mirror of the 5 Synthetic Bug Injection Cases (A, B1, B2, C1, C2) ---
cat > "${TMP_DIR}/syn_wrbmp.c" << 'EOF'
#include <stdlib.h>

void wrbmp_syn_case_a(unsigned char cond) {
  unsigned char small_buf[1];
  small_buf[0] = cond;
  small_buf[1] = 0xAA;
}

static void wrbmp_syn_b1_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xB1;
}

void wrbmp_syn_case_b1(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x01;
  wrbmp_syn_b1_callee(small_buf, 1);
}

static void wrbmp_syn_b2_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xB2;
}

void wrbmp_syn_case_b2(void) {
  unsigned char small_buf[1];
  small_buf[0] = 0x02;
  void (*volatile cb)(unsigned char *, int) = wrbmp_syn_b2_callee;
  cb(small_buf, 1);
}

void wrbmp_syn_c1_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xC1;
}

void wrbmp_syn_c2_callee(unsigned char *ptr, int offset) {
  ptr[offset] = 0xC2;
}
EOF

cat > "${TMP_DIR}/syn_djpeg.c" << 'EOF'
extern void wrbmp_syn_case_a(unsigned char cond);
extern void wrbmp_syn_case_b1(void);
extern void wrbmp_syn_case_b2(void);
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
EOF

run_esbmc_timed() {
  local tag="$1"
  shift
  echo "[*] Running ESBMC [${tag}]..."
  /usr/bin/time -v -o "${OUT_DIR}/logs/${tag}.time" \
    "${ESBMC_BIN}" "$@" > "${OUT_DIR}/logs/${tag}.log" 2>&1 || true
}

run_esbmc_timed "syn_case_a"  "${TMP_DIR}/syn_wrbmp.c" "${TMP_DIR}/syn_djpeg.c" --function wrbmp_syn_case_a --memory-leak-check --timeout 45s
run_esbmc_timed "syn_case_b1" "${TMP_DIR}/syn_wrbmp.c" "${TMP_DIR}/syn_djpeg.c" --function wrbmp_syn_case_b1 --memory-leak-check --timeout 45s
run_esbmc_timed "syn_case_b2" "${TMP_DIR}/syn_wrbmp.c" "${TMP_DIR}/syn_djpeg.c" --function wrbmp_syn_case_b2 --memory-leak-check --timeout 45s
run_esbmc_timed "syn_case_c1" "${TMP_DIR}/syn_wrbmp.c" "${TMP_DIR}/syn_djpeg.c" --function djpeg_syn_case_c1_caller --memory-leak-check --timeout 45s
run_esbmc_timed "syn_case_c2" "${TMP_DIR}/syn_wrbmp.c" "${TMP_DIR}/syn_djpeg.c" --function djpeg_syn_case_c2_caller --memory-leak-check --timeout 45s

# --- 2. Isolated TurboJPEG control-flow slice (modeling CSA-0404 & CSA-0405, before vs after patch) ---
cat > "${TMP_DIR}/tj_slice_unpatched.c" << 'EOF'
#include <assert.h>
#include <stdlib.h>

static int mock_setCompDefaults(int subsamp, int can_fail_without_longjmp) {
  if (subsamp < 0 && can_fail_without_longjmp)
    return -1;
  return 0;
}

static int tjCompress2_model(int pf, unsigned long *jpegSize, int subsamp, int can_fail) {
  unsigned char **row_pointer = NULL;
  if (pf < 0) return -1;
  row_pointer = (unsigned char **)malloc(8 * sizeof(unsigned char *));
  if (!row_pointer) return -1;
  if (mock_setCompDefaults(subsamp, can_fail) == -1)
    return -1; /* CSA-0404 slice: misses free(row_pointer) */
  *jpegSize = 128;
  free(row_pointer);
  return 0;
}

int verify_csa0404_unpatched(int subsamp, int can_fail) {
  unsigned long sz = 0;
  return tjCompress2_model(0, &sz, subsamp, can_fail);
}

int verify_csa0405_unpatched(void) {
  int retval = 0;
  unsigned long size; /* CSA-0405: uninitialized */
  unsigned long out_size = 0xDEADBEEFUL;
  retval = tjCompress2_model(-1, &size, 0, 0);
  out_size = size;
  assert(retval == 0 || out_size == 0xDEADBEEFUL);
  return retval;
}
EOF

cat > "${TMP_DIR}/tj_slice_patched.c" << 'EOF'
#include <assert.h>
#include <stdlib.h>

static int mock_setCompDefaults(int subsamp, int can_fail_without_longjmp) {
  if (subsamp < 0 && can_fail_without_longjmp)
    return -1;
  return 0;
}

static int tjCompress2_model(int pf, unsigned long *jpegSize, int subsamp, int can_fail) {
  int retval = 0;
  unsigned char **row_pointer = NULL;
  if (pf < 0) return -1;
  row_pointer = (unsigned char **)malloc(8 * sizeof(unsigned char *));
  if (!row_pointer) return -1;
  if (mock_setCompDefaults(subsamp, can_fail) == -1) {
    retval = -1;
    goto bailout;
  }
  *jpegSize = 128;
bailout:
  free(row_pointer);
  return retval;
}

int verify_csa0404_patched(int subsamp, int can_fail) {
  unsigned long sz = 0;
  return tjCompress2_model(0, &sz, subsamp, can_fail);
}

int verify_csa0405_patched(void) {
  int retval = 0;
  unsigned long size = 0;
  unsigned long out_size = 0xDEADBEEFUL;
  retval = tjCompress2_model(-1, &size, 0, 0);
  if (retval == 0) out_size = size;
  assert(retval == 0 || out_size == 0xDEADBEEFUL);
  return retval;
}
EOF

run_esbmc_timed "tj_csa0404_unpatched" "${TMP_DIR}/tj_slice_unpatched.c" --function verify_csa0404_unpatched --memory-leak-check --timeout 45s
run_esbmc_timed "tj_csa0404_patched"   "${TMP_DIR}/tj_slice_patched.c"   --function verify_csa0404_patched   --memory-leak-check --timeout 45s
run_esbmc_timed "tj_csa0405_unpatched" "${TMP_DIR}/tj_slice_unpatched.c" --function verify_csa0405_unpatched --memory-leak-check --timeout 45s
run_esbmc_timed "tj_csa0405_patched"   "${TMP_DIR}/tj_slice_patched.c"   --function verify_csa0405_patched   --memory-leak-check --timeout 45s

# --- 3. Real libjpeg-turbo 2.0.1 production scale test (djpeg.c + wrbmp.c under 45s timeout) ---
if [ -f "${ZIP_FILE}" ]; then
  unzip -q "${ZIP_FILE}" -d "${TMP_DIR}/src_wrap"
  SRC_201="${TMP_DIR}/src_wrap/libjpeg-turbo-2.0.1"
  BLD_201="${TMP_DIR}/bld_201"
  cmake -S "${SRC_201}" -B "${BLD_201}" -G "Unix Makefiles" -DCMAKE_C_COMPILER=clang -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF >/dev/null 2>&1
  run_esbmc_timed "real_djpeg_wrbmp" \
    -I"${SRC_201}" -I"${BLD_201}" \
    "${SRC_201}/djpeg.c" "${SRC_201}/wrbmp.c" \
    --memory-leak-check --unwind 2 --no-unwinding-assertions --timeout 45s
fi

rm -rf "${TMP_DIR}"
echo "[*] Exp 1D ESBMC runs completed. Logs in ${OUT_DIR}/logs"
