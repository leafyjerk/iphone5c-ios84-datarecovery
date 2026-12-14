# Credits

This repository is a write-up plus original helper scripts. It does **not**
redistribute upstream code — links only. Please respect each project's license.

## Exploits / device tooling

- **checkm8** — axi0mX.
  <https://github.com/axi0mX/ipwndfu>
- **Legacy-iOS-Kit** — LukeZGD (SSH ramdisk, `a6meow`, firmware handling).
  <https://github.com/LukeZGD/Legacy-iOS-Kit>
- **iphone-dataprotection** — Jean-Baptiste Bédrune and contributors
  (comex, chronic dev team, idroid/openiboot team, iPhone Dev Team,
  Jonathan Zdziarski, msftguy, planetbeing).
  Repository used: <https://github.com/nabla-c0d3/iphone-dataprotection>
  (the upstream project ships no LICENSE file — link only, do not redistribute).
- **xpwntool / xpwn** — planetbeing and contributors.

## Build toolchain

- **cctools-port / ld64** — tpoechtrager.
  <https://github.com/tpoechtrager/cctools-port>
- **Theos SDKs** — <https://github.com/theos/sdks>
- **IOKitUser** — Apple OSS.
  <https://github.com/apple-oss-distributions/IOKitUser>
- **MacOSX-SDKs** — phracker.
  <https://github.com/phracker/MacOSX-SDKs>
- **ldid** — sbingner / Procursus.
  <https://github.com/ProcursusTeam/ldid>
- **libdispatch** — Apple.
  <https://github.com/apple/swift-corelibs-libdispatch>

## People

- **David (@leafyjerk)** — owner of the iPhone 5c used here. This recovery was
  performed on his own device, and he ran the physical DFU / ramdisk steps.
- **Claude (Anthropic)** — prior session: established the encrypted data
  partition image, explored the toolkit/ramdisk, and wrote the initial
  recovery-status handoff.
- **OpenCode coding agent (this session)** — kernelcache analysis, the AES UID
  gate patch, the armv7s build, the on-device keybag unlock, and the data
  extraction/export. (DeepSeek V4.1 Flash via OpenRouter, running in OpenCode.)

## Disclaimer

Only for devices you own and are authorized to access. iOS 8.4 is end-of-life;
these notes are for legacy data recovery, not for accessing other people's
devices.
