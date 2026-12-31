# Symphony of the Night Dual 0.39

A mod to bring *Castlevania: Symphony of the Night* (PlayStation, USA) to two screens: the game on the main screen in 16:9 widescreen,
and a companion page (the map screen) on the other. The map screen keeps the castle map open and follows you on it, shows
your HP, MP, hearts and how much of the castle you've seen, and casts your spells with a tap. Made for dual-screen
handhelds first, but it works on a single screen too: there the map slides in as a panel.

<img width="1280" height="640" alt="social-preview" src="https://github.com/user-attachments/assets/23aa7de3-a42a-4c39-97b3-7e06bb589456" />


## AI assisted?
- Feel free to skip if you feel strongly about the topic. Initial RAM mapping and code was done with assistance of
  Claude's `Opus 5.5` and `Opus 5.6` models. Code is open source so feel free to human it up if you want to.

An unofficial fan project for Android. You need your own copy of the game: nothing from the game comes with the app.

## Design Philosophy
The goal of these projects is to take the most common complaints of a game and see if they can be mitigated through more information. Old reviews, internet forums, and videos are researched beforehand to see where extra information can help. We want something that feels less like it's tacked on and more like the actual game's systems expanded.

## What it does
- **The castle map, always open (MAP):** drawn the way the game draws it, from your own disc, with the room you're in
  blinking. Rooms and secret passages show as you find them. Tap the map to switch between NEAR, which follows you, and
  WHOLE, every room you've seen. It uses the colors of the DS Castlevania maps; MAP COLORS switches to this game's own.

<img width="2000" height="2240" alt="01 The Castle at a Glance" src="https://github.com/user-attachments/assets/301e4984-97d6-4d50-af4a-d294241cd34f" />

- **Widescreen (WIDESCREEN):** while you play, the picture fills a 16:9 screen from edge to edge, and longer screens up
  to about 2:1. Rooms, backdrops and water carry on past both sides of the PlayStation's picture, and enemies come and go
  out of sight. The title, the game's menus, Game Over and the last scene of an ending fill the screen too. Movies stay 4:3.
<img width="540" height="604" alt="02 From 4-3 to True 16-9" src="https://github.com/user-attachments/assets/8e718fbd-ea25-481c-8513-c720b1e9ea09" />


- **Rooms keep their edges (WIDE ROOMS, BORDERS):** the view stops at a room's edge, and a room one screen wide gets
  borders: GALLERY, the Marble Gallery's wall, made from your disc's own graphics; GILDED, a thin bronze line in the style of
  the game's HUD; or plain BLACK. Movies get the same. Set WIDE ROOMS to OPEN to see the next room past the edge instead.
<img width="540" height="604" alt="04 Gilded Frames for Small Rooms" src="https://github.com/user-attachments/assets/c2d0a8ef-9e14-4a31-aa7d-1ddaebad11cc" />


- **Tap to cast (SPELLS):** every spell you've learned, with its button motion and its MP. Tap one on the map screen and
  the motion is put in for you. A spell you can't cast right now is dimmed.
- **A button for each spell (SPELL BUTTONS):** hold L3 and press a button to cast without looking down: L3 and right on the
  d-pad is Soul Steal, for example. The game still takes the MP, and a spell you don't know yet is learned as
  you cast it.

<img width="540" height="604" alt="03 One Tap Spell Casting with Hotkeys" src="https://github.com/user-attachments/assets/dbe6416f-0701-497b-860c-628563c0db22" />


- **What a relic does:** when you pick one up, a box shows its name and the game's own description for about five seconds.

<img width="540" height="604" alt="06 Relics Tell You What They Do" src="https://github.com/user-attachments/assets/649f93e7-e3dc-4d69-b3c1-c1734f268f12" />


- **Rewind (REWIND):** hold L3 and X to go back, up to about a minute and a half.

