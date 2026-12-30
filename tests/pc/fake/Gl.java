package fake;

import java.nio.ByteBuffer;

/** The drawing surface behind the app's GL view when it draws on a real driver (tests/pc/make_gl.py writes the C half). All of it on the GL thread. */
final class Gl {
    private Gl() {}
    static final boolean TAPE = "tape".equals(System.getProperty("rig.gl"));
    static { if (!TAPE) System.load(System.getProperty("rig.gllib")); }
    static native int open();
    static native int size(int w, int h);
    static native void close();
    /** the picture as it stands, RGBA from the top row down; the GL error, or 0 */
    static native int read(int w, int h, ByteBuffer to);
    /** the same, 64 times smaller each way: (w / 64) x (h / 64) fields of brightness, 0-255, from the top row down; the GL error, or 0 */
    static native int small(int w, int h, ByteBuffer to);
}
