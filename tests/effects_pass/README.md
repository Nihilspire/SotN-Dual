# The effects in every room

Made for 0.23: a close look at each effect in every room. None may be too bright, shadows have to look real, nothing may overwhelm the picture or flash much, and the same with the LCD and CRT looks on.

The app's own `GameFx.java` draws real pictures from the game's own core, on this PC's GLES driver (`tests/fx`), and each result is measured against the game's plain picture. Game art stays in `~/sotn-work/pass24` and the project's `Renders` folder: never in chat or on a page.

**After any change to `GameFx.java`, or to the labels in `core/ws/sotn_ws.c` or `psx_gpu_wide.c`, run it again.** Every number in the shader was set by it.

## Run it (WSL, from this folder)

```
bash ../sotn_build_host.sh ; bash ../fx/build.sh     # today's core and the GLES bridge
python3 -B ep_rooms.py                               # once: a state in every stage, every room with a place to stand on each of its screens, every way out of each area (ep_rooms.py ways: those alone)
python3 -B ep_open.py                                # once: a new game to the opening fight, which no save can get back to: its rooms and two states of the fight
python3 -B ep_cap.py                                 # again after a change to the core: 6,228 pictures, 643 of the 649 rooms
python3 -B ep_run.py app all                         # 2 min  every picture, all four effects
python3 -B ep_run.py app parts                       # 2 min  each effect alone
python3 -B ep_run.py app looks                       # 3 min  LCD, CRT curved, CRT flat, with and without the effects
python3 -B ep_film.py app all                        # 2 min  90 frames of play in every room: what flashes
python3 -B ep_events.py app,now                      # 5 min  251 busy scenes, beside 0.22: bosses, spells, shield rod, weapons, items, crashes, forms, familiars, the opening, the storm, doors, the next area loading, what opens over the game, REWIND, fast forward
python3 -B ep_shade.py app                          # 1 min  where the shadows fall, how dark, on which side of the lamp
python3 -B ep_clock.py                               #        nothing jumps where the patterns' clock starts again
python3 -B ep_square.py stills                       # 5 min  squares and straight edges that only the effects show, in every picture; ep_square.py events: in the scenes. Lists to look at
python3 -B ep_report.py "../../../Renders/effects-X.YZ"    # the room table (CSV) and the sheets to look at
```

