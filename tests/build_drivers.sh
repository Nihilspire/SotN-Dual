#!/bin/bash
# Links tests/drive.c (a line-command driver around app/jni/psxlink.c) against the x86 and ARM test cores.
# From 0.49 psxlink.c calls RetroAchievements (app/jni/ra.c), so ra.c and rcheevos go in too; nothing turns RA on here,
# so every call does nothing (tests/ra covers it).
set -e
ROOT="${ROOT:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}"
J=/usr/lib/jvm/java-17-openjdk-amd64/include
RC="$ROOT/app/jni/rcheevos"
mapfile -t RCS < <(find "$RC/src" -name '*.c' | LC_ALL=C sort)
RA=(-DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG -I"$ROOT/app/jni" -I"$RC/include" -I"$RC/src")
cd "$ROOT/work/host" && gcc -O1 -w -I$J -I$J/linux "${RA[@]}" "$ROOT/tests/drive.c" "$ROOT/app/jni/ra.c" "${RCS[@]}" -o drive -L. -lpcsx_rearmed -Wl,-rpath,. -lpthread -lm && echo "work/host/drive"
if [ -f "$ROOT/work/arm/libpcsx_rearmed.so" ]; then
  cd "$ROOT/work/arm" && aarch64-linux-gnu-gcc -O1 -w -I$J -I$J/linux "${RA[@]}" "$ROOT/tests/drive.c" "$ROOT/app/jni/ra.c" "${RCS[@]}" -o drive -L. -lpcsx_rearmed -Wl,-rpath,'$ORIGIN' -lpthread -lm && echo "work/arm/drive"
fi
if [ -f "$ROOT/work/hostdbg/libpcsx_rearmed.so" ]; then cp "$ROOT/work/host/drive" "$ROOT/work/hostdbg/drive"; fi
