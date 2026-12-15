# Building libjpeg-turbo 2.0.1 on Linux

This repository uses CMake. Build in a separate `build/` folder in the project directory to keep generated files out of the source files. The configuration was verified on x86-64 Linux (GCC 15.2, CMake 4.2.3, GNU Make 4.4.1) **without SIMD**.

## Prerequisites

Install a C compiler, Make, and CMake. On Ubuntu/Debian, for example:

```sh
sudo apt update
sudo apt install build-essential cmake
```

For an accelerated x86/x86-64 build, also install `nasm` (version 2.10 or newer) or `yasm` (version 1.2 or newer). The Java wrapper is optional and requires a JDK and `-DWITH_JAVA=ON`.

## Configure, build, and test

Run these commands from the root of this source checkout:

```sh
cmake -S . \
  -B build/release \
  -G 'Unix Makefiles' \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DWITH_SIMD=OFF

cmake --build build/release --parallel 4

ctest --test-dir build/release --output-on-failure
```

The generated release files are in `build/release` in this checkout. Make sure the checkout's path has no spaces: this version's TurboJPEG shared-library linker-script argument is not quoted correctly when the source path contains a space. The `CMAKE_POLICY_VERSION_MINIMUM=3.5` flag is needed with CMake 4 because this older project declares a CMake 2.8.12 minimum; on older CMake versions that do not recognize this flag, omit it.

With NASM/YASM installed, use a **fresh directory under `build/`** and omit `-DWITH_SIMD=OFF` to enable the default SIMD extensions. To inspect the output, look for `libjpeg.a`, `libjpeg.so*`, `libturbojpeg.a`, `libturbojpeg.so*`, `cjpeg`, `djpeg`, and `jpegtran` in the build directory. Installation is optional; see `BUILDING.md` in the unpacked `libjpeg-turbo-2.0.1` source tree for install options and other platforms.

## AddressSanitizer (ASan) build

Use a separate `build/asan` directory so the release build is unaffected. Run these commands from the checkout root as well. GCC's AddressSanitizer runtime must be available; it is included with the GCC toolchain on the Ubuntu setup above.

```sh
cmake -S . \
  -B build/asan \
  -G 'Unix Makefiles' \
  -DCMAKE_BUILD_TYPE=Debug \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DWITH_SIMD=OFF \
  '-DCMAKE_C_FLAGS=-fsanitize=address -fno-omit-frame-pointer' \
  '-DCMAKE_EXE_LINKER_FLAGS=-fsanitize=address' \
  '-DCMAKE_SHARED_LINKER_FLAGS=-fsanitize=address'
cmake --build build/asan --parallel 4
ctest --test-dir build/asan --output-on-failure
```

`Debug` provides source-level debug information; the sanitizer is enabled for both compilation and linking. ASan reports detected memory errors to stderr and normally causes the affected test to fail. As with the release build, omit the CMake policy flag if your CMake version does not recognize it.

## Results in this environment

- Without the CMake policy flag, configuration stopped at the minimum-version check. With the flag but without NASM/YASM, the default SIMD configuration stopped because `CMAKE_ASM_NASM_COMPILER` was missing.
- Disabling SIMD allowed compilation, but building from a checkout path containing spaces failed to link `libturbojpeg.so`.
- Using a space-free source path and `-DWITH_SIMD=OFF` built all default targets successfully; **302/302 CTest tests passed**. GCC emitted warnings in `turbojpeg.c` and `rdtarga.c`, but the build completed.
- The separate Debug + ASan build also completed, with **302/302 CTest tests passed**.