#!/bin/bash
# tests/app (0.35, from Koudelka Dual's): builds what runs the real app on the PC, into ~/<WORK>/rig (RIG_WORK or RIG_OUT for another folder):
#   sdk.jar       the SDK's android.jar with bodies that call the phone (sdk/Rewrite.java)
#   phone/        the phone (fake/), org.json
#   app/          the app's own Java, compiled as the APK build compiles it
#   lib/          the app's native library from app/jni for this PC, and the test core (CORE in game.env, or RIG_CORE)
# bash tests/app/build.sh   (RIG_SRC=folder: another version's app/ folder, for comparing)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../.." && pwd)"
. "$HERE/game.env"
APP="${RIG_SRC:-$ROOT/app}"; O="${RIG_OUT:-${RIG_WORK:-$HOME/$WORK}/rig}"; CORE="${RIG_CORE:-$HOME/$CORE}"
J=/usr/lib/jvm/java-17-openjdk-amd64; SDK="${RIG_ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"
X=(--add-exports java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED --add-exports java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED)
[ -s "$CORE" ] || { echo "no test core ($CORE): bash tests/sotn_build_host.sh first"; exit 1; }
mkdir -p "$O/lib"
if [ ! -s "$O/sdk.jar" ] || [ "$HERE/sdk/Rewrite.java" -nt "$O/sdk.jar" ]; then
  mkdir -p "$O/sdk"; "$J/bin/javac" -nowarn "${X[@]}" -d "$O/sdk" "$HERE/sdk/Rewrite.java"
  "$J/bin/java" "${X[@]}" -cp "$O/sdk" Rewrite "$SDK" "$O/sdk.jar"
fi
rm -rf "$O/phone" "$O/app"; mkdir -p "$O/phone" "$O/app"
"$J/bin/javac" -nowarn -Xlint:-options --release 17 -encoding UTF-8 -cp "$O/sdk.jar" -d "$O/phone" "$HERE"/org/json/*.java "$HERE"/fake/*.java &
A=$!
"$J/bin/javac" -nowarn -Xlint:-options --release 8 -encoding UTF-8 -cp "$SDK" -d "$O/app" "$APP/src/${PKG//.//}"/*.java &
B=$!
C=
SO="$O/lib/lib$LIB.so"
# the test core whenever it differs, so that a new one is always the one that's tested
cmp -s "$CORE" "$O/lib/libpcsx_rearmed.so" || { cp "$CORE" "$O/lib/"; echo "core updated"; }
if [ ! -s "$SO" ] || [ -n "$(find "$APP/jni" "$APP/../core/ws" "$HERE/glue.c" -newer "$SO" -name '*.[ch]' | head -1)" ]; then
  RC="$APP/jni/rcheevos"; mapfile -t RCS < <(find "$RC/src" -name '*.c' | LC_ALL=C sort)
  CS=(); [ ! -f "$APP/jni/cardsig.c" ] || CS=("$APP/jni/cardsig.c")     # from 0.35: the real signal reaches the app here as well
  gcc -shared -fPIC -O1 -w -D_GNU_SOURCE -DRIG_PKG="${PKG//./_}" -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG \
    -I"$J/include" -I"$J/include/linux" -I"$APP/jni" -I"$RC/include" -I"$RC/src" \
    -o "$SO" "$APP/jni/ra.c" "$APP/jni/rajni.c" "${CS[@]}" "$HERE/glue.c" "${RCS[@]}" -L"$O/lib" -lpcsx_rearmed -Wl,-rpath,'$ORIGIN' -lpthread -lm &
  C=$!
fi
wait $A; wait $B; [ -z "$C" ] || wait $C
echo "built: $O"
