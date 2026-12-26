#!/bin/bash
# One-time setup on Linux or WSL (Ubuntu 24.04 or later): packages, third-party sources, work folders. --no-apt leaves the packages out.
# Nothing here runs third-party build scripts: the core is compiled by core/build_core.sh and tests/build_*.sh.
set -e
ROOT="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
cd "$ROOT"
if [ "$1" != "--no-apt" ]; then
  sudo apt-get update
  sudo apt-get install -y clang-18 lld-18 llvm-18 aapt zipalign apksigner dalvik-exchange android-sdk-platform-23 \
    openjdk-17-jdk-headless python3-pil git zip \
    gcc-aarch64-linux-gnu libc6-dev-arm64-cross qemu-user xdelta3
  # only tests/scripts/sotn_cam_asm.sh needs it (core/ws/sotn_cam.s, whose words are in sotn_ws.c)
  sudo apt-get install -y binutils-mipsel-linux-gnu 2>/dev/null || echo "binutils-mipsel-linux-gnu not available (sotn_cam_asm.sh only)"
  # toolchain/android-clang calls clang-18 itself; the host test builds use plain "clang"/"ld.lld"
  command -v clang >/dev/null || sudo ln -s /usr/bin/clang-18 /usr/local/bin/clang
  command -v ld.lld >/dev/null || sudo ln -s /usr/bin/ld.lld-18 /usr/local/bin/ld.lld
  pip3 install --break-system-packages -q capstone playwright 2>/dev/null || true
fi
mkdir -p third_party
# pcsx_rearmed (libretro fork) at the commit every build so far used, with libpicofe
if [ ! -d third_party/pcsx_rearmed ]; then
  git clone https://github.com/libretro/pcsx_rearmed third_party/pcsx_rearmed
  git -C third_party/pcsx_rearmed checkout c881679
  git -C third_party/pcsx_rearmed submodule update --init --recursive
fi
# bionic headers + .map.txt files only (for the Android stub sysroot in toolchain/)
if [ ! -d third_party/bionic ]; then
  git clone --filter=blob:none --sparse https://github.com/aosp-mirror/platform_bionic third_party/bionic
  git -C third_party/bionic checkout 731631f
  git -C third_party/bionic sparse-checkout set --no-cone /libc/include/ /libc/kernel/uapi/ /libc/kernel/android/ \
    /libc/arch-common/ /libc/libc.map.txt /libm/libm.map.txt /libm/include/ /libdl/libdl.map.txt /libc/private/
fi
# the stub Android sysroot toolchain/android-clang links against
[ -f toolchain/sysroot/usr/lib/libc.so ] || toolchain/build_sysroot.sh
# pcsx_rearmed needs a generated header the makefiles would make
[ -f core/inc/revision.h ] || echo '#define REV "c881679"' > core/inc/revision.h
# work folders for the tests that run the core on the PC
mkdir -p work/host work/arm work/hostdbg
echo
echo "Done. Next: step 2 in BUILDING.md."
