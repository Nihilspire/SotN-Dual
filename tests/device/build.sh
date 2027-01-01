#!/bin/bash
# Builds a copy of the app under a name of its own (com.jack.sotndual.playtest, "SotN Dual TEST") with the player for tests/playthrough's recordings in it (Play.java, glue.c):
# ~/sotn-work/twin/SotN Dual TEST.apk. It asks for no permission at all, so Android keeps it out of the SotN folder and off the network: the saves, the settings and the login of
# the app itself stay as they are, and nothing it plays can count for RetroAchievements.
# Run tests/sotn_build_apk.sh first: its tree gives the sources and the core, so but for the changes below this is the app as delivered.
set -e
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"; W="${WORK:-$HOME/sotn-work}"; B="$W/apk"; T="$W/twin"
[ -f "$B/app/out/lib/arm64-v8a/libpcsx_rearmed.so" ] || { echo "no build of the app in $B: run tests/sotn_build_apk.sh first"; exit 1; }
mkdir -p "$T"
rsync -a --delete --exclude /signing --exclude '/*.apk*' --exclude /gen --exclude /obj --exclude /dex "$B/app/" "$T/app/"
cp "$HERE/Play.java" "$T/app/src/com/jack/sotndual/"; cp "$HERE/glue.c" "$HERE/sum.h" "$T/app/jni/"
ln -sfn "$B/core" "$T/core"                                                                          # psxlink.c reads core/ws/dual_ws.h beside the app's folder
cd "$T/app"
python3 - <<'E'
"""what is changed in the copy: each text has to be there exactly once"""
S = 'src/com/jack/sotndual/'
C = {'AndroidManifest.xml': [
        ('package="com.jack.sotndual"', 'package="com.jack.sotndual.playtest"'), ('android:name=".MainActivity"', 'android:name="com.jack.sotndual.MainActivity"'), ('android:label="SotN Dual"', 'android:label="SotN Dual TEST"'),
        *[('    <uses-permission android:name="android.permission.%s" />\n' % p, '') for p in ('READ_EXTERNAL_STORAGE', 'WRITE_EXTERNAL_STORAGE', 'INTERNET')]],
     S + 'Emu.java': [
        ('        long now = now();\n        synchronized (lock) {\n            long prev', '        long now = now();\n        Play.tick();\n        synchronized (lock) {\n            long prev'),
        ('            int frames;\n            if (fastForward', '            int frames = Play.frames();\n            if (frames > 0) {}\n            else if (fastForward'),
        ('                Native.runFrame();\n', '                if (Play.still()) break;\n                Native.runFrame();\n'),
        ('pumpAudio(!fastForward && !muted && !rewinding);', 'pumpAudio(!fastForward && !muted && !rewinding && Play.loud());')],
     S + 'MainActivity.java': [
        ('    private final Emu emu = ', '    final Emu emu = '), ('    private SharedPreferences prefs;', '    SharedPreferences prefs;'), ('    private GameView gameView;', '    GameView gameView;'),
        ('    private WebView menu, link;', '    WebView menu, link;'), ('    private LinkPresentation presentation;', '    LinkPresentation presentation;'), ('    private boolean running = false,', '    boolean running = false,'),
        ('    private void requestStorage(boolean byButton) {\n', '    private void requestStorage(boolean byButton) {\n        if (VERSION != null) return;   // the copy has no permission to ask for\n'),
        ('Native.setVariable("pcsx_rearmed_drc", "enabled");', 'Native.setVariable("pcsx_rearmed_drc", prefs.getBoolean("playExact", false) ? "disabled" : "enabled");'),
        ('        if (freshRun) CrashCollect.checkLastRun(', '        Play.begin(this);\n        if (freshRun) CrashCollect.checkLastRun(')]}
for f, L in C.items():
    t = open(f, encoding='utf-8', newline='').read()
    for a, b in L:
        assert t.count(a) == 1, '%s: %d times: %s' % (f, t.count(a), a)
        t = t.replace(a, b)
    open(f, 'w', encoding='utf-8', newline='').write(t)
E
J=/usr/lib/jvm/java-17-openjdk-amd64; AJAR=/usr/lib/android-sdk/platforms/android-23/android.jar
mapfile -t RCS < <(find jni/rcheevos/src -name '*.c' | LC_ALL=C sort)
"$B/toolchain/android-clang" -O2 -fno-omit-frame-pointer -w -shared -DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP -DNDEBUG -I$J/include -I$J/include/linux -Ijni -Ijni/rcheevos/include -Ijni/rcheevos/src \
  jni/glue.c jni/crashlog.c jni/cardsig.c jni/ra.c jni/rajni.c "${RCS[@]}" -o out/lib/arm64-v8a/libsotnlink.so -Wl,-soname,libsotnlink.so -Lout/lib/arm64-v8a -lpcsx_rearmed -llog -lm -lc -ldl -Wl,-z,max-page-size=16384 -Wl,-z,defs
cmp out/lib/arm64-v8a/libpcsx_rearmed.so "$B/app/out/lib/arm64-v8a/libpcsx_rearmed.so"          # the core is the app's own
rm -rf gen obj dex *.apk; mkdir -p gen obj dex
aapt package -f -m -J gen --custom-package com.jack.sotndual -M AndroidManifest.xml -S res -I $AJAR
$J/bin/javac --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d obj -classpath $AJAR -sourcepath src:gen $(find src gen -name '*.java')
dalvik-exchange --dex --min-sdk-version=23 --output=dex/classes.dex obj
aapt package -f -M AndroidManifest.xml -S res -A assets -I $AJAR -F u.apk
cp dex/classes.dex .; aapt add u.apk classes.dex > /dev/null; rm classes.dex
( cd out && for f in lib/arm64-v8a/*.so; do aapt add -0 so ../u.apk "$f" > /dev/null; done )
zipalign -f -p 4 u.apk z.apk
K="$T/test.jks"                                                                                   # a key for this copy only, never the app's
[ -f "$K" ] || keytool -genkeypair -keystore "$K" -alias test -keyalg RSA -keysize 2048 -validity 3650 -storepass playtest -keypass playtest -dname "CN=playtest" > /dev/null 2>&1
apksigner sign --ks "$K" --ks-pass pass:playtest --ks-key-alias test --out "$T/SotN Dual TEST.apk" z.apk
rm -f u.apk z.apk; apksigner verify "$T/SotN Dual TEST.apk"
aapt dump badging "$T/SotN Dual TEST.apk" | grep -E "^package|uses-permission" ; ls -la "$T/SotN Dual TEST.apk"
