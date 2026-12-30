#!/bin/bash
# Builds the watching player (watch.c) beside the test core: ~/sotn-work/b/work/host/watch. Run tests/sotn_build_host.sh first.
set -e
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"; ROOT="$HERE/../.."
H="${HOST_DIR:-$HOME/sotn-work/b/work/host}"; J=/usr/lib/jvm/java-17-openjdk-amd64/include; RC="$ROOT/app/jni/rcheevos"
[ -f "$H/libpcsx_rearmed.so" ] || { echo "no test core in $H: run tests/sotn_build_host.sh first"; exit 1; }
mapfile -t RCS < <(find "$RC/src" -name '*.c' | LC_ALL=C sort)
gcc -O3 -march=native -w -I$J -I$J/linux -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG -I"$ROOT/app/jni" -I"$RC/include" -I"$RC/src" \
  "$HERE/watch.c" "$ROOT/app/jni/ra.c" "${RCS[@]}" -o "$H/watch.new" -L"$H" -lpcsx_rearmed -Wl,-rpath,. -lpthread -lm
mv "$H/watch.new" "$H/watch"; echo "$H/watch"