<img width="540" height="604" alt="05 Rewind Any Mistake" src="https://github.com/user-attachments/assets/b2a515e3-3cd6-4e3e-b1be-44031ff20d00" />


- **Light, water, shadows and mist (EFFECTS, each off):** candles, spells and fire light up the walls near them, water
  mirrors the room, Alucard and his enemies cast soft shadows, and mist drifts over the water. Experimental.

<img width="2000" height="2240" alt="07 Light, Shadows, Water and Mist" src="https://github.com/user-attachments/assets/71066e13-f5df-40fe-87fa-a83aed1cf886" />

- **Screen looks (SCREEN LOOK, off):** LCD GRID, CRT CURVED or CRT FLAT, over the game, the map screen and the menus.

<img width="540" height="604" alt="08 LCD and CRT Screen Looks" src="https://github.com/user-attachments/assets/448ff623-bd7e-467c-b84f-b1500ec51287" />


- **End card:** when an ending starts, the map screen shows which one it is, your time, and how much you saw, found and
  fought, with the date and a field to sign. Tap the field and it fills the screen to write on with a finger. SAVE keeps
  the card in SIGNED RUNS (SETTINGS). On one screen, once it's saved, the card shrinks to a small box beside the ending;
  tap it for the whole card.

<img width="540" height="604" alt="10 Finish It and Sign Your Run" src="https://github.com/user-attachments/assets/60cce13b-35b0-4913-a6cd-c904f925a35d" />


- **One screen (THIS SCREEN):** the game fills the screen, and the map screen slides in over it from the right when you
  want it. The game keeps running.

<img width="540" height="604" alt="09 One Screen, the Map Slides In" src="https://github.com/user-attachments/assets/a7544eda-3d86-4bc4-8bce-f2000d594181" />


- **Save states (SAVE STATES):** four slots, each with a picture and the time, plus a quick save and CONTINUE.
- **Fast forward:** press L3 and R1; again for normal speed. Three times the speed, no sound.
- **Your own buttons (CONTROLLER BUTTONS):** every button, hotkey and L3 combo on a button you choose.
- **Saves in and out (MEMORY CARD):** bring in a memory card from RetroArch or another emulator, or take yours out.
- **Your own GameShark codes (MODS):** typed in, or from a `mods.txt`.
- **Your disc can be on an SD card:** the app finds it there by itself, or you pick it in Android's file picker. If the card
  comes out while you play, the game closes and your place is kept: put the card back and choose **CONTINUE**.
- **Menus made from your disc:** the launcher's logo, lettering and backdrop are read from your own copy of the game.
- **App tours (APP TOUR, MAP SCREEN TOUR):** the first time you open the app, a few cards show you round the launcher, and
  the first time you play, round the map screen. SETTINGS > SYSTEM shows them again.
- **RetroAchievements (softcore):** log in with your RetroAchievements.org account and earn the game's achievements as you
  play. ACHIEVEMENTS lists the whole set.

## What you need
- **Android 6.0 or newer**, 64-bit (arm64-v8a).
- **Two screens** for the full layout. Played on the Retroid Pocket Duo. On one screen, set LINK to THIS SCREEN and the map
  screen slides in over the game (see Screens).
- **Your own *Symphony of the Night* (USA) disc** (SLUS-00067): a `.chd`, or a `.cue` with its two `.bin` files, not
  zipped. The app was made with the disc whose Track 1 is CRC32 `05BE47B2` and Track 2 `70EFB5C6`. It looks at the disc
  when you pick it and refuses any other: "THE APP PLAYS ONLY SYMPHONY OF THE NIGHT (USA), SLUS00067." The Japanese and
  European discs aren't accepted currently. `.iso` and `.pbp` files play too, with limits (see Known issues).
