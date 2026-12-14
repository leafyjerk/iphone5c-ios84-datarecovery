# How we got here — process, dead ends, and reasoning

`NOTES.md` is the recipe. This is the unpolished story: what we assumed, what
failed, and why the final path looks the way it does. It is written so someone
with the same problem can avoid the same detours.

## 0. Starting point

An iPhone 5c (A6, iOS 8.4), passcode-locked and in the "iPhone is disabled"
state, with a full encrypted data-partition image already on the PC and no
SHSH blobs (so no restore lifeline). Goal: the owner's own photos and messages.
Everything below assumes physical access and ownership.

## 1. "Just reset the failed tries" — why that is not the unlock

The first instinct was reasonable: SSH in, set the attempt counter to 0, type
the code. It does not work, for several reasons:

- The phone's normal iOS has no SSH server; the shell we had was a **ramdisk**
  shell, not the running OS.
- In the ramdisk the data partition is a **read-only ciphertext** mount until
  the keybag is unlocked, so `com.apple.springboard.plist` is not editable text.
- Most importantly, the counter is a **delay**, not the lock. Clearing it lets
  you *try*; it does not make a wrong code right.

Later we found the 10-try state in `com.apple.springboard.plist`
(`SBDeviceLockFailedAttempts`, `SBDeviceLockBlocked`, …). The system keybag
itself only carries `HMCK/ITER/SALT/VERS`, and effaceable storage has no
lockout locker — but clearing the plist was **not sufficient** on our device
(see §8). The real unlock was still the PIN, recovered separately.

## 2. The A4-era toolkit and the hardware-bound KDF

`iphone-dataprotection` was the obvious offline tool, but its README says
newer devices are unsupported, and its patches are for iOS 4/5/6. More
fundamentally:

- The passcode key is derived by `AppleKeyStore_derivation`, which loops over
  the AES accelerator with the **UID key** (`kIOAESAcceleratorUIDMask`). That
  is hardware-bound; you cannot reproduce it on the PC from `key835` alone.
- So "brute force the image on the desktop" is not a thing. The guess loop has
  to run on the phone's AES engine.

This is the key architectural point that rules out a whole category of plans.

## 3. AMFI: the wrong bootarg

A previous session built `device_infos` and saw it die with `Trace/BPT trap: 5`
right after dyld loaded every library. The conclusion was "AMFI". The fix the
kit used was `amfi=0xff` — which **this kernel ignores**.

The breakthrough was reading the kernel's own strings: next to
`_PE_parse_boot_argn` are `amfi_allow_any_signature`,
`amfi_get_out_of_my_way`, and `cs_enforcement_disable`. `amfi_get_out_of_my_way`
is the iOS 7–10 switch. Booting with it let our ad-hoc/`ldid` binary run.

Lesson: don't trust a generic bootarg from a toolkit; read what the target
kernel actually parses.

A subtlety: even with AMFI off, the old `device_infos` binary still trapped
(its own assert/bug). Our rebuilt `bruteforce` ran fine. One binary crashing is
not proof about the whole environment.

## 4. tfp0: why the runtime patch failed

The toolkit can patch the AES kext at runtime:

```c
task_for_pid(mach_task_self(), 0, &kernel_task);
vm_write(kernel_task, addr, value);
```

On the stock SSH ramdisk this returns **5** (`KERN_FAILURE`) — there is no
`tfp0`. No amount of entitlement signing fixes that; the kernel has to allow
it. So the alternative was to patch the **kernelcache** and boot that.

## 5. Finding the UID gate

The iOS 6 byte pattern (`B0 F5 FA 6F 00 F0 92 80`) is absent in 8.4. The kext
is Thumb-2 with most C++ symbols stripped, so linear disassembly of the
`__PRELINK_TEXT` section desyncs and the strings live after a stub table.

The reliable approach was to search for the **mask comparison** rather than the
old bytes. A byte-aligned Thumb-2 sweep found:

```
80810db8: cmp.w  r0, #0x3e8      ; GID
80810dbc: it ne
80810dbe: cmpne.w r0, #0x7d0     ; UID   -> b0 f5 fa 6f
80810dc2: beq.w  0x80810eca      ; deny  -> 00 f0 82 80
```

The deny path returns `r4 = 0xe00002c1` (`kIOReturnNotPrivileged`). Replacing
the `beq.w` with `movs r0,#0; movs r0,#0` (`00 20 00 20`) makes UID fall through
to the normal AES path. The 8-byte sequence is unique, and the offset is the
same in 12H143 and 12H321.

## 6. Building armv7s on Linux (the accidental yak-shave)

- Public iOS SDKs have **no IOKit headers**; reconstruct them from the macOS
  10.13 SDK plus `IOKitUser`, with a `libkern/OSTypes.h` stub that just includes
  `MacTypes.h` (otherwise `UnsignedWide`/`AbsoluteTime` collide).
