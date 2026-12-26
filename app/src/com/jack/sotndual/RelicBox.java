package com.jack.sotndual;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Shader;
import android.os.SystemClock;
import android.view.View;

import java.util.List;

/**
 * What a relic does, in a text box as it's picked up (0.17). Just under the game's own "Obtained ..." message (its rows 155-179), in the menus' navy window and the
 * game's letters (CardView's). Up SHOW_MS, a moment after the game's message has gone; it takes no touches and the game runs
 * on. Nothing shows while the menu is up, and its time waits.
 */
final class RelicBox extends View {
    static final long SHOW_MS = 5000, IN_MS = 150, OUT_MS = 300;
    private static final int TOP = 186;          // the game's row the box starts on
    private final GameView game;
    private final CardView letters;
    private final Paint p = new Paint();
    private String[] text;                       // {name, what it does}
    private long start, heldAt;                  // heldAt: the menu went up then (0: it's down)

    RelicBox(Context c, GameView game, CardView letters) { super(c); this.game = game; this.letters = letters; }

    /** UI thread, these three. null: take it away (a state loaded, REWIND, the game left). */
    void show(String[] t) {
        text = t;
        start = SystemClock.uptimeMillis();
        if (heldAt != 0) heldAt = start;
        invalidate();
    }
    void hold(boolean h) {
        long now = SystemClock.uptimeMillis();
        if (h && heldAt == 0) heldAt = now;
        else if (!h && heldAt != 0) { start += now - heldAt; heldAt = 0; }
        invalidate();
    }

    @Override protected void onDraw(Canvas c) {
        if (text == null || heldAt != 0) return;
        long t = SystemClock.uptimeMillis() - start;
        if (t >= SHOW_MS) { text = null; return; }
        int[] r = game.gameRect(getWidth(), getHeight());
        if (r[3] <= 0) return;
        boolean cut = Native.wideState() > 0;    // the wide picture is the game's rows 20-226 only (psxlink.c SOTN_ROW0, SOTN_ROWS)
        float px = r[3] / (cut ? 207f : 240f), pad = 6 * px, step = 11 * px;
        int most = Math.max(8, (int) ((Math.min(r[2], getWidth()) - 8 * px - 2 * pad) / (8 * px)));
        List<String> name = CardView.wrap(text[0], most, 1), desc = CardView.wrap(text[1], most, 2);
        int n = 0;
        for (String s : name) n = Math.max(n, s.length());
        for (String s : desc) n = Math.max(n, s.length());
        float w = n * 8 * px + 2 * pad, h = (name.size() + desc.size()) * step - 3 * px + 2 * pad;
        float left = r[0] + r[2] / 2f - w / 2f, top = r[1] + (TOP - (cut ? 20 : 0)) * px;
        top = Math.min(top, r[1] + r[3] - h - 2 * px);
        float a = t < IN_MS ? t / (float) IN_MS : t > SHOW_MS - OUT_MS ? (SHOW_MS - t) / (float) OUT_MS : 1;
        int layer = a < 1 ? c.saveLayerAlpha(left - px, top - px, left + w + px, top + h + px, Math.round(255 * a)) : c.save();
        p.setShader(null);
        p.setColor(0xFF20204A); c.drawRect(left - px, top - px, left + w + px, top + h + px, p);
        p.setColor(0xFFA8ACC8); c.drawRect(left, top, left + w, top + h, p);
        p.setColor(0xFF000000);
        p.setShader(new LinearGradient(0, top, 0, top + h, 0xFF10106A, 0xFF000028, Shader.TileMode.CLAMP));
        c.drawRect(left + px, top + px, left + w - px, top + h - px, p);
        float y = top + pad;
        for (String s : name) { letters.text(c, s, r[0] + r[2] / 2f - s.length() * 4 * px, y, px, CardView.TITLE); y += step; }
        for (String s : desc) { letters.text(c, s, r[0] + r[2] / 2f - s.length() * 4 * px, y, px, CardView.DESC); y += step; }
        c.restoreToCount(layer);
        if (a < 1) postInvalidateOnAnimation(); else postInvalidateDelayed(Math.max(1, SHOW_MS - OUT_MS - t + 1));
    }
}
