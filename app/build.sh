#!/bin/bash
# Builds "Symphony of the Night Dual <version>.apk": javac -> dx -> aapt -> zipalign -> apksigner. No Gradle.
set -e
cd "$(dirname "$0")"
mkdir -p signing assets/licenses
cp ../LICENSE assets/licenses/AGPL-3.0.txt; cp ../CREDITS.md assets/licenses/CREDITS.txt      # SETTINGS > SYSTEM > LICENCES shows them
VER=$(grep -o 'versionName="[^"]*"' AndroidManifest.xml | cut -d'"' -f2)
AJAR=/usr/lib/android-sdk/platforms/android-23/android.jar
JDK=/usr/lib/jvm/java-17-openjdk-amd64/bin
rm -rf gen obj dex unsigned.apk aligned.apk
mkdir -p gen obj dex
aapt package -f -m -J gen -M AndroidManifest.xml -S res -I $AJAR
$JDK/javac --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d obj -classpath $AJAR -sourcepath src:gen $(find src gen -name '*.java')
dalvik-exchange --dex --min-sdk-version=23 --output=dex/classes.dex obj
aapt package -f -M AndroidManifest.xml -S res -A assets -I $AJAR -F unsigned.apk
cp dex/classes.dex .
aapt add unsigned.apk classes.dex > /dev/null
rm classes.dex
( cd out && for f in lib/arm64-v8a/*.so; do aapt add -0 so ../unsigned.apk "$f" > /dev/null; done )
zipalign -f -p 4 unsigned.apk aligned.apk
# The signing password is the one line of signing/sotn.jks.pass, which stays out of git and out of source zips.
if [ ! -f signing/sotn.jks ]; then
  echo "no key in app/signing: making one of your own (keep sotn.jks and sotn.jks.pass; an app signed with another key can't install over this one)"
  [ -f signing/sotn.jks.pass ] || { head -c 18 /dev/urandom | base64 | tr -d '/+=' > signing/sotn.jks.pass; chmod 600 signing/sotn.jks.pass; }
  P=$(cat signing/sotn.jks.pass)
  keytool -genkeypair -keystore signing/sotn.jks -alias sotn -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass "$P" -keypass "$P" -dname "CN=SotN Dual" > /dev/null 2>&1
fi
[ -f signing/sotn.jks.pass ] || { echo "missing signing/sotn.jks.pass (the key's password, one line)"; exit 1; }
apksigner sign --ks signing/sotn.jks --ks-pass file:signing/sotn.jks.pass --ks-key-alias sotn \
  --out "Symphony of the Night Dual $VER.apk" aligned.apk
rm -f unsigned.apk aligned.apk
apksigner verify "Symphony of the Night Dual $VER.apk" && echo "Built Symphony of the Night Dual $VER.apk"
