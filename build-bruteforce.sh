#!/usr/bin/env bash
# Build iphone-dataprotection's `bruteforce` for armv7s / iOS 8 on Linux.
#
# Prerequisites (see BUILD-NOTES.md):
#   - clang (targets armv7s Mach-O)
#   - Theos iPhoneOS9.3.sdk
#   - reconstructed IOKit headers tree
#   - cctools-port ld64 (LLVM ld64.lld cannot link 32-bit Mach-O)
#   - the real armv7s dylibs from a decrypted ramdisk
#   - ldid + the toolkit entitlements
#
# Override any of the paths below via environment variables.
set -euo pipefail

IPDP=${IPDP:-$HOME/iphone-dataprotection}                 # upstream repo
SDK=${SDK:-$HOME/iPhoneOS9.3.sdk}                         # Theos SDK
INC=${INC:-$HOME/iokit-headers}                           # IOKit headers tree
LD64=${LD64:-$HOME/cctools-port/cctools/ld64/src/ld/ld}   # cctools-port ld64
RDLIB=${RDLIB:-$HOME/rdroot/ramdisk}                      # extracted ramdisk root
LDID=${LDID:-ldid}
OUT=${OUT:-./bruteforce}

for p in "$IPDP/ramdisk_tools" "$SDK" "$INC" "$LD64" "$RDLIB/usr/lib"; do
    [ -e "$p" ] || { echo "missing: $p" >&2; exit 1; }
done

cd "$IPDP/ramdisk_tools"
SRCS=(
  systemkb_bruteforce.c AppleKeyStore.c AppleEffaceableStorage.c IOKit.c
  IOAESAccelerator.c util.c registry.c AppleKeyStore_kdf.c
  bsdcrypto/pbkdf2.c bsdcrypto/sha1.c bsdcrypto/rijndael.c
  bsdcrypto/key_wrap.c device_info.c ioflash/ioflash.c
  ioflash/IOFlashPartitionScheme.c kernel_patcher.c
)

OBJ=$(mktemp -d)
trap 'rm -rf "$OBJ"' EXIT
for s in "${SRCS[@]}"; do
    clang -target armv7s-apple-ios8.0 -isysroot "$SDK" \
        -miphoneos-version-min=8.0 -I. -I"$INC" -O2 -w \
        -c "$s" -o "$OBJ/$(basename "${s%.c}").o"
done

"$LD64" -arch armv7s -platform_version ios 8.0 9.3 -syslibroot "$RDLIB" \
    -o "$OUT" "$OBJ"/*.o \
    -framework CoreFoundation -framework IOKit -framework Security -lSystem

"$LDID" -S"$IPDP/ramdisk_tools/entitlements.plist" "$OUT"
file "$OUT"
