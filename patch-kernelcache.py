#!/usr/bin/env python3
"""Patch the A6 / iOS 8.4 IOAESAccelerator UID gate in a DECRYPTED kernelcache.

The gate is Thumb-2:

    cmp.w  r0, #0x3e8      ; GID
    it ne
    cmpne.w r0, #0x7d0     ; UID   -> b0 f5 fa 6f
    beq.w  <deny>          ;       -> 00 f0 82 80
                           ; deny returns 0xe00002c1 (kIOReturnNotPrivileged)

Patching the `beq.w` to `movs r0,#0; movs r0,#0` (00 20 00 20) lets UID fall
through to the normal AES path.

Known offsets in kernelcache.release.n48 (12H143 and 12H321): 0x7c8dc2.
The 8-byte signature below is unique in those kernels.

Usage:
    patch-kernelcache.py kernelcache.dec kernelcache.patched
"""
import sys

SIG = bytes.fromhex("b0f5fa6f00f08280")
PATCH = bytes.fromhex("00200020")

def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    data = bytearray(open(src, "rb").read())
    hits = [i for i in range(len(data)) if data[i:i + 8] == SIG]
    if len(hits) != 1:
        print(f"expected exactly 1 signature match, found {len(hits)}")
        return 1
    off = hits[0]
    data[off + 4:off + 8] = PATCH
    open(dst, "wb").write(data)
    print(f"patched gate at file offset 0x{off + 4:x} (cmp.w at 0x{off:x})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
