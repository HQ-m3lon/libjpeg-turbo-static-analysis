#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
TAR_URL="https://github.com/libjpeg-turbo/libjpeg-turbo/archive/refs/tags/2.0.2.tar.gz"
TAR_FILE="${WORK_DIR}/libjpeg-turbo-2.0.2.tar.gz"
SRC_DIR="${WORK_DIR}/libjpeg-turbo-2.0.2"
BUILD_DIR="${WORK_DIR}/tmp_build_202"
OUT_DIR="${WORK_DIR}/results/static/v202_comparison"
REP_DIR="${OUT_DIR}/reports"

mkdir -p "${OUT_DIR}" "${REP_DIR}"

if [ ! -f "${TAR_FILE}" ]; then
  echo "[*] Downloading libjpeg-turbo-2.0.2.tar.gz..."
  if command -v curl >/dev/null 2>&1; then
    curl -L --fail --connect-timeout 20 -o "${TAR_FILE}" "${TAR_URL}"
  else
    wget -O "${TAR_FILE}" "${TAR_URL}"
  fi
fi

if [ ! -f "${TAR_FILE}" ]; then
  echo "ERROR: Failed to download ${TAR_FILE}" >&2
  exit 1
fi

sha256sum "${TAR_FILE}" > "${OUT_DIR}/v202_sha256.txt"

echo "[*] Extracting ${TAR_FILE}..."
rm -rf "${SRC_DIR}" "${BUILD_DIR}" "${REP_DIR}"
mkdir -p "${REP_DIR}"
tar -xzf "${TAR_FILE}" -C "${WORK_DIR}"

if [ ! -f "${SRC_DIR}/CMakeLists.txt" ]; then
  echo "ERROR: ${SRC_DIR}/CMakeLists.txt not found" >&2
  exit 1
fi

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
  echo "=== CSA SCAN: libjpeg-turbo 2.0.2 (Unified Profile) ==="
  echo "Start: $(date -Iseconds)"
  echo "Enabled extra checkers: ${CHECKERS[*]}"
  scan-build --use-cc=/usr/bin/clang cmake -S "${SRC_DIR}" -B "${BUILD_DIR}" \
    -G "Unix Makefiles" \
    -DCMAKE_BUILD_TYPE=Debug \
    -DWITH_SIMD=OFF \
    -DENABLE_STATIC=OFF \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

  echo "CMAKE_C_COMPILER in CMakeCache.txt:"
  grep "^CMAKE_C_COMPILER:" "${BUILD_DIR}/CMakeCache.txt" || true

  /usr/bin/time -v -o "${OUT_DIR}/time.log" \
    scan-build --use-cc=/usr/bin/clang \
      -o "${REP_DIR}" \
      -plist-html \
      "${CHECKERS[@]}" \
      cmake --build "${BUILD_DIR}" --parallel "$(nproc)"
  echo "Build/Analyze Exit Code: $?"
  echo "End: $(date -Iseconds)"
} > "${OUT_DIR}/scan_build.log" 2>&1

if [ -f "${BUILD_DIR}/compile_commands.json" ]; then
  cp "${BUILD_DIR}/compile_commands.json" "${OUT_DIR}/compile_commands.json"
fi

{
  echo "=== SMOKE TEST & CTEST (2.0.2) ==="
  echo "Timestamp: $(date -Iseconds)"
  "${BUILD_DIR}/djpeg" -version 2>&1 || true
  "${BUILD_DIR}/djpeg" -bmp -colors 256 -outfile /dev/null "${SRC_DIR}/testimages/testorig.jpg" 2>&1
  echo "Smoke exit code: $?"
  ctest --test-dir "${BUILD_DIR}" --output-on-failure 2>&1 || true
} > "${OUT_DIR}/ctest.log" 2>&1

# Source diffs between 2.0.1 and 2.0.2
if [ -d "${WORK_DIR}/libjpeg-turbo-2.0.1" ]; then
  diff -u "${WORK_DIR}/libjpeg-turbo-2.0.1/wrbmp.c" "${SRC_DIR}/wrbmp.c" > "${OUT_DIR}/wrbmp_201_vs_202.diff" || true
  diff -u "${WORK_DIR}/libjpeg-turbo-2.0.1/turbojpeg.c" "${SRC_DIR}/turbojpeg.c" > "${OUT_DIR}/turbojpeg_201_vs_202.diff" || true
fi

rm -rf "${BUILD_DIR}"
echo "[*] Gói 1.2 completed. plist=$(find "${REP_DIR}" -name '*.plist' | wc -l) html=$(find "${REP_DIR}" -name 'report-*.html' | wc -l)"
