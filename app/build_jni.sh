#!/bin/bash
# Builds jni/psxlink.c into out/lib/arm64-v8a/libsotnlink.so, and copies in the core if core/ has a newer build.
# From 0.49 RetroAchievements (softcore) is in it too: jni/ra.c, jni/rajni.c and rcheevos 12.3.0 (jni/rcheevos, MIT), with
# rcheevos' own build switches (Dual Playbook 13). No disc hashing in C: the menu page works the hash out (menu/rahash.js).
# From SotN Dual 0.15, crash reports (Dual Playbook 15, Mega Man Legends Dual 0.19's): jni/crashlog.c (the signal handler and
# Native.crashInstall), and -fno-omit-frame-pointer so its report can follow the call chain. From 0.35 jni/cardsig.c too:
# Android's request to close the files on an SD card that goes out (CardWatch.java).
set -e
ROOT="${ROOT:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"
cd "$ROOT/app"
mkdir -p out/lib/arm64-v8a
J=/usr/lib/jvm/java-17-openjdk-amd64/include
CORE="$ROOT/core/pcsx_rearmed_libretro_android.so"
if [ -f "$CORE" ] && [ "$CORE" -nt out/lib/arm64-v8a/libpcsx_rearmed.so ]; then cp "$CORE" out/lib/arm64-v8a/libpcsx_rearmed.so; echo "core updated"; fi
[ -f out/lib/arm64-v8a/libpcsx_rearmed.so ] || { echo "no core yet: run core/build_core.sh first"; exit 1; }
mapfile -t RCS < <(find jni/rcheevos/src -name '*.c' | LC_ALL=C sort)
RC_DEFS="-DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG"
"$ROOT/toolchain/android-clang" -O2 -fno-omit-frame-pointer -w -shared $RC_DEFS -I$J -I$J/linux -Ijni -Ijni/rcheevos/include -Ijni/rcheevos/src \
  jni/psxlink.c jni/crashlog.c jni/cardsig.c jni/ra.c jni/rajni.c "${RCS[@]}" -o out/lib/arm64-v8a/libsotnlink.so \
  -Wl,-soname,libsotnlink.so -Lout/lib/arm64-v8a -lpcsx_rearmed -llog -lm -lc -ldl -Wl,-z,max-page-size=16384 -Wl,-z,defs
echo "built out/lib/arm64-v8a/libsotnlink.so ($(nm -D out/lib/arm64-v8a/libsotnlink.so | grep -c Java_) JNI functions)"
