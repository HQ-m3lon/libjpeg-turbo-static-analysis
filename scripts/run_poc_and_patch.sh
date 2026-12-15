#!/usr/bin/env bash
set -u

WORK_DIR="${HOME}/csa_work"
ZIP_FILE="${WORK_DIR}/libjpeg-turbo-2.0.1.zip"
POC_SRC="${WORK_DIR}/scripts/poc_turbojpeg_csa.c"
OUT_DIR="${WORK_DIR}/results/static/poc_verification"
UNPATCHED_SRC="${WORK_DIR}/tmp_poc_unpatched"
PATCHED_SRC="${WORK_DIR}/tmp_poc_patched"

mkdir -p "${OUT_DIR}"

if [ ! -f "${ZIP_FILE}" ] || [ ! -f "${POC_SRC}" ]; then
  echo "ERROR: Missing ${ZIP_FILE} or ${POC_SRC}" >&2
  exit 1
fi

build_and_run() {
  local label="$1"
  local src_root="$2"
  local bdir_norm="${WORK_DIR}/tmp_build_${label}_norm"
  local bdir_asan="${WORK_DIR}/tmp_build_${label}_asan"

  rm -rf "${bdir_norm}" "${bdir_asan}"

  echo "[*] [${label}] Configuring & building normal (-g -O0)..."
  cmake -S "${src_root}" -B "${bdir_norm}" \
    -G "Unix Makefiles" \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_C_FLAGS="-g -O0" \
    -DWITH_SIMD=OFF \
    -DENABLE_STATIC=OFF >/dev/null
  cmake --build "${bdir_norm}" --parallel "$(nproc)" >/dev/null

  mkdir -p "${OUT_DIR}/lib_${label}"
  cp -a "${bdir_norm}/libturbojpeg.so"* "${OUT_DIR}/lib_${label}/"

  clang -g -O0 -I"${src_root}" -I"${bdir_norm}" \
    "${POC_SRC}" \
    -Wl,-z,now -Wl,-rpath,"\$ORIGIN/lib_${label}" -L"${OUT_DIR}/lib_${label}" -lturbojpeg \
    -o "${OUT_DIR}/poc_${label}_norm"

  echo "=== [${label}] Sentinel Run ===" | tee "${OUT_DIR}/${label}_runtime.log"
  "${OUT_DIR}/poc_${label}_norm" 2>&1 | tee -a "${OUT_DIR}/${label}_runtime.log"

  VG_BIN="valgrind"
  VG_EXTRA=""
  VG_LDFLAGS=""
  if ! command -v valgrind >/dev/null 2>&1 && [ -x "${WORK_DIR}/tools/valgrind/usr/bin/valgrind" ]; then
    VG_ROOT="${WORK_DIR}/tools/valgrind"
    export VALGRIND_LIB="${VG_ROOT}/usr/libexec/valgrind"
    VG_BIN="${VG_ROOT}/usr/bin/valgrind"
    VG_LDFLAGS="-Wl,--dynamic-linker=${VG_ROOT}/usr/lib/x86_64-linux-gnu/ld-linux-x86-64.so.2 -Wl,-rpath,${VG_ROOT}/usr/lib/x86_64-linux-gnu"
  fi

  if command -v "${VG_BIN}" >/dev/null 2>&1 || [ -x "${VG_BIN}" ]; then
    clang -g -O0 -I"${src_root}" -I"${bdir_norm}" \
      "${POC_SRC}" \
      -Wl,-z,now ${VG_LDFLAGS} \
      -Wl,-rpath,"\$ORIGIN/lib_${label}" -L"${OUT_DIR}/lib_${label}" -lturbojpeg \
      -o "${OUT_DIR}/poc_${label}_vg"
    echo "=== [${label}] Valgrind --track-origins=yes ===" > "${OUT_DIR}/${label}_valgrind.log"
    "${VG_BIN}" --track-origins=yes --leak-check=full \
      "${OUT_DIR}/poc_${label}_vg" >> "${OUT_DIR}/${label}_valgrind.log" 2>&1 || true
  else
    echo "valgrind not installed" > "${OUT_DIR}/${label}_valgrind.log"
  fi

  echo "[*] [${label}] Configuring & building ASan/LSan (-g -O0 -fsanitize=address)..."
  cmake -S "${src_root}" -B "${bdir_asan}" \
    -G "Unix Makefiles" \
    -DCMAKE_C_COMPILER=clang \
    -DCMAKE_BUILD_TYPE=Debug \
    -DCMAKE_C_FLAGS="-g -O0 -fsanitize=address -fno-omit-frame-pointer" \
    -DWITH_SIMD=OFF \
    -DENABLE_STATIC=OFF >/dev/null
  cmake --build "${bdir_asan}" --parallel "$(nproc)" >/dev/null

  clang -g -O0 -fsanitize=address -fno-omit-frame-pointer \
    -I"${src_root}" -I"${bdir_asan}" \
    "${POC_SRC}" \
    -Wl,-z,now -Wl,-rpath,"${bdir_asan}" -L"${bdir_asan}" -lturbojpeg \
    -o "${OUT_DIR}/poc_${label}_asan"

  echo "=== [${label}] ASan/LSan Run ===" > "${OUT_DIR}/${label}_asan.log"
  ASAN_OPTIONS=detect_leaks=1 "${OUT_DIR}/poc_${label}_asan" >> "${OUT_DIR}/${label}_asan.log" 2>&1 || true

  echo "[*] [${label}] Running CTest on normal build..."
  ctest --test-dir "${bdir_norm}" --output-on-failure > "${OUT_DIR}/${label}_ctest.log" 2>&1 || true
}