- **No BIOS file:** one is built in. Your own can be used (SETTINGS > SYSTEM > BIOS).
- **RetroAchievements (softcore):** SETTINGS > RETROACHIEVEMENTS, off at first. Turn it on and LOG IN with your
  RetroAchievements.org account (it needs an internet connection). Unlocks show as cards over the game. Your password is
  sent once, to retroachievements.org, and not kept: the app keeps the login token it gets back, until you LOG OUT. While
  RetroAchievements is on, that site gets your name, a fingerprint of the disc, your unlocks and what you're doing in the
  game; while it's off, nothing.

## Install
1. Download `Symphony.of.the.Night.Dual.0.39.apk` from the Assets of the latest release: <https://github.com/Nihilspire/SotN-Dual/releases/latest>
2. Open it on the device. The first time, Android asks you to allow installs from the app you opened it with (your
   browser or file manager).
3. Start **SotN Dual**. Android first asks for access to your files: choose **Allow**, so the app can read your disc. A short
   tour of the launcher comes up next: go through it, or choose **SKIP**. (If you refused access, choose **ALLOW FILE ACCESS**
   after the tour. Refuse twice and Android no longer asks. The button then opens the app's page in Android's settings: choose
   **Permissions**, then **Files** (**Files and media** on Android 11 and 12, **Storage** on older versions), allow it and come
   back.) The app then looks for the disc itself,
   on the device's storage and on every SD card, whatever the file is called. If it doesn't find it, choose **PICK DISC** and
   pick the file in Android's file picker.
4. Choose **START GAME**.

**Updating:** install the new APK over the old one. Your saves stay.

**Uninstalling:** the memory card and save states stay in the `SotN` folder on the device's storage. Settings and signed
runs go with the app.

## Screens
SETTINGS > LINK. SECOND SCREEN is the default. On a device with one screen, set it to THIS SCREEN.

| LINK | Main screen | Second screen |
|---|---|---|
| **SECOND SCREEN** | The game | The map screen |
| **THIS SCREEN** | The game fills it; the map screen slides in over it (tap the arrow at the right edge, LINK PANEL in the pause menu, or the Link panel hotkey) | Not used |
| **OFF** | The game on its own | Not used |

- **SWAP SCREENS** makes the game and the map screen trade places. With a second display (the Retroid Pocket Duo) the game
  goes to that one and the map screen to the main one; the menus stay on the main one. It shows only where there are two
  places to swap.
- **LINK ON THIS SCREEN** (at SECOND SCREEN, with no second screen there) puts the game on one half of the screen and the
  map screen on the other.

## Controls
| Button | Does |
|---|---|
| D-pad, left stick | D-pad |
| A, B, X, Y | Cross, Circle, Square, Triangle |
| L1, R1, L2, R2, L3, R3 | The PlayStation's buttons of the same names |
| Start, Select | Start, Select |
| L3 + L1 / L3 + L2 | Save to slot 1 / load slot 1 |
| L3 + X (hold) | Rewind |
| L3 + R1 | Fast forward on / off |
| Back, the pad's home button, or Select + Start | Pause menu (first closes the map screen if it's open over the game) |

The spells. If one can't be cast, the game screen says why, such as NOT ENOUGH MP.

| Hold L3 and press | Spell |
|---|---|
| D-pad up | Dark Metamorphosis |
| Y | Summon Spirit |
| D-pad left | Hellfire |
| D-pad down | Tetra Spirit |
| D-pad right | Soul Steal |
| B | Sword Brothers |
| R2 | Wolf Charge (as a wolf, with the Skill of Wolf) |
| A | Wing Smash (as a bat) |

**Hotkeys:** quick save, quick load, fast forward, the Link panel (the map screen at THIS SCREEN) and rewind can each have
a button of their own. None is set at first.

Everything here can be changed in SETTINGS > CONTROLLER BUTTONS, and the spells in SETTINGS > SPELL BUTTONS: pick one, then
press its new button; a button already in use swaps with it. BACK TO DEFAULTS puts both tables back. On a device without
buttons, on-screen controls show, with a ≡ button for the pause menu (SETTINGS > CONTROLS: TOUCH CONTROLS AUTO, ON or OFF,
ON-SCREEN STICK and TOUCH OPACITY). The map screen is used by touch.

