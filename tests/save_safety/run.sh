#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
src="$here/../../app/src/com/jack/sotndual"
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
cd "$out"
gcc -Wall -Werror "$here/card.c" -o card
./card
javac -d . "$src/CardAutosave.java" "$src/SaveFiles.java" "$here/SaveTest.java"
java -ea -cp . com.jack.sotndual.SaveTest
