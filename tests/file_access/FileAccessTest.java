package com.jack.sotndual;

import java.util.Random;

/**
 * Plain-Java test of FileAccess (no device): tests/file_access/run.sh compiles and runs it. The Phone below keeps Android's rules as its source
 * has them (GrantPermissionsActivity, KotlinUtils, Activity.requestPermissions): the first refusal sets one flag, the last one another, BACK and a
 * tap beside the question set none, and once refused for good Android's own screen starts, shows nothing and answers "denied". How long that takes on
 * a real device is only guessed at here (warm and cold).
 */
public class FileAccessTest {
    static final int ALLOW = 0, DENY = 1, BACK = 2, CLOSED = 3;       // CLOSED: called off (the app started again from Home): an answer with nothing in it
    static int fails = 0, checks = 0;
    static void check(String name, boolean ok) { checks++; if (!ok) { fails++; System.out.println("FAIL " + name); } else if (loud) System.out.println("PASS " + name); }
    static boolean loud = true;

    /** Android and the app's part of MainActivity: asks, waits, and does what FileAccess says. */
    static final class Phone {
        FileAccess app = new FileAccess();
        boolean given, refused, forGood;
        long clock = 100000;
        int warm = 150, cold = 500, leave = 30;       // ms: Android's screen, started before or not, and this app's way to the end of onPause
        boolean started;
        int shown, opened;                            // questions on the screen; Android's settings opened
        int[] todo = {}; int at;                      // what the player does with each question: what, after how long, ...
        Phone does(int... t) { todo = t; at = 0; return this; }
        boolean again() { return !given && refused && !forGood; }

        void start() { run(false); }
        void press() { run(true); }
        private void run(boolean byButton) {
            if (!app.ask(byButton, again(), clock)) return;
            clock += leave; app.away(clock);
            clock += started ? warm : cold; started = true;
            boolean empty = false;
            if (!given && !forGood) {
                shown++;
                int what = todo[at++]; clock += todo[at++];
                if (what == ALLOW) given = true;
                else if (what == DENY) { forGood = refused; refused = true; }
                else if (what == CLOSED) empty = true;
            }
            int next = app.answer(empty, given, again(), clock);
            if (next == FileAccess.ASK_AGAIN) { clock += 5; run(true); }
            if (next == FileAccess.SETTINGS) opened++;
        }
        /** The app closed and started again: only "never" is kept, and not once it has access (MainActivity.onResume). */
        void restart() { boolean n = app.never && !given; app = new FileAccess(); app.never = n; started = false; clock += 60000; if (!given) start(); }
        String now() { return shown + " shown, " + opened + " opened" + (app.over() ? ", over" : ""); }
    }
    static void is(String name, Phone p, String want) { boolean ok = p.now().equals(want); check(name + (ok ? "" : ": " + p.now() + ", not " + want), ok); }

