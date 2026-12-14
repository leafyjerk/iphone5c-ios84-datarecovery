# Technical notes

## Target

- iPhone 5c: `iPhone5,3` / board `n48ap`, SoC A6 `s5l8950x`, no Secure Enclave.
- Installed OS: iOS 8.4, build `12H143`.
- SSH ramdisk (Legacy-iOS-Kit) uses build `12H321` (iOS 8.4.1) components.

## 1. checkm8 and ramdisk

- `a6meow` (Legacy-iOS-Kit) lands reliably; put a **USB 2.0 hub** between the
  phone and the PC. `ipwndfu`'s own checkm8 can crash on Python 3.14.
- `restore.sh --sshrd --build-id=12H321` boots the ramdisk and forwards SSH on
  port 6414 (user `root`, password `alpine`).

## 2. AMFI bootarg (the key finding)

iOS 8.4's kernel contains, next to `_PE_parse_boot_argn`:

```
amfi_allow_any_signature
amfi_get_out_of_my_way
cs_enforcement_disable
```

Boot with:

```
--bootargs="amfi_get_out_of_my_way=1 amfi_allow_any_signature=1 cs_enforcement_disable=1"
```

`amfi=0xff` (what Legacy-iOS-Kit passes in some paths) is **ignored** by this
kernel, so ad-hoc/`ldid`-signed binaries die with `Trace/BPT trap: 5` at
startup. `amfi_get_out_of_my_way=1` is the switch that actually disables AMFI
on iOS 7–10.

## 3. AES UID gate in the kernelcache

The `IOAESAccelerator` kext denies UID-key AES to userland with
`kIOReturnNotPrivileged` (`0xe00002c1`). The gate is Thumb-2:

```
cmp.w  r0, #0x3e8      ; GID mask
it ne
cmpne.w r0, #0x7d0     ; UID mask   -> bytes B0 F5 FA 6F
beq.w  0x80810eca      ; deny       -> bytes 00 F0 82 80
```

Patch the `beq.w` to `movs r0,#0; movs r0,#0` (`00 20 00 20`) so UID falls
through to the normal AES path.

- Applies to the **decompressed** `kernelcache.release.n48`.
- Offset in both 12H143 and 12H321: **`0x7c8dc2`** (the `beq.w`; the `cmp.w`
  starts at `0x7c8dbe`).
- Unique 8-byte signature: `B0 F5 FA 6F 00 F0 82 80`.
- Use `patch-kernelcache.py`.

The runtime alternative (`task_for_pid(..., 0, ...)` then `vm_write`) does
**not** work on the stock ramdisk kernel: `task_for_pid` returns 5
(`KERN_FAILURE`), i.e. no `tfp0`. Patch the kernelcache and boot it instead.

## 4. Building `bruteforce` for armv7s on Linux

Known-good toolchain:

- clang 23, target `armv7s-apple-ios8.0`, `-miphoneos-version-min=8.0`.
- SDK: Theos `iPhoneOS9.3.sdk` (sparse clone of `theos/sdks`).
- **IOKit headers are not in public iOS SDKs.** Reconstruct them from the
  macOS 10.13 SDK (`IOKit.framework/Versions/A/Headers` and
  `Kernel.framework/.../IOKit`, `.../libkern/OSTypes.h`) plus
  `apple-oss-distributions/IOKitUser`. Use `#include <MacTypes.h>` for
  `OSTypes.h` to avoid `UnsignedWide`/`AbsoluteTime` redefinitions.
- **Linker:** LLVM `ld64.lld` cannot link 32-bit Mach-O (v20 and v23 reject
  `-arch armv7/armv7s`). Use **cctools-port `ld64` 957.1**
  (`tpoechtrager/cctools-port`), built against `libdispatch` 6.2.2.
- Link against the **real armv7s dylibs** extracted from a decrypted ramdisk
  (`usr/lib`, `usr/lib/system`, `System/Library/Frameworks`), with
  `-syslibroot`; do not use `.tbd` stubs without TAPI.
- Sign with `ldid -S<entitlements.plist>` (the toolkit's entitlements include
  `task_for_pid-allow`, `com.apple.keystore.device`).

See `BUILD-NOTES.md` for the exact commands and `build-bruteforce.sh`.

## 5. Unlocking the keybag on-device

After recovering the PIN, the toolkit's `AppleKeyStoreUnlockDevice(pin)` call
returns `kIOReturnSuccess` on 8.4 (selector 9, A4-era value, still works).
Once the kernel keybag is unlocked, reads from `/mnt2` return **plaintext**,
which is much simpler than decrypting the image offline.

If you prefer the kext path from the shell, the setup order is:

```
AppleKeyStoreKeyBagInit()
AppleKeyStoreKeyBagCreateWithData(KeyBagKeys, &id)
AppleKeyStoreKeyBagSetSystem(id)
AppleKeyStoreUnlockDevice(conn, CFString/CFData pin)
```

## 6. Offline decrypter bug (report upstream)

`iphone-dataprotection`'s `emf_decrypter.py` opens the HFS image and decrypts
files in place. On iOS 7+/8 the volume reports `cprotect version: 4`, and the
`EMFFile.processBlock` v4 path applies the EMF layer and derives IVs from a
byte offset. In practice this produces garbage (even with the correct
`dataVolumeOffset` and real EMF key): the first 16 bytes of `sms.db` are not
`SQLite format 3`. The reliable path is the on-device kext unlock (section 5).

Worth filing as an issue/PR against the upstream project.

## 7. Lockout / "connect to iTunes" reset

The 10-attempt lockout lives in
`/mobile/Library/Preferences/com.apple.springboard.plist`:

```
SBDeviceLockFailedAttempts = 11
SBDeviceLockBlocked = True
SBDeviceLockBlockTimeIntervalSinceReferenceDate = 63113904000.0
SBDeviceLockBlockStateGeneration = 96615
```

The system keybag only carries `HMCK`, `ITER`, `SALT`, `VERS`, and the
effaceable lockers are `BAG1`, `Dkey`, `LwVM`, `Skey` (no counter). We tried
clearing the SpringBoard keys (with the data partition mounted rw and the keybag
unlocked) and rebooting:

```
SBDeviceLockFailedAttempts = 0
SBDeviceLockBlocked = False
SBDeviceLockBlockTimeIntervalSinceReferenceDate = 0.0
SBDeviceLockBlockStateGeneration = 0
```

Back up the original plist first.

**Result on our device: it did not work.** After the reboot the phone still
showed "connect to iTunes"; the 10-try state was not cleared. The SpringBoard
plist is therefore not the only gate on 8.4 — the block is likely re-derived
from keybagd/keystore state or the block-generation counter. Treat this method
as unverified/insufficient; the data-recovery path does not depend on it.

## References

- `axi0mX/ipwndfu` — checkm8.
- `LukeZGD/Legacy-iOS-Kit` — SSH ramdisk / tooling.
- `tpoechtrager/cctools-port` — `ld64` for Linux.
- `theos/sdks` — iOS SDKs.
- `Jean-Baptiste Bédrune` / `iphone-dataprotection` — keybag/EMF tooling.
- `apple-oss-distributions/IOKitUser`, `phracker/MacOSX-SDKs` — IOKit headers.
