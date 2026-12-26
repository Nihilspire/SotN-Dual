package com.jack.sotndual;

/**
 * Combos.java on the PC (Dual Playbook 05 "Combos"; Symphony of the Night Dual 0.5, from Mega Man Legends Dual's): bash tests/combos/run.sh
 * The key path (a combo only while the COMBO KEY is held and in play, its key swallowed down, repeated and up, the COMBO
 * KEY itself passing to the game, the 250 ms guard, a trigger as key and axis making one combo, the menu letting go), the
 * binding rules (swaps, the COMBO KEY refused as a combo's key), the pref (round trip, unreadable, a later version's combo,
 * one missing) and a random rebind run in which no combo loses its key and no two share one.
 */
public class CombosTest {
    static int pass, fail;
    static void check(boolean ok, String msg) { if (ok) { pass++; System.out.println("PASS " + msg); } else { fail++; System.out.println("FAIL " + msg); } }
    static final int A = 96, X = 99, R2 = 105, F4 = 134;

    public static void main(String[] a) {
        Combos c = new Combos();
        check(c.comboKey == Combos.L3 && c.keys[0] == Combos.L1 && c.keys[1] == Combos.L2 && c.keys[2] == Combos.R1 && c.keys[3] == X, "defaults: L3, then L1 save, L2 load, R1 fast forward, X rewind");
        check(Combos.NAMES.length == 12 && Combos.NAMES[Combos.REWIND].equals("Rewind") && Combos.REWIND == 3, "REWIND fourth, as in Portrait of Ruin Dual");
        check(Combos.SPELL0 == 4 && Combos.NAMES[Combos.SPELL0 + 5].equals("Soul Steal") && c.keys[Combos.SPELL0] == Combos.UP && c.keys[Combos.SPELL0 + 5] == Combos.RIGHT
            && c.keys[Combos.SPELL0 + 2] == Combos.LEFT && c.keys[Combos.SPELL0 + 3] == Combos.DOWN, "0.9: the spells after them in the game's order; L3 & Up Dark Metamorphosis, Right Soul Steal, Left Hellfire, Down Tetra Spirit");
        check(Combos.load("106|102:0,104:1,103:2,99:3").keys[Combos.SPELL0 + 5] == Combos.RIGHT, "a 0.5 pref (four combos) gets the spells' defaults");

        long t = 10000;
        // L1 alone: the game's
        check(c.key(Combos.L1, true, false, t, true) == Combos.PASS && c.key(Combos.L1, false, false, t + 50, true) == Combos.PASS, "L1 alone goes to the game");
        // L3 held: L3 itself passes (it's a game button), L1 makes SAVE SLOT 1 and is swallowed
        check(c.key(Combos.L3, true, false, t += 1000, true) == Combos.PASS, "the COMBO KEY passes to the game");
        check(c.key(Combos.L1, true, false, t += 20, true) == 0, "L3 & L1: SAVE SLOT 1");
        check(c.key(Combos.L1, true, true, t += 400, true) == Combos.EAT, "  L1's repeats are swallowed");
        check(c.key(Combos.L3, false, false, t += 10, true) == Combos.PASS, "  L3 let go passes");
        check(c.key(Combos.L1, false, false, t += 10, true) == Combos.EAT, "  L1 let go after L3 is still swallowed");
        check(c.key(Combos.L1, true, false, t += 10, true) == Combos.PASS, "  L1 again, L3 up: the game's");
        c.key(Combos.L1, false, false, t += 10, true);
        // two combos while L3 stays down
        c.key(Combos.L3, true, false, t += 1000, true);
        check(c.key(Combos.R1, true, false, t += 30, true) == 2 && c.key(Combos.R1, false, false, t += 30, true) == Combos.EAT, "L3 & R1: FAST FORWARD, R1's release swallowed");
        check(c.key(Combos.L2, true, false, t += 300, true) == 1, "L3 & L2 with L3 still held: LOAD SLOT 1");
        // a trigger sending a key and an axis: one combo within 250 ms
        check(c.key(Combos.L2, false, false, t += 5, true) == Combos.EAT && c.key(Combos.L2, true, false, t += 5, true) == Combos.EAT,
              "the same trigger again within 250 ms (key, then axis) makes no second combo");
        c.key(Combos.L2, false, false, t += 5, true);
        check(c.key(Combos.L2, true, false, t += 300, true) == 1, "  past 250 ms it does");
        c.key(Combos.L2, false, false, t += 5, true);
        check(c.key(109, true, false, t += 5, true) == Combos.PASS, "a key that isn't a combo's (Select) still works with L3 held");
        c.key(A, false, false, t, true);
        c.key(Combos.L3, false, false, t += 5, true);
        // REWIND: held, and quick taps each count (no 250 ms guard)
        c.key(Combos.L3, true, false, t += 1000, true);
        check(c.key(X, true, false, t += 20, true) == Combos.REWIND, "L3 & X: REWIND");
        check(c.key(X, true, true, t += 300, true) == Combos.EAT, "  X's repeats while held are swallowed");
        check(c.key(X, false, false, t += 10, true) == Combos.EAT, "  X let go is swallowed (the caller ends REWIND)");
        check(c.key(X, true, false, t += 40, true) == Combos.REWIND, "  a quick second tap counts too");
        c.key(X, false, false, t += 10, true);
        c.key(Combos.L3, false, false, t += 5, true);
        check(c.key(X, true, false, t += 10, true) == Combos.PASS, "X with L3 up is the game's (Square)");
        c.key(X, false, false, t, true);
        // only in play
        c.key(Combos.L3, true, false, t += 1000, false);
        check(c.key(Combos.L1, true, false, t += 20, false) == Combos.PASS, "the menu up: no combo");
        c.key(Combos.L1, false, false, t, false); c.key(Combos.L3, false, false, t, false);
        c.key(Combos.L3, true, false, t += 1000, true);
        check(c.key(Combos.L1, true, false, t += 20, true) == 0, "L3 held in play, then L1: a combo");
        c.releaseAll();                                    // the menu opened: L1's and L3's ups may never come
        check(!c.held() && c.key(Combos.L1, true, false, t += 600, true) == Combos.PASS, "after the menu let go of everything, L1 is the game's again");
        c.key(Combos.L1, false, false, t, true);

        // binding
        Combos b = new Combos();
        check(!b.setKey(0, Combos.L3) && b.keys[0] == Combos.L1, "the COMBO KEY is refused as a combo's key");
        check(b.setKey(0, Combos.R1) && b.keys[0] == Combos.R1 && b.keys[2] == Combos.L1, "a key another combo has swaps");
        b.setComboKey(Combos.L2);
        check(b.comboKey == Combos.L2 && b.keys[1] == Combos.L3, "COMBO KEY onto a combo's key swaps: that combo takes L3");
        check(b.setKey(2, F4) && b.keys[2] == F4, "any other key will do (F4)");
        // the pref
        Combos r = Combos.load(b.save());
        check(r.comboKey == b.comboKey && java.util.Arrays.equals(r.keys, b.keys), "the pref round trip: " + b.save());
        check(Combos.load("junk").comboKey == Combos.L3 && Combos.load("").keys[0] == Combos.L1 && Combos.load(null).keys[2] == Combos.R1, "unreadable or none: the defaults");
        Combos later = Combos.load("106|102:0,104:1,103:2,99:3,134:12");
        check(later.keys.length == 12 && later.keys[0] == Combos.L1 && later.indexOf(F4) < 0, "a later version's combo (index 12) is dropped, not the pref");
        Combos older = Combos.load("106|103:0,102:1,99:2");
        check(older.keys[0] == Combos.R1 && older.keys[1] == Combos.L1 && older.keys[2] == X && older.keys[3] == -1, "a combo the pref has no key for gets its default only where free (X taken: none)");
        Combos older2 = Combos.load("106|102:0,104:1,103:2");
        check(older2.keys[3] == X && older2.keys[2] == Combos.R1, "  and where free, its default (a 3-combo pref gets REWIND on X)");
        check(Combos.load("104|104:0,102:1").keys[0] != 104, "a combo on the COMBO KEY in a pref isn't taken");
        b.reset();
        check(b.comboKey == Combos.L3 && b.keys[0] == Combos.L1 && b.keys[1] == Combos.L2 && b.keys[2] == Combos.R1 && b.keys[3] == X, "BACK TO DEFAULTS puts them back");

        // a random rebind run: no combo loses its key, no two share one, none is the COMBO KEY
        java.util.Random rnd = new java.util.Random(31);
        int[] pool = { 96, 97, 99, 100, 102, 103, 104, 105, 106, 107, 108, 109, 19, 20, 21, 22, F4 };
        Combos z = new Combos();
        boolean ok = true; String why = "";
        for (int i = 0; i < 20000 && ok; i++) {
            int code = pool[rnd.nextInt(pool.length)];
            if (rnd.nextInt(5) == 0) z.setComboKey(code); else z.setKey(rnd.nextInt(Combos.NAMES.length), code);
            java.util.HashSet<Integer> seen = new java.util.HashSet<Integer>();
            for (int k : z.keys) { if (k < 0 || k == z.comboKey || !seen.add(k)) { ok = false; why = "step " + i + ": " + z.save(); } }
            Combos back = Combos.load(z.save());
            if (back.comboKey != z.comboKey || !java.util.Arrays.equals(back.keys, z.keys)) { ok = false; why = "step " + i + " pref: " + z.save(); }
        }
        check(ok, "20000 random rebinds: every combo keeps a key of its own, never the COMBO KEY, and the pref reads back " + why);

        System.out.println(fail == 0 ? "ALL PASS (" + pass + " checks)" : fail + " of " + (pass + fail) + " FAILED");
        System.exit(fail == 0 ? 0 : 1);
    }
}
