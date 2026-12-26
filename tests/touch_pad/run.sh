#!/bin/bash
# PadGeom (app/src/.../PadGeom.java, plain Java) on the PC: the touch pad's layout and hit tests. Native.java is compiled for its
# button numbers only (constants, so its libraries are never loaded).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
APP="$HERE/../../app/src/com/jack/sotndual"
O=$(mktemp -d)
trap 'rm -rf "$O"' EXIT
javac -encoding UTF-8 -d "$O" "$APP/PadGeom.java" "$APP/Native.java" "$HERE/PadGeomTest.java"
java -cp "$O" com.jack.sotndual.PadGeomTest
