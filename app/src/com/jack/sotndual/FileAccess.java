package com.jack.sotndual;

/**
 * Android's question for file access, and what its answer means (SotN 0.32). Plain Java, no Android classes, so tests/file_access runs it on
 * the PC.
 *
 * Refused twice (up to Android 10: refused with "Don't ask again"), Android stops asking. From then on it refuses by itself and shows nothing,
 * and until 0.31 a press of ALLOW FILE ACCESS then did nothing at all. Only the app's own page in Android's settings is left. Android never
 * says when that is so, but it can be told:
 *   - "again" (shouldShowRequestPermissionRationale) is true only from the first refusal to the last. When it goes from true to false, the last
 *     one was given a moment ago. That is kept (never), and the next press goes to the settings.
 *   - It is false before any refusal too, and a question that was put away without an answer (BACK, a tap beside it) looks the same to the app
 *     as one that Android never showed. Only the time differs: nobody sees a question and puts it away within AT_ONCE.
 *   - The second tap of a double tap can do that. So after such an answer a press asks once more: if Android does ask, its question is back, and if
 *     it doesn't, the second answer comes as fast as the first.
 * Only a press leads to the settings, never the question the app asks by itself at the start.
 */
final class FileAccess {
    /** What to do after an answer: go on as before, ask once more, or open the app's page in Android's settings. */
    static final int GO_ON = 0, ASK_AGAIN = 1, SETTINGS = 2;
    /** Faster than anyone answers (ms). */
    static final int AT_ONCE = 700;
    /** The same where it is known already that Android no longer asks, and at the start, when the device is busy: there it only picks the words. */
    static final int SOON = 1500;
    /** An answer that is still missing after this no longer holds up the next press. */
    static final int LOST = 3000;

    /** Android no longer asks. MainActivity keeps it from one start to the next (prefs "filesNeverAsk"). */
    volatile boolean never;
    /** It looks that way from its answer at the start. */
    private volatile boolean likely;
    /** How long the last answer took (ms), for the crash report's trail. */
    long took;
    private boolean out, button, second, before;       // a question is out; for a press; it is the second one; "again" before it
    private long since;

    /**
     * Before each question. byButton: the player pressed for it. False: don't ask, one is still out. (Android would answer this one at once, with
     * nothing in it: the second press of a double press.)
     */
    boolean ask(boolean byButton, boolean again, long now) {
        if (out && now - since < LOST) return false;
        out = true; button = byButton; before = again; since = now;
        return true;
    }

    /** The app's screen has made way (the end of onPause): what comes now is Android's own time, and the player's. */
    void away(long now) { if (out) since = now; }

    /** Android's answer. empty: it came with no permission in it, so the question was called off, and that says nothing. */
    int answer(boolean empty, boolean given, boolean again, long now) {
        boolean asked = out, twice = second;
        out = second = false;
        took = asked ? now - since : 0;
        if (given || again) { never = likely = false; return GO_ON; }       // allowed, or refused once: Android will ask again
        if (!asked || empty) return GO_ON;
        if (before) { never = true; return GO_ON; }                         // the last refusal, just given
        if (took >= (button && !never ? AT_ONCE : SOON)) { never = likely = false; return GO_ON; }     // the question was up, and put away
        if (!button) { likely = true; return GO_ON; }
        if (!never && !twice) { second = true; return ASK_AGAIN; }
        never = true;
        return SETTINGS;
    }

    /** For the page's words: a press will most likely open Android's settings. */
    boolean over() { return never || likely; }

    /** What the app's Permissions page in Android's settings calls file access, for an app that asks for it the old way (targetSdk 28). */
    static String row(int sdk) { return sdk < 30 ? "Storage" : sdk < 33 ? "Files and media" : "Files"; }
}
