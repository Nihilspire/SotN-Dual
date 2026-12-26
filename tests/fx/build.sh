#!/bin/bash
# The app's own effects renderer (GameFx.java) on this PC's GLES driver (Mesa, no window). Then run.sh. Needs gcc, a JDK, libgles-dev, libegl-dev.
# make_gles.py is Fusion Dual's (tests/scene3d/gles), copied beside this.
set -e
D=$(cd "$(dirname "$0")" && pwd); S=$D/../../app/src/com/jack/sotndual
O=${FX_OUT:-$HOME/sotn-work/fxgl}
rm -rf "$O"; mkdir -p "$O/gen" "$O/cls"
tr -d '\r' < "$D/make_gles.py" > "$O/make_gles.py"
python3 "$O/make_gles.py" "$O/gen"
sed -i 's/Java_com_jack_fusiondual_Shot_open/Java_com_jack_sotndual_FxRun_open/' "$O/gen/bridge.c"
JH=$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")
gcc -O1 -w -shared -fPIC -I"$JH/include" -I"$JH/include/linux" -o "$O/libgles.so" "$O/gen/bridge.c" -lGLESv2 -lEGL
javac -nowarn -d "$O/cls" "$O/gen/android/opengl/GLES20.java" "$D/FxRun.java" "$S/GameFx.java"
printf '%s\n' '#!/bin/bash' "exec java -Xmx900m --enable-native-access=ALL-UNNAMED -Dgles.lib=$O/libgles.so -cp $O/cls com.jack.sotndual.FxRun \"\$@\" 2> >(grep -v -e JAVA_TOOL -e libEGL -e '^\$' >&2)" > "$O/run.sh"
echo "built in $O (bash $O/run.sh W H job ...)"
