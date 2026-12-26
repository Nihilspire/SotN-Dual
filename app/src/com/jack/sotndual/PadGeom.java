package com.jack.sotndual;

/**
 * The touch pad's layout and hit tests, with no Android in it: TouchPad draws from it and asks it which part a finger is on, and
 * tests/touch_pad runs it on the PC. Sizes are in 1/100 of the view's short side (u). Rectangles are {left, top, right, bottom}
 * in the view's pixels: r* as drawn, h* as they take taps (a little bigger, so a near miss counts).
 *
 * 0.49, from the touch point evaluation:
 * - SELECT, START and the menu button are drawn 7u tall (6u before): 5.2 mm on the Thor's top screen, 4.8 on the Pocket Duo's,
 *   and take taps 11.2u tall (8.4 and 7.7 mm).
 * - L1 and L2 (R1 and R2) no longer share a strip: their tap areas grew into each other across the 2u gap, so a press on the seam
 *   pressed both. Now the seam is split half way.
 * - A finger near two face buttons presses the nearer one. Their tap circles overlapped by about 3.5 mm, so a press between
 *   two pressed both (between CIRCLE and CROSS, confirm and cancel at once).
 */
final class PadGeom {
    float u, dpadX, dpadY, dpadR, faceX, faceY, faceR, btnR, stickX, stickY, stickR, camR;
    final float[] rL1 = new float[4], rL2 = new float[4], rR1 = new float[4], rR2 = new float[4],
            rSel = new float[4], rStart = new float[4], rMenu = new float[4];
    final float[] hL1 = new float[4], hL2 = new float[4], hR1 = new float[4], hR2 = new float[4],
            hSel = new float[4], hStart = new float[4], hMenu = new float[4];
    boolean showStick = true;
    int gameBottom = 0;   // in portrait, controls start below the picture

    /** portrait puts the pad under the picture, landscape on its sides */
    void layout(int w, int h) {
        u = Math.min(w, h) / 100f;
        boolean portrait = h > w * 1.15f;
        float top = portrait ? Math.max(gameBottom, h * 0.42f) : 0;
        btnR = (portrait ? 7.5f : 6.5f) * u;
        dpadR = (portrait ? 17f : 15f) * u;
        faceR = dpadR;
        float sidePad = dpadR + 4 * u;
        if (portrait) {
            float shY = top + 6 * u;
            dpadX = sidePad; faceX = w - sidePad;
            dpadY = faceY = Math.min(shY + 6 * u + dpadR, h - 10 * u - dpadR);
            stickR = Math.min(10 * u, (faceX - dpadX) / 2 - dpadR - 1 * u);
            stickX = w * 0.5f; stickY = dpadY + dpadR * 0.45f;
            float bw = 17 * u, bh = 8 * u;
            set(rL2, 4 * u, shY - bh / 2, 4 * u + bw, shY + bh / 2);
            set(rL1, rL2[2] + 3 * u, rL2[1], rL2[2] + 3 * u + bw, rL2[3]);
            set(rR2, w - 4 * u - bw, rL2[1], w - 4 * u, rL2[3]);
            set(rR1, rR2[0] - 3 * u - bw, rL2[1], rR2[0] - 3 * u, rL2[3]);
            float sy = h - 5.5f * u;
            set(rSel, w / 2f - 21 * u, sy - 4 * u, w / 2f - 3 * u, sy + 4 * u);
            set(rStart, w / 2f + 3 * u, sy - 4 * u, w / 2f + 21 * u, sy + 4 * u);
            set(rMenu, w / 2f - 7 * u, shY - 4 * u, w / 2f + 7 * u, shY + 4 * u);
        } else {
            dpadX = sidePad; faceX = w - sidePad;
            dpadY = faceY = h * 0.62f;
            stickR = 11 * u; stickX = sidePad + 6 * u; stickY = h - stickR - 3 * u;
            if (stickY - stickR < dpadY + dpadR) { dpadY = h * 0.5f; faceY = h * 0.55f; }
            float bw = 18 * u, bh = 7 * u;
            set(rL2, 3 * u, 3 * u, 3 * u + bw, 3 * u + bh);
            set(rL1, 3 * u, rL2[3] + 2 * u, 3 * u + bw, rL2[3] + 2 * u + bh);
            set(rR2, w - 3 * u - bw, 3 * u, w - 3 * u, 3 * u + bh);
            set(rR1, w - 3 * u - bw, rR2[3] + 2 * u, w - 3 * u, rR2[3] + 2 * u + bh);
            set(rSel, w / 2f - 19 * u, h - 10 * u, w / 2f - 3 * u, h - 3 * u);
            set(rStart, w / 2f + 3 * u, h - 10 * u, w / 2f + 19 * u, h - 3 * u);
            set(rMenu, w / 2f - 6 * u, 2 * u, w / 2f + 6 * u, 9 * u);
        }
        camR = 14 * u;
        grow(rL1, hL1); grow(rL2, hL2); grow(rR1, hR1); grow(rR2, hR2); grow(rSel, hSel); grow(rStart, hStart); grow(rMenu, hMenu);
        split(rL2, rL1, hL2, hL1); split(rR1, rR2, hR1, hR2); split(rSel, rStart, hSel, hStart);
    }

