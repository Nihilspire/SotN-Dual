#!/bin/bash
# tests/app: an older version's own app, built from its source zip for the rig, for app_test.py's `old`: bash tests/app/old.sh 0.34 [...]
# Into <WORK>/rig/old/<version>; again whenever fake/ or glue.c changes. The zips are the ones delivered beside this folder (RIG_ZIPS: another place).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"; . "$HERE/game.env"; W="${RIG_WORK:-$HOME/$WORK}"
Z="${RIG_ZIPS:-$HERE/../../..}"
for v in "$@"; do
  O="$W/rig/old/$v"; mkdir -p "$O"
  if [ ! -d "$O/src" ]; then rm -rf "$O/src.new"; mkdir -p "$O/src.new"; unzip -q "$Z/Symphony of the Night Dual $v source.zip" -d "$O/src.new"; mv "$O/src.new" "$O/src"; fi
  [ -s "$O/sdk.jar" ] || cp "$W/rig/sdk.jar" "$O/sdk.jar" 2>/dev/null || true
  RIG_SRC="$(echo "$O"/src/*/app)" RIG_OUT="$O" bash "$HERE/build.sh"
done
