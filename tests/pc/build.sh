#!/bin/bash
# tests/pc: builds what shows the app's screens on this PC, on top of tests/app's rig (which it builds first), into <rig>/pc:
#   cls/          the screens (fake/), and the GLES20 class that goes before the rig's (make_gl.py)
#   libriggl.so   the way to the PC's own GLES driver (Mesa: the graphics card by way of d3d12 in WSL, else the processor)
#   front.html, bridge.js, tape.js   the window
# bash tests/pc/build.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
bash "$HERE/../app/build.sh"
. "$HERE/../app/game.env"
O="${RIG_OUT:-${RIG_WORK:-$HOME/$WORK}/rig}"; P="$O/pc"; J=/usr/lib/jvm/java-17-openjdk-amd64
rm -rf "$P"; mkdir -p "$P/gen" "$P/cls"
python3 "$HERE/make_gl.py" "$P/gen"
"$J/bin/javac" -nowarn -Xlint:-options --release 17 -encoding UTF-8 -cp "$O/phone:$O/sdk.jar" -d "$P/cls" "$P/gen/android/opengl/GLES20.java" "$HERE"/fake/*.java &
A=$!
gcc -shared -fPIC -O2 -w -I"$J/include" -I"$J/include/linux" -o "$P/libriggl.so" "$P/gen/gl.c" -lEGL -lGLESv2
wait $A
cp "$HERE/front.html" "$HERE/bridge.js" "$P/gen/tape.js" "$P/"
printf '<!DOCTYPE html><style>body{margin:0;overflow:hidden;background:transparent}iframe{border:0;display:block}</style><iframe></iframe>\n' > "$P/frame.html"
echo "built: $P"
