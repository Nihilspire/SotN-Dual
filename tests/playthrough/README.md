# The whole game, played by a script

A new game from power on to the end of the credits, in 36 named steps, on the test core. Every button is written down frame by frame, so the same game can be played again to the byte: on the core alone, where every frame is measured, and in the real app with both its screens and every graphics option on (`tests/pc`).

It needs `tests/sotn_build_host.sh`, the disc under `~/sotn-work/disc`, the room states of `tests/effects_pass/ep_rooms.py`, and for the app `bash tests/pc/build.sh`. Once: `bash tests/playthrough/build.sh` and `python3 tests/playthrough/world.py`. Everything it makes stays in `~/sotn-work/play`: it has the game's data and pictures in it.

## The four programs

**`route.py`** plays. `route.py list` names the steps, `route.py all [FROM [TO]]` plays them in a row, `route.py STEP` one of them from where the one before it ended. About an hour for all of it.
Each step leaves `STEP.rec` (the buttons), `.from.state` and `.from.srm` (where it began), `.state`, `.srm` and `.ram` (where it ended).

**`watch.py`** plays the recordings again and measures every frame (`watch.c`).
- `watch.py play [STEP ...]`, then `watch.py say` for what stands out and `watch.py sheet` for the same as pictures.
- The measure for the wide picture is the PS1's own: the core draws everything twice, once into the PS1's video memory as ever and once 294 columns wide, so the middle 256 columns have to be the same in both. Only the status display and its boxes are moved, and since 0.40 up to two columns are covered at ten doors (What it found, below).
- The side strips have no such twin. For them it looks for seams, flat pieces, black pieces and flashes that the middle has and they don't. What it says is a hint, to be looked at.
- `OPEN=1` does it with WIDE ROOMS on OPEN.
- **After any change in the core:** copy `look/` aside before it (`look036`), then `watch.py play` and `watch.py beside look036`. Only the frames that were meant to change may differ. All steps take about ten minutes with `JOBS=8`.
- `../effects_pass/ep_backs_check.py play` plays the steps with worked-out backdrops on the core that checks those piece by piece.

**`replay.py`** plays them in the real app.
- `replay.py play [STEP ...]`: it stands still in every room, talk, menu and map, keeps a picture of both screens as the handheld shows them, and compares what the map screen says with the game's memory. At the end of a step the whole memory has to be the recording's.
- `MORE=1` before it: each room at two more moments, as the camera goes fastest and just after he came in, without the SCREEN LOOK, whose lines hide small faults.
- `replay.py scenes [STEP ...]`: the talks, the shop, warps and rides, where the game lets nobody pause. `play` doesn't stop in those: what it calls a talk is ordinary play.
- `replay.py beside END [STEP ...]`: beside an older version's pictures. Before the new version plays, rename them (`mv boot boot_038`). On the lower screen the white mark blinks by the real clock, and so does the box that says what a relic does: a picture that differs by those is none that changed.
- `replay.py light [STEP ...]`: twice more without stops, with the effects and without, for each frame's brightness: flicker or glare that the game doesn't have.
- `replay.py say`, `replay.py sheet`, `replay.py shots STEP FRAME ...`.
- The recording goes into the core, not through the app's buttons: those have tests of their own (`tests/app`, `tests/pc/link_test.py`).
- The same on a real handheld: `tests/device`.

**`ends.py`** needs no picture. It asks the rooms' own tables where a wall stops because a PS1 never shows any further, and `watch.py`'s measurements how near the camera comes to it. `ends.py read` once, then `ends.py` (a minute): it names the places that show in a strip, and says which are new. `ends.py doors` (four seconds; the first time two minutes more) looks at the ten known ones in the picture itself, frame by frame: whether the wall goes on there dot for dot as it does 64 columns further in, and whether it is the same to the light. Also with `W=342`, with `OPEN=1`, and with `JOLT=2` and `JOLT=4`, where the game shakes its screen meanwhile.

## What it found

In 0.35, all mended in 0.36. The places, to be looked at again after a change there (`replay.py shots STEP FRAME`, or `watch.py shots` for the core alone):

| | where |
|---|---|
| THE END came up in the middle of the game, after the prologue is told again | brothers 18050 to 20393 |
| a black panel for a few frames as a door opens | chapel 943, 2634, 3913, 24703, 42282; antichapel 7731; tower 24857; wall 9312; rwall 21596 |
| the prologue: Dracula's life bar stood in the picture, and the dark that opens round Richter missed the sides | richter 6 to 50, 572, 4428; library 8288 to 8450, 10100 to 10357 |
| a flash over the whole picture left the backdrop at the sides | wall 18791; forbidden 13063; chapel 1524, 5364; caverns 33089; rwall 1573; rkeep 12; rcaverns 37808, 95943 |
| the WATER effect drew a second water line | caverns 53690; rcaverns 50164; at the bend of the falls caverns 49144, 54280, rcaverns 39727, 44548 |
| the SHADOWS effect threw shadows on open sky | entrance 10235; tower 3861, 13733, 26298; rtower 1608, 12851 |
| the LIGHT effect took the green Axe Knight and the golden Stone Skull for lamps, and lamps went on glowing in the black between two rooms | gallery 752, 1643; laboratory 8194, 25140; rgallery 5752, 26703, 53855; rwall 31224; any door in the laboratory, the tower or the library |
| a talk's window left a bit of the status display beside it | brothers 11756, 17006, 20894; cave 9495; gallery 21300; library 4397 |
| the map screen's NEAR view was empty where the game has no map | caverns 14353 to 23906 (the dream) |
| Scylla's rooms: the water ended before the picture's edges | scyllas 3179, 3277, 4500, 5995 |
| the Catacombs' spike room: the right edge lit up nine frames late | catacombs 12046 to 12054 |