    private static void set(float[] r, float l, float t, float rt, float b) { r[0] = l; r[1] = t; r[2] = rt; r[3] = b; }
    /** a pill takes taps 30% of its height beyond its edge all round */
    private static void grow(float[] r, float[] out) { float g = (r[3] - r[1]) * 0.3f; set(out, r[0] - g, r[1] - g, r[2] + g, r[3] + g); }
    /** two neighbours' tap areas meet half way across the gap between them, never overlap */
    private static void split(float[] a, float[] b, float[] ha, float[] hb) {
        if (a[3] <= b[1]) { float m = (a[3] + b[1]) / 2; ha[3] = Math.min(ha[3], m); hb[1] = Math.max(hb[1], m); }
        else if (b[3] <= a[1]) { float m = (b[3] + a[1]) / 2; hb[3] = Math.min(hb[3], m); ha[1] = Math.max(ha[1], m); }
        else if (a[2] <= b[0]) { float m = (a[2] + b[0]) / 2; ha[2] = Math.min(ha[2], m); hb[0] = Math.max(hb[0], m); }
        else if (b[2] <= a[0]) { float m = (b[2] + a[0]) / 2; hb[2] = Math.min(hb[2], m); ha[0] = Math.max(ha[0], m); }
    }
    static boolean in(float[] r, float x, float y) { return x >= r[0] && x < r[2] && y >= r[1] && y < r[3]; }
    private static boolean near(float x, float y, float cx, float cy, float r) { float dx = x - cx, dy = y - cy; return dx * dx + dy * dy < r * r; }

    /** the face buttons' middles, and the bit each presses: triangle top, circle right, cross bottom, square left */
    float[][] faces() {
        float o = faceR * 0.6f;
        return new float[][] { { faceX, faceY - o, Native.TRIANGLE }, { faceX + o, faceY, Native.CIRCLE },
                               { faceX, faceY + o, Native.CROSS }, { faceX - o, faceY, Native.SQUARE } };
    }

    boolean onMenu(float x, float y) { return in(hMenu, x, y); }

    /** which part a finger went down on: 1 d-pad, 2 buttons, 3 stick, 4 camera */
    int hit(float x, float y) {
        if (near(x, y, dpadX, dpadY, dpadR * (float) Math.sqrt(1.3))) return 1;
        if (showStick && near(x, y, stickX, stickY, stickR * (float) Math.sqrt(1.6))) return 3;
        if (gameBottom > 0 && y < gameBottom - 4) return 4;              // on the picture: camera
        if (buttonsAt(x, y) != 0 || near(x, y, faceX, faceY, faceR * 1.3f)) return 2;
        return 4;                                                         // free space: camera
    }

    /** the one button a finger presses: a pill it's on, or else the nearer face button (within 1.35x its radius). In portrait the
     *  shoulder pills sit just above the face buttons, and the pill wins there */
    int buttonsAt(float x, float y) {
        if (in(hL1, x, y)) return 1 << Native.L;
        if (in(hL2, x, y)) return 1 << Native.L2;
        if (in(hR1, x, y)) return 1 << Native.R;
        if (in(hR2, x, y)) return 1 << Native.R2;
        if (in(hSel, x, y)) return 1 << Native.SELECT;
        if (in(hStart, x, y)) return 1 << Native.START;
        float rr = btnR * 1.35f, best = rr * rr; int face = -1;
        for (float[] f : faces()) { float dx = x - f[0], dy = y - f[1], d = dx * dx + dy * dy; if (d < best) { best = d; face = (int) f[2]; } }
        return face >= 0 ? 1 << face : 0;
    }

    /** the d-pad's directions where a finger is (a middle of 0.3 of its radius is none) */
    int dpadAt(float x, float y) {
        float dx = (x - dpadX) / dpadR, dy = (y - dpadY) / dpadR, t = 0.3f;
        int m = 0;
        if (dx < -t) m |= 1 << Native.LEFT;
        if (dx > t) m |= 1 << Native.RIGHT;
        if (dy < -t) m |= 1 << Native.UP;
        if (dy > t) m |= 1 << Native.DOWN;
        return m;
    }
}
