# The playthrough on a real handheld

The recordings of `tests/playthrough`, played over adb in the app on a device with two screens, and both screens photographed at the same frames as in the PC app. It answers one question: does the PC app (`tests/pc`) show what the handheld shows? If it does, everything else can be looked at on the PC.

## The copy

Nothing of this runs in the app itself. `build.sh` makes a copy of it, "SotN Dual TEST", under a name of its own (`com.jack.sotndual.playtest`), with a player in it (`Play.java`, `glue.c`) that answers over a local socket. The core is the app's own file, to the byte; the script says which few lines of the Java are changed, and stops if one of them isn't there any more.

**The copy asks for no permission.** So Android keeps it out of the SotN folder and off the network: the saves, the settings and the login of the app itself stay as they are, whatever the copy does, and nothing it plays counts for RetroAchievements. It has a key of its own too.

## To run it

```
bash tests/sotn_build_apk.sh          # the app; the copy is made from its build folder
bash tests/device/build.sh
python3 tests/device/duo.py setup     # installs it and gives it the disc that is on the device
python3 tests/device/duo.py play boot richter gate scyllas
python3 tests/device/duo.py say
python3 tests/device/duo.py clean     # takes it off again, with everything it was given
```

The PC app has to have played the same steps before (`replay.py play`): its log says where to stop. `duo.py` needs nothing but Python, so it can run on the system that has adb, with `PLAY=` as that system's path of `~/sotn-work/play`.

Then, on the PC:

- `sums.py make STEP ...` and `sums.py beside STEP ...`: one number for each frame's picture, from the test core and from the device. Every frame, not only the stops.
- `compare.py look STEP ...`: the photographs of both screens beside the PC app's. `compare.py pair STEP FRAME` puts two of them and their difference under each other.

`duo.py live` plays the beginnings of the steps at the app's own pace, with the recompiler, for the time a frame takes, late refreshes, warmth and battery. It has not been run yet.

## Measured on a Pocket Duo, 2026-12-31, version 0.39

| | |
|---|---|
| frames whose picture is the PC's, dot for dot | 26,653 of 26,653, in four steps (boot, richter, gate, scyllas) |
| the game's memory at the end of each step | the same, to the byte |
| photographs of the upper screen, 39 stops | 0.04 to 0.6 of 255 apart on average |
| photographs of the lower screen | 0.17 to 0.62 of 255 apart on average |
| the core's time for a frame, with the interpreter | 1.6 to 2.7 ms |

So the picture is the same, and the rest of that playthrough ran in the PC app.

## What bites

- **The recompiler counts cycles in its own way.** With it, as the app runs, a recording goes another way after some seconds: a door opens a frame later, and he is hit where he wasn't. With the interpreter (`pcsx_rearmed_drc` on `disabled`, the copy's `playExact`) an arm64 device does what the PC did, to the byte.
- **A picture's sum covers the game's own columns only.** The borders beside a narrow room differ from setting to setting, and beside a film the app has borders where a bare core has none (`sum.h`). After a change in `sum.h` both sides have to be made again.
- **The relic's text box runs on the real clock,** so at a stop just after a relic it may be gone on one side and not on the other.
- The copy keeps its windows dark (`LIGHT`, 0.08) to spare battery and screens. The photographs don't get darker by it.
- Pictures have game art in them: they stay in the work folder (`play/device`).
