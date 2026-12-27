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

- `core/ws`: this project's changes to PCSX-ReARMed (commit `c881679`): the 16:9 picture, the rooms' borders, the backdrops, and
  what the lighting effects need to know. `patch_core.py` makes the edits in `third_party`.
- `app/jni`: the app's own library around the core: memory card, save states, REWIND, spells, RetroAchievements (with rcheevos).
- `app/src`: the Android app. `app/assets/menu` has the launcher and the menus, `app/assets/link` the map screen.
- `app/README.txt`: what each version changed. `RAM-MAP.md`: where the game keeps things in memory.
- `app/assets/licenses`: the licences of the parts. `LICENSE` and `CREDITS.md` are copied there when the app is built.

Comments that mention the Dual Playbook mean notes kept outside this repository.

## Tests

These need no disc: `bash tests/<name>/run.sh` for `combos`, `crash`, `disc_file`, `disc_find`, `file_access`, `konami`, `save_safety`,
`slot_files` and `touch_pad`, `bash tests/ra/jvm/jvm.sh` and `node tests/ra/rahash_test.js`.

The tests that play the game need your own disc. `bash tests/sotn_workarea.sh "folder with the .cue and .bin files"` sets up
`~/sotn-work`, and `bash tests/sotn_build_host.sh` builds the core for the PC with `drive`, a small program that plays it by
command. Each script in `tests/scripts` and `tests/effects_pass` says on top what it checks and how to run it.
Some of them need Python's numpy, scipy, Pillow, capstone or playwright.
