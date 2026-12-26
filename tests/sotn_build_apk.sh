#!/bin/bash
# Builds the released APK in ~/sotn-work/apk, a copy of the tree (the build tools can't take a path with spaces), and puts it in
# releases/ and in the folder above the tree. For a build of your own, see BUILDING.md.
set -e
SRC="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
B=~/sotn-work/apk; T=~/sotn-work/third_party
[ -f "$SRC/app/signing/sotn.jks" ] || { echo "app/signing/sotn.jks isn't there. An app signed with a new key can't install over the released one, so none is made here"; exit 1; }
[ -d "$T" ] || T="$SRC/third_party"
mkdir -p "$B"
rsync -a --delete --exclude /releases --exclude /third_party --exclude /core/obj --exclude /toolchain/sysroot --exclude /app/out "$SRC/" "$B/"
cd "$B"
ln -sfn "$T" third_party                      # PCSX-ReARMed and Android's headers, from setup.sh
mkdir -p toolchain/extra/include
[ -f toolchain/sysroot/usr/lib/libc.so ] || bash toolchain/build_sysroot.sh
ROOT="$B" bash core/build_core.sh
ROOT="$B" bash app/build_jni.sh
bash app/build.sh
VER=$(grep -o 'versionName="[^"]*"' app/AndroidManifest.xml | cut -d'"' -f2)
APK="app/Symphony of the Night Dual $VER.apk"
mkdir -p "$SRC/releases"
cp "$APK" "$SRC/releases/"
cp "$APK" "$SRC/../"
echo "--- apk contents"
unzip -l "$APK" | awk '{print $1, $4}'
sha256sum "$APK"
