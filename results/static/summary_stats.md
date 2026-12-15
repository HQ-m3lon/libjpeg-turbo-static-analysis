# CSA Unified Run Summary (`csa_unified`)

- **Raw warnings (`.plist`)**: 794 (`scan-build` HTML reported: 459)
- **Unique warnings (deduplicated)**: 547
- **Elapsed wall time**: 1:44.91 (104.91s)
- **Max RSS RAM**: 210.0 MB (215036 KB)
- **By Module Tier**: `Tier1-djpeg`=92, `Tier2-core-decoder`=63, `Tier3-other`=392
- **By Triage Label**: `FP`=527, `TP-Quality`=18, `TP-Security`=2

## Top Checkers
- `security.insecureAPI.DeprecatedOrUnsafeBufferHandling`: 444
- `alpha.security.ArrayBoundV2`: 33
- `core.NullDereference`: 26
- `deadcode.DeadStores`: 16
- `alpha.security.MallocOverflow`: 9
- `core.NonNullParamChecker`: 5
- `core.DivideZero`: 3
- `security.insecureAPI.strcpy`: 3
- `core.BitwiseShift`: 2
- `core.UndefinedBinaryOperatorResult`: 2
- `core.uninitialized.Branch`: 1
- `unix.StdCLibraryFunctions`: 1
- `unix.Malloc`: 1
- `core.uninitialized.Assign`: 1

## Top Files
- `turbojpeg.c`: 125
- `djpeg.c`: 64
- `cjpeg.c`: 45
- `jpegtran.c`: 44
- `wrjpgcom.c`: 37
- `tjbench.c`: 35
- `rdswitch.c`: 18
- `rdjpgcom.c`: 17
- `jchuff.c`: 16
- `jcarith.c`: 14
- `tjunittest.c`: 10
- `md5/md5.c`: 9
