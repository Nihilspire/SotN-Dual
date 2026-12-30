package fake;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/**
 * A recording of the playthrough played into the running app (tests/playthrough/replay.py; the core's side is in tests/app/glue.c): the game does what it did there, the app what it does on
 * a device. "show" {do: "film"} with
 *   load: file, whence: 1 it begins with the next state that is loaded, 0 with the disc; stops: [frames], rising; small: file for every frame's two small pictures
 *   at: where it is: {at, size, held}; held: the frame it stands still at, or -1
 *   go: on from a stop
 * At a stop the picture of just that frame is kept and the GL thread waits: the game stands still, the app's pages catch up, and both screens can be photographed as one moment.
 */
final class Film {
    private Film() {}
    static native int load(String path, int whence);
    static native int at();
    static native int small(int w, int h, ByteBuffer to);
    static volatile int held = -1;
    private static volatile int size = -1;
    private static int[] stops = {};
    private static int next, was = -1;
    private static FileOutputStream eye;
    private static ByteBuffer core, all, row;
    private static final Object lock = new Object();

    /** after each frame the app has drawn: whether the recording stands still at this one */
    static boolean frame(int w, int h) throws Exception {
        if (size < 0) return false;
        int f = at();
        if (f < 1 || f == was) return false;
        was = f;
        if (eye != null) {
            // frame, the core's picture's size, brightness of 30 x 16 fields: the core's picture, then the screen
            int W = w >> 6, H = h >> 6;
            if (core == null) { core = ByteBuffer.allocateDirect(4096); all = ByteBuffer.allocateDirect(4096); row = ByteBuffer.allocate(8 + 2 * W * H).order(ByteOrder.LITTLE_ENDIAN); }
            int d = small(W, H, core), e = Gl.small(w, h, all);
            if (e != 0) Phone.fault("GL error " + Integer.toHexString(e), null);
            row.clear(); row.putInt(f).putInt(d);
            core.clear().limit(W * H); all.clear().limit(W * H); row.put(core).put(all);
            eye.write(row.array(), 0, row.position());
        }
        while (next < stops.length && stops[next] < f) next++;
        boolean stop = next < stops.length && stops[next] == f || f >= size;
        if (stop) { next++; if (f >= size && eye != null) { eye.close(); eye = null; } }
        return stop;
    }
    static void hold() throws InterruptedException {
        synchronized (lock) {
            held = was;
            long end = System.nanoTime() + 300_000_000_000L;
            while (held >= 0 && System.nanoTime() < end) lock.wait(1000);
            held = -1;
        }
    }
    static Object command(JSONObject c) throws Exception {
        if (c.has("load")) {
            JSONArray a = c.optJSONArray("stops");
            stops = new int[a == null ? 0 : a.length()];
            for (int i = 0; i < stops.length; i++) stops[i] = a.getInt(i);
            next = 0; was = -1;
            if (eye != null) eye.close();
            eye = c.has("small") ? new FileOutputStream(c.getString("small")) : null;
            size = load(c.getString("load"), c.optInt("whence", 1));
            if (size < 0) throw new IOException("no recording " + c.getString("load"));
            return size;
        }
        if (c.has("go")) { synchronized (lock) { held = -1; lock.notifyAll(); } return true; }
        return new JSONObject().put("at", size < 0 ? -1 : at()).put("size", size).put("held", held);
    }
}
