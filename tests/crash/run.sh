#!/bin/bash
# tests/crash/run.sh (Linux or WSL): Symphony of the Night Dual's crash reports (0.15).
#   bash tests/crash/run.sh [work folder]     (default ~/sotn-work/crash; only its native/, java/ and android/ are replaced)
# 1. jni/crashlog.c with the host gcc (CC=clang works too): real crashes in child processes (a bad write three calls deep,
#    abort(), a divide by zero, a trap, a frame pointer into nowhere, a crash on a thread named GLThread, a crash in code
#    made at run time); each report checked, and each child must still die of its own signal.
# 2. The deep case on its own, its frames named by addr2line: deep3, deep2, deep1, main in that order.
# 3. CrashReport.java and CrashCollect.java compiled as build.sh compiles them (javac --release 8 against android-23's
#    android.jar, then dx for API 23), and CrashReportTest.java on the JVM.
# 4. jni/crashlog.c built for the phone with the app's own android-clang, in the folder the app was built in (this one once setup.sh
#    has run here, else tests/sotn_build_apk.sh's; SOTN_BUILD names another), into a library of its own with -z defs: it compiles for
#    arm64, needs nothing beyond libc and libdl, and exports Native.crashInstall.
# 5. (0.35) jni/cardsig.c with the host gcc: Android's signal about a card, in children that are really sent it; and built for the phone.
set -e
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
D="$(cd "$HERE/../.." && pwd)"
W="${1:-${SOTN_CRASH_WORK:-$HOME/sotn-work/crash}}"
CC="${CC:-gcc}"
# deep3 keeps a local on the stack: gcc 15 gives a leaf that never touches the stack no frame, even with
# -fno-omit-frame-pointer, and its caller then drops out of the chain. (On the phone, clang leaves arm64 leaf functions
# without a frame record too; the report's "(lr)" line names their caller there.)
CFLAGS="-O1 -g -fno-omit-frame-pointer"
JDK=/usr/lib/jvm/java-17-openjdk-amd64/bin
AJAR=/usr/lib/android-sdk/platforms/android-23/android.jar
mkdir -p "$W"; W="$(cd "$W" && pwd)"
rm -rf "$W/native" "$W/java" "$W/android"
mkdir -p "$W/native" "$W/java/app" "$W/java/test" "$W/java/dir" "$W/android"

echo "== 1. the native handler ($CC)"
"$CC" $CFLAGS -pthread -o "$W/native/nativetest" "$HERE/nativetest.c" "$D/app/jni/crashlog.c" -ldl
"$W/native/nativetest" "$W/native/report.txt" > "$W/native/native.log" || { cat "$W/native/native.log"; echo "native: FAILED"; exit 1; }
grep -E '^(ok|FAIL)' "$W/native/native.log"
tail -1 "$W/native/native.log"

echo "== 2. the deep case's frames by name (addr2line)"
cat > "$W/native/one.c" <<'EOF'
#include "crashlog.h"
__attribute__((noinline)) void deep3(volatile int *p) { volatile int one = 1; *p = one; }
__attribute__((noinline)) void deep2(volatile int *p) { deep3(p); __asm__ volatile(""); }
__attribute__((noinline)) void deep1(volatile int *p) { deep2(p); __asm__ volatile(""); }
int main(int c, char **v) { (void)c; crashlog_install(v[1]); W("the deep case"); deep1((volatile int *)16); return 0; }
EOF
"$CC" $CFLAGS -I"$D/app/jni" -o "$W/native/one" "$W/native/one.c" "$D/app/jni/crashlog.c" -ldl
( "$W/native/one" "$W/native/one.txt" ) 2>/dev/null || true     # it crashes on purpose
grep -o 'one+0x[0-9a-f]*' "$W/native/one.txt" | sed 's/one+//' | addr2line -f -e "$W/native/one" | grep -v '^/' | grep -v '^??' > "$W/native/names.txt" || true
names=$(tr '\n' ' ' < "$W/native/names.txt")
echo "deep case frames: $names"
case "$names" in *"deep3 deep2 deep1 main"*) echo "ok   frames by name: deep3 deep2 deep1 main";; *) echo "FAIL frames by name"; exit 1;; esac