**The picture while the next area loads (0.24):** `ep_load.py FOLDER` walks out of every area by every way (97, 7 of them to bosses) on the core in FOLDER and on today's side by side, in six settings: the wide picture has to stand whole from the last of play to the first black of the new area, with nothing else changed and the console the same to the byte. FOLDER is 0.23's core, and since 0.26 that works only for `open`, `plain43` and `effects43`: in framed rooms he stands elsewhere there, so the other settings complain about differences that are no fault. For those `ep_load.py alone` looks at one core by itself (two minutes; 0 wrong on 0.24, 0.26 and 0.27, all 388 on 0.23; since 0.37 also with borders out of a picture, `gallery`). `ep_load.py FOLDER mid open` interrupts each load (REWIND, a state, the settings; on 0.27 96 of 97 are right, and the last, into Doppleganger 10's arena, is no fault: one core has a slow frame there that the other hasn't, so from then on the game's clock is a tick apart). FOLDER can't be 0.24 or later: that keeps the picture itself, and then every way is reported as "no picture kept". `ep_load.py FOLDER rooms` begins one in every room, in every boss's arena, by the Library Card and between the castles (a name after `rooms`, `boss`, `card`, `down` or `up`, runs those alone). `PART=1/4` runs a quarter, `THREAD=enabled` both cores with the renderer in its own thread.

**Where he stands (0.26, all of it again for 0.27):** `ep_place.py` makes every walk in 4:3, which is the game itself, then in OPEN and FRAMED (294 and 342 wide) from the same start, and compares his place in the room at every tick of the game's own clock (`g_Timer`, 0x8003C998). Not by screen frames: the game has slow ones, and with another width they fall elsewhere. Since 0.27 every room is made in the setting it is walked in, as in play, and he is carried to his place with the game's own camera. (Set down by hand in the inverted castle he found three red doors shut that open in play: our camera then stepped back by the margin, and everything alive stood that much off.) Run it after any change to the camera (`core/ws/sotn_cam.s`), the widths or the borders. Each part ends with "n wrong", which has to be 0; `PART=i/n` splits it over several runs. `HOST=host_024` runs it on 0.24's core, where the faults must show, or a clean result means nothing.

| | what | 0.24 | 0.26 and 0.27 |
|---|---|---|---|
| `doors` | through each of 798 doors and on into the next room (795 can be walked) | of 135 into wide rooms, 125 leave him 19 px too far in (43 at the widest) | 0 wrong |
| `ways` | the 103 ways out of the areas (99 walked), 200 frames on | after arriving a hop of 17 or 18 px in 43 of 97 | 0 wrong |
| `floors` | down and up through 481 holes in floors and ceilings (310 walked) | not measured | 0 wrong |
| `start` | a new game's run through the forest and the castle's gate | 558 frames of 1,300 off | 0 off |
| `edges` | against the 41 edges where the game itself stops him | 6 of a share of 21 wrong | 0 wrong |
| `switch` | the settings changed while he stands, 402 places | not measured | he never moves |
| `scripts` | past the 83 things whose code moves the bounds or goes by his place on the screen | not measured | 0 wrong |
| `scenes` | the busy scenes of `ep_events.py` (246) | not measured | 0 wrong |
| `old CORE` | 97 states saved by 0.24, 46 of them 19 px off (0.27: and 97 by 0.26) | | put right within 6 frames |
| `bytes CORE` | 798 doors in 4:3 and OPEN on both cores | | 0.26 against 0.24: the console the same to the byte. 0.27 against 0.26, `bytes CORE 4:3`: the same but for two words of the game's code at 93 doors in six areas, which 0.26 had spoilt (the limits, below) |

By that clock he stands on the same pixel as in 4:3 at every tick, at every door, hole, way out and dead end, but for one: the red doors at the right end of the Reverse Outer Wall's rooms hold the room change (0x80097418) until he is 257 px across the screen. With FRAMED our camera stands further back, so they let go sooner, and where he happens to step exactly on the room's end he leaves one tick earlier, by the same door into the same room. Left as it is.

In 3 of the 159 walks of `scripts` he goes otherwise than in 4:3 in OPEN and FRAMED alike. That is the moved spawn edge and no doing of the camera's, so they don't count as wrong: a boat comes alive sooner and carries him from a little earlier (Underground Caverns 25, two walks, 4 to 12 px), and the talk with Dracula at the end of the opening begins 18 px sooner (41 at 342), as the thing that starts it comes alive sooner (Final Stage 0). Until 0.26 there was a fourth, the ferry of Underground Caverns 23 (152 px at 342): the gap below.

**What comes alive (0.27):** 16:9 moves out the edges at which the game makes a room's things, and the limits past which it takes them away (`core/ws/sotn_ws.c`, pop-in). `ep_things.py` looks whether everything that was alive in 4:3, for more than two looks, is alive in the wide picture as well, whether each tile that changed in 4:3 changed there too, and whether all of a stage's edges are the setting's in the first frame behind a door. Things that remove themselves at once in 4:3 too are left out. Run it after any change there, with `../scripts/sotn_popin_test.py` first (a few seconds: the module's own C over every stage and boss overlay of the disc, all 64 margins and back, states from 0.4 to 0.26, and when the edges may move; since 0.28 also the houses behind the windows and the first forest's three planters, `scenery_set`).

| | what | 0.26 | 0.27 |
|---|---|---|---|
| `rooms` | every wide room from end to end and back, he held in the air (473 of 484 flights), 4,047 things in each of seven ways: made in a setting and flown through in it, and with the setting changed on the way | 78 wrong in a twentieth of them | 0 wrong |
| `ways` | 404 things behind the 99 ways out of the areas that can be walked | 21 wrong in a sixth of them | 0 wrong |
| `doors` | 3,104 things behind 795 doors | 0 wrong | 0 wrong |
| `start` | a new game: the forest, the gate, the first five Wargs | the big trees and the Wargs missing | 0 wrong |

Two faults, both there from 0.4 to 0.26:
- **The gap.** The edges were moved out only once the game was in play: at the first frame of 41 of the 99 arrivals the stage's code still had the PS1's. When they then jumped out, the game's own pointer into the room's list passed over what lies between, and that wasn't made until he had been away and back. The same when the width changed in the middle of a room. Now they stand before a room is filled, and a room keeps those it was filled with.
- **The limits.** The game has two, 64 pixels outside the picture for some things and 128 for most enemies and much scenery. The second was taken for the first with a margin, so at 16:9 all of it went 64 pixels too soon, and what is made further out than that was gone in the same frame: the big trees in front of the first forest (up to 28% of the picture) and the first five Wargs.

0.26's `ways` and `doors` hadn't seen the second fault, because a thing alive for one frame counted as made. And what things make (the trees) is in no room's list, so `rooms` now also counts each kind by how often one of it stands on the picture; what hardly ever does where 4:3 has it is flown past three times more in both, as splashes and drops of blood come and go by chance. (Some things a room lists on every one of its screens, all under one slot: a sky, the view through a window. The wide edge reaches another of those places first, so the thing's own place is a screen away from 4:3's. Nothing is drawn there, so such a thing only has to be alive.) For 0.27 the same flights were also compared as pictures, a look every four ticks, the 256 columns both widths show (244 rooms): nothing missing. What differs is timing, as lava or a backdrop starts a tick or two sooner when the thing that draws it comes alive sooner.

**The backdrops at the wide edges (0.28):** the game lays its skies, seas, clouds, far walls and trees only as far as its own 256 columns need them. `core/ws/sotn_back.c` makes the pieces that are missing beside them. `ep_backs.py` reads the game's display list out of RAM after a frame, asks sotn_back.c (compiled by itself) what it adds to that list, and lays the two together. Run it after any change there, to the tiles beside the picture (`side_layer` in `sotn_ws.c`) or to the wide rectangles (`wide_rect_ends` in `psx_gpu_wide.c`). Half a minute to a minute a part; `PART=1/2` and `2/2` side by side. Then `ep_backs_check.py` and `ep_backs_fuzz.py`, below.

| | what | 0.27 | 0.28 |
|---|---|---|---|
| `rooms` | every wide room on its highest and lowest screen, the camera at seven places and on the way from each to the next, in high rooms up or down and back too, the Outer Walls in all their weathers (529; 3,635 looks at rest, 14,594 in motion). What runs right across the game's picture goes on to both edges, at 294 and at 342. Nothing see-through lies twice on one place. What is worked out from the game's numbers (clouds in perspective, the caverns' wall, water and falls, the nave's windows, the pines) is worked out for the game's own picture too, and is the game's own there, piece for piece. The core sent as many pieces as sotn_back.c gives | | 0 wrong |
| `bare` | the same places on two consoles alike but for the colour the game clears its picture with: what differs was never drawn. `W=342` for the widest | wrong in all 23 rooms listed until then | 0 wrong at both widths |
| `mirror` | a layer of tiles that ends with the game's picture goes on as its mirror image, pixel for pixel (414 ends, some 116,000 pixels, and 264,000 with `W=342`) | | 0 wrong |
| `pops` | every wide room, 3 pixels a frame to the right and back (120,918 frames), and with `FAST=8` as fast as he ever goes (45,614): no piece of a backdrop comes in or goes out inside the strips | the first forest's pines, bushes and big trees, the caverns' hanging columns; at 342 the houses behind the windows | 0 wrong at both widths |
| `walk` | the clouds frame by frame while he walks and jumps, and with the screen shaken (9,245 frames) | | 0 wrong |
| `shake` | every wide room, the camera at rest at three places: the same six frames without and with the game's own sideways jolt, 3 columns to and fro. The second, moved back, is the first: in the strips and where they meet the game's picture (9,448 frames) | | 0 wrong at both widths |
| `scenes` | the 251 busy scenes (9,923 looks) | | 0 wrong |
| `CORE` | the same places on an older core and today's (`ep_backs.py ~/sotn-work/host_027`): the console the same to the byte, and the picture's own 255 columns. No thin line with nothing in it stands where the strips meet the game's picture | | the same, but for the 13 words of the game's code that `scenery_set` moves and what comes of them: houses in four rooms, trees in the first forest; and for up to 8 columns in six rooms (`LAPS`). All 23 rooms have something new beside the picture, and about 70 more |
| `old CORE` | CONTINUE after an update: a state saved by an older core and one saved by today's at the same place and tick, both loaded in today's, 1, 3 and 15 frames on (4,749 looks) | | the same picture, but for the trees and houses that 0.27 had put in already |

`ep_backs_check.py` goes one better: a core that checks itself. What `ep_backs.py` reads out of RAM once a frame is over isn't quite what the list was made from, so this puts a check into a copy of sotn_back.c. As each list is drawn, all that is worked out from the game's numbers is worked out for the game's own columns too and laid beside the pieces in that very list. `rooms`, `scenes`, `walk` and `shake` are then played on it: 86,270 lists, all exact; so were 86,075 on the phone's recompiler (`ep_backs_check.py arm`).

Its part `play` (0.36) lets eight steps of `../playthrough` be played on it (scyllas, caverns, rcaverns, chapel, antichapel, keep, entrance, dracula): 390,605 lists. Nothing else here looks at Scylla's rooms, a stage of their own that lies over the caverns', nor at doors with their fades. It found that the glimmer on the caverns' far wall was laid one step ahead for a few frames at a door, from 0.28 to 0.35: it went by the game's clock, and has to go by the wall's own count. All exact since.

`ep_backs_fuzz.py` (a minute) runs sotn_back.c over damaged RAM. It reads the game's numbers in every frame, also while one area is loaded over another, so none of them may make it crash, read or write outside, or hang: 865,000 lists, nothing wrong.

All this is with WIDE ROOMS on OPEN, which hides least. With `ROOMS=FRAMED`, the players' default, `bare`, `pops`, `shake` and `old` are clean too.

What rightly ends beside the game's picture stands in `STOPS`, with the reason: the Libraries' sixteen far shelves, the lava's far edge, a corner of the Reverse Clock Tower's sky, the bushes by the gate, the tunnel behind Dracula's second form (with OPEN rooms; borders cover it with FRAMED). What comes and goes by the game's own doing stands in `POPS`.

Where this test was blind at first:
- **It only looked while the camera stood still.** Most things lay their pieces, then the camera moves, and they with it. But pieces with 2 in their drawMode are moved too before the list is made of them, and the caverns' water and its line are such pieces. Worked out from the place before the step they stood up to 8 pixels off while he ran, so that much of a strip was twice as blue or not blue at all. At rest it was perfect, and 0.28 was ready to go out. The self-checking core showed it at once: exact in every list where the camera stands, off in every one where it moves. With the old source (`BACK=file`) `rooms` now marks 22 of 28 flights through those caverns.
- **It shook the screen only for the clouds,** and by writing the shake itself, which comes too late: the packets are made with the one before. The mirrored tiles went by where their layer ends in the picture, and a jolt to the side moves that end off the picture's edge, so the Castle Entrance's sky was gone from one strip in every other frame of it. `shake` now goes through the game's own sideways jolt in every room.
- **It looked at the strips, not at the line where they meet the game's picture.** Some rows have pieces that lap over each other, 72 wide every 64 columns, and the first or last of those columns have nothing in them. The game's own neighbour covers that; at the picture's edge there was none, and the piece added there stopped at the edge. So a black line one or two columns wide stood in Olrox's Quarters 4, Death Wing's Lair 4 and both Marble Galleries 8. In 0.27 the whole strip had been black there. `shake` found it by chance: the jolt moved the line into the strip. Now the added piece goes on as far as it reaches, and the comparison with an older core looks for such lines.
- A strip that nothing is drawn into has the colour the game clears its picture with, and that is often the backdrop's own. So `bare` runs two consoles with two different ones.
- A core that sends no pieces at all looked like a frame that ended in the middle of the next one's things, which happens and is left out. Now that is a fault as soon as it is so in a third of a scene. Where the game is busy (the first forest) its list is drawn a frame later, and is judged with that frame's count.
- Things the game makes only once the camera gets near their place (the gears of the Clock Towers, Olrox's houses, the forest) are missing for a while where he is set down in the middle of a room, in 4:3 just the same.

**On the phone's recompiler:** the PC core interprets the game's code, the phone recompiles it. `ROOT=~/sotn-work/b bash ../build_arm.sh` and `../build_drivers.sh` build the core for arm64 Linux into `~/sotn-work/b/work/arm`. Copy both files to `~/sotn-work/host_arm`, the driver as `drive.arm`, beside a script `drive`: `exec qemu-aarch64 -L /usr/aarch64-linux-gnu ./drive.arm "$@"`. Then `HOST=host_arm` runs any test here on it, about four times slower. For 0.26: 84 doors, all 41 edges, 26 ways, the new game's start, 27 walks past the things of `scripts`, 30 places for `switch` and 13 old states, 0 wrong. For 0.27: 40 doors, 21 dead ends, 27 walks past such code, 31 places for the settings, the new game's start and 17 of 0.26's states for his place; a new game, 12 ways, 27 doors and 30 rooms for what comes alive, 0 wrong. For 0.28: `rooms`, `walk`, `scenes` and `shake` of the backdrops in full, `bare` in the 23 rooms listed until then, `pops` in eight more; for what comes alive 13 ways out, 30 rooms and the new game's start, 0 wrong.

**After a change to the core alone,** `ep_same.py FOLDER again` (3 min; FOLDER: a copy of `~/sotn-work/b/work/host` from before it) plays every scene on both cores, compares all that GameFx gets, frame by frame, and sends only the scenes that differ through the looks again. The last two changes of 0.23 touched 17 and 5 of 251. 0.24's touched 37, all of them while an area loads, and their results stayed as they were but for one: back by REWIND from Doppleganger 10's door, up to 8 blocks step by themselves through the LCD and the flat CRT, where it was 5. 0.26's touched 69, the doors, arrivals and arenas where he stands elsewhere now; measured again, plain and through the looks, they are as before: none over 60, at most 43 levels brighter. 0.27's touched 39, each by something that 0.26 took away too soon: in 35 scenes of one Marble Gallery room a Diplocephalus now comes in from the left, and the others are trees in the storm at the entrance, Wing Smash there, Akmodan II and Beelzebub. Measured again: none over 60, at most 45 levels brighter. 0.28's touched 34: backdrops that now reach the edge (the storms, the entrance, Hippogryph, Medusa, Cerberus, the doors into such rooms), Doppleganger 10's flash, and sparks and drops that no longer streak there. Measured again: none over 60, at most 45 levels brighter.

`JOBS=6` is the default; run under `nice`, and one of these at a time (each job is a game and a renderer, 300 MB). Words after the name pick scenes: `ep_events.py app 'spell Hellfire' boss`. `LOOKS=1` on `ep_film.py` (about 64 rooms) and `ep_events.py` (half an hour) measures flashing through the LCD and CRTs too. `PROVE=1 ep_film.py app 40` makes the picture blink: the flashing measure has to catch it in every room, or its clean results mean nothing.

4:3: `WIDE=256 LOOK=look256 ep_cap.py`, then `LOOK=look256 ep_run.py NAME all` with a copy named otherwise than `app` (the result file is named after the copy alone).

**Names:** `app` is the app's own file, `now` is 0.22's (`~/sotn-work/pass24/GameFx_022.java`, with 0.22's core and pictures: `HOST=host_022 LOOK=look022`), anything else a draft kept as `pass24/GameFx_<name>.java`, so a change can be tried on every room before it goes into the app. `ep_sheet.py OUT.png up 24 now,app` puts the worst rooms side by side.

## The limits

The same as the GBA and DS Castlevanias', so the numbers compare. Levels 0-255, in blocks of 16 x 12 game pixels, text, HUD and borders left out:

| | limit |
|---|---|
| too bright | a block up by over 60 |
| too dark | a block down by over 60 |
| blacks greyed | the darkest twentieth up by over 12 |
| near-white | over 2% more of the picture above 215 in every colour |
| detail lost | over 10% of the blocks with under half their contrast |
| steps of its own | over 3 blocks stepping by over 6 in one frame where the game's own picture moves by under 2 |
| flashing | the share of the picture that goes up and down by a tenth of full light three times within a second, against the game's own |
| pulse | no limit, a list to look at: a wall that stands still in the game going up and down by over 30 within half a second. Each has to be the glow of something the game lights itself (a fire, a spell, a beam) fading once, never something that comes back with every move |

## What it found

**0.37** (sides for the title, the menus and the game's other flat pictures, borders out of the disc's graphics; nothing in the labels or the shader changed):
- Beside 0.36's core (`ep_same.py`) 249 of the 251 busy scenes are the same to the last bit, so the numbers below stand. The other two go over from play into a flat picture (the end of the prologue, Game Over): the last lit picture now stays there until the new one has its sides, 4 and 10 frames, where 0.36 went to 4:3 at once.
- `ep_load.py alone` with a border out of a picture (`gallery`): 97 ways, 0 wrong. Where he stands, all parts: 0 wrong.
- The backdrops with states saved by 0.36, every room, FRAMED and OPEN: 0 wrong. For the first frames after a load the picture from before it stays (at most `HOLD`, `core/ws/sotn_sides.c`), so a test that looks one frame after it sees that one: `old` counts them and judges from the third frame on.

**Again for 0.36** (the labels, the shader and the edges changed: what the playthrough in `../playthrough` had found): every part of it, on the PC.
- Standing, 643 rooms, 6,223 pictures: with all four effects 0 rooms over a limit, +46 / -27, light x1.01 (0.97 to 1.05); light and glow alone +45 / -27, water +34 / -22, shadows +0 / -21, mist and dust +17 / -0. Through LCD GRID 0 rooms over, then 0; CRT CURVED and CRT FLAT 4, then 1: as in 0.25.
- Moving, every room: none over 60, steps of its own in 3 rooms (7 blocks at once), a still wall pulses by 27 at most, x1.01. The 251 busy scenes: none over 60, most 48 (spell Hellfire, Marble Gallery), steps of its own in 6 (12 blocks), flashing 1.2 points over the game's own, x1.01.
- Beside 0.35's core (`ep_same.py`) 193 of the 251 scenes are the same to the last bit. The other 58: the opening's 14, where the boss's life bar stands elsewhere; two talks, where the status display now goes under the window; and 42 at doors, loads and REWINDs, by the labels and by the light that goes down with the picture. Through LCD GRID, CRT CURVED and CRT FLAT no scene is over 60 (most 49, 48, 48), and the flashing stays within 1.0, 2.4 and 2.8 points of the game's.
- 3,778 figures cast a shadow, on nothing but the wall just behind; the darkest takes 42% of its light; near a lamp 84% fall away from it. The twenty strongest straight edges in the still pictures all lie along something real.
- The backdrops, all parts in OPEN at 294, `bare`, `shake`, `pops` and `old` in FRAMED too, and `bare`, `mirror`, `shake` and `pops` at 342: 0 wrong. The self-checking core: 86,270 lists, and `play`'s 390,605, all exact. `ep_backs_fuzz.py`: nothing wrong. Beside 0.35's core the strips are the same; only in the prologue's rooms the boss's life bar is gone from where there is no boss. A state saved by 0.35 gives the same picture.
- Where he stands, all parts, and `ep_load.py alone`: 0 wrong.
- On the phone's recompiler (`HOST=host_arm`, with `../playthrough/watch.c` built like the driver, and `watch.py play`): the prologue's 15,102 frames have the PC core's picture in every number, and Scylla's rooms run a frame or two apart with the same outcome. In longer steps the recorded buttons and the recompiler's clock part after a few seconds, so he goes another way there; nothing lies over the game's picture on it either.

**Standing, every room** (643 rooms, 6,228 pictures; brighter / darker is the most any block changes):

| | 0.22 | 0.23 |
|---|---|---|
| all four effects | 370 of 640 rooms over, +100 / -83 | 0 of 643 rooms over, +45 / -34 |
| the picture's light, against the game's (5 to 95% of the pictures) | x1.05 (0.92 to 1.22) | x1.01 (0.97 to 1.05) |
| light and glow alone | 58 of 636 rooms over, +88 / -79 | 0 of 638 rooms over, +45 / -27 |
| water alone | 0 of 636 rooms over, +39 / -14 | 0 of 638 rooms over, +34 / -22 |
| shadows alone | 0 of 636 rooms over, +0 / -35 | 0 of 638 rooms over, +0 / -22 |
| mist and dust alone | 1 of 636 rooms over, +29 / -0 | 0 of 638 rooms over, +16 / -0 |
| all four in 4:3 | not measured | 0 of 643 rooms over, +47 / -34 |

**Through the screen looks** (638 rooms; rooms over a limit with the look alone, then with the effects under it; the look's own light):

| | 0.22 | 0.23 | 0.23 in 4:3 | 0.25 | 0.25 in 4:3 |
|---|---|---|---|---|---|
| LCD GRID | 18, then 98; x1.06 | 0, then 0; x1.02 | 0, then 0; x1.02 | 0, then 0; x1.00 | 0, then 0; x1.00 |
| CRT CURVED | 28, then 152; x1.02 | 3, then 2; x0.98 | 1, then 1; x0.98 | 4, then 1; x1.01 | 0, then 0; x1.02 |
| CRT FLAT | 35, then 148; x1.04 | 5, then 2; x1.00 | 1, then 1; x1.00 | 4, then 1; x1.03 | 0, then 0; x1.04 |

Since 0.25 the looks have the family's mended text: even grid lines, and a CRT line whose light no longer grows with its width. This check draws them at six screen pixels to one, where the old grid's lines were even too, and a room's average hides what a pale patch gains and a dark one loses: `python3 ../look_light.py` measures both at every size a device shows.

The x is a mean of colour values, which a soft beam raises without adding light. Measured in light, over 124 of the rooms, the flat CRT is x0.99 (0.24: x0.97), the curved x0.97 with its dark corners (x0.94) and the grid x1.00 (x1.03). Rooms over with a CRT alone: Olrox's Quarters 7 and 15 and Death Wing's Lair 13 and 15, fine window bars whose blacks read 12.4 to 15.4 paler (limit 12); the two near-white ones, Underground Caverns 26 and Castle Entrance 13 on the first visit, are gone.

**Moving:**

| | 0.22 | 0.23 |
|---|---|---|
| 90 frames of play in every room: rooms with a block over 60 | 624 of 643, most 132 | 0 of 643, most 47 |
| rooms with steps of its own (most blocks at once) | 634 of 643 (77) | 4 of 643 (6) |
| rooms where a still wall pulses by over 30 | 599 of 643, most 123 | 0 of 643, most 27 |
| rooms: flashing over the game's own, points of the picture | 4.9 | 3.0 |
| rooms: change from frame to frame, against the game's | x1.14 | x1.01 |
| 251 busy scenes: a block over 60 | 188, most 122 (boss Olrox) | 0, most 48 (spell Hellfire, Marble Gallery) |
| scenes with steps of its own (most blocks at once) | 206 (260 (crash holy water, the opening)) | 8 (12 (rewind Floating Catacombs 28 to Cave)) |
| scenes: flashing over the game's own, points of the picture | 14.6 (spell Wing Smash, Marble Gallery) | 1.4 (item Power of Sire, Marble Gallery) |
| scenes where a still wall pulses by over 30 | 222, most 118 (boss Olrox) | 7, most 39 (spell Hellfire, Marble Gallery) |
| scenes: frames that came without labels | 700 in 4 scenes | 0 |
| scenes: change from frame to frame, against the game's | x1.09 | x1.01 |

Through the LCD, the curved and the flat CRT the same scenes go up by at most 51, 50, 50, with 0, 0, 0 over 60 and 9, 14, 14 with steps of their own; the flashing stays within 4.2 points of the game's. In 0.25, with the even grid and CRTs: at most 49, 48, 48, with 0, 0, 0 over 60 and 8, 13, 12 with steps of their own (Dark Metamorphosis in the Catacombs in 6 blocks through the CRTs, where it was 4 and 3); the flashing within 3.1 points.

**Shadows:** 3,750 figures cast one. None darkens anything but the wall just behind; the darkest takes 42% of its light. Where a lamp is near (1,881), 84% fall on the far side of it.

What was wrong in 0.22 and in the drafts of 0.23, all of it still easy to bring back:

- **The core's labels.** In three boss fights and Dracula's end in the opening 700 frames, up to every second one (Dracula, Akmodan II, Cerberus), came without them, so the light went on and off 30 times a second. Alucard hurt, candle halos, waterfalls, mist and white fades all counted as lamps. A frame with nothing drawn in it was given an older frame's labels.
- **Two things labelled as figures that are none,** so each stood as a faint square without light, with a shadow under its edges. *A piece of the screen drawn back over itself, bent:* the ripple of Summon Spirit and Tetra Spirit (with the black panel the game lays under it first) and Richter's bible crash; it now keeps the label of what is under it (`fx_copy`). *Stone that is none of the room's tiles:* the lift in the Outer Wall's floor, a block that hides a way in the library, loose pieces of wall in the Colosseum and Castle Center, so the effects showed just what the game hides. It is told by its palette, the wall's own or a copy of it with the same 16 colours (`fx_stone`), and it fills the hole the game's tiles have under it (`fx_fill`), or that hole gets a dark frame.
- **Light on pale stone** added up to near-white. Light is now softer the more there is of it (`e *= 2.3 / (1. + 6.2 * top(e))`, and the glow the same way).
- **His own sword.** The white arc of each swing lit the stone beside it, up to 31 levels and back within half a second, at every blow. Turning white glows down in the shader didn't do it: over golden stone the arc is as yellow as a fire. The core now compares what each channel gained (`cls_commit`), and a glow without a colour of its own is no lamp's when it is drawn at his depth or in front. (Asked of every glow, that turned off the Catacombs' white lanterns; the rooms' lamps are drawn well behind him.) Cold light counts half as much as before, and light comes on a little slower (`EMIT`, `HOLD`).
- **The next area loading.** For about two seconds the game shows its last picture as one flat image, so every lamp went out at once, most of all at the bosses' doors (25 levels). The last lit picture now stays up (`kept`).
- **A lamp scrolling off the edge** switched its light off at once. The light's buffer now reaches 32 pixels past the picture.
- **Halving the light buffer unevenly** made it blink as the room scrolled by single pixels. Its size is now a multiple of 16.
- **Shadows** fell down and to the right whatever side the lamp was on, and on skies and far halls too (at 40%). They now fall only on the wall just behind (label 1), away from the lamp, or straight down and back where none is near.
- **The screen looks** were lighter than the plain picture (LCD x1.06; the CRTs up to x1.20 on pale stone).
- **The clock** of the water, mist and dust started again every 100,000 frames, so in a water room the whole picture jumped once every 28 minutes. It now only starts again on the way into another room.

## Where the measure itself was blind

- A block that was without a label in any one frame was left out of the whole scene, so a spell that begins with a plain flash measured as no flashing at all. Such a frame is now judged where the one before it was.
- The frame in which the room's number changes was left out: that is where the lamps went out as an area loads. It now counts whenever the game's own picture stands still.
- Limits on one frame's step, and on flashing three times a second, both pass a light that swells and fades with each blow. `pulse` lists it.
- A square that stays put passes every limit: it is not bright, not dark and doesn't move. The two above were found only by listing every plain rectangle the labels mark as a figure and every straight edge the effects show where the game's picture has none, and looking at them (`ep_square.py`): 372 rooms and 121 scenes had such a rectangle, 143 of them cut off by straight edges. The last loose stone (a copy of the wall's palette under another number) showed only when the pictures before and after the first fix were laid side by side.
- A move that never came out measures clean. Hit by the Catacombs' skeleton he cast none of 37 of them there; the spell scenes check `spellstate`, the sheets show the rest.

## What stays, on purpose

- A big fire lights the floor under it, and its light takes about half a second to fade: a lamp knocked out, a burning enemy, an explosion. The scenes left over 30 in the pulse list are all this: Hellfire (twice), the Creature's blue flames, a potion's gold glow, the Medusa Shield's beams, an enemy blown up in Reverse Entrance 2, the fire sword Marsil.
- As Dracula changes, the game draws his whole hall as one thing for a while, its label going from wall to figure in one frame; the light on it drops by over 6 in 4 blocks at once.
- Steps of its own in a few rooms (Castle Entrance 7 in both visits, Forbidden Library 0, Reverse Caverns 25) and in the storm there: 4 to 6 blocks by 7 to 12 levels, for one frame. The room scrolls by a few pixels under the blocks there, with a pale pillar or a ledge at their edge. Looked at frame by frame: nothing blinks.
- REWIND back over an area's loading: the picture kept while it loaded was the next area's, so the light comes back in one step (over 6 levels in up to 12 blocks, once).
- Through the CRTs one room is over, as the plain game is through them: Death Wing's Lair 13 reads as "blacks greyed" (fine window bars, the beam's width). Up to 0.24 the white waterfall cavern, Underground Caverns 26, was too, as near-white.
- Places the game itself flashes do so with the effects too: Necromancy Laboratory 22 (86% of the picture), Reverse Entrance 12 (37%), the storm at the entrance, and most of all three spells: Soul Steal, Tetra Spirit and Summon Spirit (up to the whole picture). The effects add nothing to these and take nothing away.

## Not covered

- Nothing here ran on a phone: its screen, its GPU's rounding and its speed are unmeasured.
- 6 of 649 rooms: four the game leaves at once (Anti-Chapel 12, Reverse Entrance 1, Reverse Castle Center 2, Reverse Caverns 16), one black (Castle Center 2), one an empty join (the opening's 2).
- One save (1782, both castles open); Richter only in the opening.