# 1. Extract isolated copies
rm -rf "${UNPATCHED_SRC}" "${PATCHED_SRC}"
unzip -q "${ZIP_FILE}" -d "${UNPATCHED_SRC}_wrap"
mv "${UNPATCHED_SRC}_wrap/libjpeg-turbo-2.0.1" "${UNPATCHED_SRC}"
rm -rf "${UNPATCHED_SRC}_wrap"

cp -a "${UNPATCHED_SRC}" "${PATCHED_SRC}"

# 2. Run on unpatched isolated copy
build_and_run "unpatched" "${UNPATCHED_SRC}"

# 3. Apply minimal patch to PATCHED_SRC/turbojpeg.c ONLY
python3 - "${PATCHED_SRC}/turbojpeg.c" << 'PYEOF'
import sys
from pathlib import Path

p = Path(sys.argv[1])
text = p.read_text(encoding="utf-8")

old1 = """  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1)
    return -1;"""
new1 = """  if (setCompDefaults(cinfo, pixelFormat, jpegSubsamp, jpegQual, flags) == -1) {
    retval = -1;
    goto bailout;
  }"""

old2 = """  int retval = 0;
  unsigned long size;"""
new2 = """  int retval = 0;
  unsigned long size = 0;"""

old3 = """  *jpegSize = size;
  return retval;"""
new3 = """  if (retval == 0) *jpegSize = size;
  return retval;"""

for idx, (o, n) in enumerate([(old1, new1), (old2, new2), (old3, new3)], 1):
    assert o in text, f"Patch hunk {idx} not found!"
    text = text.replace(o, n, 1)

p.write_text(text, encoding="utf-8")
print("Patched successfully.")
PYEOF

diff -u "${UNPATCHED_SRC}/turbojpeg.c" "${PATCHED_SRC}/turbojpeg.c" > "${OUT_DIR}/turbojpeg_minimal.patch" || true

# 4. Run dynamic tests on patched isolated copy
build_and_run "patched" "${PATCHED_SRC}"

# 5. Run CSA unified scan-build on PATCHED_SRC to confirm CSA-0404 and CSA-0405 disappear
PATCH_CSA_BUILD="${WORK_DIR}/tmp_build_patched_csa"
PATCH_CSA_REP="${OUT_DIR}/patched_csa_reports"
rm -rf "${PATCH_CSA_BUILD}" "${PATCH_CSA_REP}"
mkdir -p "${PATCH_CSA_REP}"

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
  scan-build --use-cc=/usr/bin/clang cmake -S "${PATCHED_SRC}" -B "${PATCH_CSA_BUILD}" \
    -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Debug -DWITH_SIMD=OFF -DENABLE_STATIC=OFF
  scan-build --use-cc=/usr/bin/clang -o "${PATCH_CSA_REP}" -plist-html "${CHECKERS[@]}" \
    cmake --build "${PATCH_CSA_BUILD}" --target turbojpeg --parallel "$(nproc)"
} > "${OUT_DIR}/patched_csa_scan.log" 2>&1

python3 - "${PATCH_CSA_REP}" > "${OUT_DIR}/patched_turbojpeg_csa_check.txt" << 'PYEOF'
import plistlib, sys
from pathlib import Path
rep = Path(sys.argv[1])
hits = []
for p in sorted(rep.rglob("report-*.plist")):
    data = plistlib.loads(p.read_bytes())
    files = data.get("files", [])
    for d in data.get("diagnostics", []):
        loc = d.get("location", {})
        fi = loc.get("file", 0)
        fn = files[fi] if fi < len(files) else ""
        if "turbojpeg.c" in fn:
            hits.append((Path(fn).name, loc.get("line"), d.get("check_name"), d.get("description")))
print(f"turbojpeg.c warnings after minimal patch: {len(hits)}")
for h in hits:
    print(" ", h)
PYEOF

# Clean temporary build directories to keep VM disk tidy
rm -rf "${WORK_DIR}"/tmp_poc_* "${WORK_DIR}"/tmp_build_*
echo "[*] Gói 1.1 completed. Outputs in ${OUT_DIR}"
