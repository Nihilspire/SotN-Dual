# Symphony of the Night (USA) RAM map

PS1 addresses (`0x80xxxxxx`). "RA notes" are the code notes of the game's RetroAchievements set, which count from 0: add `0x80000000`. Every row says how it was established.

| Address | Size | What | How established |
|---|---|---|---|
| 0x80097BA0 | 32 | HP now | RA notes ("Opening - Richter - Health"). Read 0x48B (1163) from save 1782 in play, matching the HUD's 1163 (2026-12-16) |
| 0x80097BA4 | 32 | HP max | RA notes. 0x48B on the same save (full HP) |
| 0x80097BA8 | 32 | Hearts now | RA notes. 0x153 (339) on the same save, the HUD showing 339 |
| 0x80097BAC | 32 | Hearts max | RA notes. 0x153 on the same save |
| 0x80097BB0 | 32 | MP now | RA notes. 0x12E (302) on the same save; not compared with the HUD |
| 0x80097BB4 | 32 | MP max | RA notes. 0x12E on the same save |
| 0x80097BB8 | 32 | STR | RA notes. 0x2D (45) on the same save; not compared with the status screen |
| 0x80097BBC | 32 | CON | RA notes. 0x29 (41) on the same save; not compared |

These come from sotn-decomp (github.com/Xeeynamo/sotn-decomp), with its names. The app reads all of them:

| Address | Size | What | How established |
|---|---|---|---|
| 0x8003C734 | 32 | `g_GameState`: 2 in play, 9 an ending | The end card and the 16:9 picture go by it |
| 0x80073060 | 32 | `g_GameStep`: 3 fills an area's first room, 5 to 10 while the next area loads | The 16:9 picture's tests |
| 0x800974A0 | 32 | `g_StageId`: bit 0x20 is the inverted castle | The map in both castles |
| 0x8006BB74 | 0x800 | `g_CastleMap`: 2 bits a room, 0x55 seen, 0xAA from the bought map; the inverted castle from +0x400 | The map drawn from it is the game's own in VRAM, pixel for pixel, in both castles (2026-12-16) |
| 0x8003BDEC | 0x300 | `g_CastleFlags`: among them the secret passages | The same |
| 0x8003C760 | 32 | `g_RoomCount`: percent = rooms / 942 x 100 | 1890 rooms on save 1782, the 200.6% the game shows |
| 0x800973F0, F4 | 32 | `g_PlayerX`, `g_PlayerY`: his place in the room | With the next two they give his room on the map: left + x / 256, top + y / 256 |
| 0x800730B0, B4 | 32 | `g_Tilemap.left`, `.top`: the room's place on the map | |
| 0x8007308E | 16 | `g_Tilemap.scrollX`: the camera | Compared at every tick of the game's clock through every door (`tests/effects_pass/ep_place.py`) |
| 0x800730C0, C8 | 32 | The room's left and right ends, which bosses move to lock an arena | The same |
| 0x800974A4 | 32 | Paused | Spells and the relic text wait for it |
| 0x80097964 | 30 | Relics, a byte each: bit 1 found | Every relic picked up in a test, one after another |
| 0x80097982 | 8 | Spells learned, in the game's menu order: the spell's number, 0x80 on top once known | The SPELLS tab |
| 0x800A8410 | 0x1C each | `g_SpellDefs`: name, motion, MP at +0x0C | The same |
| 0x80097B90 | 12 | The name, plain letters | The end card |
| 0x80097C30, C34, C38 | 32 | Play time: hours, minutes, seconds | The same |
| 0x80097BE8, BEC, BF0, BF4 | 32 | Level, experience, gold, kills | The same |
| 0x800978B4 | 32 | `g_EndingVariant`: 1 worst, 2 bad, 3 good, 4 Richter, 5 best | The same |
| 0x8003C9A0 | 32 | `g_PlayableCharacter` | The same |
