# Building `bruteforce` (armv7s / iOS 8) on Linux

This is a generic recipe. The exact paths are yours to set; `build-bruteforce.sh`
is a wrapper that uses environment variables.

## Components

- clang (tested with LLVM 23), target `armv7s-apple-ios8.0`,
  `-miphoneos-version-min=8.0`.
- SDK: Theos `iPhoneOS9.3.sdk`. Sparse clone:

  ```bash
  git clone --depth 1 --filter=blob:none --sparse https://github.com/theos/sdks
  cd sdks && git sparse-checkout set iPhoneOS9.3.sdk
  ```

- IOKit headers are **not** in public iOS SDKs. Reconstruct them:
  - `IOKitLib.h`, `IOCFPlugIn.h`, … from `apple-oss-distributions/IOKitUser`.
  - `IOReturn.h`, `IOTypes.h`, `IOKitKeys.h`, … from
    `phracker/MacOSX-SDKs` (`MacOSX10.13.sdk` → `IOKit.framework/Versions/A/Headers`
    and `Kernel.framework/.../Headers/IOKit`).
  - `libkern/OSTypes.h` stub: `#include <MacTypes.h>` (avoids
    `UnsignedWide`/`AbsoluteTime` redefinitions).
  - Put them in an include tree as `IOKit/*.h` and pass `-I<tree>`.

- Linker: **cctools-port `ld64`**, not LLVM `ld64.lld` (LLD is 64-bit only):

  ```bash
  git clone --depth 1 https://github.com/tpoechtrager/cctools-port
  # needs libdispatch (provides libblocksruntime)
  cd cctools-port/cctools
  LDFLAGS="-L<dispatch>/lib -Wl,-rpath,<dispatch>/lib" \
    ./configure --target=arm-apple-darwin11 --with-libdispatch=<dispatch>
  make -j"$(nproc)"
  ```

- The real armv7s dylibs: decrypt a ramdisk for your build with `xpwntool`
  (keys from `LukeZGD/Legacy-iOS-Kit-Keys` or `ipsw.me`), extract
  `usr/lib`, `usr/lib/system`, and `System/Library/Frameworks` with `7z`/`hfsplus`.
  Link with `-syslibroot <root>` and **do not** use `.tbd` stubs (they require
  libtapi).

- Sign with `ldid -S</path/to/entitlements.plist>`.

## Build

```bash
IPDP=~/iphone-dataprotection \
SDK=~/iPhoneOS9.3.sdk \
INC=~/iokit-headers \
LD64=~/cctools-port/cctools/ld64/src/ld/ld \
RDLIB=~/rdroot/ramdisk \
LDID=~/ldid \
./build-bruteforce.sh
```

## Notes

- `IOAES_key835()` needs UID-AES from userland. On A6/iOS 8.4 the kext returns
  `kIOReturnNotPrivileged` unless the kernelcache UID gate is patched; see
  `patch-kernelcache.py` and `NOTES.md`.
- If `task_for_pid(..., 0, ...)` returns 5, the ramdisk has no `tfp0`; patch
  the kernelcache and boot it rather than trying a runtime `vm_write`.