In 0.37, whose flat pictures reach the screen's edges and whose borders are out of the disc's graphics: one frame, mended before it went out (chapel 152, and every other time the START menu closes: the ends of its window's line stood beside a picture that was black already; `../scripts/sotn_sides_test.py` asks for it now). Every recording ends in the same memory, on the core and in the app. Beside 0.36's measurements only the START menu, the flat pictures, the films and the few frames before them differ: of the 1,266,868 wide frames of play (of 1,317,713 in all) none does, in any number.

In 0.38, whose built-in BIOS has letters as wide as a PlayStation's, only frames with the game's own messages differ from 0.37's: the menus, the shop, signs, relic names, the prologue, the credits. **Nothing here reads a text:** the sign at gallery 28210 had lost its first letter until then, and no number stood out. `../scripts/sotn_letters_test.py` looks at every text on the disc. Writing them takes another time now, so in four recordings a frame comes sooner or later than before: laboratory, gallery and brothers still end in the same place, one to three frames apart, and Death Wing's Lair, where one frame led him another way, was played again.

In 0.39 (played on 2026-12-31): all 37 recordings in the app with `MORE=1`, and `scenes`. 1,317,711 frames, each step to its last one and with the same memory at its end; both screens photographed and checked in 2,986 places, and the PS1's own picture beside the app's wherever something looked odd. The map screen was right in all of them. Beside 0.38's pictures only the game's letters, the end card's date and what goes by the real clock are others.

One fault in the picture, mended in 0.41: at the ten doors that lead out of the chapels' towers the wall outside stopped up to 19 columns short of the picture's edge while he stood by the door, since the game has nothing painted further on (chapel 2633, 13701, 42281, 43887, 47186; antichapel 5266, 7728, 9160, 28386, 38497). One of the 2,986 pictures showed it, by two columns; `ends.py` names all ten. The wall goes on there now, over the PS1's own last two columns as well: at these doors, and nowhere else, up to two columns of the middle 256 differ from the PS1's. 0.40 had done half of it, without a look at the picture: it let the room's tiles go on, which are the wall's dark inner side, seen only through its windows. The stones before them are a thing of their own (EntityCastleWall1, two pieces that end where the tiles do), and nothing in the rooms' tables says so. `ends.py doors` fails 0.40 at all ten.

Three more on the second screen were `../pc/link_test.py`'s finds, not this one's. Mended in 0.40: a spell's name in the START menu and in scenes, and the map while REWIND is held. Left as it is: on one screen the line over the game lies under the panel while that is out.

What looked odd and is the game's own, to save looking twice:
- light and things in the air: rcaverns 1241 and mine 1932 (discs with a hard rim round lamps and torches), library 23209 (the rainbow pillar at the right edge calls the Lesser Demon), colosseum 22167 (blasts with straight sides), necromancy 32170 (white streaks), quarters 23333 (a white squiggle over the flaming skull), gallery 26424 (a puff at the top edge), library 11406 (a diamond as he changes shape), dracula 18 (smooth patches in the clouds)
- stone: deathwing 14221 (the wall ends there), floating 2170, 13503 and 42039 (a column's end), caverns 73452 and antichapel 33982 (paler pillars), forbidden 11839 (dark ceiling), 20256 and 20389 (a gap between the stones that the PS1 hides behind the status display), rcaverns 149234 (the water's line begins in mid-tunnel)
- figures and signs: caverns 63734 (an enemy with a fish's head), catacombs 16743 and 29558 (black shapes), brothers 2713 (a chain in bright green), richter 7617 (the life bar comes apart), fall 18 (a dark band across the floor)
- ours, and meant: cave 10758 (a faint warm patch on the black: a pillar of light stood there until just before, and LIGHT lets a lamp go by 5% a frame)

Left as it is: under the chapel's long stairs (chapel 54142) SHADOWS draws a step of 5 in 255 across plain stone, where the game's stone has no collision tiles further in.

Two more came from the app's first start without a disc's letters: `../scripts/sotn_link_test.py` (the lower screen's title) and `start` in `../app/app_test.py` (the letters in the boxes over the game).

## How he finds his way

- **`world.py`** reads the rooms of all stages into one map of tiles for each castle. Where two stages meet both have the room between them.
- **`hero.py`** moves him by the pad only, on foot or as a bat, along ways planned over that map. It fights with the sword, waits out scenes, answers dialogs, shakes himself free.
- **`scenes.py`** has what is done once: menus, saving, the shop, the ferry, the dream, the clock, Richter, Shaft.
- **`route.py`** has the order, the bosses and what is picked up.

**What it cheats:** outside a fight nothing hurts him; where a step says so he is given a relic, a ring or a weapon that he would have by then; a boss is fought for some seconds with sword and spells, then its strength is cut to one point and the next blow ends it. So it says nothing about how hard the game is, or about what a boss does late in a long fight. It goes to nearly every screen of the areas it visits, not to all of them: the log names those it didn't reach.

## What bites

- Rooms change while he crosses them: scripts open walls, move a room's bounds (both chapels, the clock towers), and turn him to stone. A plan made from the tiles of a minute ago leads into a wall, so `Hero.go` looks again as it goes.
- A door that opens for him on foot stays shut for a bat.
- Some floor tiles look open and aren't, and the other way round: `WALLS` and `pry` in `hero.py`.
- An app's frame isn't a game's: `g_Timer` stands still while the game is behind. Recordings go by the core's frames.
- Change nothing in the core, the camera or the widths and expect an old recording to end in the same memory: play the route again.
