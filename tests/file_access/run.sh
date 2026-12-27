#!/bin/bash
# compiles app/.../FileAccess.java (SotN 0.32: plain Java) with this test, a stand-in for Android's question for file access, and runs it
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
O=$(mktemp -d)
/usr/lib/jvm/java-17-openjdk-amd64/bin/javac --release 8 -nowarn -Xlint:-options -d $O \
  "$ROOT/app/src/com/jack/sotndual/FileAccess.java" "$ROOT/tests/file_access/FileAccessTest.java" && java -cp $O com.jack.sotndual.FileAccessTest
r=$?; rm -rf $O; exit $r
