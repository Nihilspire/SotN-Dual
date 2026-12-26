package com.jack.sotndual;

/**
 * The touch pad's layout and hit tests (PadGeom, 0.49) on the PC: the game's top screen of the AYN Thor and the Retroid Pocket Duo
 * (1920 x 1080 px, landscape) and a portrait phone. Every 3 px over the whole screen, a tap presses at most one button (L1 and L2,
 * R1 and R2, SELECT and START, and the four face buttons no longer share a strip); each button answers at its middle; SELECT, START
 * and the menu take taps at least 7 mm tall on both devices; the d-pad, the stick and the camera still get their fingers.
 * Run with run.sh.
 */
public class PadGeomTest {
    static int fails = 0;
    static void check(String name, boolean ok) { System.out.println((ok ? "PASS " : "FAIL ") + name); if (!ok) fails++; }
    static String names(int m) {
        String[] n = { "CROSS", "SQUARE", "SELECT", "START", "UP", "DOWN", "LEFT", "RIGHT", "CIRCLE", "TRIANGLE", "L1", "R1", "L2", "R2", "L3", "R3" };
        StringBuilder b = new StringBuilder();
        for (int i = 0; i < 16; i++) if ((m & (1 << i)) != 0) b.append(b.length() > 0 ? "+" : "").append(n[i]);
        return b.toString();
    }
    static float cx(float[] r) { return (r[0] + r[2]) / 2; }
    static float cy(float[] r) { return (r[1] + r[3]) / 2; }

    static void screen(String tag, int w, int h, boolean stick) {
        PadGeom g = new PadGeom(); g.showStick = stick; g.layout(w, h);
        int two = 0; String eg = "";
        for (int y = 0; y < h; y += 3) for (int x = 0; x < w; x += 3) {
            int m = g.buttonsAt(x, y);
            if (Integer.bitCount(m) > 1) { if (two++ == 0) eg = x + "," + y + " " + names(m); }
        }
        check(tag + ": no tap presses two buttons (" + two + (two > 0 ? ", e.g. " + eg : "") + ")", two == 0);
        boolean mid = true; String bad = "";
        Object[][] pills = { { g.rL1, Native.L }, { g.rL2, Native.L2 }, { g.rR1, Native.R }, { g.rR2, Native.R2 }, { g.rSel, Native.SELECT }, { g.rStart, Native.START } };
        for (Object[] p : pills) { float[] r = (float[]) p[0]; int b = (Integer) p[1]; if (g.buttonsAt(cx(r), cy(r)) != 1 << b) { mid = false; bad += names(1 << b) + " "; } }
        for (float[] f : g.faces()) if (g.buttonsAt(f[0], f[1]) != 1 << (int) f[2]) { mid = false; bad += names(1 << (int) f[2]) + " "; }
        check(tag + ": each button answers at its middle " + bad, mid);
        check(tag + ": the menu button at its middle, and only there of the pills", g.onMenu(cx(g.rMenu), cy(g.rMenu)) && !g.onMenu(cx(g.rSel), cy(g.rSel)));
        // the seam between L1 and L2 (and R1 and R2): one of them, not both
        float sx = cx(g.rL1), sy = (Math.min(g.rL1[3], g.rL2[3]) + Math.max(g.rL1[1], g.rL2[1])) / 2;
        boolean vertical = g.rL2[3] <= g.rL1[1];
        if (!vertical) { sy = cy(g.rL1); sx = (g.rL2[2] + g.rL1[0]) / 2; }
        int seam = g.buttonsAt(sx, sy);
        check(tag + ": the L1 / L2 seam presses one (" + names(seam) + ")", Integer.bitCount(seam) == 1);
        // between two face buttons: the nearer one
        float[][] f = g.faces(); float bx = (f[0][0] + f[1][0]) / 2 + 2, by = (f[0][1] + f[1][1]) / 2 + 2;
        check(tag + ": between TRIANGLE and CIRCLE, the nearer (" + names(g.buttonsAt(bx, by)) + ")", g.buttonsAt(bx, by) == 1 << Native.CIRCLE);
        check(tag + ": the d-pad's middle is the d-pad, its arms its directions",
              g.hit(g.dpadX, g.dpadY) == 1 && g.dpadAt(g.dpadX, g.dpadY - g.dpadR * 0.6f) == 1 << Native.UP && g.dpadAt(g.dpadX + g.dpadR * 0.6f, g.dpadY) == 1 << Native.RIGHT);
        if (stick) check(tag + ": the stick's middle is the stick", g.hit(g.stickX, g.stickY) == 3);
        check(tag + ": the middle of the screen is the camera", g.hit(w / 2f, h / 2f) == 4);
        check(tag + ": the face cluster is buttons", g.hit(g.faceX, g.faceY) == 2);
    }

    public static void main(String[] a) {
        screen("Thor / Pocket Duo top, 1920x1080", 1920, 1080, true);
        screen("1920x1080, stick off", 1920, 1080, false);
        screen("portrait 1080x2400", 1080, 2400, true);
        // the thin pills in mm on the two devices' top screens: SELECT, START and the menu take taps at least 7 mm tall
        PadGeom g = new PadGeom(); g.layout(1920, 1080);
        double[][] dev = { { 25.4 / 367 }, { 25.4 / 400 } }; String[] dn = { "Thor", "Pocket Duo" };
        for (int i = 0; i < 2; i++) {
            double mm = dev[i][0];
            double sel = (g.hSel[3] - g.hSel[1]) * mm, men = (g.hMenu[3] - g.hMenu[1]) * mm, l1 = (g.hL1[3] - g.hL1[1]) * mm, l2 = (g.hL2[3] - g.hL2[1]) * mm;
            double selD = (g.rSel[3] - g.rSel[1]) * mm, l1D = (g.rL1[3] - g.rL1[1]) * mm;
            System.out.printf("   %s: SELECT/START drawn %.1f mm, take taps %.1f mm tall; menu %.1f mm; L1 drawn %.1f mm, takes %.1f, L2 %.1f%n", dn[i], selD, sel, men, l1D, l1, l2);
            check(dn[i] + ": SELECT, START and the menu take taps at least 7 mm tall", sel >= 7 && men >= 7);
            check(dn[i] + ": L1 and L2 still take taps at least 6.5 mm tall each, with the seam split", l1 >= 6.5 && l2 >= 6.5);
        }
        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
