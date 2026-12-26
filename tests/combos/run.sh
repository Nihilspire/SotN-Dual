#!/bin/bash
# The L3 combos (Combos.java) on the PC: bash tests/combos/run.sh
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; SRC="$HERE/../../app/src/com/jack/sotndual"
JDK=/usr/lib/jvm/java-17-openjdk-amd64/bin; OUT=$(mktemp -d)
$JDK/javac -d "$OUT" "$SRC/Combos.java" "$HERE/CombosTest.java"
$JDK/java -cp "$OUT" com.jack.sotndual.CombosTest
rm -rf "$OUT"
