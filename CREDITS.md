# Symphony of the Night Dual: credits

Copyright (C) 2026 Nihilspire

This is free software under the GNU Affero General Public License, version 3
(AGPL-3.0). It comes with no warranty. The parts named below are other
people's work, and each keeps its own licence. In the app, the texts are in
SETTINGS > SYSTEM > LICENCES. In the source, `LICENSE` is the app's own, and
the others are in `app/assets/licenses`.

## The emulator

**PCSX-ReARMed**, by notaz and many others, in the libretro project's version
(https://github.com/libretro/pcsx_rearmed, commit `c881679`): GNU General
Public License, version 2 or later. It goes back to PCSX, PCSX-df and
PCSX-Reloaded, with Ari64's recompiler, Exophase's and notaz's NEON renderer
and Pete Bernert's P.E.Op.S. sound. `pcsx_rearmed-AUTHORS.txt` names everyone.

This app changes it, for the wide picture and the lighting effects, and for a
disc whose SD card is pulled out: `core/ws/patch_core.py` makes the edits when
the core is built, and the files beside it are what is added. The built-in BIOS
is as it was, except for its Latin letters, figures and signs, which are drawn
for this app (`core/ws/bios_letters.h`).

Built into the core:

- **libchdr**, by Romain Tisserand (BSD, 3 clauses)
- **Zstandard** 1.5.7, by Meta and contributors (BSD, 3 clauses)
- **miniz** 3.1.2, by Rich Geldreich, RAD Game Tools and Valve Software (MIT)
- **LZMA SDK** 26.02, by Igor Pavlov (public domain)
- **dr_flac** 0.13.3, by David Reid (public domain)
- **libretro-common**, by the RetroArch team (MIT)

## How the game works

**sotn-decomp**, by Luciano Ciccariello and contributors
(https://github.com/Xeeynamo/sotn-decomp): GNU Affero General Public License,
version 3. Most of what this app knows about the game comes from it: the
castle map and its colours, the camera, the rooms and their backdrops,
relics, spells and endings. Some of the app's code follows its code closely,
so the whole app has the same licence.

More memory addresses come from RetroAchievements' code notes for the game.

## RetroAchievements

**rcheevos** 12.3.0, by RetroAchievements.org
(https://github.com/RetroAchievements/rcheevos): MIT, with an MD5 by
L. Peter Deutsch (zlib licence). `app/jni/ra.c`, between it and the app,
follows `ra_client.c` of **SeedlessDS** by SapphireRhodonite
(https://github.com/SapphireRhodonite/SeedlessDS): GNU General Public
License, version 3 or later.

## Smaller parts

- `app/assets/menu/chd.js` is ported from libchdr and the LZMA SDK.
- `app/jni/libretro.h` is the RetroArch team's (MIT).
- Android's start-up code for libraries, by the Android Open Source Project
  (BSD, 2 clauses, and Apache 2.0), is linked into the app's two libraries.

## The game

Nothing from Castlevania: Symphony of the Night is in the app or its source.
You pick your own disc image, and the app reads the pictures, letters and maps
it shows from that.

Castlevania is a trademark of Konami. This project isn't affiliated with
Konami, Sony or RetroAchievements.org.