- **LLVM `ld64.lld` cannot link 32-bit Mach-O** — both v20 and v23 reject
  `-arch armv7/armv7s`. cctools-port `ld64` 957.1 does, but needs libdispatch,
  and its `configure` checks `-lBlocksRuntime` *before* it adds the dispatch
  path, so you have to pass `LDFLAGS` manually.
- Link against the **real dylibs** from a decrypted ramdisk, not `.tbd` stubs
  (stubs need libtapi).

Two practical traps:

- Piping a binary through `ssh -tt` corrupts it (the PTY mangles stdin). Upload
  with no PTY, run separately with a PTY if needed.
- The minimal ramdisk lacks `head`, `tail`, `wc`, `od`, `find`. Use `sed`,
  `ls`, `/bin/tar`, and shell builtins, or pipe to the PC.

## 7. The brute force

`bruteforce -u` (the userland method) ran after the kernelcache patch. It
printed `keyboardType=0` (simple PIN) and walked 0000–9999, finally producing
the PIN and the class keys. Before the patch, the same run printed
`Tangling: IOConnectCallStructMethod fail : e00002c1` on every guess — a clean
signal that the UID gate was the blocker.

The default (kext) method was avoided: its selectors are A4-era, and calling a
wrong `AppleKeyStore` selector on 8.4 is not worth the risk.

## 8. Lockout reset

We backed up the original `com.apple.springboard.plist`, set:

```
SBDeviceLockFailedAttempts = 0
SBDeviceLockBlocked = False
SBDeviceLockBlockTimeIntervalSinceReferenceDate = 0.0
SBDeviceLockBlockStateGeneration = 0
```

wrote it back (data partition mounted rw, keybag unlocked), verified the
read-back, and rebooted.

**Result: it did not work.** The phone still showed "connect to iTunes" after
the reboot, so the SpringBoard plist is not the only gate on 8.4 — the block is
likely re-derived from keybagd/keystore state or the generation counter. We
stopped there because the data was already recovered. (A full erase would reset
it, but that destroys the device data and is not needed for recovery.)

## 9. Getting the data out — and the offline decrypter bug

The obvious path was `emf_decrypter.py` on the image. It **does not work** here:

- The volume reports `cprotect version: 4`.
- The 2012 `EMFFile.processBlock` v4 path applies an EMF layer and derives IVs
  from a running byte offset. With the wrong `dataVolumeOffset` (the tool wrote
  `0`; the real value was `614400`) it is obviously garbage, but even with
  614400 the output is still garbage for every IV/EMF variant we tried.
- We did not fully root-cause it (units vs. EMF layer vs. something else);
  the first 16 bytes of `sms.db` never became `SQLite format 3`.

The pivot that worked: once the PIN was known, call
`AppleKeyStoreUnlockDevice(pin)` on the device. It returned
`kIOReturnSuccess`, the kernel keybag unlocked, and reads from `/mnt2`
returned **plaintext**. Then `tar` streamed the data off, no offline crypto
needed.

Lesson: for iOS 7+, on a checkm8-capable device, the on-device kext unlock is
far more reliable than the legacy offline decrypter.

## 10. Inventory surprises

- `7z` reported **0 bytes** for the large DCIM files; `hfsplus` showed the real
  sizes. 7-Zip mishandles HFS extents/overflow; use `hfsplus` for extraction.
- 237 DCIM files included **10 zero-byte placeholders** (failed screenshots),
  so the real Camera Roll was 227 assets.
- `Photos.sqlite` showed **249 assets** (238 photos + 11 videos): 227 DCIM +
  **22 Photo Stream** photos in `PhotoStreamsData`. The first "all photos"
  folder missed those 22.
- **43 of the DCIM assets were trashed/deleted** but still on disk, and 21 were
  hidden in the app — both recoverable.
- `PhotoData/CPL` was empty (no iCloud-only originals); `PhotoData/Mutations`
  held edited derivatives, not extra photos.
- The 40 **message attachments** live in `SMS/Attachments`, separate from the
  Camera Roll. They were never part of `photos_by_date`.

Lesson: verify against the app's own database before declaring "that's all."

## 11. What we'd do differently

- Read the target kernel's bootarg strings before trusting a toolkit's
  `amfi=0xff`.
- Try the on-device `AppleKeyStoreUnlockDevice` earlier instead of porting the
  offline decrypter.
- Check `Photos.sqlite` before counting photos.
- Don't diagnose "AMFI" from one binary's SIGTRAP when another binary runs.
- Don't assume the SpringBoard plist is the only lockout gate; on 8.4 clearing
  it was not sufficient, so the state is likely keystore-enforced.
- Don't pipe binaries through a PTY.

## 12. Ethics

These are legacy devices and public techniques, but the capability is
dual-use. This write-up is deliberately scoped to a device you own, with
physical access, on an end-of-life OS. It documents *why* the methods work, not
a one-click tool for someone else's phone.
