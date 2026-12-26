package com.jack.sotndual;

/**
 * Button combos (Dual Playbook 05 "Combos"; Symphony of the Night Dual 0.5, from Mega Man Legends Dual 0.19 with
 * Portrait of Ruin Dual 0.24's REWIND): hold the COMBO KEY (L3) and press a second key.
 *   Save slot 1   L3 & L1   saves the SAVE STATES page's first card without asking
 *   Load slot 1   L3 & L2   loads it
 *   Fast forward  L3 & R1   fast forward on or off
 *   Rewind        L3 & X    goes back while held (X is the pad's X key, Square in the game, as Android names keys)
 * 0.9, the spells (SPELL BUTTONS; the core plays each one's motion in, Native.castSpell): index SPELL0 + the game's
 * SpellIds. L3 & Up Dark Metamorphosis, Down Tetra Spirit, Left Hellfire, Right Soul Steal, Y Summon Spirit, B Sword
 * Brothers, A Wing Smash, R2 Wolf Charge.
 * Index order is an API (the pref stores indices), so a later combo goes at the end. Stored in the pref "comboBinds" as
 * "comboKey|code:combo,..." (Portrait of Ruin's form), apart from "keyBinds".
 *
 * Plain Java, keycodes as numbers (Android's KeyEvent values), so tests/combos/CombosTest.java runs it on a desktop JVM.
 */
final class Combos {
    static final int L3 = 106, L1 = 102, R1 = 103, L2 = 104, X = 99;   // KEYCODE_BUTTON_THUMBL, _L1, _R1, _L2, _X
    static final int UP = 19, DOWN = 20, LEFT = 21, RIGHT = 22, A = 96, B = 97, Y = 100, R2 = 105;   // KEYCODE_DPAD_*, _BUTTON_*
    static final String[] NAMES = { "Save slot 1", "Load slot 1", "Fast forward", "Rewind",   // this menu's rows are mixed case
        "Dark Metamorphosis", "Summon Spirit", "Hellfire", "Tetra Spirit", "Wolf Charge", "Soul Steal", "Wing Smash", "Sword Brothers" };
    static final int SAVE1 = 0, LOAD1 = 1, FAST = 2, REWIND = 3, SPELL0 = 4, SPELLS = 8;
    static final int[] DEFAULTS = { L1, L2, R1, X, UP, Y, LEFT, DOWN, R2, RIGHT, A, B };
    static final int GUARD_MS = 250;                           // one press makes one combo (a pad may send a trigger as key and axis)
    /** what key() answers besides a combo's index */
    static final int PASS = -1, EAT = -2;

    int comboKey = L3;
    final int[] keys = DEFAULTS.clone();

    private boolean held;                                       // the COMBO KEY is down, in play
    private final java.util.HashSet<Integer> swallow = new java.util.HashSet<Integer>();   // combos' keys still down
    private final long[] last = new long[NAMES.length];

    /**
     * A key going down or up. Answers a combo's index to do now, EAT (the key does nothing else: a combo's key while the
     * COMBO KEY is held, its repeats and its release, wherever focus is), or PASS (the key works as ever; the COMBO KEY
     * itself always passes, so a COMBO KEY that is a game button still presses it). inPlay false (the menu is up, no game):
     * no new combo, only ends what one began. REWIND is held: whoever calls this ends it when either of its keys comes up.
     * Its quick taps must each count, so the guard doesn't hold it back.
     */
    int key(int code, boolean down, boolean repeat, long now, boolean inPlay) {
        if (!down) {
            if (swallow.remove(code)) return EAT;
            if (code == comboKey) held = false;
            return PASS;
        }
        if (code == comboKey) { if (!repeat) held = inPlay; return PASS; }
        if (repeat && swallow.contains(code)) return EAT;
        if (!held || !inPlay) return PASS;
        int i = indexOf(code);
        if (i < 0) return PASS;
        swallow.add(code);
        if (i != REWIND && now - last[i] < GUARD_MS && last[i] != 0) return EAT;
        last[i] = now;
        return i;
    }

    /** The menu opened or the app went to the background: a key's release may never come, so let go of everything. */
    void releaseAll() { held = false; swallow.clear(); }

    boolean held() { return held; }

    int indexOf(int code) { for (int i = 0; i < keys.length; i++) if (keys[i] == code) return i; return -1; }

    /** COMBO KEY onto `code`. A combo that used that key takes the old COMBO KEY (a swap). */
    void setComboKey(int code) {
        for (int i = 0; i < keys.length; i++) if (keys[i] == code) keys[i] = comboKey;
        comboKey = code;
        releaseAll();
    }

    /** Combo i's second key. Refused (false) if it is the COMBO KEY: a combo is two keys. A key another combo has swaps. */
    boolean setKey(int i, int code) {
        if (i < 0 || i >= keys.length) return false;
        if (code == comboKey) return false;
        for (int j = 0; j < keys.length; j++) if (j != i && keys[j] == code) keys[j] = keys[i];
        keys[i] = code;
        releaseAll();
        return true;
    }

    void reset() { comboKey = L3; System.arraycopy(DEFAULTS, 0, keys, 0, keys.length); releaseAll(); }

    String save() {
        StringBuilder s = new StringBuilder().append(comboKey).append('|');
        for (int i = 0; i < keys.length; i++) { if (i > 0) s.append(','); s.append(keys[i]).append(':').append(i); }
        return s.toString();
    }

    /** Anything unreadable gives the defaults; a combo past this version's (a later one's) is dropped; one the pref has
     *  no key for gets its default where that's free. */
    static Combos load(String s) {
        Combos c = new Combos();
        if (s == null || s.isEmpty()) return c;
        try {
            int bar = s.indexOf('|');
            int ck = Integer.parseInt(s.substring(0, bar).trim());
            int[] got = new int[NAMES.length];
            java.util.Arrays.fill(got, -1);
            String rest = s.substring(bar + 1).trim();
            if (!rest.isEmpty()) for (String p : rest.split(",")) {
                String[] kv = p.split(":");
                int code = Integer.parseInt(kv[0].trim()), i = Integer.parseInt(kv[1].trim());
                if (i >= 0 && i < NAMES.length && code != ck) got[i] = code;
            }
            c.comboKey = ck;
            for (int i = 0; i < NAMES.length; i++) c.keys[i] = -1;
            for (int i = 0; i < NAMES.length; i++) if (got[i] >= 0 && c.indexOf(got[i]) < 0) c.keys[i] = got[i];
            for (int i = 0; i < NAMES.length; i++)
                if (c.keys[i] < 0) c.keys[i] = DEFAULTS[i] != ck && c.indexOf(DEFAULTS[i]) < 0 ? DEFAULTS[i] : -1;
            return c;
        } catch (Exception e) { return new Combos(); }
    }
}
