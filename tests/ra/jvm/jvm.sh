#!/bin/bash
# tests/ra/jvm (0.49): the app's RetroAchievements on the PC, ported from Fire Emblem Dual 0.43's (Xenogears' ra.c and
# Ra.java are FE's) with Parasite Eve Dual 0.30's PlayStation memory and disc swap (Dual Playbook 13).
# Ra.java and Native.java as in the APK, over app/jni/rajni.c + ra.c + rcheevos 12.3.0 built for the PC's JVM (testlib.c
# stands in for psxlink.c: main RAM and the scratchpad), talking HTTP to mockserver.py with tests/ra/mock's made-up set,
# under -Xcheck:jni. Never RetroAchievements' own servers: the client's host and the pictures' host are the mock, and the
# JVM's proxy for any other host is a closed port. No game files: the set is asked for by the discs' hashes (the menu page
# works them out; tests/ra/rahash_test.js checks that). About 45 s: 10 to build, 30 waiting for a ping while paused.
# Run: bash tests/ra/jvm/jvm.sh (Linux or WSL)
# Work: ~/sotn-work/ra-jvm (W=... for another)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
W=${W:-$HOME/sotn-work/ra-jvm}
JDK=${JDK:-$( [ -d /usr/lib/jvm/java-25-openjdk-amd64 ] && echo /usr/lib/jvm/java-25-openjdk-amd64 || echo /usr/lib/jvm/java-17-openjdk-amd64 )}
rm -rf "$W"; mkdir -p "$W/lib" "$W/classes"
RC="$ROOT/app/jni/rcheevos"
mapfile -t RCS < <(find "$RC/src" -name '*.c' | LC_ALL=C sort)
VERSION=$(grep -o 'VERSION = "[0-9.]*"' "$ROOT/app/src/com/jack/sotndual/MainActivity.java" | grep -o '[0-9.]*')
RC_DEFS="-DRC_DISABLE_LUA=1 -DRC_HASH_NO_DISC -DRC_HASH_NO_ENCRYPTED -DRC_HASH_NO_ZIP"   # app/build_jni.sh's (asserts left on)

echo "building libsotnlink.so for the PC (rajni.c, ra.c, rcheevos, testlib.c): one compiler at a time"
gcc -shared -fPIC -O1 -w -D_GNU_SOURCE $RC_DEFS \
  -I"$JDK/include" -I"$JDK/include/linux" -I"$ROOT/app/jni" -I"$RC/include" -I"$RC/src" \
  -o "$W/lib/libsotnlink.so" "$ROOT/app/jni/rajni.c" "$ROOT/app/jni/ra.c" "$HERE/testlib.c" "${RCS[@]}" -lpthread -lm
# Native.java loads the core first, as in the APK: an empty one stands in
echo 'int xg_test_no_core;' > "$W/nocore.c"
gcc -shared -fPIC -o "$W/lib/libpcsx_rearmed.so" "$W/nocore.c"

echo "compiling Ra.java, Native.java, RaJniTest.java"
"$JDK/bin/javac" -nowarn --release 17 -encoding UTF-8 -d "$W/classes" \
  "$ROOT/app/src/com/jack/sotndual/Ra.java" "$ROOT/app/src/com/jack/sotndual/Native.java" "$HERE/RaJniTest.java"

python3 -I "$HERE/mockserver.py" "$ROOT/tests/ra/mock" "$W" "$W/port" &
MP=$!
trap 'kill $MP 2>/dev/null' EXIT
for i in $(seq 50); do [ -s "$W/port" ] && break; sleep 0.1; done
PORT=$(cat "$W/port")
echo "mock server on 127.0.0.1:$PORT"

