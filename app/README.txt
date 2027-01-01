SYMPHONY OF THE NIGHT DUAL 0.41 - Castlevania: Symphony of the Night (PS1, USA) on two screens

  Free software under the GNU AGPL-3.0, with no warranty. Its emulator is PCSX-ReARMed (GPL-2.0, libretro/pcsx_rearmed @
  c881679). From 0.29, Settings > System > LICENCES has the credits and the licence of every part. Forked from Xenogears
  Dual 0.58.
  None of the game is in the app: you pick your own disc image (.chd, .cue with its .bin files, .bin, .iso or .pbp of SLUS-00067).

YOUR DISC, AND AN SD CARD (new in 0.35)
  - PICK DISC opens Android's own file picker, so the disc can be on the device, an SD card or a USB drive. (Up to 0.34 the
    app had a file list of its own, which couldn't leave the device's storage.) BIOS and IMPORT CARD open it too.
  - With no disc chosen, the app looks for it by itself on the device and on every card, whatever the file is called: it
    reads each disc image's own number. FIND MY DISC looks again.
  - A file is looked at before it's chosen, and only the USA disc can be. Pick a .bin that has a .cue beside it, and the .cue
    is taken.
  - A .chd, or a .cue with its .bin files, is best. An .iso has no music. With a .pbp there is no map, no menu art and no
    RetroAchievements.
  - A disc from a place the app can't play from (some USB drives, a cloud) is copied into its folder, if you say so.
  - Take the card out while you play, and the game closes with your place and its memory card kept; put it back and press
    CONTINUE. Up to 0.34 the app just closed, and the next start took that for a crash.
  - Take it out or put it in with the launcher up, and the launcher shows it by itself. After QUIT TO TITLE the disc's file
    is closed, so the card can go out then without closing anything.