## The map screen
Tap a tab at the bottom to switch:
- **MAP:** the castle map, in the gold frame of the game's own HUD. A tap switches between **NEAR** and **WHOLE**; the word
  at the lower right says which one it is. The room you're in blinks. Save rooms are red and warp rooms blue (orange with
  MAP COLORS at ORIGINAL).
- **SPELLS:** the spells you've learned, in the game's order, each with its motion in arrows (HOLD where a direction is held)
  and its MP. Tap one to cast it. With none learned it says NO SPELLS YET: cast a spell once to learn it.

HP, MP, your hearts and how much of the castle you've seen are at the top. Where there's no castle to show (the title,
picking a save, movies), the map screen shows the game's logo, dimmed. If you left an ending's card unsaved, LAST ENDING
there opens it again.

## Default Settings
- **LINK** (SECOND SCREEN; THIS SCREEN or OFF), SWAP SCREENS (OFF) and LINK ON THIS SCREEN (OFF): see Screens. The last two
  show only where they apply.
- **PICTURE:** WIDESCREEN (ON), WIDE ROOMS (FRAMED; OPEN), BORDERS (GALLERY; GILDED or BLACK), HIGH-RES 3D (OFF; from the
  next start, and it waits while WIDESCREEN or an effect is on), SMOOTH PICTURE (ON), INTEGER SCALING (OFF), SCREEN LOOK (OFF;
  LCD GRID, CRT CURVED or CRT FLAT), MAP COLORS (DS STYLE; ORIGINAL), EFFECTS (OFF).
- **EFFECTS** (in PICTURE, each OFF):
  - LIGHT AND GLOW: candles, spells and fire light up the walls near them.
  - WATER: water mirrors the room, and what is under it wavers.
  - SHADOWS: Alucard, enemies and walls cast soft shadows behind them.
  - MIST AND DUST: mist drifts over water, and dust floats in the light.
- **CONTROLS:** CONTROLLER (DIGITAL; ANALOG or DUALSHOCK), STICK MOVES D-PAD (ON), STICK PUSH NEEDED (40%), TOUCH CONTROLS
  (AUTO), ON-SCREEN STICK (AUTO), TOUCH OPACITY (55%), REWIND (ON).
- **CONTROLLER BUTTONS** and **SPELL BUTTONS:** every button, hotkey, combo and spell (see Controls).
- **SIGNED RUNS:** the last 20 end cards you signed and saved. CLEAR ALL deletes them.
- **MODS:** your GameShark codes, each ON or OFF.
- **MEMORY CARD:** FORMAT, IMPORT CARD, EXPORT CARD (see Saves).
- **RETROACHIEVEMENTS** (OFF): softcore only. ON / OFF, LOG IN or LOG OUT, and ACHIEVEMENTS once the game's set is loaded.
- **SYSTEM:** SHOW LAUNCHER AT START (ON), REMEMBER MY PLACE (ON), BIOS (BUILT-IN), BUILT-IN BIOS ONLY (OFF), MUTE SOUND
  (OFF), APP TOUR (on the launcher) or MAP SCREEN TOUR (in the pause menu), LICENCES.

## Saves
- **The game's own save** goes on the memory card, in the game's save rooms, as on a PlayStation. The card is
  `SotN/saves/SotN.srm` on the device's storage.
- **MEMORY CARD** (SETTINGS) has three rows:
  - **IMPORT CARD** brings in a card from RetroArch or another emulator: a plain 128 KB `.srm`, `.mcr` or `.mcd`, or a
    `.gme`. RetroArch's compressed `.srm` isn't read. Do it before START GAME, or reset the game after. The old card is kept
    in `SotN/saves/backup`.
  - **EXPORT CARD** saves a copy in `SotN/saves/export`, for RetroArch, DuckStation or a backup.
  - **FORMAT** empties the card. The old one is kept in `SotN/saves/backup`.
