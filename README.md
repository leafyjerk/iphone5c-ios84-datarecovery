# iPhone 5c (A6, iOS 8.4) — legacy data-recovery notes

Scope: recovering data from **your own** passcode-locked iPhone 5c
(iPhone5,3 / n48ap, A6 / s5l8950x, iOS 8.4). iOS 8.4 is end-of-life and
these techniques are for legacy data recovery on hardware you own and have
physical access to. They do not apply to newer devices, and are not for
accessing devices you do not own.

## Contents

- `NOTES.md` — the technical chain and findings (offsets, bootargs, caveats).
- `PROCESS.md` — the story: dead ends, wrong assumptions, and reasoning.
- `patch-kernelcache.py` — apply the A6/iOS 8.4 AES UID gate patch to a
  **decrypted** kernelcache.
- `reset-lockout.py` — clear the SpringBoard failed-attempt/lockout keys in a
  pulled `com.apple.springboard.plist`.
- `build-bruteforce.sh` / `BUILD-NOTES.md` — build the
  `iphone-dataprotection` `bruteforce` tool for armv7s on Linux.

No device keys, passcodes, disk images, or personal data are included.

## High-level chain

1. **checkm8** via `a6meow` (a USB 2.0 hub makes it reliable on A6) →
   boot a Legacy-iOS-Kit SSH ramdisk.
2. Boot with `amfi_get_out_of_my_way=1` — **not** `amfi=0xff`, which iOS 8.4
   ignores (this is why ad-hoc binaries get SIGTRAP'd).
3. Patch the ramdisk kernelcache's AES UID gate
   (`cmp.w r0,#0x7d0` + `beq.w <deny>` → fall through).
4. Build/run `bruteforce -u` to recover a 4-digit PIN and the class keys.
5. Unlock the kernel keybag with `AppleKeyStoreUnlockDevice(pin)`; after that,
   reads from the mounted data partition return plaintext.
6. Optionally reset the SpringBoard lockout keys if you want to type the PIN
   on the device instead of reading data from the ramdisk.

## Important caveats

- The ramdisk boot is tethered / RAM-only; the kernelcache patch does not
  require writing to NAND.
- **Do not restore or update** the device. A restore destroys the effaceable
  keys needed to decrypt an existing image.
- Clearing the SpringBoard lockout keys did **not** clear the 10-try state on
  the 8.4 device we tested; the data-recovery path does not depend on it.
- The offline `emf_decrypter` from `iphone-dataprotection` produces garbage on
  iOS 7+/8 (`cprotect v4`); use the on-device kext unlock instead.
- Only use this on a device you own and are authorized to access.

## Credits

See [CREDITS.md](CREDITS.md). Upstream projects are linked, not redistributed.

