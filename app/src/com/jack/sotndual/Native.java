package com.jack.sotndual;

import java.nio.ByteBuffer;

/** JNI surface of libsotnlink.so (see jni/psxlink.c), which hosts the pcsx_rearmed core (libpcsx_rearmed.so). */
final class Native {
    static {
        System.loadLibrary("pcsx_rearmed");
        System.loadLibrary("sotnlink");
    }
    private Native() {}

    // ---- start-up and core options
    /** Crash reports (0.15, Dual Playbook 15): the native signal handler (jni/crashlog.c), writing to path. Before init. */
    static native void crashInstall(String path);
    /** Waits until Android asks for the files on a card to be closed (jni/cardsig.c, 0.35: CardWatch's thread). The first call puts the handler in place; false when it can't. */
    static native boolean cardAsked();
    /** It wasn't for a card: the signal does what it always does, and ends the app. */
    static native void cardNot();
    static native void init(String systemDir, String saveDir);
    static native void setVariable(String key, String value);

    // ---- the game: load, run one frame, timing, picture, sound
    static native boolean loadGame(String path, String memcardPath, int padType);
    static native void setPadType(int padType);
    static native void runFrame();
    static native double fps();
    static native double sampleRate();
    /** The shape of the newest frame: 16:9 while widescreen draws it wide, else the core's 4:3. */
    static native float aspect();
    static native int copyFrame(ByteBuffer dst, int lastSeq, int[] seqOut);
    static native int readAudio(short[] out);
    static native void unload();

    // ---- input (port 0 and 1): buttons as a bit mask, sticks -32767..32767
    static native void setButtons(int port, int mask);
    static native void setAxes(int port, int lx, int ly, int rx, int ry);
    static native void setStickDpad(boolean on, int threshold);

    // ---- RAM for Link, the disc's ID, the core's on-screen messages
    static native byte[] readRam(int addr, int len);
    static native boolean writeRam(int addr, byte[] data);
    static native String gameId();
    static native String pollMessage(int[] seq);

    // ---- memory card and save states
    static native boolean saveMemcard();
    static native long memcardHash();
    static native int cardStatus();
    static native byte[] readMemcard();
    static native boolean writeMemcard(byte[] data);
    static native boolean saveState(String path);
    /** The state as bytes (same contents saveState writes), for writing on another thread; null on failure. */
    static native byte[] stateBytes();
    static native boolean loadState(String path);
    static native void reset();

    // ---- GameShark codes (mods)
    static native void setCheat(int index, boolean enabled, String code);
    static native void clearCheats();

    /** 0.4: SotN's 16:9 picture: width 0 (off) or 288 to 342 columns in play; popin moves the enemies' spawn and despawn edges out with it. The title, the menus
     *  and the game's other 4:3 pictures get sides as broad (0.37, core/ws/sotn_sides.c). */
    static native void setWide(int width, boolean popin);
    /** The width play is drawn at now: 0 while it isn't play, or off. */
    static native int wideState();
    /** 0.21, the lighting effects (GameFx): the core keeps what each pixel of the picture is, and where the room's water lies. */
    static native void setFx(boolean on);
    /** The frame copyFrame gave last, for GameFx (GameFx.BYTES at most): how many bytes, 0 when it isn't play. */
    static native int copyFx(ByteBuffer dst);
    /** 0.6: rooms framed as on the DS (the camera stops so the wide view ends at each room's edge; narrow rooms get
     *  borders), or open (the next rooms drawn past the edge). */
    static native void setWideFramed(boolean framed);
    /** 0.7: the borders beside a narrow room, and since 0.37 beside a film: 0 black, 1 black with the status display's bronze line round it, 2 the Marble
     *  Gallery's wall (setBorderArt; the bronze line until that is there). */
    static native void setWideBorders(int kind);
    /** 0.37: a border's picture off the player's disc, from the menu page (sotnart.js, ART.border): 1 the bronze line beside a film (in play the core draws it out
     *  of VRAM), 2 the wall. 80 x 240 dots of 15 bits, two bytes each; null: none. Any thread. */
    static native void setBorderArt(int which, byte[] px);
    /** 0.9: cast spell 0-7 (the game's SpellIds: Dark Metamorphosis, Summon Spirit, Hellfire, Tetra Spirit, Wolf Charge,
     *  Soul Steal, Wing Smash, Sword Brothers) by playing its motion in, from the next frame. */
    static native void castSpell(int id);
    /** (sequence << 8) | last answer (1 begun, -1 busy, -2 not now: not in play, in the game's menu, at a door or in a scene, -3 wrong
     *  form or not on the ground, -4 short of MP, as a signed byte); bit 30 while a motion plays. */
    static native int spellState();
    /** 0.17: a relic just picked up off the ground (0-29), told once; -2 a box still up should go (a state loaded, REWIND,
     *  out of play); -1 nothing new. Ask after each frame. */
    static native int relicGot();
    /** REWIND (0.5): on, a state every every frames (1-4), mb MB of history (4-512); off frees it. */
    static native void rewind(boolean on, int every, int mb);
    /** held: from the next frame, a state back each frame (no buttons to the game) until let go. */
    static native void rewindHold(boolean held);
    /** out[10]: states, KB, a state's bytes, the last take's us, the mean, the mean delta's bytes, MB, on,
     *  the last step (1 back, 0 at the oldest: NO FURTHER BACK, -1 nothing kept), where the state holds VRAM. */
    static native void rewindInfo(int[] out);
    /** Plain-text report of the emulator and the card (MainActivity.diagnosticsReport). */
    static native String diagnostics();

    // ---- RetroAchievements, softcore only (0.49; jni/ra.c, jni/rajni.c; Ra.java drives them). tests/ra/jvm runs these on
    // the PC's JVM over the same C, with a stand-in for the core.
    static native boolean raInit();
    /** The password (token false) passes through once; its bytes are wiped in C. */
    static native void raLogin(byte[] user, byte[] secret, boolean token);
    static native void raLogout();
    /** The set for the disc with this hash (rcheevos' PlayStation hash, 32 lower-case hex digits, from menu/rahash.js). */
    static native void raLoad(String hash);
    /** The other disc went in: its hash. */
    static native void raMedia(String hash);
    static native void raUnload();
    static native void raReset();
    static native void raIdle();
    /** The safety save's state file (written from stateBytes on another thread): progress beside it, "<state>.ra". */
    static native void raStateSaved(String statePath);
    /** { id, url, post or null, content type or null }, or null after waitMs. */
    static native String[] raNext(int waitMs);
    static native void raReply(int id, int status, byte[] body);
    static native byte[] raPoll();
    static native byte[] raUser();
    static native byte[] raGame();
    static native byte[] raList();
    static native String raUserAgent();

    // ---- in the library but not used by the app (tests/drive.c uses some of them)
    static native int audioQueued();
    static native String gameLabel();
    static native boolean addDisc(String path);
    static native void setAnalogMode(boolean on);

    // libretro joypad bit ids
    static final int B = 0, Y = 1, SELECT = 2, START = 3, UP = 4, DOWN = 5, LEFT = 6, RIGHT = 7,
            A = 8, X = 9, L = 10, R = 11, L2 = 12, R2 = 13, L3 = 14, R3 = 15;
    // PlayStation names for the same bits
    static final int CROSS = B, SQUARE = Y, CIRCLE = A, TRIANGLE = X;
}
