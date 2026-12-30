#!/bin/bash
# compiles DocPath (a file picked in Android's picker, as a path) with its test and runs it on this PC
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
O=$(mktemp -d)
/usr/lib/jvm/java-17-openjdk-amd64/bin/javac --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d $O \
  "$ROOT/app/src/com/jack/sotndual/DocPath.java" "$ROOT/tests/doc_path/DocPathTest.java" && java -cp $O com.jack.sotndual.DocPathTest
r=$?; rm -rf $O; exit $r
