#!/usr/bin/env python3
"""Clear the iOS SpringBoard failed-attempt / lockout keys in a plist.

The 10-try "iPhone is disabled / connect to iTunes" state on iOS 8 is stored in
/mobile/Library/Preferences/com.apple.springboard.plist:

    SBDeviceLockFailedAttempts
    SBDeviceLockBlocked
    SBDeviceLockBlockTimeIntervalSinceReferenceDate
    SBDeviceLockBlockStateGeneration

The system keybag itself has no failed-attempt counter, and effaceable storage
has no lockout locker, so resetting these keys (with the data partition mounted
rw and the keybag unlocked) and rebooting is the lever.

This does NOT reveal or change the passcode; it only clears the attempt state.

Usage:
    reset-lockout.py com.apple.springboard.plist com.apple.springboard.reset.plist
"""
import sys
import plistlib

def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, "rb") as f:
        d = plistlib.load(f)
    d["SBDeviceLockFailedAttempts"] = 0
    d["SBDeviceLockBlocked"] = False
    d["SBDeviceLockBlockTimeIntervalSinceReferenceDate"] = 0.0
    d["SBDeviceLockBlockStateGeneration"] = 0
    with open(dst, "wb") as f:
        plistlib.dump(d, f, fmt=plistlib.FMT_BINARY)
    print(f"wrote {dst}")
    print("  SBDeviceLockFailedAttempts = 0")
    print("  SBDeviceLockBlocked = False")
    print("  block time / generation cleared")
    return 0

if __name__ == "__main__":
    sys.exit(main())
