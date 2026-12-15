#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
ZIP_FILE="${WORK_DIR}/libjpeg-turbo-2.0.1.zip"
SRC_DIR="${WORK_DIR}/libjpeg-turbo-2.0.1"
OUT_DIR="${WORK_DIR}/results/static"
PROF_DIR="${OUT_DIR}/csa_unified"
BUILD_DIR="${WORK_DIR}/build_unified"

mkdir -p "${PROF_DIR}/reports"

if [ ! -f "${ZIP_FILE}" ]; then
  echo "ERROR: Missing ${ZIP_FILE}" >&2
  exit 1
fi

echo "[*] Extracting clean ${ZIP_FILE} into ${WORK_DIR}..."
rm -rf "${SRC_DIR}"
unzip -q "${ZIP_FILE}" -d "${WORK_DIR}"

if [ ! -f "${SRC_DIR}/CMakeLists.txt" ]; then
  echo "ERROR: ${SRC_DIR}/CMakeLists.txt not found after unzip" >&2
  exit 1
fi

# Capture environment & run metadata
META_FILE="${OUT_DIR}/run_metadata.txt"
{
  echo "=== CSA UNIFIED RUN METADATA ==="
  echo "Timestamp (ISO-8601): $(date -Iseconds)"
  echo "Hostname: $(hostname)"
  echo "Kernel / OS: $(uname -a)"
  if [ -f /etc/os-release ]; then
    grep -E '^(PRETTY_NAME|VERSION_ID)=' /etc/os-release
  fi
  echo "CPU:"
  lscpu | grep -E 'Model name|CPU\(s\):|Architecture:'
  echo "Memory:"
  free -h
  echo "Source Zip SHA256:"
  sha256sum "${ZIP_FILE}"
  echo "Clang Version:"
  clang --version
  echo "scan-build Path: $(command -v scan-build)"
  echo "ccc-analyzer Path: $(command -v ccc-analyzer || find /usr -name ccc-analyzer 2>/dev/null | head -n1)"
  echo "CMake Version:"
  cmake --version
  echo "Cores used: $(nproc)"
} > "${META_FILE}" 2>&1

cat "${META_FILE}"

# ==============================================================================
# UNIFIED PROFILE: csa_unified (Default + 10 Security & Alpha Checkers)
# ==============================================================================
echo ""
echo "=================================================================="
echo "[*] Running Unified Profile: csa_unified ($(date -Iseconds))"
echo "=================================================================="
rm -rf "${BUILD_DIR}" "${PROF_DIR}/reports"
mkdir -p "${PROF_DIR}/reports"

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
  echo "=== PROFILE: csa_unified ==="
  echo "Start: $(date -Iseconds)"
  echo "Enabled extra checkers: ${CHECKERS[*]}"
  echo "Configure CMD: scan-build --use-cc=/usr/bin/clang cmake -S ${SRC_DIR} -B ${BUILD_DIR} -G \"Unix Makefiles\" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON"
  scan-build --use-cc=/usr/bin/clang cmake -S "${SRC_DIR}" -B "${BUILD_DIR}" \
    -G "Unix Makefiles" \
    -DCMAKE_BUILD_TYPE=Debug \
    -DWITH_SIMD=OFF \
    -DENABLE_STATIC=OFF \
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON

  echo "CMAKE_C_COMPILER in CMakeCache.txt:"
  grep "^CMAKE_C_COMPILER:" "${BUILD_DIR}/CMakeCache.txt" || true

  echo "Analyze CMD: scan-build --use-cc=/usr/bin/clang -o ${PROF_DIR}/reports -plist-html ${CHECKERS[*]} cmake --build ${BUILD_DIR} --parallel $(nproc)"
  /usr/bin/time -v -o "${PROF_DIR}/time.log" \
    scan-build --use-cc=/usr/bin/clang \
      -o "${PROF_DIR}/reports" \
      -plist-html \
      "${CHECKERS[@]}" \
      cmake --build "${BUILD_DIR}" --parallel "$(nproc)"
  echo "Build/Analyze Exit Code: $?"
  echo "End: $(date -Iseconds)"
} > "${PROF_DIR}/scan_build.log" 2>&1

if [ -f "${BUILD_DIR}/compile_commands.json" ]; then
  cp "${BUILD_DIR}/compile_commands.json" "${PROF_DIR}/compile_commands.json"
fi

echo "[*] Unified scan-build summary:"
grep -E "scan-build:|CMAKE_C_COMPILER|End:" "${PROF_DIR}/scan_build.log" || true

# Smoke test & CTest verification
{
  echo "=== SMOKE TEST & CTEST (build_unified) ==="
  echo "Timestamp: $(date -Iseconds)"
  if [ -x "${BUILD_DIR}/djpeg" ]; then
    echo "--- djpeg -version ---"
    "${BUILD_DIR}/djpeg" -version 2>&1 || true
    echo "--- djpeg -bmp -colors 256 smoke test ---"
    "${BUILD_DIR}/djpeg" -bmp -colors 256 -outfile /dev/null "${SRC_DIR}/testimages/testorig.jpg" 2>&1
    echo "Smoke exit code: $?"
  else
    echo "ERROR: ${BUILD_DIR}/djpeg not built!"
  fi
  echo "--- ctest ---"
  ctest --test-dir "${BUILD_DIR}" --output-on-failure 2>&1 || true
} > "${PROF_DIR}/ctest.log" 2>&1

tail -n 10 "${PROF_DIR}/ctest.log"
echo "[*] plist count: $(find "${PROF_DIR}/reports" -name '*.plist' | wc -l)"
echo "[*] html count : $(find "${PROF_DIR}/reports" -name 'report-*.html' | wc -l)"
echo "[*] Done."