WHAT IT HAS
  - The game, with Xenogears Dual's launcher, pause menu, save states, CONTINUE, memory card tools, controller
    buttons, touch controls, RetroAchievements (softcore, off until turned on) and GameShark codes (MODS).
  - The menu in the game's own font, with its title logo and the title screen's carved stone behind it. These are
    read off your disc the first time you choose it and kept in the app; before that the menu uses a plain font.
  - The second screen (span the app across a dual-screen device, or a second display), from 0.2: the castle map,
    drawn the way the game draws its own (from your disc's map blueprint and what you've seen, both castles, secret
    passages and the bought map included), centred on Alucard with his room blinking. Tap it for the whole castle seen
    so far, tap again to come back. Above it: HP and MP with bars, hearts, and the rooms' percent. Outside play: the
    game's logo, dimmed.
    From 0.3 the map sits in the gilded filigree frame of the game's own status display, also read off your disc.
  - MAP COLORS (Settings > Picture), from 0.33: DS STYLE, the default, draws the castle map in the colors of the DS
    Castlevanias (as in Portrait of Ruin and Order of Ecclesia): plum rooms with white walls, red save rooms, blue warp
    rooms, and dark purple for rooms you know only from the bought map. ORIGINAL goes back to this game's own colors: blue
    rooms with grey walls, red save rooms, orange warp rooms.
    From 0.33 the frame no longer covers any room when the map shows the whole castle. On 4:3 screens such as the Retroid
    Pocket Duo's lower one, it cut through the highest and lowest rooms once you had seen them.
  - SWAP SCREENS (Settings) puts the game on the second display and the map on this one. From 0.3 it works with a
    real second display (the Retroid Pocket Duo), not only on a spanned screen.
  - WIDESCREEN (Settings > Picture, on by default), from 0.4: play is drawn 16:9. The room goes on past the old
    edges, and past a room's end the next room does (only rooms drawn with the same tiles, so not beside a save
    room); the HUD sits at the left edge. Enemies and candles appear and go away out of sight instead of at the old
    edges. From 0.37 the title, the game's menus, Game Over and the last scene of an ending fill the screen too. Movies
    stay 4:3. High-res 3D waits while the game is drawn wide.
    From 0.24 the wide picture stays whole while the next area or a boss's arena loads (for one to three seconds its
    sides went black, the borders vanished and the status bar jumped inward).
    From 0.27 nothing is left out of a room at 16:9. Enemies and scenery were taken away too soon once they were
    outside the picture: at the start of a new game the big dark trees at the front of the forest were missing, and the
    five Wargs that meet you in the castle never showed up at all. And a candle, an enemy or a piece of the backdrop
    near the left edge could be missing after you came into a new area, or after the picture's width was changed in the
    middle of a room, until you had been away and back. Older save states are put right as they load.
    From 0.28 the backdrops go on to both edges of the wide picture. Skies, clouds, the sea and far walls stopped where
    the old screen ended, with a flat strip beside them: on the Outer Wall (in rain, in fog and on a clear night), at the
    Castle Entrance, round the Royal Chapel, the Castle Keep and the caverns, in both castles. In the forest where a new
    game begins, trees and bushes no longer appear or vanish inside the picture.
    From 0.13 the see-through water in the Castle Entrance's merman room reaches both sides of the wide picture (it
    was drawn only as wide as the old screen, so strips of it came and went at the edges as you moved).
  - ONE SCREEN, from 0.11: with Settings > LINK on THIS SCREEN (a single-screen device such as the AYANEO Pocket S), the map screen lies over the game, out of the way: a small arrow at the right edge slides it in as a
    panel two thirds of the width (the strip, MAP and SPELLS, the map), and slides it away again; the pause menu's
    LINK PANEL and the panel combo do the same. Taps outside the panel still go to the game. At an ending THE END
    slides out by itself; once you SAVE it, it shrinks to a small box at the right edge with your time, the date and
    your signature, so the credits stay in view. Tap the box for the whole card; the arrow puts it away.
  - THE END, from 0.10: when an ending starts, the map screen becomes your end card: which ending (worst, bad, good,
    best, or Richter's), your name, play time, rooms explored, level, relics, spells, kills, gold and your maximum HP, MP
    and hearts, all as they were the moment the ending began. Tap the field to sign (from 0.16): it opens over
    the whole screen the map is on, with CLEAR, BACK and SAVE under it. SAVE keeps the card with your signature fitted
    in, the date and time beside it; SIGN AGAIN replaces that signature; BACK keeps what you wrote without saving. The
    controller's BACK folds the field first, then shuts the panel, then opens the pause menu. The card stays up through the credits until CLOSE. A card you missed comes back as LAST ENDING on the
    map screen's quiet page. The saved ones are in Settings > SIGNED RUNS (from 0.12; until then on the map screen's
    quiet page): each with its signature, date, ending, time and rooms, newest first, the last 20. CLEAR ALL there
    deletes them (press it twice).
  - RELICS, from 0.17: picking up a relic shows what it does in a text box under the game's "Obtained" message, for about
    five seconds, in the game's own words.
  - SPELLS, from 0.9: one button casts a spell. Hold L3 and press Up (Dark Metamorphosis), Y (Summon Spirit), Left
    (Hellfire), Down (Tetra Spirit), R2 (Wolf Charge), Right (Soul Steal), A (Wing Smash) or B (Sword Brothers); change
    them in Settings > SPELL BUTTONS. Or tap one on the map screen's SPELLS page, which lists the spells you've learned
    with their motions and MP. The app puts the spell's motion in for you, so the game still checks everything: you
    need the MP, the right form (a bat for Wing Smash, a wolf for Wolf Charge), and to be on the ground. A spell you don't
    know yet is learned as you cast it. If it can't be cast, the game screen says why.
    From 0.14 the MAP and SPELLS tabs sit at the bottom of the map screen, under the map (they were under the strip).
  - From 0.8: in play the picture fills a 16:9 screen, top to bottom, at the true shape. The game draws only 207 of
    its 240 lines (the rest is black on a PS1 too), so those are cut off and the view is as wide as the screen's
    shape allows (294 columns on 16:9). The fade between rooms now darkens the sides too (they flashed), and an
    enemy's name stays in its bar. The BEZEL option is gone (the borders do that job now).
  - BORDERS (Settings > Picture, under WIDE ROOMS): what stands at both sides of a narrow room and, from 0.37, of a movie.
    GALLERY, new in 0.37 and the default, is a strip of the Marble Gallery's wall, put together from your disc's own
    graphics. GILDED (from 0.7; the default until 0.36) is a thin bronze line round black, in the style of the game's HUD.
    BLACK is plain black. If you had chosen BLACK before, it stays.
  - SCREEN LOOK (Settings > Picture), from 0.21, OFF at first: LCD GRID, CRT CURVED or CRT FLAT, on the game, the map
    screen and the menus. On the map screen and in the menus CRT CURVED has the round dark corners, but those pages aren't
    bent. From 0.23 all three keep the picture as bright as it is without them (white stone was too bright through CRT,
    the whole picture a little through LCD). From 0.25 the grid's lines are all alike at every size, and the CRTs keep
    pale and dark places as bright as they are, not just the whole picture.
  - EFFECTS (Settings > Picture > EFFECTS), from 0.21, each with its own switch and all OFF at first (0.22 to 0.25 kept
    them behind a code):
      LIGHT AND GLOW  candles, spells and fire light the walls and stone near them, and the rest of the room is a
                      little darker
      WATER           water mirrors the room above it, and what is under it wavers (waterfalls stay as they are)
      SHADOWS         Alucard, enemies and walls cast soft shadows on what is behind them
      MIST AND DUST   mist over water, dust in the light
    They are drawn only in play: the HUD, text, the pause menu and movies stay as they are. With all four off the picture
    is the same as without them. If the game slows down, turn some of them off.
  - WIDE ROOMS (Settings > Picture, under WIDESCREEN), from 0.6: FRAMED, the default, plays 16:9 as the DS games do:
    the view stops at each room's edge, so you never see past it, and a room one screen wide (and a boss's locked
    arena) sits in the middle with borders. OPEN is 0.4's way: the next rooms are drawn past the edge.
    From 0.26 Alucard always stands where he does on a PS1. With FRAMED he came into wide rooms a little too far in, and
    hopped back a step after arriving in an area.
  - 0.19 keeps palette changes during rewind to prevent flashing colors and green blocks. The history still uses 64 MB.
  - 0.20 no longer says "closed unexpectedly" after the app was stopped on purpose (by Android's Force stop), and the
    thin green line round the game screen is gone.
  - REWIND and button combos, from 0.5 (as the Portrait of Ruin Dual has them). Hold L3 and press:
      L1  save to slot 1 (the first SAVE STATES card, without asking)    L2  load slot 1
      R1  fast forward on or off                                         X   rewind, while you hold both
    The combos and the COMBO KEY can be changed under Settings > Controller buttons > COMBOS. REWIND can also have a
    hotkey of its own there (HOTKEYS > REWIND, none at first); it goes back while held. Up to about a minute and a
    half is kept (64 MB); letting go plays on from there. A message at the top of the game says REWIND, or NO
    FURTHER BACK at the oldest, and FAST FORWARD / NORMAL SPEED. Loading a state, a reset or a new game starts the
    history again. Settings > Controls > REWIND: OFF keeps nothing.
  - Crash reports, from 0.15: if the app closes by itself, the next time it starts it says so and saves a report of
    what went wrong (the last steps, the device, the settings that matter, whether the disc was there, the app's own
    log). Nothing typed in, no RetroAchievements name or key, no disc names or paths, nothing of the game. It goes in
    SotN/reports (the newest 10 kept) and, when the app can write there, next to your disc; else the box offers
    "Save next to disc" with Android's folder picker. The launcher shows where until you start a game. Please send
    that file to the developer.
  - From 0.15 the SAVE STATES cards fit the AYN Thor's lower screen (LOAD ran past the card's edge there), and EMPTY
    no longer touches its box on the Retroid Pocket Duo.
  - From 0.29 the app has an icon of its own, the castle and its inverted twin (an adaptive one, themed on Android 13 and
    later). With no disc chosen, the messages ask for your disc instead of Disc 1.
    The back button of some pages (MODS, ACHIEVEMENTS) is an arrow again: it was a kanji, as the game's font has kanji in
    place of < > * ; and a few more signs.
  - From 0.30 the red pointer beside the selected item is whole on every page. The screen's left edge cut it off beside the
    arrow button of MODS, ACHIEVEMENTS, the file pickers and the licences, and beside two columns of buttons on small
    screens (where there's no room for it, the gold frame alone marks the choice). On CONTROLLER BUTTONS and SIGNED RUNS it
    lay over the next button, and on MODS over the code's field.
  - APP TOUR, from 0.31: the first time you open the app, a few cards show you round the launcher, with a gold frame round
    the button being explained. The map screen has a tour of its own, which starts the first time you stand still for a
    moment in the game with the map screen showing. SKIP, on the first card, ends a tour. To see one again: Settings >
    System > APP TOUR on the launcher, and MAP SCREEN TOUR in the same place in the pause menu. The word NEAR or WHOLE on
    the map has a dark background now, so you can read it over the rooms.
  - From 0.32 ALLOW FILE ACCESS also works after you have refused access twice. Android no longer asks then, and the button
    did nothing. Now it opens the app's page in Android's settings: choose Permissions there, then Files (Files and media on
    Android 11 and 12, Storage on older versions), allow it and come back. The app then looks for your disc as usual.
  - From 0.34 the message "No PlayStation BIOS file found - add for better compatibility" is gone. It came up at the first game
    after every start of the app, though nothing is missing: a BIOS is built in. Settings > System > BIOS says so now, and you
    can still add a file of your own there.
  - From 0.36 what was found wrong when a script played the whole game through is put right:
      THE END         it no longer comes up in the middle of the game, in the scene where the second castle appears
      WIDESCREEN      no black panel over part of the game for a moment at some doors (Royal Chapel, Clock Tower, Outer Wall
                      and their inverted twins, with WIDE ROOMS on FRAMED). In the prologue Dracula's life bar stands at the
                      right, and the dark at the start opens to both edges. A flash fills the sides too. A talk's window at
                      the top leaves no bit of the status display beside it. The water in Scylla's rooms and the light in
                      the Catacombs' spike room reach both edges.
      EFFECTS         WATER draws no second water line in two pools of the caverns, SHADOWS none on open sky, and the
                      green Axe Knight and the golden Stone Skull no longer glow like lamps. At a door the lamps go dark
                      with the picture.
      SECOND SCREEN   NEAR isn't empty any more where the game has no map (the dream), and the title on it fits the screen
                      before your disc is read
      LETTERS         the relic box and RetroAchievements' cards have the game's own from the first start on (they had
                      plain ones until the app was started again)
  - From 0.37, with WIDESCREEN on, the pictures that still had black at both sides fill the screen or get a border:
      TITLE, MENUS    the title, the file select, the words after the prologue, Game Over and the last scene of an ending go
                      on to both edges. The game has no more of these pictures than a 4:3 screen shows, so each goes on
                      mirrored, a little darker towards the outside. Words and figures aren't repeated.
      START MENU      its windows reach from one edge to the other; what is written in them stays where it was
      GAME OVER       the whole wide picture falls away, not only its middle
      BORDERS         narrow rooms and movies stand between two strips of the Marble Gallery's wall (GALLERY). The bronze
                      line (GILDED) and BLACK are still there to choose.
  - From 0.38 the game's own messages are whole. It writes them with the letters in the console's BIOS and cuts each one to
    the length it has on a PlayStation. The BIOS built into the app had wider letters, so at a save point "Yes" lost the end
    of its s, "Magically sealed." and "Mist could pass." lost their M, and the START menu cut "Nose-devil Card" short. The
    app has letters of its own there now, as wide as a PlayStation's. Older save states get them as they load. With a BIOS
    file of your own nothing was cut, and nothing changes.
  - From 0.39 the app's own words are whole too. On small screens, such as the Retroid Pocket Duo's lower one, about ten of
    the launcher's notes lost their last words, and so did long texts in ACHIEVEMENTS and long names in MODS. The card that
    tells of an achievement during the game was too narrow for its heading, so the points were missing.
  - From 0.40 three things are put right that playing 0.39 through had shown:
      WIDESCREEN      at ten doors of the Royal Chapel's towers, in both castles, the wall outside goes on to the picture's edge.
                      A strip of sky stood there while you were near the door. (0.40 did only half of it: its strip showed the
                      dark inside of the wall. The stones before it are there from 0.41.)
      SPELLS          one button or a tap no longer acts in the game's START menu or in a scene (a talk, a lift, a warp). It
                      showed the spell's name as if it had been cast, and in the menu it moved the cursor. Now it says NOT NOW.
      SECOND SCREEN   the map and the numbers over it stay while you hold REWIND. The numbers fell to 0 now and then, or the
                      map went away for a moment.

NOT YET - Area names and the slide-out tabs (drops, relics, bosses).
  - In widescreen: the next room's back layers (its doorways show the backdrop colour), and its candles and doors
    until you walk in.

FILES
  /sdcard/SotN (or the app's own folder, as long as it has no access to files):
    saves/SotN.srm             the memory card (Settings > Memory Card imports .srm .mcr .mcd and .gme cards)
    states/SotN.slotN.state    save states 1-4, with pictures
    states/SotN.resume.state   where CONTINUE picks up
    mods.txt                   your own GameShark codes
    reports/                   crash reports (from 0.15)
  With no disc chosen, the app looks for yours on the device and on every SD card (see above). It checks the USA disc's ID
  before it opens the memory card.
  If the card cannot be read, check storage access. An invalid card stays untouched until you explicitly
  import or format a card under Settings. Replacing a card requires a successful backup in saves/backup.
