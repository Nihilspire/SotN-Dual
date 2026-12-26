package com.jack.sotndual;

import java.nio.charset.Charset;

/**
 * A relic's name and what it does, from the running game's own table (g_RelicDefs through g_api, sotn-decomp config_us.h:
 * 16 bytes a relic, the name's and the description's address first). Nothing of it is in the app. Plain Java: the PC test
 * can run clean() over a RAM dump.
 */
final class RelicText {
    static final int RELICS = 30;
    private static final int API_RELICDEFS = 0x8003C850, MAX = 64;
    private RelicText() {}

    /** {name, what it does}, or null if the table isn't there. On the game's thread, between frames. */
    static String[] read(int id) {
        if (id < 0 || id >= RELICS) return null;
        byte[] t = Native.readRam(API_RELICDEFS, 4);
        byte[] d = t == null ? null : Native.readRam(u32(t, 0) + id * 16, 8);
        if (d == null) return null;
        byte[] n = Native.readRam(u32(d, 0), MAX), s = Native.readRam(u32(d, 4), MAX);
        if (n == null || s == null) return null;
        String name = clean(n), desc = clean(s);
        return name.isEmpty() || desc.isEmpty() ? null : new String[] { name, desc };
    }

    static int u32(byte[] b, int o) { return b[o] & 0xFF | (b[o + 1] & 0xFF) << 8 | (b[o + 2] & 0xFF) << 16 | (b[o + 3] & 0xFF) << 24; }

    /** Up to the first 0, as plain letters: the game writes digits, signs and quotes in Shift JIS's full-width ones, and a
     *  quote as two half-width marks. */
    static String clean(byte[] b) {
        int n = 0;
        while (n < b.length && b[n] != 0) n++;
        String s = new String(b, 0, n, Charset.forName("Shift_JIS"));
        StringBuilder o = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c >= 0xFF01 && c <= 0xFF5E) c -= 0xFEE0;
            else if (c == 0x2018 || c == 0x2019) c = '\'';
            else if (c == 0x201C || c == 0x201D) c = '"';
            else if (c == 0x2212 || c == 0xFF0D || c == 0x2010) c = '-';
            else if (c == 0x3000) c = ' ';
            if (c < 0x20 || c > 0x7E) continue;
            if (c == '"' && o.length() > 0 && o.charAt(o.length() - 1) == '"') continue;
            o.append(c);
        }
        return o.toString().trim();
    }
}
