# The app in a window of this PC

The real app, with both of a handheld's screens at once: `MainActivity` and all its Java as they are in the APK, its native code, the test core, the player's own disc, its GL effects and both pages. It is `tests/app`'s stand-in phone with screens added, so what runs is the app, not a copy of its looks.

It needs what `tests/app` needs (`BUILDING.md`): WSL, `tests/sotn_build_host.sh`, the disc under `~/sotn-work/disc`.

## To play and to look

```
python3 tests/pc/live.py [duo|thor|one]
```

It builds what is older than the source, starts the app and opens a window (Edge or Chrome of the PC). The phone it plays on is kept in `~/sotn-work/pc/home`: memory card, save states and settings are there at the next start. Close the window and the app goes to the back as on a device, then ends.

- **Keys:** arrows, X Cross, C Circle, Z Square, S Triangle, A D L1 R1, Q E L2 R2, F G L3 R3, Enter Start, Tab Select, Escape Back. A controller works too. The mouse is a finger, on either screen.
- **Size:** both screens together, made smaller to fit the monitor, or one screen at 1 to 1, a dot of the handheld on a dot of the monitor. Letters and the grid of a SCREEN LOOK can only be judged at 1 to 1.
- **Device:** `duo` Retroid Pocket Duo (1920 x 1080 at 369 dpi above, 1280 x 960 at 320 dpi below), `thor` AYN Thor, `one` a handheld with one 16:9 screen.
- **Files:** where the app opens Android's file picker, a box asks for the path of a file on this PC. `C:\...` works.
- `--no-window` only says the address, `--no-build` starts what is built. `PC_PORT` moves it off port 47067, so that two can run.

## Exact pictures for tests

```python
from pc import Pc                       # tests/pc/pc.py
a = Pc('duo', prefs={'wide': True})     # App() of tests/app/app.py, with screens
up, low = a.screens()[0], a.screens()[1]   # each display as Android puts it together, in the handheld's own pixels
a.both('both.png')
```

`python3 tests/pc/pc.py OUTDIR [duo|thor|konkr|tablet] [STATE]` starts the app, goes on from a save state and keeps a picture of each screen. Pictures have game art in them: they stay on the PC.

## How near it is to the handheld

Measured on 2026-12-28 against screenshots of a Pocket Duo, dot by dot, the share of dots that differ by no more than two levels of 255:

| | within 2 | within 8 |
|---|---|---|
| the game's picture | 99.99% | |
| the pages on the lower screen | 99.14% | 100% |
| the launcher on the upper screen | | 99.56% |

On the Thor's upper screen the launcher's backdrop comes to 4.5 dots for each pixel of the art. Every second edge falls on half a dot there, and the window and the exact picture round it to different sides: 1% of the dots, one dot wide.

What it took:

- **A page's density has to be the browser's real one.** A device emulated in Chromium rounds letters differently. An `<iframe>` with CSS `zoom` in a browser started with `--force-device-scale-factor` gives the device's dots (`frame.html`, `Exact`). Android rounds a page's size up to whole page pixels, and a density is a 32-bit float.
- **The GL calls go to a real driver** (`make_gl.py` writes the GLES20 class: Mesa here, for the exact pictures; WebGL in the window, by a tape of the same calls).
- **Views that draw themselves** (cards, the touch pad, the line of text) go through `fake/Screen.java`, with the same Roboto the page uses.

## What it can't show

Speed, heat and battery of a phone; how a panel's colours look; Android's own pages (the file picker, the question about the files, settings); two screens of different refresh rates; sleep and wake. The core is the PC's build with the interpreter, not the phone's recompiler (`tests/build_arm.sh` runs that one).

Once in about a hundred starts WSL's driver for the graphics card took the whole app down, just as a GL thread ended: `hs_err_*.log` in the phone's folder names libc and none of the app's libraries. Start it again, or let the processor draw with `GPU=0`.

## Test

`python3 tests/pc/pc_test.py [duo|thor|one] [STATE]`, under a minute: the window shows what the exact pictures show, for the launcher, a page of the settings, the game in play and the map. `tests/playthrough` runs the whole game through it.

**The lower screen by hand:** `python3 tests/pc/link_test.py [duo|thor|one] [PART ...]`, under a minute for each part. Taps and buttons go in as a player gives them, and the game's own memory says whether each did what it should: the map follows him, NEAR and WHOLE, every spell by a tap and by its L3 combo, what a spell says when there is no MP, when he is in another form, in the game's menu or in a scene, the map while REWIND is held, the menus of the app and of the game, SWAP SCREENS, where LINK puts the map, THE END, a relic's box, leaving and coming back. `OUT=folder` keeps pictures of both screens. Run it after any change to `link/index.html`, to the spells or to the way the screens are laid out. How near all this is to a real device: `tests/device`.

## Files

`live.py` the starter; `front.html` the window (layers, WebGL, sound, keys); `bridge.js` what a page finds where the app's Java objects would be; `pc.py` the exact pictures; `make_gl.py` the GLES20 class and its table of calls; `fake/Screen.java` what is on each display; `fake/Tape.java` the GL calls for the window; `fake/Gl.java` those for the driver; `fake/Wire.java` the way to the window, for this PC only; `fake/Film.java` plays a recording into the core (`tests/playthrough/replay.py`).
