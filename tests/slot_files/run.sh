#!/bin/bash
# SlotFiles (app/src/.../SlotFiles.java, plain Java) on the PC: the upgrade to four slots and the boot-order note. No Android needed.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
APP="$HERE/../../app/src/com/jack/sotndual"
O=$(mktemp -d)
trap 'rm -rf "$O"' EXIT
javac -encoding UTF-8 -d "$O" "$APP/SlotFiles.java" "$HERE/SlotFilesTest.java"
java -cp "$O" com.jack.sotndual.SlotFilesTest
