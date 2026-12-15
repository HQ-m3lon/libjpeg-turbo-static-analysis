#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
ZIP_201="${WORK_DIR}/libjpeg-turbo-2.0.1.zip"
TAR_202="${WORK_DIR}/libjpeg-turbo-2.0.2.tar.gz"
OUT_DIR="${WORK_DIR}/results/static/v202_comparison/walltime_3x"
TMP_ROOT="${WORK_DIR}/tmp_walltime_3x"

if [ ! -f "${ZIP_201}" ] || [ ! -f "${TAR_202}" ]; then
  echo "ERROR: Missing source archives in ${WORK_DIR}" >&2
  exit 1
fi

rm -rf "${TMP_ROOT}"
mkdir -p "${OUT_DIR}" "${TMP_ROOT}/s201_wrap" "${TMP_ROOT}/s202_wrap"

unzip -q "${ZIP_201}" -d "${TMP_ROOT}/s201_wrap"
SRC_201="${TMP_ROOT}/s201_wrap/libjpeg-turbo-2.0.1"
tar -xzf "${TAR_202}" -C "${TMP_ROOT}/s202_wrap"
SRC_202="${TMP_ROOT}/s202_wrap/libjpeg-turbo-2.0.2"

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

run_one_scan() {
  local ver="$1"
  local idx="$2"
  local src="$3"
  local bdir="${TMP_ROOT}/bld_${ver}_r${idx}"
  local rdir="${TMP_ROOT}/rep_${ver}_r${idx}"
  local tlog="${OUT_DIR}/${ver}_run${idx}.time"
  local slog="${OUT_DIR}/${ver}_run${idx}.log"

  rm -rf "${bdir}" "${rdir}"
  mkdir -p "${rdir}"
  sleep 2

  echo "[*] Walltime 3x: ${ver} run ${idx} (parallel=$(nproc))..."
  scan-build --use-cc=/usr/bin/clang cmake -S "${src}" -B "${bdir}" -G "Unix Makefiles" \
    -DCMAKE_BUILD_TYPE=Debug \
    -DWITH_SIMD=OFF -DENABLE_STATIC=OFF > "${slog}" 2>&1

  /usr/bin/time -v -o "${tlog}" \
    scan-build --use-cc=/usr/bin/clang -o "${rdir}" -plist-html "${CHECKERS[@]}" \
    cmake --build "${bdir}" --parallel "$(nproc)" >> "${slog}" 2>&1

  pcount=$(find "${rdir}" -name '*.plist' | wc -l)
  echo "plist_count=${pcount}" >> "${tlog}"
  if [ "${pcount}" -lt 100 ]; then
    echo "ERROR: Expected >= 100 plists, got ${pcount}" >&2
    exit 1
  fi
  rm -rf "${bdir}" "${rdir}"
}

for idx in 1 2 3; do
  run_one_scan "2.0.1" "${idx}" "${SRC_201}"
  run_one_scan "2.0.2" "${idx}" "${SRC_202}"
done

# Back-to-back CTest timing check (preserve if already run, else run once)
for ver in 2.0.1 2.0.2; do
  if [ -f "${OUT_DIR}/ctest_${ver}.log" ] && grep -q "100% tests passed" "${OUT_DIR}/ctest_${ver}.log"; then
    echo "[*] Preserving existing clean CTest benchmark for ${ver}"
    continue
  fi
  src="${SRC_201}"
  [ "${ver}" = "2.0.2" ] && src="${SRC_202}"
  bdir="${TMP_ROOT}/ctest_${ver}"
  rm -rf "${bdir}"
  cmake -S "${src}" -B "${bdir}" -G "Unix Makefiles" -DCMAKE_C_COMPILER=clang -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF >/dev/null 2>&1
  cmake --build "${bdir}" --parallel "$(nproc)" >/dev/null 2>&1
  /usr/bin/time -v -o "${OUT_DIR}/ctest_${ver}.time" \
    ctest --test-dir "${bdir}" --output-on-failure > "${OUT_DIR}/ctest_${ver}.log" 2>&1 || true
  rm -rf "${bdir}"
done

rm -rf "${TMP_ROOT}"
echo "[*] Exp 1A 3-run walltime benchmark finished. Outputs in ${OUT_DIR}"
