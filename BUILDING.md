# Building Symphony of the Night Dual

You need Linux, or WSL on Windows, with Ubuntu 24.04 or later. Put this folder where its path has no spaces (the build tools
can't take them), and run these in it.

1. **Get what the build needs:** `bash setup.sh`. It installs Ubuntu's packages (it asks for your password) and fetches
   PCSX-ReARMed and Android's headers at fixed commits.

2. **Build** the emulator core, the app's own library and the app:

       bash core/build_core.sh
       bash app/build_jni.sh
       bash app/build.sh

   The APK comes out in `app/`.

**Signing.** Android only installs signed apps, and the released app's key isn't in the source. The first build makes a key of
your own, `app/signing/sotn.jks`, with its password beside it in `sotn.jks.pass`. Keep both: an app signed with another key
can't be installed over yours. Nor can yours be installed over the released one, so uninstall that first. The memory card and
the save states stay in the `SotN` folder on the device; settings and signed runs go with the app. (Without file access the card
and the states are in the app's own folder and go too.)

## What is where

- `core/ws`: this project's changes to PCSX-ReARMed (commit `c881679`): the 16:9 picture, the rooms' borders, the backdrops,
  the sides of the title, the menus and movies, what the lighting effects need to know, and reading the disc while its SD card
  is pulled out. `patch_core.py` makes the edits in `third_party`.
- `app/jni`: the app's own library around the core: memory card, save states, REWIND, spells, RetroAchievements (with rcheevos).
- `app/src`: the Android app. `app/assets/menu` has the launcher and the menus, `app/assets/link` the map screen.
- `app/README.txt`: what each version changed. `RAM-MAP.md`: where the game keeps things in memory.
- `app/assets/licenses`: the licences of the parts. `LICENSE` and `CREDITS.md` are copied there when the app is built.

Comments that mention the Dual Playbook mean notes kept outside this repository.

## Tests

These need no disc: `bash tests/<name>/run.sh` for `combos`, `crash`, `disc_file`, `disc_find`, `doc_path`, `file_access`, `konami`,
`save_safety`, `slot_files` and `touch_pad`, `bash tests/ra/jvm/jvm.sh`, `node tests/ra/rahash_test.js`, and
`python3 tests/scripts/menu_pick_test.py` (the launcher's disc page in a browser, with a stand-in app; it needs playwright).

The tests that play the game need your own disc. `bash tests/sotn_workarea.sh "folder with the .cue and .bin files"` sets up
`~/sotn-work`, and `bash tests/sotn_build_host.sh` builds the core for the PC with `drive`, a small program that plays it by
command. Each script in `tests/scripts` and `tests/effects_pass` says on top what it checks and how to run it.
Some of them need Python's numpy, scipy, Pillow, capstone or playwright.

`tests/app` runs the whole app on the PC: its own Java and native code over a stand-in phone with made-up SD cards, the core from
`sotn_build_host.sh`, your disc, and the pages in Chromium (playwright). `bash tests/app/discs.sh` makes the disc's other formats once
(it needs `chdman`, from Ubuntu's `mame-tools`, and 2 GB), `bash tests/app/build.sh` builds it, and `python3 tests/app/app_test.py` lists what
it checks, a group at a time. The groups `card...` also want a save state from play (`SOTN_STATE=file`). `python3 tests/app/faults.py`
breaks the app in 59 ways and sees that these tests notice.

`tests/pc` shows that app in a window of the PC, with both screens of a handheld at once, to play and to look at: `python3 tests/pc/live.py`
(or with `thor` or `one`), after the steps above. `tests/playthrough` plays the whole game by a script, from power on to the credits, and
plays it again in the app with both screens. Each has a README.
