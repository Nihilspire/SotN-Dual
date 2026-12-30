package fake;

import java.nio.Buffer;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.nio.charset.StandardCharsets;

/**
 * The app's GL calls written down, for the window to play back in WebGL (tests/pc/front.html): one message a frame. A call is its number (make_gl.py), then its
 * arguments, 4 bytes each; words and data have their length before them and are filled up to 4 bytes. Only the GL thread writes.
 */
public final class Tape {
    private Tape() {}
    private static ByteBuffer b = ByteBuffer.allocate(1 << 20).order(ByteOrder.LITTLE_ENDIAN);
    private static int ids;
    /** the frame being written makes something that later ones need, so it must not be left out */
    static boolean must;

    private static void room(int n) { if (b.remaining() < n) { ByteBuffer c = ByteBuffer.allocate(Math.max(b.capacity() * 2, b.position() + n + 1024)).order(ByteOrder.LITTLE_ENDIAN); b.flip(); c.put(b); b = c; } }
    public static void op(int k) { room(64); b.putInt(k); }
    public static void i(int v) { room(4); b.putInt(v); }
    public static void f(float v) { room(4); b.putFloat(v); }
    /** a number of its own for whatever the app was given: a shader, a texture, the place of a uniform */
    public static int id() { must = true; return ++ids; }
    public static void made(int n, int[] a, int o) { must = true; for (int k = 0; k < n; k++) i(a[o + k] = ++ids); }
    public static void list(int n, int[] a, int o) { must = true; for (int k = 0; k < n; k++) i(a[o + k]); }
    public static void words(String s) { must = true; bytes(ByteBuffer.wrap(s.getBytes(StandardCharsets.UTF_8))); }
    /** how many bytes a texture's picture takes */
    public static int size(int w, int h, int format, int type) { return w * h * (type == 0x1401 ? format == 0x1908 ? 4 : format == 0x1907 ? 3 : format == 0x190A ? 2 : 1 : 2); }
    /** what a buffer holds from its position on, n bytes of it (-1: all) */
    public static void data(Buffer x, int n) {
        if (x == null) { i(-1); return; }
        ByteBuffer c;
        if (x instanceof FloatBuffer q) { c = ByteBuffer.allocate(q.remaining() * 4).order(ByteOrder.LITTLE_ENDIAN); c.asFloatBuffer().put(q.duplicate()); }
        else { c = ((ByteBuffer) x).duplicate(); if (n >= 0 && n < c.remaining()) c.limit(c.position() + n); }
        bytes(c);
    }
    private static void bytes(ByteBuffer c) { int n = c.remaining(); room(n + 8); b.putInt(n); b.put(c); while ((b.position() & 3) != 0) b.put((byte) 0); }

    /** the frame as a message: a head of 4 bytes, the view it's drawn in, then the calls. The next one starts empty */
    static byte[] cut(int kind, int view, int w, int h) {
        byte[] r = new byte[12 + b.position()];
        ByteBuffer o = ByteBuffer.wrap(r).order(ByteOrder.LITTLE_ENDIAN);
        o.put((byte) kind).put((byte) view).putShort((short) 0).putInt(w).putInt(h);
        b.flip(); o.put(b); b.clear();
        return r;
    }
    static void wipe() { b.clear(); }
}