    public static void main(String[] a) {
        Phone p = new Phone().does(DENY, 2000, DENY, 1500);
        p.start(); is("refused at the start: Android will ask again", p, "1 shown, 0 opened");
        p.press(); is("refused a second time: no settings right after it, but the words change", p, "2 shown, 0 opened, over");
        p.press(); is("the next press opens the settings", p, "2 shown, 1 opened, over");
        p.press(); is("and so does each one after it", p, "2 shown, 2 opened, over");
        p.restart(); is("the app started again: it knows from the first moment, and opens nothing by itself", p, "2 shown, 2 opened, over");
        p.press(); is("a press then opens them", p, "2 shown, 3 opened, over");
        p.given = true; p.restart(); check("access given there: forgotten at the next start", !p.app.never && !p.app.over());

        p = new Phone().does(DENY, 900, DENY, 900); p.start(); p.restart();
        is("refused at two starts, never pressed", p, "2 shown, 0 opened, over"); p.press(); is("the first press opens the settings", p, "2 shown, 1 opened, over");

        p = new Phone().does(BACK, 2500, BACK, 1200, BACK, 800, BACK, 560, ALLOW, 900); p.start(); p.press(); p.press(); p.press();
        is("put away with BACK four times: never the settings", p, "4 shown, 0 opened"); p.press(); check("then allowed", p.given && p.opened == 0);

        p = new Phone().does(BACK, 3000, BACK, 40, ALLOW, 1500); p.start(); p.press();
        check("a double tap puts the question away: it comes back, and is answered", p.shown == 3 && p.given && p.opened == 0);
        p = new Phone().does(BACK, 3000, BACK, 40, BACK, 1500); p.start(); p.press(); is("... or is put away again", p, "3 shown, 0 opened");
        p = new Phone().does(BACK, 3000, BACK, 40, DENY, 1500); p.start(); p.press(); is("... or refused, for the first time", p, "3 shown, 0 opened");

        p = new Phone().does(DENY, 2000, BACK, 40, BACK, 40, BACK, 40, BACK, 40); p.start(); p.press(); p.press(); p.press(); p.press();
        is("refused once, then put away however fast: Android still asks, so no settings", p, "5 shown, 0 opened");

        for (int[] t : new int[][] { { 60, 200 }, { 150, 500 }, { 450, 1300 }, { 660, 1450 } }) {
            p = new Phone(); p.refused = p.forGood = true; p.warm = t[0]; p.cold = t[1]; String n = "refused twice in 0.31, " + t[0] + " ms, " + t[1] + " cold: ";
            p.start(); is(n + "nothing opens at the start, and the words are right", p, "0 shown, 0 opened, over");
            p.press(); is(n + "the first press opens the settings", p, "0 shown, 1 opened, over"); check(n + "and it is kept", p.app.never);
        }
        p = new Phone(); p.refused = p.forGood = true; p.cold = 4000; p.start(); is("the same, Android very slow at the start: the usual words", p, "0 shown, 0 opened");
        p.press(); is("the first press opens the settings all the same", p, "0 shown, 1 opened, over");
        p = new Phone(); p.refused = p.forGood = true; p.app.never = true; p.warm = 1100; p.start(); p.press(); is("a slow device that has seen the last refusal", p, "0 shown, 1 opened, over");

        p = new Phone().does(BACK, 3000, CLOSED, 200, CLOSED, 5000); p.start(); p.press(); p.press(); is("called off: no answer at all, so nothing changes", p, "3 shown, 0 opened");
        p = new Phone(); p.refused = p.forGood = true; p.start(); boolean first = p.app.ask(true, false, 500000), twice = p.app.ask(true, false, 500120), late = p.app.ask(true, false, 503000);
        check("a second press while one is out asks nothing", first && !twice); check("an answer that never came doesn't hold up the button for good", late);
        FileAccess f = new FileAccess(); check("an answer to a question from before (the screen made again) says nothing", f.answer(false, false, false, 1000) == FileAccess.GO_ON && !f.over());
        f.never = true; check("... unless it is a yes", f.answer(false, true, false, 1000) == FileAccess.GO_ON && !f.over());
        p = new Phone().does(BACK, 2000); p.app.never = true; p.start(); is("what was kept is wrong (the flags were reset): the question shown once puts it right", p, "1 shown, 0 opened");

        String rows = ""; for (int s : new int[] { 23, 28, 29, 30, 31, 32, 33, 34, 35, 36 }) rows += s + " " + FileAccess.row(s) + ", ";
        check("the row's name: " + rows, rows.equals("23 Storage, 28 Storage, 29 Storage, 30 Files and media, 31 Files and media, 32 Files and media, 33 Files, 34 Files, 35 Files, 36 Files, "));

        // any order of things, on any device: a person needs AT_ONCE to see a question and put it away
        loud = false; Random r = new Random(32); int runs = 200000, opened = 0, asked = 0;
        for (int i = 0; i < runs; i++) {
            Phone q = new Phone(); q.warm = 40 + r.nextInt(600); q.cold = q.warm + r.nextInt(1500); q.leave = r.nextInt(120);
            if (r.nextInt(4) == 0) q.refused = q.forGood = true; else if (r.nextInt(3) == 0) q.refused = true;
            int[] t = new int[60]; for (int k = 0; k < 60; k += 2) { t[k] = new int[] { ALLOW, DENY, DENY, BACK, BACK, BACK, CLOSED }[r.nextInt(7)]; t[k + 1] = 700 + r.nextInt(4000); }
            q.does(t); q.start();
            for (int k = 0; k < 8 && !q.given; k++) {
                boolean gone = q.forGood; int was = q.opened, seen = q.shown;
                if (r.nextInt(4) == 0) { q.restart(); check("run " + i + ": the start opened the settings", q.opened == was); continue; }
                q.press(); opened += q.opened - was; asked += q.shown - seen;
                check("run " + i + ": a press while Android asks shows one question and no settings", gone || q.opened == was && q.shown == seen + 1);
                check("run " + i + ": a press when it no longer asks opens the settings, once", !gone || q.opened == was + 1 && q.shown == seen);
                check("run " + i + ": kept as refused for good, and Android still asks", !q.app.never || q.forGood);
                check("run " + i + ": allowed, and it isn't forgotten", !q.given || !q.app.over());
                q.clock += r.nextInt(20000);
            }
        }
        System.out.println(runs + " made-up runs: " + asked + " presses with a question, " + opened + " that opened the settings");
        System.out.println(fails == 0 ? "ALL PASS (" + checks + " checks)" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
