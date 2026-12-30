#!/bin/bash
# compiles DiscFinder (finding the disc, 0.35) with its test and runs it on made-up storages
ROOT="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
O=$(mktemp -d)
/usr/lib/jvm/java-17-openjdk-amd64/bin/javac --release 8 -nowarn -Xlint:-options -encoding UTF-8 -d $O \
  "$ROOT/app/src/com/jack/sotndual/DiscFinder.java" "$ROOT/app/src/com/jack/sotndual/DiscFile.java" "$ROOT/tests/disc_find/DiscFindTest.java" && java -cp $O com.jack.sotndual.DiscFindTest
r=$?; rm -rf $O; exit $r
