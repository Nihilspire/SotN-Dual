#!/bin/bash
# Build the x86-64 test core and the line-command driver from a scratch root without spaces.
set -e
DEST="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
B=~/sotn-work/b
mkdir -p $B
rsync -a --delete --exclude third_party --exclude work "$DEST/" $B/
if [ ! -d ~/sotn-work/third_party/pcsx_rearmed ]; then
  [ -d "$DEST/third_party/pcsx_rearmed" ] || { echo "no third_party/pcsx_rearmed: run setup.sh first"; exit 1; }
  mkdir -p ~/sotn-work/third_party
  cp -r "$DEST/third_party/pcsx_rearmed" ~/sotn-work/third_party/
fi
git -C ~/sotn-work/third_party/pcsx_rearmed log --oneline -1 2>/dev/null || echo "(no git info)"
ln -sfn ~/sotn-work/third_party $B/third_party
mkdir -p $B/work/host
sed -i 's/-ge 8/-ge 3/' $B/tests/build_host.sh
time ROOT=$B bash $B/tests/build_host.sh 2>&1 | tail -5
ROOT=$B bash $B/tests/build_drivers.sh 2>&1 | tail -3
ls -la $B/work/host
