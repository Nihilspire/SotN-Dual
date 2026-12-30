package com.jack.sotndual;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.PorterDuff;
import android.graphics.PorterDuffColorFilter;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.SystemClock;
import android.view.View;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;

/**
 * RetroAchievements' cards over the game picture (0.49; Dual Playbook 13): an unlock, the set loaded, offline and back.
 * One at a time for CARD_MS, at most 8 waiting, at the top of the picture (the battle HUD and the command ring are at its
 * foot). A dark see-through card with a thin gold edge, the head in the menu's cyan, the title in its gold (three lines at
 * most), the description in white (five), in the menu's own letters: the font atlas the menu page draws with (sotnfont.js,
 * with the signs it adds), which the page hands over (setFont), 8 game pixels a letter. RA's badge, or the
 * game's icon, at the card's left, 32 game pixels square (RA's are 64), drawn smooth. Sizes in game pixels (the picture's
 * height / 240), so they scale with the picture; 236 of them wide, or as wide as the head needs (0.39: beside a badge only 23
 * letters fitted, and "ACHIEVEMENT UNLOCKED: 10 POINTS" lost its points). Over the game view and the touch pad; it takes no
 * touches. Nothing shows while the menu is up (held): the cards wait for the game.
 */
final class CardView extends View {
    static final long CARD_MS = 4500;
    static final int MAX_WAITING = 8;
    private final GameView game;
    private final ArrayDeque<String[]> cards = new ArrayDeque<String[]>();
    private String[] card;
    private long cardUntil;
    private Bitmap cardImg;
    private volatile boolean held;
    private volatile Bitmap atlas;
    private final Paint fill = new Paint(), edge = new Paint(), glyph = new Paint(), img = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.ANTI_ALIAS_FLAG);
    private final Paint plainText = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Rect src = new Rect();
    private final RectF dst = new RectF();
    // the menu's colours (sotnfont.js COLORS): c headings, y gold, w the atlas' own white
    static final int HEAD = 0xFF7FD8FF, TITLE = 0xFFFFD866, DESC = 0xFFEFEFEF;
    static final int FILL = 0xE80B0B1C, EDGE = 0xFFC9B37A;

    CardView(Context c, GameView game) {
        super(c);
        this.game = game;
        edge.setStyle(Paint.Style.STROKE);
        glyph.setFilterBitmap(false);
        plainText.setTypeface(Typeface.MONOSPACE);
    }

    /** The menu page's font atlas (sotnfont.js FONT.w, a PNG data URL), once it has drawn it; again when it has the disc's own letters (0.36). Any thread. */
    void setFont(String dataUrl) {
        try {
            int i = dataUrl.indexOf("base64,");
            if (i < 0) return;
            byte[] b = android.util.Base64.decode(dataUrl.substring(i + 7), android.util.Base64.DEFAULT);
            Bitmap a = BitmapFactory.decodeByteArray(b, 0, b.length);
            if (a != null && a.getWidth() >= 128 && a.getHeight() >= 120) { atlas = a; postInvalidate(); }
        } catch (Throwable ignored) {}
    }

    /** Any thread. More than MAX_WAITING waiting: dropped. image: a kept picture's path (Ra.imagePath), or null. */
    void show(String head, String title, String desc, String image) {
        synchronized (cards) {
            if (cards.size() < MAX_WAITING) cards.add(new String[] { Ra.plain(head), Ra.plain(title), Ra.plain(desc), image });
        }
        postInvalidate();
    }

    /** The menu is up: nothing is shown and the time doesn't run (the card on show starts again after). */
    void hold(boolean h) {
        held = h;
        synchronized (cards) { if (h && card != null) { cards.addFirst(card); card = null; cardUntil = 0; } }
        postInvalidate();
    }

    /** Leaving the game: cards still waiting aren't shown at the next one. */
    void drop() {
        synchronized (cards) { cards.clear(); card = null; cardUntil = 0; }
        postInvalidate();
    }

    /** The cell (x, y) of c in the atlas, or null (a space, or a letter the font hasn't: a gap). SotN's sheet (sotnfont.js) is
     *  16 glyphs a row from ' ' (0x20); '@' isn't asked for (Ra.plain writes "at"). */
    static int[] cell(char c) {
        if (c <= 0x20 || c >= 0x7F || c == '@') return null;
        int i = c - 0x20;
        return new int[] { i % 16, i / 16 };
    }

    /** Words to lines of at most n letters (a longer word is cut), at most max lines, the last ending "..." if cut. */
    static List<String> wrap(String s, int n, int max) {
        List<String> out = new ArrayList<String>();
        String line = "";
        for (String w : s.trim().split(" ")) {
            if (w.isEmpty()) continue;
            while (w.length() > n) {
                if (!line.isEmpty()) { out.add(line); line = ""; }
                out.add(w.substring(0, n));
                w = w.substring(n);
            }
            String t = line.isEmpty() ? w : line + " " + w;
            if (t.length() <= n) { line = t; continue; }
            out.add(line);
            line = w;
        }
        if (!line.isEmpty()) out.add(line);
        if (out.size() > max) {
            List<String> cut = new ArrayList<String>(out.subList(0, max));
            String last = cut.get(max - 1);
            if (last.length() + 3 > n) last = last.substring(0, Math.max(0, n - 3));
            cut.set(max - 1, last.trim() + "...");
            return cut;
        }
        return out;
    }

    /** How many letters a line of a card has: what 236 game pixels hold, or as many as the head needs where the view (wide, in game pixels) has room for them. */
    static int letters(int head, float wide, boolean pic) {
        int side = 10 + (pic ? 37 : 0);
        return Math.max(8, Math.min((int) ((wide - 8 - side) / 8 + .01f), Math.max((236 - side) / 8, head)));
    }

    /** Also RelicBox's letters (0.17). */
    void text(Canvas c, String s, float x, float y, float px, int color) {
        Bitmap a = atlas;
        if (a == null) {   // before the menu page has handed its font over: the system's, the same size and colour
            plainText.setColor(color);
            plainText.setTextSize(8 * px);
            plainText.setTextScaleX(1f);
            for (int i = 0; i < s.length(); i++) c.drawText(s, i, i + 1, x + i * 8 * px, y + 7 * px, plainText);
            return;
        }
        glyph.setColorFilter(new PorterDuffColorFilter(color, PorterDuff.Mode.MULTIPLY));
        for (int i = 0; i < s.length(); i++) {
            int[] g = cell(s.charAt(i));
            if (g == null) continue;
            src.set(g[0] * 8, g[1] * 8, g[0] * 8 + 8, g[1] * 8 + 8);
            dst.set(x + i * 8 * px, y, x + (i + 1) * 8 * px, y + 8 * px);
            c.drawBitmap(a, src, dst, glyph);
        }
    }

    @Override protected void onDraw(Canvas c) {
        if (held) return;
        long now = SystemClock.uptimeMillis();
        String[] k;
        Bitmap pic;
        synchronized (cards) {
            if (card == null || now >= cardUntil) {
                card = cards.poll();
                if (cardImg != null) { cardImg.recycle(); cardImg = null; }
                if (card == null) return;
                cardUntil = now + CARD_MS;
                if (card[3] != null) {   // decoded once per card; a file that won't decode: no picture
                    try { cardImg = BitmapFactory.decodeFile(card[3]); } catch (Throwable e) { cardImg = null; }
                }
            }
            k = card;
            pic = cardImg;
        }
        postInvalidateDelayed(cardUntil - now + 20);   // gone (or the next one up) on time
        int[] r = game.gameRect(getWidth(), getHeight());
        if (r[3] <= 0) return;
        float px = r[3] / 240f;
        float pad = 5 * px, step = 11 * px;
        float is = pic != null ? 32 * px : 0, gap = pic != null ? 5 * px : 0;
        int n = letters(k[0].length(), getWidth() / px, pic != null);
        float w = Math.min(getWidth() - 8 * px, Math.max(236 * px, n * 8 * px + 2 * pad + is + gap));
        List<String> head = wrap(k[0], n, 2), title = wrap(k[1], n, 3), desc = wrap(k[2], n, 5);
        float th = (head.size() + title.size() + desc.size()) * step - 3 * px;
        float h = 2 * pad + Math.max(th, is);
        float left = r[0] + r[2] / 2f - w / 2f, top = r[1] + 6 * px;
        left = Math.max(4 * px, Math.min(left, getWidth() - 4 * px - w));
        fill.setColor(FILL);
        c.drawRect(left, top, left + w, top + h, fill);
        edge.setColor(EDGE);
        edge.setStrokeWidth(Math.max(1f, px));
        c.drawRect(left + px / 2, top + px / 2, left + w - px / 2, top + h - px / 2, edge);
        if (pic != null) {
            dst.set(left + pad, top + pad, left + pad + is, top + pad + is);
            c.drawBitmap(pic, null, dst, img);
        }
        float x = left + pad + is + gap, y = top + pad;
        for (String s : head) { text(c, s, x, y, px, HEAD); y += step; }
        for (String s : title) { text(c, s, x, y, px, TITLE); y += step; }
        for (String s : desc) { text(c, s, x, y, px, DESC); y += step; }
    }
}