echo "== 3. CrashReport.java and CrashCollect.java (javac --release 8 against android-23, dx), CrashReportTest on the JVM"
"$JDK/javac" --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d "$W/java/app" -classpath "$AJAR" \
  "$D/app/src/com/jack/sotndual/CrashReport.java" "$D/app/src/com/jack/sotndual/CrashCollect.java"
echo "ok   both compile as build.sh compiles them"
if command -v dalvik-exchange > /dev/null; then
  dalvik-exchange --dex --min-sdk-version=23 --output="$W/java/classes.dex" "$W/java/app" && echo "ok   dx takes them for API 23"
else echo "(no dalvik-exchange here: the dx step skipped)"; fi
"$JDK/javac" --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d "$W/java/test" -classpath "$W/java/app:$AJAR" "$HERE/CrashReportTest.java"
"$JDK/java" -cp "$W/java/test:$W/java/app:$AJAR" com.jack.sotndual.CrashReportTest "$W/java/dir"

echo "== 4. jni/crashlog.c for the phone (android-clang, as build_jni.sh)"
B="${SOTN_BUILD:-$D}"    # toolchain/ and third_party/bionic, no spaces in its path
{ [ -d "$B/third_party/bionic" ] && [ "$B" = "${B// /}" ]; } || B="$HOME/sotn-work/apk"
if [ -f "$B/toolchain/android-clang" ] && [ -d "$B/third_party/bionic" ]; then
  J=/usr/lib/jvm/java-17-openjdk-amd64/include
  ACC="$W/android/android-clang"
  # a copy that knows its folder, as it is run from another
  sed -e "s|^ROOT=.*|ROOT='$B'|" -e 's/\$ROOT/"$ROOT"/g' "$B/toolchain/android-clang" > "$ACC"
  L="$W/android/libcrashlog.so"
  sh "$ACC" -O2 -w -fno-omit-frame-pointer -shared -I$J -I$J/linux -I"$D/app/jni" "$D/app/jni/crashlog.c" -o "$L" \
    -Wl,-soname,libcrashlog.so -lc -ldl -Wl,-z,max-page-size=16384 -Wl,-z,defs
  readelf -h "$L" | grep -q 'AArch64' && echo "ok   an arm64 library, linked with -z defs"
  nm -D "$L" | grep -q ' T Java_com_jack_sotndual_Native_crashInstall$' && echo "ok   exports Java_com_jack_sotndual_Native_crashInstall" \
    || { echo "FAIL Native.crashInstall not exported"; exit 1; }
  [ "$(nm -D "$L" | grep -cE ' [TB] (crashlog_install|crashlog_where|crashlog_frames)$')" = 3 ] \
    && echo "ok   exports crashlog_install, crashlog_where, crashlog_frames" || { echo "FAIL crashlog symbols"; exit 1; }
  echo "     needs from libc/libdl: $(nm -D --undefined-only "$L" | awk '{print $2}' | tr '\n' ' ')"
else
  echo "(run bash setup.sh first for this one: the phone build check skipped)"
fi
echo "== 5. jni/cardsig.c: a card that goes out ($CC, then the phone's)"
J=/usr/lib/jvm/java-17-openjdk-amd64/include
"$CC" -O1 -g -Wall -pthread -I$J -I$J/linux -o "$W/native/cardsigtest" "$HERE/cardsigtest.c"
"$W/native/cardsigtest"
if [ -n "${ACC:-}" ]; then
  L="$W/android/libcardsig.so"
  sh "$ACC" -O2 -w -shared -I$J -I$J/linux "$D/app/jni/cardsig.c" -o "$L" -Wl,-soname,libcardsig.so -lc -Wl,-z,max-page-size=16384 -Wl,-z,defs
  [ "$(nm -D "$L" | grep -cE ' T Java_com_jack_sotndual_Native_card(Asked|Not)$')" = 2 ] && echo "ok   built for the phone, and exports cardAsked and cardNot" || { echo "FAIL Native.cardAsked and cardNot not exported"; exit 1; }
fi
echo "== all crash tests passed"