set +e
cd "$W"
START=$SECONDS
# JDK 22 and later note every System.loadLibrary from the class path unless native access is allowed
NA=$("$JDK/bin/java" --enable-native-access=ALL-UNNAMED -version > /dev/null 2>&1 && echo --enable-native-access=ALL-UNNAMED)
XG_RA_VERBOSE=1 nice "$JDK/bin/java" -Xcheck:jni $NA \
  -Dhttp.proxyHost=127.0.0.1 -Dhttp.proxyPort=9 -Dhttps.proxyHost=127.0.0.1 -Dhttps.proxyPort=9 \
  "-Dhttp.nonProxyHosts=127.0.0.1|localhost" \
  -Djava.library.path="$W/lib" -cp "$W/classes" com.jack.sotndual.RaJniTest \
  "http://127.0.0.1:$PORT" "$W" "$VERSION" 2> "$W/stderr.log"
R=$?
echo "requests: $(wc -l < "$W/requests.log"); rc_client's log: $W/stderr.log; the test ran $((SECONDS - START)) s"
grep -iE "WARNING in native method|FATAL|Exception" "$W/stderr.log" | head -5
if grep -qiE "WARNING in native method|FATAL ERROR" "$W/stderr.log"; then echo "FAIL -Xcheck:jni complained"; R=1; fi

# the ACHIEVEMENTS page's JSON (Ra.achievementsJson) as the test saved it parses, with every field the menu reads, the
# groups each achievement is in at that step, every word in the menu's font (no ; $ @ _ or the middle dot), and the
# icon and badges as file:// URLs into the test's pictures folder, or "" (Test level 20's "../x"; list_refetch.json is
# taken while b_90001.png is missing)
python3 -I - "$W" <<'EOF' || R=1
import json, os, sys
w, bad = sys.argv[1], 0
FONT = set("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz /.%+-!:',()&?*\"#<>[]=")   # Ra.MARKS
want = {'title', 'icon', 'unlocked', 'total', 'points', 'pointsTotal', 'unsupported', 'list'}
row = {'b', 'id', 'pts', 'title', 'desc', 'prog', 'pct', 'time', 'type', 'rarity', 'badge'}
pics = 'file://' + os.path.join(os.path.abspath(w), 'badges') + '/'
nopic = {'list_loaded.json': {900003}, 'list_almost.json': {900003}, 'list_refetch.json': {900003, 900001}}
L, U, S, R5, A7 = 1, 2, 3, 5, 7
steps = (('list_loaded.json', {900001: L, 900002: L, 900003: L, 900004: L, 900005: L, 900006: S, 900007: L, 900008: L,
                               900009: L, 900101: L}),
         ('list_almost.json', {900001: L, 900002: R5, 900003: L, 900004: A7, 900005: R5, 900006: S, 900007: L, 900008: L,
                               900009: L, 900101: R5}),
         ('list_refetch.json', {900001: U, 900002: U, 900003: L, 900004: U, 900005: U, 900006: S, 900007: U, 900008: U,
                                900009: U, 900101: U}))
for name, buckets in steps:
    try:
        d = json.load(open(os.path.join(w, name), encoding='utf-8'))
        got = {r['id']: r['b'] for r in d['list']}
        ok = set(d) == want and all(set(r) == row for r in d['list']) and got == buckets
        texts = [d['title']] + [r[k] for r in d['list'] for k in ('title', 'desc', 'prog')]
        off = sorted(set(''.join(texts)) - FONT)
        words = not off
        pic = d['icon'] == pics + 'g_90000.png' and all(
            r['badge'] == ('' if r['id'] in nopic[name] else pics + 'b_%d.png' % (r['id'] - 810000)) for r in d['list'])
    except Exception as e:
        ok, words, pic, got, off = False, False, False, e, '?'
    print(('PASS' if ok else 'FAIL') + ' the page JSON %s parses, groups %s' % (name, got))
    print(('PASS' if words else 'FAIL') + ' its words in the menu font (%s)%s' % (name, '' if words else ': not in it %r' % off))
    print(('PASS' if pic else 'FAIL') + ' its pictures as file:// URLs (%s)' % name)
    bad += (not ok) + (not words) + (not pic)
sys.exit(1 if bad else 0)
EOF
echo "jvm.sh: $([ $R = 0 ] && echo PASS || echo FAIL) in $SECONDS s"
exit $R
