#!/bin/bash
# compiles the plain-Java parts of the first-boot 3D map build (DiscFile, RoomFiles) with their test and runs it
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
O=$(mktemp -d)
/usr/lib/jvm/java-17-openjdk-amd64/bin/javac --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d $O \
  "$ROOT/app/src/com/jack/sotndual/DiscFile.java" "$ROOT/app/src/com/jack/sotndual/RoomFiles.java" "$ROOT/tests/disc_file/DiscFileTest.java" && java -cp $O com.jack.sotndual.DiscFileTest
r=$?; rm -rf $O; exit $r
