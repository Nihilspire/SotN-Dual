package com.jack.sotndual;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;

/**
 * On-screen PlayStation pad. Portrait panes put the controls under the picture;
 * landscape panes overlay them on the sides. Supports multi-touch, an 8-way
 * d-pad and an optional left analog stick. Dragging on the picture (or any free space) works as
 * the right stick, for the analog camera; a double tap there presses R3 (camera reset).
 * Where things are, and which part a finger is on, is PadGeom's (0.49; tests/touch_pad runs it on the PC).
 */
final class TouchPad extends View {
    interface Listener {
        void onPadChanged(int mask, int lx, int ly, int rx, int ry);
        void onMenu();
    }

    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG), line = new Paint(Paint.ANTI_ALIAS_FLAG),
            text = new Paint(Paint.ANTI_ALIAS_FLAG);
    private Listener listener;
    boolean showStick = true;
    float opacity = 0.55f;
    int gameBottom = 0;    // in portrait, controls start below the picture

    private final PadGeom g = new PadGeom();

    // pointer tracking
    private final int[] ptrId = new int[10];
    private final int[] ptrRole = new int[10];   // 0 none, 1 dpad, 2 face/buttons, 3 stick, 4 camera
    private int lastMask = 0, stickLx = 0, stickLy = 0, camRx = 0, camRy = 0, r3Pulse = 0;
    private final float[] downX = new float[10], downY = new float[10];
    private long lastCamTap = 0;
    private int stickPtr = -1;
    private float stickDx, stickDy;

    TouchPad(Context c) {
        super(c);
        line.setStyle(Paint.Style.STROKE);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.DEFAULT_BOLD);
        for (int i = 0; i < ptrId.length; i++) ptrId[i] = -1;
        setHapticFeedbackEnabled(true);
    }

    void setListener(Listener l) { listener = l; }

    @Override protected void onSizeChanged(int w, int h, int ow, int oh) { relayout(); }

    void relayout() {
        int w = getWidth(), h = getHeight();
        if (w == 0 || h == 0) return;
        g.showStick = showStick; g.gameBottom = gameBottom;
        g.layout(w, h);
        text.setTextSize(4.2f * g.u);
        line.setStrokeWidth(Math.max(2, 0.5f * g.u));
        invalidate();
    }

    // ---- drawing: pressed buttons light up
    @Override protected void onDraw(Canvas c) {
        int a = (int) (255 * opacity);
        drawDpad(c, a);
        String[] glyph = { "△", "○", "✕", "□" };
        int[] color = { 0x4FD8B0, 0xFF6B7A, 0x7FA8FF, 0xF59BD6 };
        float[][] f = g.faces();
        for (int i = 0; i < 4; i++) face(c, f[i][0], f[i][1], glyph[i], color[i], (int) f[i][2], a);
        pill(c, g.rL1, "L1", Native.L, a); pill(c, g.rL2, "L2", Native.L2, a);
        pill(c, g.rR1, "R1", Native.R, a); pill(c, g.rR2, "R2", Native.R2, a);
        pill(c, g.rSel, "SELECT", Native.SELECT, a); pill(c, g.rStart, "START", Native.START, a);
        pill(c, g.rMenu, "≡", -1, a);
        if (showStick) {
            fill.setColor(0x202833); fill.setAlpha(a);
            c.drawCircle(g.stickX, g.stickY, g.stickR, fill);
            line.setColor(0xFFFFFF); line.setAlpha(a / 2);
            c.drawCircle(g.stickX, g.stickY, g.stickR, line);
            fill.setColor(0x9AA7B8); fill.setAlpha(a);
            c.drawCircle(g.stickX + stickDx * g.stickR * 0.6f, g.stickY + stickDy * g.stickR * 0.6f, g.stickR * 0.45f, fill);
        }
    }

    private void drawDpad(Canvas c, int a) {
        float s = g.dpadR * 0.36f;
        int[][] dirs = { {0, -1, Native.UP}, {0, 1, Native.DOWN}, {-1, 0, Native.LEFT}, {1, 0, Native.RIGHT} };
        for (int[] d : dirs) {
            boolean on = (lastMask & (1 << d[2])) != 0;
            fill.setColor(on ? 0x6E7C90 : 0x2A313C); fill.setAlpha(a);
            float cx = g.dpadX + d[0] * g.dpadR * 0.62f, cy = g.dpadY + d[1] * g.dpadR * 0.62f;
            c.drawRoundRect(new RectF(cx - s, cy - s, cx + s, cy + s), s * 0.3f, s * 0.3f, fill);
        }
        fill.setColor(0x2A313C); fill.setAlpha(a);
        c.drawRect(g.dpadX - s, g.dpadY - s, g.dpadX + s, g.dpadY + s, fill);
    }

    private void face(Canvas c, float x, float y, String glyph, int color, int bit, int a) {
        boolean on = (lastMask & (1 << bit)) != 0;
        fill.setColor(on ? 0x58657A : 0x22293A); fill.setAlpha(a);
        c.drawCircle(x, y, g.btnR, fill);
        text.setColor(color); text.setAlpha(Math.min(255, a + 60));
        c.drawText(glyph, x, y + text.getTextSize() * 0.36f, text);
    }

    private void pill(Canvas c, float[] q, String label, int bit, int a) {
        RectF r = new RectF(q[0], q[1], q[2], q[3]);
        boolean on = bit >= 0 && (lastMask & (1 << bit)) != 0;
        fill.setColor(on ? 0x58657A : 0x22293A); fill.setAlpha(a);
        c.drawRoundRect(r, r.height() / 2, r.height() / 2, fill);
        text.setColor(0xDDE6F2); text.setAlpha(Math.min(255, a + 60));
        float ts = text.getTextSize();
        if (label.length() > 3) text.setTextSize(ts * 0.75f);
        c.drawText(label, r.centerX(), r.centerY() + text.getTextSize() * 0.36f, text);
        text.setTextSize(ts);
    }

    // ---- touches: each finger keeps the part it went down on until it lifts; the result goes to the listener
    @Override public boolean onTouchEvent(MotionEvent e) {
        int act = e.getActionMasked();
        int idx = e.getActionIndex();
        if (act == MotionEvent.ACTION_DOWN || act == MotionEvent.ACTION_POINTER_DOWN) {
            float x = e.getX(idx), y = e.getY(idx);
            if (g.onMenu(x, y)) { if (listener != null) listener.onMenu(); return true; }
            int slot = freeSlot();
            if (slot >= 0) {
                ptrId[slot] = e.getPointerId(idx);
                ptrRole[slot] = g.hit(x, y);
                downX[slot] = x; downY[slot] = y;
                if (ptrRole[slot] == 3) stickPtr = ptrId[slot];
                if (ptrRole[slot] == 4) {
                    long now = System.currentTimeMillis();
                    if (now - lastCamTap < 300) pulseR3();
                    lastCamTap = now;
                }
            }
        } else if (act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_POINTER_UP || act == MotionEvent.ACTION_CANCEL) {
            int id = e.getPointerId(idx);
            for (int i = 0; i < ptrId.length; i++) {
                if (act == MotionEvent.ACTION_CANCEL || ptrId[i] == id) {
                    if (ptrId[i] == stickPtr) { stickPtr = -1; stickDx = stickDy = 0; }
                    ptrId[i] = -1; ptrRole[i] = 0;
                }
            }
        }
        int mask = r3Pulse;
        int lx = 0, ly = 0, rx = 0, ry = 0;
        for (int i = 0; i < ptrId.length; i++) {
            if (ptrId[i] < 0) continue;
            int pi = e.findPointerIndex(ptrId[i]);
            if (pi < 0) continue;
            if ((act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_POINTER_UP) && pi == idx) continue;
            float x = e.getX(pi), y = e.getY(pi);
            if (ptrRole[i] == 1) mask |= g.dpadAt(x, y);
            else if (ptrRole[i] == 2) mask |= g.buttonsAt(x, y);
            else if (ptrRole[i] == 3) {
                float dx = (x - g.stickX) / g.stickR, dy = (y - g.stickY) / g.stickR;
                float len = (float) Math.sqrt(dx * dx + dy * dy);
                if (len > 1) { dx /= len; dy /= len; }
                stickDx = dx; stickDy = dy;
                lx = Math.round(dx * 32767); ly = Math.round(dy * 32767);
            } else if (ptrRole[i] == 4) {
                float dx = (x - downX[i]) / g.camR, dy = (y - downY[i]) / g.camR;
                float len = (float) Math.sqrt(dx * dx + dy * dy);
                if (len > 1) { dx /= len; dy /= len; }
                rx = Math.round(dx * 32767); ry = Math.round(dy * 32767);
            }
        }
        if ((mask & ~lastMask) != 0) performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
        boolean changed = mask != lastMask || lx != stickLx || ly != stickLy || rx != camRx || ry != camRy;
        lastMask = mask; stickLx = lx; stickLy = ly; camRx = rx; camRy = ry;
        if (changed) {
            if (listener != null) listener.onPadChanged(mask, lx, ly, rx, ry);
            invalidate();
        }
        return true;
    }

    /** Holds R3 for a few frames: a tap of R3 puts the room's camera tilt and zoom back. */
    private void pulseR3() {
        r3Pulse = 1 << Native.R3;
        if (listener != null) listener.onPadChanged(lastMask | r3Pulse, stickLx, stickLy, camRx, camRy);
        postDelayed(new Runnable() { public void run() {
            r3Pulse = 0;
            if (listener != null) listener.onPadChanged(lastMask & ~(1 << Native.R3), stickLx, stickLy, camRx, camRy);
        }}, 120);
    }

    private int freeSlot() { for (int i = 0; i < ptrId.length; i++) if (ptrId[i] < 0) return i; return -1; }
}