- **CONTINUE** starts where you left off: the app saves your place when you leave the game, and quietly every 5 minutes
  while you play (REMEMBER MY PLACE).
- **SAVE STATES:** four slots, each with a picture and the time, from the pause menu and the launcher. Loading one, or saving
  over one, asks for a second tap (SURE?).
- **Quick save and load** (hotkeys) use a save of their own. **L3 + L1 / L3 + L2** save and load slot 1 without asking.
- **REWIND** goes back through what you played since the last load. Loading a state or a reset clears it.
- **Pause menu:** RESUME, LINK PANEL (with LINK at THIS SCREEN), SAVE STATES, ACHIEVEMENTS (once a set is loaded), FAST
  FORWARD, SETTINGS, RESET, QUIT TO TITLE.

## Known issues
- **WIDE ROOMS at OPEN:** the next room shows without its far background, and its candles and doors come only as you walk in. Use Wide with Borders to fix this.
- **The opening:** as the first fight ends, for about two seconds the red tint covers only the middle of the wide picture
  and the status bar shows twice.
- **4:3:** movies are 4:3 even when WIDE is set to On, with a border at each side.
- **The map screen** doesn't name the areas, and doesn't list items, relics or bosses yet.
- **Disc files:** an `.iso` has no music and no sound in movies. A `.pbp` plays, but the app can't read anything else from
  it: no castle map, no SPELLS tab, plain menus and no RetroAchievements. Use a `.chd`, or a `.cue` with its `.bin` files.
- **RetroAchievements:** unlocks made offline wait in memory; if the app is closed before the connection comes back, they
  aren't sent.

Found a problem? Message on discord or put a note on the github. If the app closed by itself, its next start says so and
where the crash report is (`Symphony of the Night Dual crash <date>.txt`, in `SotN/reports` and, where the app may write
there, next to your disc): please send that with it. It holds the device, the settings, what the app was doing and the
error, never your password, account name or saves.

## Source and licence
Symphony of the Night Dual is free software under the GNU Affero General Public License, version 3 (AGPL-3.0). The source for
this version is `Symphony.of.the.Night.Dual.0.39.source.zip`, beside the APK. In it are the licence (`LICENSE`), the credits
(`CREDITS.md`) and how to build the app on Linux or WSL (`BUILDING.md`). In the app, SETTINGS > SYSTEM > LICENCES shows the
credits and the licences.

The app is built on the PCSX-ReARMed core, which is under the GNU General Public License, version 2 or later. Its castle map
and widescreen follow the sotn-decomp project, which is under the AGPL-3.0 too.

## Credits
- **Emulation:** PCSX-ReARMed by notaz and contributors, libretro port (GPL-2.0-or-later,
  <https://github.com/libretro/pcsx_rearmed>), with this project's changes to its graphics part.
- **How the game works inside:** sotn-decomp by Luciano Ciccariello and contributors (AGPL-3.0,
  <https://github.com/Xeeynamo/sotn-decomp>). The castle map, the widescreen, the spells and the relic texts follow what
  that project worked out.
- **RAM map:** from sotn-decomp and RetroAchievements' code notes for the game.
- **RetroAchievements:** rcheevos by the RetroAchievements team (MIT, <https://github.com/RetroAchievements/rcheevos>),
  joined to the app with code that began in SeedlessDS by SapphireRhodonite (GPL-3.0-or-later,
  <https://github.com/SapphireRhodonite/SeedlessDS>). The achievement set and its pictures come from retroachievements.org.
  This app isn't affiliated with RetroAchievements.org.
- **Disc files:** libchdr by Romain Tisserand (BSD-3-Clause, <https://github.com/rtissera/libchdr>) with zstd, miniz and the
  LZMA SDK, for reading `.chd`.

*Castlevania: Symphony of the Night* is a trademark of Konami. This project isn't affiliated with or endorsed by Konami or
Sony.
