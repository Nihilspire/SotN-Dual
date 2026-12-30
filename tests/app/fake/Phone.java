package fake;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.app.Presentation;
import android.content.*;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.res.AssetManager;
import android.content.res.Resources;
import android.graphics.*;
import android.hardware.display.DisplayManager;
import android.hardware.input.InputManager;
import android.net.Uri;
import android.opengl.GLSurfaceView;
import android.os.Bundle;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.util.DisplayMetrics;
import android.view.*;
import android.webkit.*;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.util.*;
import java.util.concurrent.Callable;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.FutureTask;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;

/**
 * An Android phone small enough to run one of these apps on the PC (tests/app, 0.14): the main thread and its messages, views with a layout pass,
 * key focus and touch, windows, displays coming and going, controllers, WebViews (their pages run in Chromium, see Server), the GL thread, sound
 * that plays out in real time, dialogs, toasts, preferences and files. Each rule is what Android does as far as the app can tell; what isn't
 * done here is listed by Fake.plain. Things that would hurt on a device (a view touched off the main thread, an uncaught error, a key that went
 * past the app to Android) are written down in `faults` and `past`.
 */
public final class Phone {
    private Phone() {}
    interface Has { Map<String, Object> bag(); }
    static class Base implements Has { final Map<String, Object> bag = new Fake.Bag(); public Map<String, Object> bag() { return bag; } }
    @SuppressWarnings("unchecked") static <T> T of(Object o) { return (T) ((Thing) o).$get(); }
    private static void on(String names, Fake.H h) { Fake.on(names, h); }

    // ---- what the test set up, and what it can read
    static JSONObject cfg;
    static File home, assets;
    static String pkg;
    static Activity act;
    static Win mainWin;
    static volatile boolean storage;
    static final List<String> faults = Collections.synchronizedList(new ArrayList<>()), past = Collections.synchronizedList(new ArrayList<>()),
            toasts = Collections.synchronizedList(new ArrayList<>()), slow = Collections.synchronizedList(new ArrayList<>()), log = Collections.synchronizedList(new ArrayList<>());
    static void fault(String where, Throwable t) {
        StringWriter w = new StringWriter();
        if (t != null) t.printStackTrace(new PrintWriter(w));
        String s = where + ": " + w;
        faults.add(s.length() > 3000 ? s.substring(0, 3000) : s);
        System.err.println("FAULT " + s);
    }

    // ---- time and the main thread
    static long up() { return System.nanoTime() / 1000000 + 100000; }
    record Msg(long at, long seq, Object owner, Runnable r) {}
    private static final PriorityQueue<Msg> Q = new PriorityQueue<>((x, y) -> x.at != y.at ? Long.compare(x.at, y.at) : Long.compare(x.seq, y.seq));
    private static long seq;
    static Thread main;
    static final Looper LOOPER = new Looper();
    static void post(Object owner, Runnable r, long delay) { synchronized (Q) { Q.add(new Msg(up() + Math.max(0, delay), seq++, owner, r)); Q.notifyAll(); } }
    static void drop(Object owner, Runnable r) { synchronized (Q) { Q.removeIf(m -> m.owner == owner && (r == null || m.r == r)); } }
    static int waiting() { synchronized (Q) { return Q.size(); } }
    static void loop() {
        while (true) {
            Msg m;
            synchronized (Q) {
                try { while ((m = Q.peek()) == null || m.at > up()) Q.wait(m == null ? 1000 : Math.max(1, m.at - up())); } catch (InterruptedException e) { return; }
                Q.poll();
            }
            long t = System.nanoTime();
            try { m.r.run(); } catch (Throwable x) { Thread.getDefaultUncaughtExceptionHandler().uncaughtException(main, x); }
            long ms = (System.nanoTime() - t) / 1000000;
            if (ms >= 300) slow.add(ms + " ms " + (m.r instanceof FutureTask ? "test command" : m.r.getClass().getName()));
        }
    }
    static <T> T onMain(Callable<T> c, long ms) throws Exception {
        if (Thread.currentThread() == main) return c.call();
        FutureTask<T> f = new FutureTask<>(c);
        post(Phone.class, f, 0);
        try { return f.get(ms, TimeUnit.MILLISECONDS); }
        catch (java.util.concurrent.TimeoutException e) { throw new IOException("the main thread has been busy for " + ms + " ms\n" + stacks()); }
        catch (java.util.concurrent.ExecutionException e) { throw e.getCause() instanceof Exception x ? x : new RuntimeException(e.getCause()); }
    }
    static String stacks() {
        StringBuilder b = new StringBuilder();
        for (Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
            if (e.getKey().isDaemon() && !e.getKey().getName().startsWith("Java")) continue;
            b.append(e.getKey().getName()).append(' ').append(e.getKey().getState()).append('\n');
            for (int i = 0; i < Math.min(14, e.getValue().length); i++) b.append("   ").append(e.getValue()[i]).append('\n');
        }
        return b.toString();
    }
    private static void uiOnly(String what) { if (Thread.currentThread() != main) fault("off the main thread: " + what, new Exception()); }

    // ---- what draws the screens, when something does (cfg "show": a class of its own, tests/pc's Screen). By itself the phone shows nothing
    static class Show {
        /** the GL thread's surface: made before the app hears of it, again at each new size; told of each frame; gone with the thread */
        void open(GL g) throws Exception {}
        void size(GL g, int w, int h) throws Exception {}
        void frame(GL g, int w, int h) throws Exception {}
        void close(GL g) {}
        /** a view draws itself on this, and what came of it */
        Canvas canvas(View v) { return CANVAS; }
        void drawn(View v, Canvas c) {}
        /** how big a view's text is, {w, h}, or null for a guess */
        int[] text(V s, int most) { return null; }
        /** a place, a size, a page or a box may have changed */
        void moved() {}
        void sound(int rate, short[] b, int at, int n) {}
        void toast(String s, boolean longer) {}
        /** the app has opened Android's file picker: {action, code, ...}. Whoever answers does it by answered() */
        void asked(JSONObject q) {}
        /** a request to Server that isn't its own; true when it was answered. A command it doesn't know, on the main thread or not */
        boolean http(com.sun.net.httpserver.HttpExchange x) throws IOException { return false; }
        Object command(String what, JSONObject c) throws Exception { throw new IOException("no command " + what); }
    }
    static Show show = new Show();

    // ---- displays and windows
    static final class D { int id, w, h, rotation; float density, hz; String name; Display d; }
    static final List<D> displays = Collections.synchronizedList(new ArrayList<>());
    private static final List<DisplayManager.DisplayListener> displayWatch = new ArrayList<>();
    static D display(JSONObject o) {
        D d = new D();
        d.id = o.optInt("id", 0); d.w = o.optInt("w", 1920); d.h = o.optInt("h", 1080); d.density = (float) o.optDouble("density", 2); d.hz = (float) o.optDouble("hz", 60);
        d.name = o.optString("name", "Display " + d.id); d.d = new Display(); ((Thing) d.d).$set(d);
        return d;
    }
    static void addDisplay(JSONObject o) { D d = display(o); displays.add(d); for (DisplayManager.DisplayListener l : displayWatch) l.onDisplayAdded(d.id); }
    static void removeDisplay(int id) {
        displays.removeIf(d -> d.id == id);
        for (Win w : wins.toArray(new Win[0])) if (w.d.id == id && w.owner instanceof Dialog g) dismiss(g);     // Android closes a window whose display has gone
        for (DisplayManager.DisplayListener l : displayWatch) l.onDisplayRemoved(id);
    }
    static final class Win extends Base { Object owner; D d; Window window; FrameLayout decor; View focus; int flags; boolean shown; int w, h; }
    static final List<Win> wins = new ArrayList<>();
    static Win window(Object owner, D d, Context c) {
        Win w = new Win();
        w.owner = owner; w.d = d; w.w = d.w; w.h = d.h;
        w.decor = new FrameLayout(c);
        V.of(w.decor).win = w;
        w.window = new Window(c);
        ((Thing) w.window).$set(w);
        return w;
    }
    private static void content(Win w, View x) {
        uiOnly("setContentView");
        for (View k : V.of(w.decor).kids.toArray(new View[0])) w.decor.removeView(k);
        w.decor.addView(x, new FrameLayout.LayoutParams(-1, -1));
    }

    // ---- views: a tree, one layout pass a frame, who has the key focus
    static final class V extends Base {
        final View v; Context ctx; View parent; final ArrayList<View> kids = new ArrayList<>(); ViewGroup.LayoutParams lp;
        int l, t, r, b, vis; boolean laid, canFocus, canFocusTouch; Win win;
        CharSequence text = ""; float size = 14; final int[] pad = new int[4]; final ArrayList<View.OnLayoutChangeListener> onLaid = new ArrayList<>(); View.OnClickListener click;
        View target;                                            // the child a touch went to
        V(View v, Context c) { this.v = v; ctx = c; }
        static V of(View x) { return Phone.of(x); }
        int w() { return r - l; }
        int h() { return b - t; }
    }
    static Win winOf(View x) { V s = V.of(x); while (s.parent != null) s = V.of(s.parent); return s.win; }
    static boolean attached(View x) { Win w = winOf(x); return w != null && w.shown; }
    static boolean seen(View x) { for (V s = V.of(x); ; s = V.of(s.parent)) { if (s.vis != View.VISIBLE) return false; if (s.parent == null) return s.win != null && s.win.shown; } }
    private static boolean asked;
    static void askLayout() { if (asked) return; asked = true; post(Phone.class, Phone::layoutAll, 8); }
    static void layoutAll() {
        asked = false;
        for (Win w : wins.toArray(new Win[0])) if (w.shown) put(w.decor, 0, 0, w.w, w.h);
        for (GL g : new ArrayList<>(GL.all)) g.look();
        show.moved();
    }
    private static void put(View x, int l, int t, int r, int b) {
        V s = V.of(x);
        int ol = s.l, ot = s.t, or = s.r, ob = s.b;
        s.l = l; s.t = t; s.r = r; s.b = b; s.laid = true;
        if (r - l != or - ol || b - t != ob - ot) x.onSizeChanged(r - l, b - t, or - ol, ob - ot);
        for (View k : s.kids.toArray(new View[0])) {
            V c = V.of(k);
            if (c.vis == View.GONE) continue;
            int[] m = { 0, 0, 0, 0 };
            int g = -1;
            if (c.lp instanceof ViewGroup.MarginLayoutParams p) { m[0] = p.leftMargin; m[1] = p.topMargin; m[2] = p.rightMargin; m[3] = p.bottomMargin; }
            if (c.lp instanceof FrameLayout.LayoutParams p) g = p.gravity;
            if (g <= 0) g = Gravity.TOP | Gravity.LEFT;
            int pw = r - l - m[0] - m[2], ph = b - t - m[1] - m[3];
            int w = c.lp.width == -1 ? pw : c.lp.width == -2 ? wrap(c, true, pw) : c.lp.width, h = c.lp.height == -1 ? ph : c.lp.height == -2 ? wrap(c, false, ph) : c.lp.height;
            int hg = g & 7, vg = g & 112;
            int x0 = m[0] + (hg == 1 ? (pw - w) / 2 : hg == 5 ? pw - w : 0), y0 = m[1] + (vg == 16 ? (ph - h) / 2 : vg == 80 ? ph - h : 0);
            put(k, x0, y0, x0 + w, y0 + h);
        }
        for (View.OnLayoutChangeListener z : s.onLaid.toArray(new View.OnLayoutChangeListener[0])) z.onLayoutChange(x, l, t, r, b, ol, ot, or, ob);
    }
    private static int wrap(V c, boolean wide, int most) {
        int[] m = show.text(c, most);
        if (m != null) return Math.min(most, wide ? m[0] + c.pad[0] + c.pad[2] : m[1] + c.pad[1] + c.pad[3]);
        float px = density(c.ctx) * c.size;
        return Math.min(most, wide ? Math.round(c.text.length() * px * .62f) + c.pad[0] + c.pad[2] : c.v instanceof TextView ? Math.round(px * 1.35f) + c.pad[1] + c.pad[3] : 0);
    }
    static float density(Context c) { Object d = c == null || c == act ? null : Fake.bag(c).get("display"); return d instanceof D x ? x.density : displays.get(0).density; }

    static volatile boolean touchMode = true;
    static boolean focus(View x) {
        V s = V.of(x);
        for (V p = s; p != null; p = p.parent == null ? null : V.of(p.parent)) if (p.vis != View.VISIBLE) return false;
        if (s.canFocus && (!touchMode || s.canFocusTouch) && (!s.laid || s.w() > 0 && s.h() > 0)) {
            Win w = winOf(x);
            if (w == null) return false;
            w.focus = x;
            return true;
        }
        for (View k : s.kids) if (focus(k)) return true;
        return false;
    }
    /** the view with the focus went away or can't have it any more: Android looks for another */
    private static void unfocus(Win w) { w.focus = null; focus(w.decor); }
    private static void checkFocus(Win w) {
        if (w == null || w.focus == null) return;
        V f = V.of(w.focus);
        if (winOf(w.focus) != w || !f.canFocus) { unfocus(w); return; }
        for (V p = f; p != null; p = p.parent == null ? null : V.of(p.parent)) if (p.vis != View.VISIBLE) { unfocus(w); return; }
    }

    // ---- keys, sticks and touch as they come from Android
    static final class K { int code, action, repeat, flags, source, dev; long at; }
    static final class M { int action, index, source; long at; InputDevice dev; int[] ids = {}; float[] x = {}, y = {}; Map<Integer, Float> axes = new HashMap<>(); }
    static KeyEvent keyEvent(int code, int action, int repeat, int flags) {
        KeyEvent e = new KeyEvent(action, code);
        K k = new K(); k.code = code; k.action = action; k.repeat = repeat; k.flags = flags; k.at = up(); k.source = InputDevice.SOURCE_GAMEPAD; k.dev = 7;
        ((Thing) e).$set(k);
        return e;
    }
    static final Map<Integer, String> KEYS = new HashMap<>(), AXES = new HashMap<>();
    static final Map<String, Integer> CODES = new HashMap<>(), AXIS = new HashMap<>();
    /** what Generic.kcm makes of a pad's button nothing took */
    private static int fallback(int code) {
        return switch (code) {
            case KeyEvent.KEYCODE_BUTTON_A, KeyEvent.KEYCODE_BUTTON_X, KeyEvent.KEYCODE_BUTTON_THUMBL, KeyEvent.KEYCODE_BUTTON_THUMBR, KeyEvent.KEYCODE_BUTTON_START -> KeyEvent.KEYCODE_DPAD_CENTER;
            case KeyEvent.KEYCODE_BUTTON_B, KeyEvent.KEYCODE_BUTTON_Y, KeyEvent.KEYCODE_BUTTON_C, KeyEvent.KEYCODE_BUTTON_Z -> KeyEvent.KEYCODE_BACK;
            case KeyEvent.KEYCODE_BUTTON_SELECT, KeyEvent.KEYCODE_BUTTON_MODE -> KeyEvent.KEYCODE_MENU;
            default -> 0;
        };
    }
    static final int FALLBACK = 0x400;
    static boolean key(int code, int action, int repeat, int flags) {
        if (dialog != null) { past.add("to the box: " + KEYS.get(code)); return true; }
        if (code >= KeyEvent.KEYCODE_DPAD_UP && code <= KeyEvent.KEYCODE_DPAD_CENTER && touchMode && action == KeyEvent.ACTION_DOWN) {
            touchMode = false;                                  // ViewRootImpl.leaveTouchMode: with nothing focused, the press only finds something to focus
            if (mainWin.focus == null && focus(mainWin.decor)) { past.add("press lost looking for a focus: " + KEYS.get(code)); return true; }
        }
        boolean did = act.dispatchKeyEvent(keyEvent(code, action, repeat, flags));
        if (!did && (flags & FALLBACK) == 0) {
            int f = fallback(code);
            if (f != 0) { past.add(KEYS.get(code) + " became " + KEYS.get(f)); did = key(f, action, repeat, flags | FALLBACK); }
        }
        return did;
    }
    private static final int[] dir = new int[2];
    static boolean motion(JSONObject axes) throws Exception {
        MotionEvent e = new MotionEvent();
        M m = new M(); m.action = MotionEvent.ACTION_MOVE; m.source = InputDevice.SOURCE_JOYSTICK; m.at = up(); m.dev = pads.isEmpty() ? null : pads.get(0).d;
        for (Iterator<String> i = axes.keys(); i.hasNext();) { String k = i.next(); m.axes.put(AXIS.get(k), (float) axes.optDouble(k, 0)); }
        ((Thing) e).$set(m);
        if (dialog != null) return true;
        if (act.dispatchGenericMotionEvent(e)) return true;
        // nothing took it: Android makes d-pad keys of the hat and the left stick (SyntheticJoystickHandler)
        float x = m.axes.getOrDefault(MotionEvent.AXIS_HAT_X, 0f), y = m.axes.getOrDefault(MotionEvent.AXIS_HAT_Y, 0f);
        if (x == 0) x = m.axes.getOrDefault(MotionEvent.AXIS_X, 0f);
        if (y == 0) y = m.axes.getOrDefault(MotionEvent.AXIS_Y, 0f);
        int[] now = { x >= .5f ? 1 : x <= -.5f ? -1 : 0, y >= .5f ? 1 : y <= -.5f ? -1 : 0 };
        int[][] c = { { KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT }, { KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN } };
        for (int i = 0; i < 2; i++) if (now[i] != dir[i]) {
            int was = dir[i];
            dir[i] = now[i];
            if (was != 0) key(c[i][was > 0 ? 1 : 0], KeyEvent.ACTION_UP, 0, FALLBACK);
            if (now[i] != 0) key(c[i][now[i] > 0 ? 1 : 0], KeyEvent.ACTION_DOWN, 0, FALLBACK);
        }
        return false;
    }
    /** what the last touch did: the WebView it reached, with the page's own coordinates */
    static JSONObject webTouch;
    static boolean touch(Win w, int action, int index, int[] ids, float[] x, float[] y) {
        touchMode = true;
        MotionEvent e = new MotionEvent();
        M m = new M(); m.action = action; m.index = index; m.ids = ids; m.x = x; m.y = y; m.source = InputDevice.SOURCE_TOUCHSCREEN; m.at = up();
        ((Thing) e).$set(m);
        return w.decor.dispatchTouchEvent(e);
    }
    private static MotionEvent moved(MotionEvent e, float dx, float dy) {
        M o = of(e), m = new M();
        m.action = o.action; m.index = o.index; m.ids = o.ids; m.source = o.source; m.at = o.at; m.x = o.x.clone(); m.y = o.y.clone();
        for (int i = 0; i < m.x.length; i++) { m.x[i] -= dx; m.y[i] -= dy; }
        MotionEvent r = new MotionEvent();
        ((Thing) r).$set(m);
        return r;
    }
    private static boolean dispatchTouch(View x, MotionEvent e) {
        V s = V.of(x);
        M m = of(e);
        if (m.action == MotionEvent.ACTION_DOWN) {
            s.target = null;
            for (int i = s.kids.size() - 1; i >= 0; i--) {
                View k = s.kids.get(i);
                V c = V.of(k);
                if (c.vis != View.VISIBLE || m.x[0] < c.l || m.x[0] >= c.r || m.y[0] < c.t || m.y[0] >= c.b) continue;
                if (k.dispatchTouchEvent(moved(e, c.l, c.t))) { s.target = k; return true; }
            }
            return x.onTouchEvent(e);
        }
        if (s.target != null) { V c = V.of(s.target); return s.target.dispatchTouchEvent(moved(e, c.l, c.t)); }
        return x.onTouchEvent(e);
    }

    // ---- controllers
    static final class P { int id, sources; String name; InputDevice d; final Map<Integer, float[]> range = new TreeMap<>(); }
    static final List<P> pads = Collections.synchronizedList(new ArrayList<>());
    private static final List<InputManager.InputDeviceListener> padWatch = new ArrayList<>();
    static P pad(JSONObject o) {
        P p = new P();
        p.id = o.optInt("id", 7); p.name = o.optString("name", "Test Pad"); p.sources = InputDevice.SOURCE_GAMEPAD | InputDevice.SOURCE_JOYSTICK | InputDevice.SOURCE_DPAD | InputDevice.SOURCE_KEYBOARD;
        JSONObject r = o.optJSONObject("axes");
        if (r == null) for (String a : new String[] { "X", "Y", "Z", "RZ", "HAT_X", "HAT_Y" }) p.range.put(AXIS.get(a), new float[] { -1, 1 });
        else for (Iterator<String> i = r.keys(); i.hasNext();) { String k = i.next(); JSONArray v = r.optJSONArray(k); p.range.put(AXIS.get(k), new float[] { (float) v.optDouble(0, -1), (float) v.optDouble(1, 1) }); }
        p.d = new InputDevice();
        ((Thing) p.d).$set(p);
        return p;
    }
    static void addPad(JSONObject o) { P p = pad(o); pads.add(p); for (InputManager.InputDeviceListener l : padWatch) l.onInputDeviceAdded(p.id); }
    static void removePad(int id) { pads.removeIf(p -> p.id == id); for (InputManager.InputDeviceListener l : padWatch) l.onInputDeviceRemoved(id); }

    // ---- WebViews
    static final class W { int id, gen; WebView v; String url = ""; WebChromeClient chrome; boolean dead; final Map<String, Object> js = new LinkedHashMap<>(); final LinkedBlockingDeque<String> say = new LinkedBlockingDeque<>(); double doc; }
    static final List<W> webs = Collections.synchronizedList(new ArrayList<>());
    static W web(View x) { return (W) V.of(x).bag().get("$web"); }

    // ---- the GL thread: one a view, while it's in a window with a size and not paused
    static final class GL {
        static final List<GL> all = Collections.synchronizedList(new ArrayList<>());
        final GLSurfaceView view; GLSurfaceView.Renderer r; private Thread t; boolean paused; private volatile boolean quit; volatile long frames;
        final ConcurrentLinkedQueue<Runnable> events = new ConcurrentLinkedQueue<>();
        static final double PACE = cfg.optDouble("pace", 0);                                  // frames a second whatever the display says, for a recording that needn't take its time
        GL(GLSurfaceView v) { view = v; all.add(this); }
        /** on the main thread, like GLSurfaceView's own onPause and surfaceDestroyed: stopping waits for the frame being drawn */
        void look() {
            V s = V.of(view);
            boolean want = r != null && !paused && attached(view) && s.w() > 0 && s.h() > 0;
            if (want && t == null) { quit = false; t = new Thread(this::run, "GLThread"); t.start(); }
            else if (!want && t != null) {
                quit = true;
                long a = System.nanoTime();
                try { t.join(20000); } catch (InterruptedException ignored) {}
                if (t.isAlive()) fault("the GL thread didn't stop in 20 s", null);
                long ms = (System.nanoTime() - a) / 1000000;
                if (ms > 200) slow.add(ms + " ms waiting for the GL thread to stop");
                t = null;
            }
        }
        private void run() {
            try {
                int cw = -1, ch = -1, sw = V.of(view).w(), sh = V.of(view).h();
                show.open(this);
                show.size(this, sw, sh);
                r.onSurfaceCreated(null, null);
                long next = System.nanoTime();
                while (!quit) {
                    V s = V.of(view);
                    int w = s.w(), h = s.h();
                    if (w != sw || h != sh) show.size(this, sw = w, sh = h);
                    if (w != cw || h != ch) r.onSurfaceChanged(null, cw = w, ch = h);
                    for (Runnable q; (q = events.poll()) != null; ) q.run();
                    r.onDrawFrame(null);
                    show.frame(this, w, h);
                    frames++;
                    Win win = winOf(view);
                    next += (long) (1e9 / (PACE > 0 ? PACE : win == null ? 60 : win.d.hz));
                    long d = next - System.nanoTime();
                    if (d > 0) LockSupport.parkNanos(d); else if (d < -100000000) next = System.nanoTime();
                }
            } catch (Throwable x) { Thread.getDefaultUncaughtExceptionHandler().uncaughtException(Thread.currentThread(), x); }
            show.close(this);
        }
    }
    static GL gl(View v) { return (GL) V.of(v).bag().get("$gl"); }
    /** the newest 16-bit picture handed to GL */
    static volatile int picW, picH;
    static volatile long pics;
    private static byte[] pic = new byte[0];
    static void picture(int w, int h, ByteBuffer b) {
        ByteBuffer c = b.duplicate();
        synchronized (Phone.class) { if (pic.length != w * h * 2) pic = new byte[w * h * 2]; c.get(pic); picW = w; picH = h; pics++; }
    }
    static BufferedImage picture() {
        synchronized (Phone.class) {
            if (picW == 0) return null;
            BufferedImage im = new BufferedImage(picW, picH, BufferedImage.TYPE_INT_RGB);
            for (int i = 0; i < picW * picH; i++) { int p = pic[i * 2] & 255 | (pic[i * 2 + 1] & 255) << 8; im.setRGB(i % picW, i / picW, rgb(p)); }
            return im;
        }
    }
    private static int rgb(int p) { int r = p >> 11 & 31, g = p >> 5 & 63, b = p & 31; return (r << 3 | r >> 2) << 16 | (g << 2 | g >> 4) << 8 | (b << 3 | b >> 2); }

    // ---- sound that plays out in real time
    /** what a MediaPlayer is: every call on a released one throws, as Android's does */
    static final class Mp {
        static final List<Mp> all = Collections.synchronizedList(new ArrayList<>());
        android.media.MediaPlayer self; android.media.MediaPlayer.OnCompletionListener end;
        String file = ""; boolean ready, playing, released; float vol = 1; long ms, at, since; int starts, turn;
        void on(String what) { if (released) throw new IllegalStateException(what + " on a released player"); if (Thread.currentThread() != main) fault("off the main thread: MediaPlayer." + what, new Exception()); }
        synchronized long pos() { return playing ? Math.min(ms, at + up() - since) : at; }
        synchronized void go() { if (playing) return; if (at >= ms) at = 0; playing = true; since = up(); starts++; final int t = ++turn; post(this, () -> done(t), ms - at); }
        synchronized void halt() { at = pos(); playing = false; turn++; }
        void done(int t) { synchronized (this) { if (t != turn || !playing) return; at = ms; playing = false; } if (end != null) end.onCompletion(self); }
        synchronized void near(long left) { boolean p = playing; halt(); at = ms - left; if (p) { go(); starts--; } }
        JSONObject json() throws org.json.JSONException { return new JSONObject().put("file", file).put("playing", playing).put("released", released).put("vol", Math.round(vol * 100)).put("ms", ms).put("at", pos()).put("starts", starts); }
    }
    static final class Au {
        int rate, cap, state = 2; long written, played, under, last; double part;
        static final List<Au> all = Collections.synchronizedList(new ArrayList<>());
        synchronized long head() {
            long n = System.nanoTime();
            if (state == 3) { part += (n - last) * (double) rate / 1e9; long want = (long) part; part -= want; long got = Math.min(want, written - played); played += got; if (written > 0) under += want - got; }
            last = n;
            return played;
        }
    }

    // ---- boxes
    static final class Dg extends Base {
        Context ctx; Win win; boolean showing; CharSequence title = "", msg = ""; View view; DialogInterface.OnShowListener onShow; DialogInterface.OnDismissListener onGone;
        final Map<Integer, Button> buttons = new TreeMap<>(); final Map<Integer, CharSequence> words = new TreeMap<>(); final Map<Integer, DialogInterface.OnClickListener> does = new HashMap<>();
    }
    /** the box on the screen */
    static volatile Dialog dialog;
    private static void show(Dialog d) {
        uiOnly("Dialog.show");
        Dg s = of(d);
        if (s.showing) return;
        s.showing = true;
        d.onCreate(null);
        d.onStart();
        if (d instanceof Presentation) { s.win.shown = true; wins.add(s.win); askLayout(); }
        else {
            dialog = d;
            for (Integer w : s.words.keySet()) s.buttons.put(w, new Button(s.ctx));
            letGoOfFocus(false);
            show.moved();
        }
        if (s.onShow != null) post(d, () -> s.onShow.onShow(d), 0);
    }
    static void dismiss(Dialog d) {
        if (Thread.currentThread() != main) { post(d, () -> dismiss(d), 0); return; }
        Dg s = of(d);
        if (!s.showing) return;
        s.showing = false;
        d.onStop();
        if (d instanceof Presentation) { s.win.shown = false; wins.remove(s.win); for (GL g : new ArrayList<>(GL.all)) g.look(); }
        else { dialog = null; letGoOfFocus(true); show.moved(); }
        if (s.onGone != null) post(d, () -> s.onGone.onDismiss(d), 0);
    }
    private static void letGoOfFocus(boolean on) { post(Phone.class, () -> act.onWindowFocusChanged(on), 0); }
    static void press(Dialog d, int which) {
        Dg s = of(d);
        Button b = s.buttons.get(which);
        View.OnClickListener own = b == null ? null : V.of(b).click;
        if (own != null) { own.onClick(b); return; }
        DialogInterface.OnClickListener l = s.does.get(which);
        if (l != null) l.onClick(d, which);
        dismiss(d);
    }

    // ---- preferences, kept in a file beside the app's own
    static final class Prefs implements SharedPreferences {
        final File f; final TreeMap<String, Object> m = new TreeMap<>();
        Prefs(File f) throws Exception {
            this.f = f;
            if (!f.isFile()) return;
            JSONObject o = new JSONObject(Files.readString(f.toPath()));
            for (Iterator<String> i = o.keys(); i.hasNext();) { String k = i.next(); JSONArray v = o.getJSONArray(k); m.put(k, v.getString(0).equals("l") ? (Object) ((Number) v.get(1)).longValue() : v.get(1)); }
        }
        private synchronized Object get(String k, Object d) { Object v = m.get(k); return v == null ? d : v; }
        public String getString(String k, String d) { return (String) get(k, d); }
        public int getInt(String k, int d) { return (Integer) get(k, d); }
        public long getLong(String k, long d) { return (Long) get(k, d); }
        public float getFloat(String k, float d) { return (Float) get(k, d); }
        public boolean getBoolean(String k, boolean d) { return (Boolean) get(k, d); }
        public Set<String> getStringSet(String k, Set<String> d) { throw new UnsupportedOperationException(); }
        public synchronized boolean contains(String k) { return m.containsKey(k); }
        public synchronized Map<String, ?> getAll() { return new HashMap<>(m); }
        public void registerOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) {}
        public void unregisterOnSharedPreferenceChangeListener(OnSharedPreferenceChangeListener l) {}
        public Editor edit() {
            return new Editor() {
                final LinkedHashMap<String, Object> put = new LinkedHashMap<>(); boolean clear;
                private Editor set(String k, Object v) { put.put(k, v); return this; }
                public Editor putString(String k, String v) { return set(k, v); }
                public Editor putInt(String k, int v) { return set(k, v); }
                public Editor putLong(String k, long v) { return set(k, v); }
                public Editor putFloat(String k, float v) { return set(k, v); }
                public Editor putBoolean(String k, boolean v) { return set(k, v); }
                public Editor putStringSet(String k, Set<String> v) { throw new UnsupportedOperationException(); }
                public Editor remove(String k) { return set(k, null); }
                public Editor clear() { clear = true; return this; }
                public void apply() { commit(); }
                public boolean commit() {
                    synchronized (Prefs.this) {
                        if (clear) m.clear();
                        for (Map.Entry<String, Object> e : put.entrySet()) if (e.getValue() == null) m.remove(e.getKey()); else m.put(e.getKey(), e.getValue());
                        try {
                            JSONObject o = new JSONObject();
                            for (Map.Entry<String, Object> e : m.entrySet()) o.put(e.getKey(), new JSONArray().put(e.getValue() instanceof Long ? "l" : "v").put(e.getValue()));
                            f.getParentFile().mkdirs();
                            Files.writeString(f.toPath(), o.toString());
                        } catch (Exception x) { fault("preferences", x); }
                        return true;
                    }
                }
            };
        }
    }
    static final Map<String, Prefs> prefs = new HashMap<>();

    static JSONObject asked1;                               // the last startActivityForResult or permission question
    static int asks;                                        // how many of the first there were
    static File mk(String p) { File f = new File(home, p); f.mkdirs(); return f; }

    // ---- storage as a device has it (0.17): its own at storage/emulated/0 (sdcard leads there, and no app may list the folder above: app.py), a card or a
    // drive beside it under its ID (cfg "vols"; "noDirs": Android gives the app no folder of its own there). A drive that apps can't see (cfg "drives") is in
    // mnt/media_rw only, where Android's own file provider reads it.
    static File primary() { return mk("storage/emulated/0"); }
    static List<String> ids(String which) { List<String> l = new ArrayList<>(); JSONArray v = cfg.optJSONArray(which); for (int i = 0; v != null && i < v.length(); i++) l.add(v.optString(i)); return l; }
    /** StorageManager as the app asks it, by name (its volumes came with Android 7; cfg "noVolumes": an older one) */
    public static final class Volumes {
        public List<Object> getStorageVolumes() throws Exception {
            if (cfg.optBoolean("noVolumes")) throw new NoSuchMethodException("getStorageVolumes");
            List<Object> l = new ArrayList<>(); l.add(new Volume(null)); for (String v : ids("vols")) l.add(new Volume(v)); for (String v : ids("drives")) l.add(new Volume(v)); return l;
        }
    }
    public static final class Volume implements android.os.Parcelable {
        final String id; Volume(String id) { this.id = id; } public String getUuid() { return id; } public boolean isRemovable() { return id != null; }
        public String getState() { return id == null ? "mounted" : volState.getOrDefault(id, "mounted"); }
        public int describeContents() { return 0; }
        public void writeToParcel(android.os.Parcel p, int f) {}
    }
    /** what Android says of a card when it isn't "mounted" (0.6, the command "volstate"): "ejecting" while it's on its way out, "unmounted" for one that's out and still in the slot */
    static final Map<String, String> volState = new java.util.concurrent.ConcurrentHashMap<>();
    /** Android's messages to the apps that listen (the command "say"), here about a card: to every receiver whose filter has the action and the kind of address. How many heard it */
    static final Map<BroadcastReceiver, IntentFilter> ears = Collections.synchronizedMap(new LinkedHashMap<>());
    static int say(String action, String data, String uuid) {
        int n = 0;
        for (Map.Entry<BroadcastReceiver, IntentFilter> e : new ArrayList<>(ears.entrySet())) {
            Map<String, Object> f = Fake.bag(e.getValue());
            if (!((Collection<?>) f.getOrDefault("$actions", new ArrayList<>())).contains(action) || !data.startsWith(f.get("$scheme") + ":")) continue;
            Intent i = new Intent(action, uri(data));
            if (uuid != null) i.putExtra("android.os.storage.extra.STORAGE_VOLUME", new Volume(uuid));
            e.getKey().onReceive(act, i); n++;
        }
        return n;
    }

    // ---- Android's file provider: what a content address stands for. {file, name, size, link (where /proc says it is), data, noRow, pipe, kbps, breaks, holds (ms
    // before it opens, as a cloud's does)}: what the test said (cfg "docs", the command "docs"), else by the document ID, as the provider for storage has it
    static final Map<Integer, String> links = new java.util.concurrent.ConcurrentHashMap<>();
    static JSONObject doc(String u) throws Exception {
        JSONObject all = cfg.optJSONObject("docs"), d = all == null ? null : all.optJSONObject(u);
        String own = "content://com.android.externalstorage.documents/document/";
        if (d == null && u.startsWith("content://test/")) d = new JSONObject().put("file", new File(mk("picked"), dec(u.substring(15))).getPath());
        if (d == null && u.startsWith(own)) {
            String id = dec(u.substring(own.length())), v = id.substring(0, id.indexOf(':')), rel = id.substring(v.length() + 1);
            File f = v.equals("primary") ? new File(primary(), rel) : new File(home, "mnt/media_rw/" + v + "/" + rel);
            if (!f.exists()) f = new File(home, "storage/" + v + "/" + rel);
            d = new JSONObject().put("file", f.getPath());
        }
        if (d == null || !new File(d.getString("file")).isFile()) throw new FileNotFoundException("no such document: " + u);
        if (!d.has("name")) d.put("name", new File(d.getString("file")).getName());
        if (!d.has("size")) d.put("size", new File(d.getString("file")).length());
        return d;
    }
    static JSONObject held(JSONObject d) throws Exception { if (d.has("holds")) Thread.sleep(d.getInt("holds")); return d; }
    static String dec(String s) throws Exception { return java.net.URLDecoder.decode(s.replace("+", "%2B"), "UTF-8"); }
    static String enc(String s) throws Exception { return java.net.URLEncoder.encode(s, "UTF-8").replace("+", "%20").replace("%21", "!").replace("%27", "'").replace("%28", "(").replace("%29", ")").replace("%7E", "~"); }
    /** at so many KB a second, and broken off after so many bytes (a drive pulled out) */
    static InputStream slowly(InputStream in, int kbps, long breaks) {
        if (kbps <= 0 && breaks <= 0) return in;
        return new FilterInputStream(in) {
            long n;
            @Override public int read(byte[] b, int off, int len) throws IOException {
                if (breaks > 0 && n >= breaks) throw new IOException("read failed: EIO (I/O error)");
                int r = super.read(b, off, Math.min(len, 65536));
                if (r > 0) { n += r; if (kbps > 0) LockSupport.parkNanos(r * 1000000L / kbps * 1000 / 1024); }
                return r;
            }
        };
    }
    static android.database.Cursor cursor(String[] cols, Object[] row) {
        return (android.database.Cursor) java.lang.reflect.Proxy.newProxyInstance(Phone.class.getClassLoader(), new Class<?>[] { android.database.Cursor.class }, (p, m, a) -> switch (m.getName()) {
            case "moveToFirst" -> true;
            case "getColumnIndex" -> Arrays.asList(cols).indexOf(a[0]);
            case "isNull" -> row[(Integer) a[0]] == null;
            case "getString" -> row[(Integer) a[0]] == null ? null : row[(Integer) a[0]].toString();
            case "getLong" -> row[(Integer) a[0]] == null ? 0L : ((Number) row[(Integer) a[0]]).longValue();
            case "close" -> null;
            default -> throw new UnsupportedOperationException("Cursor." + m.getName());
        });
    }
    /** what the picker hands back: one address as the intent's data, several as its clip */
    static Intent answer(JSONObject c) throws Exception {
        if (!c.has("uri") && !c.has("uris")) return null;
        Intent i = new Intent();
        if (c.has("uri")) i.setData(uri(c.getString("uri")));
        JSONArray u = c.optJSONArray("uris");
        if (u != null) {
            List<ClipData.Item> l = new ArrayList<>();
            for (int k = 0; k < u.length(); k++) { ClipData.Item t = new ClipData.Item(""); Fake.bag(t).put("$uri", uri(u.getString(k))); l.add(t); }
            ClipData d = new ClipData("", new String[0], new ClipData.Item("")); Fake.bag(d).put("$items", l); Fake.bag(i).put("$clip", d);
        }
        return i;
    }
    static void answered(JSONObject c) {
        try { act.onActivityResult(c.getInt("code"), c.optBoolean("ok", true) ? Activity.RESULT_OK : Activity.RESULT_CANCELED, answer(c)); }
        catch (RuntimeException e) { throw e; } catch (Exception e) { throw new RuntimeException(e); }
    }

    // ================================================================ what each call does
    static void install() throws Exception {
        for (java.lang.reflect.Field f : KeyEvent.class.getFields()) if (f.getName().startsWith("KEYCODE_")) { KEYS.put(f.getInt(null), f.getName()); CODES.put(f.getName().substring(8), f.getInt(null)); }
        for (java.lang.reflect.Field f : MotionEvent.class.getFields()) if (f.getName().startsWith("AXIS_")) { AXES.put(f.getInt(null), f.getName()); AXIS.put(f.getName().substring(5), f.getInt(null)); }

        // ---- time, threads, log
        on("SystemClock.uptimeMillis SystemClock.elapsedRealtime", (o, a) -> up());
        on("SystemClock.sleep", (o, a) -> { Thread.sleep((Long) a[0]); return null; });
        on("Process.myPid", (o, a) -> (int) ProcessHandle.current().pid());
        on("Log.e Log.w Log.i Log.d Log.v", (o, a) -> {
            StringBuilder b = new StringBuilder();
            for (Object x : a) { if (x instanceof Throwable t) { StringWriter w = new StringWriter(); t.printStackTrace(new PrintWriter(w)); b.append(w); } else b.append(x).append(' '); }
            log.add(b.toString());
            if (cfg.optBoolean("log")) System.err.println("LOG " + b);
            return 0;
        });
        on("Looper.getMainLooper", (o, a) -> LOOPER);
        on("Looper.myLooper", (o, a) -> Thread.currentThread() == main ? LOOPER : null);
        on("Looper.getThread", (o, a) -> main);
        on("Handler.post", (o, a) -> { post(o, (Runnable) a[0], 0); return true; });
        on("Handler.postDelayed", (o, a) -> { post(o, (Runnable) a[0], (Long) a[1]); return true; });
        on("Handler.removeCallbacks", (o, a) -> { drop(o, (Runnable) a[0]); return null; });
        on("Handler.removeCallbacksAndMessages", (o, a) -> { drop(o, null); return null; });

        // ---- context, files, permission
        on("Context.getFilesDir", (o, a) -> mk("files"));
        on("Context.getCacheDir", (o, a) -> mk("cache"));
        on("Context.getExternalFilesDir", (o, a) -> mk("storage/emulated/0/Android/data/" + pkg + "/files"));
        on("Context.getExternalFilesDirs", (o, a) -> { List<File> l = new ArrayList<>(); l.add(mk("storage/emulated/0/Android/data/" + pkg + "/files"));
            for (String v : ids("vols")) l.add(cfg.optBoolean("noDirs") ? null : mk("storage/" + v + "/Android/data/" + pkg + "/files")); return l.toArray(new File[0]); });
        on("Environment.getExternalStorageDirectory", (o, a) -> primary());
        on("Context.getPackageName", (o, a) -> pkg);
        on("Context.getApplicationContext", (o, a) -> act);
        on("Context.getSharedPreferences", (o, a) -> { synchronized (prefs) { Prefs p = prefs.get(a[0]); if (p == null) prefs.put((String) a[0], p = new Prefs(new File(home, "prefs/" + a[0] + ".json"))); return p; } });
        final AssetManager am = new AssetManager();
        on("Context.getAssets", (o, a) -> am);
        on("AssetManager.open", (o, a) -> new FileInputStream(new File(assets, (String) a[0])));
        final PackageManager pm = new PackageManager();
        on("Context.getPackageManager", (o, a) -> pm);
        on("PackageManager.getPackageInfo", (o, a) -> { PackageInfo p = new PackageInfo(); p.packageName = (String) a[0]; p.versionCode = cfg.optInt("versionCode", 1); p.versionName = cfg.optString("versionName"); return p; });
        on("Context.checkSelfPermission", (o, a) -> storage ? 0 : -1);
        on("Activity.requestPermissions", (o, a) -> {
            asked1 = new JSONObject().put("permission", new JSONArray(Arrays.asList((String[]) a[0]))).put("code", (int) (Integer) a[1]);
            if (cfg.optBoolean("neverAsk")) post(Phone.class, () -> { int[] no = new int[((String[]) a[0]).length]; Arrays.fill(no, -1); act.onRequestPermissionsResult((Integer) a[1], (String[]) a[0], no); }, 20);   // refused twice
            else if (!cfg.optBoolean("askStorage")) post(Phone.class, () -> { storage = true; int[] ok = new int[((String[]) a[0]).length]; act.onRequestPermissionsResult((Integer) a[1], (String[]) a[0], ok); }, 60);
            return null;
        });
        on("Activity.shouldShowRequestPermissionRationale", (o, a) -> !cfg.optBoolean("neverAsk"));
        final ContentResolver cr = new ContentResolver(null);
        on("Context.getContentResolver", (o, a) -> cr);
        on("ContentResolver.openOutputStream", (o, a) -> { String u = a[0].toString(); if (!u.startsWith("content://test/")) throw new FileNotFoundException(u); File f = new File(mk("picked"), u.substring(15)); return new FileOutputStream(f); });
        on("ContentResolver.query", (o, a) -> {              // what a provider says of a document: its name and size, or nothing
            JSONObject d = doc(a[0].toString()); String[] cols = (String[]) a[1]; Object[] row = new Object[cols.length];
            for (int i = 0; i < cols.length; i++) row[i] = cols[i].equals("_display_name") ? d.opt("name") : cols[i].equals("_size") ? d.opt("size") : cols[i].equals("_data") ? d.opt("data") : null;
            return d.optBoolean("noRow") ? null : cursor(cols, row);
        });
        on("ContentResolver.openInputStream", (o, a) -> { JSONObject d = held(doc(a[0].toString())); return slowly(new FileInputStream(d.getString("file")), d.optInt("kbps"), d.optLong("breaks", 0)); });
        on("ContentResolver.openFileDescriptor", (o, a) -> {
            JSONObject d = held(doc(a[0].toString())); ParcelFileDescriptor p = new ParcelFileDescriptor((ParcelFileDescriptor) null); FileInputStream in = new FileInputStream(d.getString("file"));
            int fd = 900 + links.size(); links.put(fd, d.optString("link", d.getString("file")));
            Fake.bag(p).put("$fd", fd); Fake.bag(p).put("$in", in); Fake.bag(p).put("$size", d.optBoolean("pipe") ? -1L : d.optLong("size", 0)); return p;
        });
        on("ParcelFileDescriptor.getFd", (o, a) -> Fake.bag(o).get("$fd"));
        on("ParcelFileDescriptor.getStatSize", (o, a) -> Fake.bag(o).get("$size"));
        on("ParcelFileDescriptor.getFileDescriptor", (o, a) -> ((FileInputStream) Fake.bag(o).get("$in")).getFD());
        on("ParcelFileDescriptor.close", (o, a) -> { ((FileInputStream) Fake.bag(o).get("$in")).close(); return null; });
        on("Os.readlink", (o, a) -> { String s = (String) a[0], l = s.startsWith("/proc/self/fd/") ? links.get(Integer.parseInt(s.substring(14))) : null; if (l != null) return l;
            try { return Files.readSymbolicLink(java.nio.file.Path.of(s)).toString(); } catch (IOException e) { throw new IOException("readlink failed: ENOENT"); } });
        on("Context.registerReceiver", (o, a) -> { ears.put((BroadcastReceiver) a[0], (IntentFilter) a[1]); return null; });
        on("Context.unregisterReceiver", (o, a) -> { if (ears.remove(a[0]) == null) throw new IllegalArgumentException("Receiver not registered: " + a[0]); return null; });
        on("IntentFilter.addAction", (o, a) -> { @SuppressWarnings("unchecked") List<Object> l = (List<Object>) Fake.bag(o).computeIfAbsent("$actions", k -> new ArrayList<>()); l.add(a[0]); return null; });
        on("IntentFilter.addDataScheme", (o, a) -> { Fake.bag(o).put("$scheme", a[0]); return null; });
        on("DocumentsContract.buildDocumentUri", (o, a) -> uri("content://" + a[0] + "/document/" + enc((String) a[1])));
        on("ContentResolver.getPersistedUriPermissions", (o, a) -> new ArrayList<>());
        final Resources res = new Resources(null, null, null);
        on("Context.getResources", (o, a) -> { if (o == act || !(((Thing) o).$get() instanceof Map) || Fake.bag(o).get("display") == null) return res; Resources r = new Resources(null, null, null); Fake.bag(r).put("display", Fake.bag(o).get("display")); return r; });
        on("Resources.getDisplayMetrics", (o, a) -> { Object d = Fake.bag(o).get("display"); return metrics(d instanceof D x ? x : displays.get(0), new DisplayMetrics()); });
        on("Context.getSystemService", (o, a) -> switch ((String) a[0]) {
            case "display" -> DM; case "input" -> IM; case "window" -> WM; case "activity" -> ACM; case "storage" -> new Volumes(); default -> null; });

        // ---- the activity
        on("Activity.getWindow", (o, a) -> mainWin.window);
        on("Activity.setContentView", (o, a) -> { content(mainWin, (View) a[0]); return null; });
        on("Activity.getWindowManager", (o, a) -> WM);
        on("Activity.isFinishing", (o, a) -> Boolean.TRUE.equals(Fake.bag(o).get("$over")));
        on("Activity.finish", (o, a) -> { if (Boolean.TRUE.equals(Fake.bag(o).get("$over"))) return null; Fake.bag(o).put("$over", true); past.add("finish"); post(Phone.class, () -> life("destroy"), 0); return null; });
        on("Activity.runOnUiThread", (o, a) -> { if (Thread.currentThread() == main) ((Runnable) a[0]).run(); else post(o, (Runnable) a[0], 0); return null; });
        on("Activity.startActivity Context.startActivity", (o, a) -> { past.add("opens " + Fake.bag(a[0]).get("$action") + " " + Fake.bag(a[0]).get("$data")); return null; });
        on("Activity.startActivityForResult", (o, a) -> {
            Map<String, Object> b = Fake.bag(a[0]);
            JSONObject x = new JSONObject(); for (Map.Entry<?, ?> e : ((Map<?, ?>) b.getOrDefault("$extras", new HashMap<>())).entrySet()) x.put((String) e.getKey(), e.getValue() instanceof Uri ? e.getValue().toString() : e.getValue());
            asked1 = new JSONObject().put("action", b.get("$action")).put("code", (int) (Integer) a[1]).put("type", b.get("$type")).put("cats", b.get("$cats")).put("extras", x);
            asks++;
            if (cfg.optBoolean("noFileBox") || cfg.optString("noAction").contains((String) b.get("$action"))) { asked1 = null; throw new ActivityNotFoundException("No Activity found to handle Intent"); }
            show.asked(asked1);
            return null;
        });
        on("Activity.dispatchKeyEvent", (o, a) -> {            // the app's own is done with it: the focused view, then the activity
            K k = of(a[0]);
            String n = KEYS.get(k.code);
            boolean down = k.action == KeyEvent.ACTION_DOWN;
            if (mainWin.focus instanceof WebView && (k.code >= 19 && k.code <= 23 || k.code == KeyEvent.KEYCODE_ENTER || k.code >= 7 && k.code <= 16 || k.code >= 29 && k.code <= 56 || k.code >= 61 && k.code <= 78)) {
                past.add((down ? "to the page: " : "to the page, up: ") + n);
                return true;
            }
            past.add((down ? "to Android: " : "to Android, up: ") + n);
            if (k.code == KeyEvent.KEYCODE_BACK) { if (!down) ((Activity) o).onBackPressed(); return true; }
            return false;
        });
        on("Activity.onBackPressed", (o, a) -> { past.add("BACK closes the app"); ((Activity) o).finish(); return null; });
        on("Activity.dispatchGenericMotionEvent Activity.dispatchTouchEvent", (o, a) -> false);

        // ---- windows and displays
        on("Window.getDecorView", (o, a) -> ((Win) of(o)).decor);
        on("Window.addFlags", (o, a) -> { ((Win) of(o)).flags |= (Integer) a[0]; return null; });
        on("Window.clearFlags", (o, a) -> { ((Win) of(o)).flags &= ~(Integer) a[0]; return null; });
        on("DisplayManager.getDisplays", (o, a) -> { List<Display> l = new ArrayList<>(); for (D d : displays.toArray(new D[0])) if (a.length == 0 || d.id != 0) l.add(d.d); return l.toArray(new Display[0]); });
        on("DisplayManager.getDisplay", (o, a) -> { for (D d : displays.toArray(new D[0])) if (d.id == (Integer) a[0]) return d.d; return null; });
        on("DisplayManager.registerDisplayListener", (o, a) -> { displayWatch.add((DisplayManager.DisplayListener) a[0]); return null; });
        on("DisplayManager.unregisterDisplayListener", (o, a) -> { displayWatch.remove(a[0]); return null; });
        on("Display.getDisplayId", (o, a) -> ((D) of(o)).id);
        on("Display.getName", (o, a) -> ((D) of(o)).name);
        on("Display.getRefreshRate", (o, a) -> ((D) of(o)).hz);
        on("Display.getRotation", (o, a) -> ((D) of(o)).rotation);
        on("Display.getRealSize Display.getSize", (o, a) -> { D d = of(o); ((Point) a[0]).x = d.w; ((Point) a[0]).y = d.h; return null; });
        on("Display.getRealMetrics Display.getMetrics", (o, a) -> { metrics(of(o), (DisplayMetrics) a[0]); return null; });

        // ---- views
        on("View.<init>", (o, a) -> { ((Thing) o).$set(new V((View) o, a.length > 0 ? (Context) a[0] : null)); return null; });
        on("ViewGroup.<init> FrameLayout.<init> LinearLayout.<init> TextView.<init> EditText.<init> Button.<init> SurfaceView.<init> AbsoluteLayout.<init>", (o, a) -> { if (a.length > 0 && a[0] != null) V.of((View) o).ctx = (Context) a[0]; return null; });
        on("View.getContext", (o, a) -> V.of((View) o).ctx);
        on("View.getResources", (o, a) -> V.of((View) o).ctx.getResources());
        on("View.getParent", (o, a) -> V.of((View) o).parent);
        on("View.getWidth View.getMeasuredWidth", (o, a) -> V.of((View) o).w());
        on("View.getHeight View.getMeasuredHeight", (o, a) -> V.of((View) o).h());
        on("View.getLeft", (o, a) -> V.of((View) o).l);
        on("View.getTop", (o, a) -> V.of((View) o).t);
        on("View.getLocationOnScreen View.getLocationInWindow", (o, a) -> { int x = 0, y = 0; for (V s = V.of((View) o); s != null; s = s.parent == null ? null : V.of(s.parent)) { x += s.l; y += s.t; } ((int[]) a[0])[0] = x; ((int[]) a[0])[1] = y; return null; });
        on("View.setLayoutParams", (o, a) -> { uiOnly("setLayoutParams"); V.of((View) o).lp = (ViewGroup.LayoutParams) a[0]; askLayout(); return null; });
        on("View.getLayoutParams", (o, a) -> V.of((View) o).lp);
        on("View.requestLayout", (o, a) -> { uiOnly("requestLayout"); askLayout(); return null; });
        on("View.setVisibility", (o, a) -> {
            uiOnly("setVisibility");
            V s = V.of((View) o);
            if (s.vis == (Integer) a[0]) return null;
            s.vis = (Integer) a[0];
            Win w = winOf((View) o);
            checkFocus(w);
            askLayout();
            return null;
        });
        on("View.getVisibility", (o, a) -> V.of((View) o).vis);
        on("View.isShown", (o, a) -> seen((View) o));
        on("View.setPadding", (o, a) -> { for (int i = 0; i < 4; i++) V.of((View) o).pad[i] = (Integer) a[i]; return null; });
        on("View.addOnLayoutChangeListener", (o, a) -> { V.of((View) o).onLaid.add((View.OnLayoutChangeListener) a[0]); return null; });
        on("View.setOnClickListener", (o, a) -> { V.of((View) o).click = (View.OnClickListener) a[0]; return null; });
        on("View.post", (o, a) -> { post(o, (Runnable) a[0], 0); return true; });
        on("View.postDelayed", (o, a) -> { post(o, (Runnable) a[0], (Long) a[1]); return true; });
        on("View.removeCallbacks", (o, a) -> { drop(o, (Runnable) a[0]); return true; });
        on("View.invalidate View.postInvalidate View.postInvalidateDelayed View.postInvalidateOnAnimation", (o, a) -> { redraw((View) o, a.length == 1 && a[0] instanceof Long n ? n : 0); return null; });
        on("View.setFocusable", (o, a) -> { V s = V.of((View) o); s.canFocus = (Boolean) a[0]; if (!s.canFocus) { s.canFocusTouch = false; checkFocus(winOf((View) o)); } return null; });
        on("View.setFocusableInTouchMode", (o, a) -> { V s = V.of((View) o); s.canFocusTouch = (Boolean) a[0]; if (s.canFocusTouch) s.canFocus = true; return null; });
        on("View.requestFocus", (o, a) -> { uiOnly("requestFocus"); return focus((View) o); });
        on("View.hasFocus View.isFocused", (o, a) -> { Win w = winOf((View) o); return w != null && w.focus == o; });
        on("View.clearFocus", (o, a) -> { Win w = winOf((View) o); if (w != null && w.focus == o) unfocus(w); return null; });
        on("View.dispatchTouchEvent", (o, a) -> dispatchTouch((View) o, (MotionEvent) a[0]));
        on("View.onTouchEvent View.dispatchGenericMotionEvent View.dispatchKeyEvent", (o, a) -> false);
        on("ViewGroup.addView", (o, a) -> {
            uiOnly("addView");
            View k = (View) a[0];
            V s = V.of((View) o), c = V.of(k);
            if (c.parent != null) throw new IllegalStateException("The specified child already has a parent. You must call removeView() on the child's parent first.");
            int at = a.length > 1 && a[1] instanceof Integer i && (a.length == 2 || a[2] instanceof ViewGroup.LayoutParams) ? i : -1;
            if (a[a.length - 1] instanceof ViewGroup.LayoutParams p) c.lp = p;
            if (c.lp == null) c.lp = new FrameLayout.LayoutParams(-1, -1);
            c.parent = (View) o;
            if (at < 0) s.kids.add(k); else s.kids.add(at, k);
            askLayout();
            return null;
        });
        on("ViewGroup.removeView", (o, a) -> {
            uiOnly("removeView");
            V s = V.of((View) o);
            View k = (View) a[0];
            if (!s.kids.contains(k)) return null;
            Win w = winOf(k);
            s.kids.remove(k);
            V.of(k).parent = null;
            for (GL g : new ArrayList<>(GL.all)) g.look();      // a GL view out of its window loses its surface now
            checkFocus(w);
            askLayout();
            return null;
        });
        on("ViewGroup.getChildCount", (o, a) -> V.of((View) o).kids.size());
        on("ViewGroup.getChildAt", (o, a) -> V.of((View) o).kids.get((Integer) a[0]));
        on("ViewGroup$LayoutParams.<init> ViewGroup$MarginLayoutParams.<init> FrameLayout$LayoutParams.<init> LinearLayout$LayoutParams.<init>", (o, a) -> {
            if (a.length < 2 || !(a[0] instanceof Integer)) return null;
            ((ViewGroup.LayoutParams) o).width = (Integer) a[0]; ((ViewGroup.LayoutParams) o).height = (Integer) a[1];
            if (o instanceof FrameLayout.LayoutParams p) p.gravity = a.length > 2 ? (Integer) a[2] : -1;
            return null;
        });
        on("TextView.setText", (o, a) -> { uiOnly("setText"); V s = V.of((View) o); s.text = a[0] == null ? "" : o instanceof EditText ? new Ed((CharSequence) a[0]) : (CharSequence) a[0]; askLayout(); return null; });
        on("TextView.getText", (o, a) -> { V s = V.of((View) o); if (o instanceof EditText && !(s.text instanceof Ed)) s.text = new Ed(s.text); return s.text; });
        on("TextView.length", (o, a) -> V.of((View) o).text.length());
        on("TextView.setTextSize", (o, a) -> { V.of((View) o).size = (Float) a[a.length - 1]; return null; });

        // ---- WebViews
        on("WebView.<init>", (o, a) -> {
            uiOnly("new WebView");
            V s = V.of((View) o);
            if (a.length > 0 && a[0] != null) s.ctx = (Context) a[0];
            if (s.bag().get("$web") != null) return null;
            W w = new W(); w.v = (WebView) o; w.id = webs.size() + 1; webs.add(w);
            s.canFocus = s.canFocusTouch = true;
            s.bag().put("$web", w);
            s.bag().put("$set", new WebSettings());
            return null;
        });
        on("WebView.getSettings", (o, a) -> V.of((View) o).bag().get("$set"));
        on("WebView.addJavascriptInterface", (o, a) -> { uiOnly("addJavascriptInterface"); web((View) o).js.put((String) a[1], a[0]); return null; });
        on("WebView.loadUrl", (o, a) -> { uiOnly("loadUrl"); W w = web((View) o); w.url = (String) a[0]; w.gen++; w.say.clear(); return null; });
        on("WebView.evaluateJavascript", (o, a) -> { uiOnly("evaluateJavascript"); if (a[1] != null) fault("evaluateJavascript with a callback isn't done here", null); W w = web((View) o); if (!w.dead) w.say.add((String) a[0]); return null; });
        on("WebView.setWebChromeClient", (o, a) -> { web((View) o).chrome = (WebChromeClient) a[0]; return null; });
        on("WebView.destroy", (o, a) -> { uiOnly("destroy"); if (V.of((View) o).parent != null) fault("WebView.destroy() called while still attached", new Exception()); web((View) o).dead = true; return null; });
        on("WebView.onTouchEvent", (o, a) -> {
            M m = of(a[0]);
            V s = V.of((View) o);
            if (s.canFocusTouch && m.action == MotionEvent.ACTION_DOWN) focus((View) o);
            float d = winOf((View) o).d.density;
            webTouch = new JSONObject().put("web", web((View) o).id).put("x", m.x[0] / d).put("y", m.y[0] / d);
            return true;
        });

        // ---- the GL view and its picture
        on("GLSurfaceView.<init>", (o, a) -> { V s = V.of((View) o); if (a.length > 0 && a[0] != null) s.ctx = (Context) a[0]; if (s.bag().get("$gl") == null) s.bag().put("$gl", new GL((GLSurfaceView) o)); return null; });
        on("GLSurfaceView.setRenderer", (o, a) -> { gl((View) o).r = (GLSurfaceView.Renderer) a[0]; askLayout(); return null; });
        on("GLSurfaceView.onPause", (o, a) -> { gl((View) o).paused = true; gl((View) o).look(); return null; });
        on("GLSurfaceView.onResume", (o, a) -> { gl((View) o).paused = false; gl((View) o).look(); return null; });
        on("GLSurfaceView.queueEvent", (o, a) -> { gl((View) o).events.add((Runnable) a[0]); return null; });
        final int[] ids = { 1 };
        on("GLES20.glCreateProgram GLES20.glCreateShader", (o, a) -> ids[0]++);
        on("GLES20.glGenTextures GLES20.glGenFramebuffers GLES20.glGenBuffers GLES20.glGenRenderbuffers", (o, a) -> { for (int i = 0; i < (Integer) a[0]; i++) ((int[]) a[1])[(Integer) a[2] + i] = ids[0]++; return null; });
        on("GLES20.glGetShaderiv GLES20.glGetProgramiv", (o, a) -> { ((int[]) a[2])[(Integer) a[3]] = 1; return null; });
        on("GLES20.glCheckFramebufferStatus", (o, a) -> 0x8CD5);
        on("GLES20.glTexImage2D", (o, a) -> { if ((Integer) a[7] == 0x8363 && a[8] instanceof ByteBuffer b) picture((Integer) a[3], (Integer) a[4], b); return null; });
        on("GLES20.glTexSubImage2D", (o, a) -> { if ((Integer) a[7] == 0x8363 && a[8] instanceof ByteBuffer b) picture((Integer) a[4], (Integer) a[5], b); return null; });

        // ---- sound
        // a MediaPlayer: the file's own length, played out in real time; `player` {near} takes the last one to a moment before its end
        on("MediaPlayer.<init>", (o, a) -> { Mp m = new Mp(); m.self = (android.media.MediaPlayer) o; ((Thing) o).$set(m); Mp.all.add(m); return null; });
        on("MediaPlayer.setDataSource", (o, a) -> { Mp m = of(o); m.on("setDataSource"); m.file = (String) a[0]; return null; });
        on("MediaPlayer.setVolume", (o, a) -> { ((Mp) of(o)).vol = (Float) a[0]; return null; });
        on("MediaPlayer.setAudioAttributes", (o, a) -> { ((Mp) of(o)).on("setAudioAttributes"); return null; });
        on("MediaPlayer.setOnCompletionListener", (o, a) -> { ((Mp) of(o)).end = (android.media.MediaPlayer.OnCompletionListener) a[0]; return null; });
        on("MediaPlayer.setOnErrorListener", (o, a) -> null);
        on("MediaPlayer.prepare", (o, a) -> { Mp m = of(o); m.on("prepare"); if (cfg.optBoolean("noPlayer")) throw new IOException("Prepare failed.: status=0x1");
            byte[] h = new byte[44]; try (DataInputStream in = new DataInputStream(new FileInputStream(m.file))) { in.readFully(h); }
            ByteBuffer b = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN); m.ms = b.getInt(40) * 1000L / b.getInt(28); m.ready = true; return null; });
        on("MediaPlayer.start", (o, a) -> { Mp m = of(o); m.on("start"); if (!m.ready) throw new IllegalStateException("start called in state 0"); m.go(); return null; });
        on("MediaPlayer.pause", (o, a) -> { Mp m = of(o); m.on("pause"); m.halt(); return null; });
        on("MediaPlayer.isPlaying", (o, a) -> { Mp m = of(o); m.on("isPlaying"); return m.playing; });
        on("MediaPlayer.seekTo", (o, a) -> { Mp m = of(o); m.on("seekTo"); boolean p = m.playing; m.halt(); m.at = (Integer) a[0]; if (p) m.go(); return null; });
        on("MediaPlayer.release", (o, a) -> { Mp m = of(o); m.halt(); m.released = true; return null; });
        on("AudioTrack.<init>", (o, a) -> { Au s = new Au(); s.rate = (Integer) a[1]; s.cap = (Integer) a[4] / 4; ((Thing) o).$set(s); Au.all.add(s); return null; });
        on("AudioTrack.getMinBufferSize", (o, a) -> 3528 * 4);
        on("AudioTrack.play", (o, a) -> { Au s = of(o); if (cfg.optBoolean("noSound")) throw new IllegalStateException("play() called on uninitialized AudioTrack."); s.head(); s.state = 3; return null; });
        on("AudioTrack.pause", (o, a) -> { Au s = of(o); s.head(); s.state = 2; return null; });
        on("AudioTrack.flush", (o, a) -> { Au s = of(o); synchronized (s) { s.written = s.played = 0; } return null; });
        on("AudioTrack.release", (o, a) -> { ((Au) of(o)).state = 0; return null; });
        on("AudioTrack.getPlayState", (o, a) -> ((Au) of(o)).state);
        on("AudioTrack.getPlaybackHeadPosition", (o, a) -> (int) ((Au) of(o)).head());
        on("AudioTrack.write", (o, a) -> { Au s = of(o); synchronized (s) { int f = (int) Math.min((Integer) a[2] / 2, s.cap - (s.written - s.head())); s.written += f; if (f > 0) show.sound(s.rate, (short[]) a[0], (Integer) a[1], f * 2); return f * 2; } });

        // ---- controllers, keys, touch
        on("InputManager.registerInputDeviceListener", (o, a) -> { padWatch.add((InputManager.InputDeviceListener) a[0]); return null; });
        on("InputManager.unregisterInputDeviceListener", (o, a) -> { padWatch.remove(a[0]); return null; });
        on("InputDevice.getDeviceIds", (o, a) -> pads.stream().mapToInt(p -> p.id).toArray());
        on("InputDevice.getDevice", (o, a) -> { for (P p : pads.toArray(new P[0])) if (p.id == (Integer) a[0]) return p.d; return null; });
        on("InputDevice.getSources", (o, a) -> ((P) of(o)).sources);
        on("InputDevice.getId", (o, a) -> ((P) of(o)).id);
        on("InputDevice.getName", (o, a) -> ((P) of(o)).name);
        on("InputDevice.isVirtual", (o, a) -> false);
        on("InputDevice.getMotionRange", (o, a) -> range((Integer) a[0], ((P) of(o)).range.get(a[0])));
        on("InputDevice.getMotionRanges", (o, a) -> { List<Object> l = new ArrayList<>(); ((P) of(o)).range.forEach((k, v) -> l.add(range(k, v))); return l; });
        on("InputDevice$MotionRange.getAxis", (o, a) -> Fake.bag(o).get("$axis"));
        on("InputDevice$MotionRange.getMin", (o, a) -> Fake.bag(o).get("$min"));
        on("InputDevice$MotionRange.getMax", (o, a) -> Fake.bag(o).get("$max"));
        on("KeyEvent.getKeyCode", (o, a) -> ((K) of(o)).code);
        on("KeyEvent.getAction", (o, a) -> ((K) of(o)).action);
        on("KeyEvent.getRepeatCount", (o, a) -> ((K) of(o)).repeat);
        on("KeyEvent.getEventTime KeyEvent.getDownTime", (o, a) -> ((K) of(o)).at);
        on("KeyEvent.getFlags", (o, a) -> ((K) of(o)).flags);
        on("KeyEvent.getSource", (o, a) -> ((K) of(o)).source);
        on("KeyEvent.keyCodeToString", (o, a) -> KEYS.getOrDefault(a[0], String.valueOf(a[0])));
        on("KeyEvent.getMaxKeyCode", (o, a) -> java.util.Collections.max(KEYS.keySet()));
        on("MotionEvent.axisToString", (o, a) -> AXES.getOrDefault(a[0], String.valueOf(a[0])));
        on("MotionEvent.getAction", (o, a) -> { M m = of(o); return m.action | m.index << 8; });
        on("MotionEvent.getActionMasked", (o, a) -> ((M) of(o)).action);
        on("MotionEvent.getActionIndex", (o, a) -> ((M) of(o)).index);
        on("InputEvent.isFromSource MotionEvent.isFromSource", (o, a) -> { int s = o instanceof KeyEvent ? ((K) of(o)).source : ((M) of(o)).source; return (s & (Integer) a[0]) == (Integer) a[0]; });
        on("MotionEvent.getSource", (o, a) -> ((M) of(o)).source);
        on("MotionEvent.getDevice", (o, a) -> ((M) of(o)).dev);
        on("MotionEvent.getEventTime", (o, a) -> ((M) of(o)).at);
        on("MotionEvent.getPointerCount", (o, a) -> ((M) of(o)).ids.length);
        on("MotionEvent.getPointerId", (o, a) -> ((M) of(o)).ids[(Integer) a[0]]);
        on("MotionEvent.findPointerIndex", (o, a) -> { int[] i = ((M) of(o)).ids; for (int k = 0; k < i.length; k++) if (i[k] == (Integer) a[0]) return k; return -1; });
        on("MotionEvent.getX", (o, a) -> ((M) of(o)).x[a.length == 0 ? 0 : (Integer) a[0]]);
        on("MotionEvent.getY", (o, a) -> ((M) of(o)).y[a.length == 0 ? 0 : (Integer) a[0]]);
        on("MotionEvent.getAxisValue", (o, a) -> ((M) of(o)).axes.getOrDefault(a[0], 0f));

        // ---- boxes and toasts
        on("Dialog.<init>", (o, a) -> { Dg s = new Dg(); ((Thing) o).$set(s); s.ctx = a.length > 0 ? (Context) a[0] : null; return null; });
        on("AlertDialog.<init>", (o, a) -> { if (a.length > 0 && a[0] != null) ((Dg) of(o)).ctx = (Context) a[0]; return null; });
        on("Presentation.<init>", (o, a) -> {
            if (a[0] == null) return null;
            Dg s = of(o);
            D d = of(a[1]);
            s.ctx = new ContextWrapper((Context) a[0]);
            Fake.bag(s.ctx).put("display", d);
            s.win = window(o, d, s.ctx);
            return null;
        });
        on("Presentation.getDisplay", (o, a) -> ((Dg) of(o)).win.d.d);
        on("Dialog.getContext", (o, a) -> ((Dg) of(o)).ctx);
        on("Dialog.getWindow", (o, a) -> { Dg s = of(o); if (s.win == null) s.win = window(o, displays.get(0), s.ctx); return s.win.window; });
        on("Dialog.setContentView", (o, a) -> { content(((Dg) of(o)).win, (View) a[0]); return null; });
        on("Dialog.show", (o, a) -> { show((Dialog) o); return null; });
        on("Dialog.dismiss Dialog.cancel", (o, a) -> { dismiss((Dialog) o); return null; });
        on("Dialog.isShowing", (o, a) -> ((Dg) of(o)).showing);
        on("Dialog.setOnDismissListener", (o, a) -> { ((Dg) of(o)).onGone = (DialogInterface.OnDismissListener) a[0]; return null; });
        on("Dialog.setOnShowListener", (o, a) -> { ((Dg) of(o)).onShow = (DialogInterface.OnShowListener) a[0]; return null; });
        on("AlertDialog.getButton", (o, a) -> ((Dg) of(o)).buttons.get(a[0]));
        on("AlertDialog$Builder.<init>", (o, a) -> { Dg s = new Dg(); s.ctx = (Context) a[0]; ((Thing) o).$set(s); return null; });
        on("AlertDialog$Builder.setTitle", (o, a) -> { ((Dg) of(o)).title = (CharSequence) a[0]; return o; });
        on("AlertDialog$Builder.setMessage", (o, a) -> { ((Dg) of(o)).msg = (CharSequence) a[0]; return o; });
        on("AlertDialog$Builder.setView", (o, a) -> { ((Dg) of(o)).view = (View) a[0]; return o; });
        on("AlertDialog$Builder.setPositiveButton", (o, a) -> button(o, a, -1));
        on("AlertDialog$Builder.setNegativeButton", (o, a) -> button(o, a, -2));
        on("AlertDialog$Builder.setNeutralButton", (o, a) -> button(o, a, -3));
        on("AlertDialog$Builder.create", (o, a) -> {
            Dg s = of(o);
            AlertDialog d = new AlertDialog(s.ctx);
            Dg t = of(d);
            t.title = s.title; t.msg = s.msg; t.view = s.view; t.words.putAll(s.words); t.does.putAll(s.does);
            return d;
        });
        on("AlertDialog$Builder.show", (o, a) -> { AlertDialog d = ((AlertDialog.Builder) o).create(); d.show(); return d; });
        on("Toast.makeText", (o, a) -> { uiOnly("Toast.makeText"); if (String.valueOf(a[1]).length() > 40 && (Integer) a[2] == Toast.LENGTH_SHORT) fault("a whole sentence, gone after two seconds: " + a[1], null); Toast t = new Toast(null); Fake.bag(t).put("$text", String.valueOf(a[1])); Fake.bag(t).put("$long", (Integer) a[2] == Toast.LENGTH_LONG); return t; });
        on("Toast.show", (o, a) -> { toasts.add((String) Fake.bag(o).get("$text")); show.toast((String) Fake.bag(o).get("$text"), Boolean.TRUE.equals(Fake.bag(o).get("$long"))); return null; });

        // ---- small things that carry values
        // SparseIntArray: a sorted map of ints (the older versions keep the buttons' keys in one)
        on("SparseIntArray.put", (o, a) -> { ints(o).put((Integer) a[0], (Integer) a[1]); return null; });
        on("SparseIntArray.get", (o, a) -> { Integer v = ints(o).get((Integer) a[0]); return v != null ? v : a.length > 1 ? a[1] : (Integer) 0; });
        on("SparseIntArray.size", (o, a) -> ints(o).size());
        on("SparseIntArray.keyAt", (o, a) -> new java.util.ArrayList<>(ints(o).keySet()).get((Integer) a[0]));
        on("SparseIntArray.valueAt", (o, a) -> new java.util.ArrayList<>(ints(o).values()).get((Integer) a[0]));
        on("SparseIntArray.indexOfKey", (o, a) -> { int i = new java.util.ArrayList<>(ints(o).keySet()).indexOf(a[0]); return i < 0 ? -1 : i; });
        on("SparseIntArray.indexOfValue", (o, a) -> new java.util.ArrayList<>(ints(o).values()).indexOf(a[0]));
        on("SparseIntArray.removeAt", (o, a) -> { ints(o).remove(new java.util.ArrayList<>(ints(o).keySet()).get((Integer) a[0])); return null; });
        on("SparseIntArray.delete", (o, a) -> { ints(o).remove(a[0]); return null; });
        on("SparseIntArray.clear", (o, a) -> { ints(o).clear(); return null; });
        on("Rect.<init>", (o, a) -> { Rect r = (Rect) o; if (a.length == 4) set(r, a); else if (a.length == 1 && a[0] instanceof Rect s) { r.left = s.left; r.top = s.top; r.right = s.right; r.bottom = s.bottom; } return null; });
        on("Rect.set", (o, a) -> { if (a.length == 4) set((Rect) o, a); else { Rect r = (Rect) o, s = (Rect) a[0]; r.left = s.left; r.top = s.top; r.right = s.right; r.bottom = s.bottom; } return null; });
        on("Rect.width", (o, a) -> ((Rect) o).right - ((Rect) o).left);
        on("Rect.height", (o, a) -> ((Rect) o).bottom - ((Rect) o).top);
        on("Rect.offset", (o, a) -> { Rect r = (Rect) o; r.left += (Integer) a[0]; r.right += (Integer) a[0]; r.top += (Integer) a[1]; r.bottom += (Integer) a[1]; return null; });
        on("Rect.intersects", (o, a) -> { Rect r = (Rect) a[0], s = (Rect) a[1]; return r.left < s.right && s.left < r.right && r.top < s.bottom && s.top < r.bottom; });
        on("RectF.<init> RectF.set", (o, a) -> { if (a.length == 4) { RectF r = (RectF) o; r.left = (Float) a[0]; r.top = (Float) a[1]; r.right = (Float) a[2]; r.bottom = (Float) a[3]; } return null; });
        on("RectF.width", (o, a) -> ((RectF) o).right - ((RectF) o).left);
        on("RectF.height", (o, a) -> ((RectF) o).bottom - ((RectF) o).top);
        on("RectF.centerX", (o, a) -> (((RectF) o).left + ((RectF) o).right) / 2);
        on("RectF.centerY", (o, a) -> (((RectF) o).top + ((RectF) o).bottom) / 2);
        on("RectF.contains", (o, a) -> { RectF r = (RectF) o; return (Float) a[0] >= r.left && (Float) a[0] < r.right && (Float) a[1] >= r.top && (Float) a[1] < r.bottom; });
        on("Point.<init>", (o, a) -> { if (a.length == 2) { ((Point) o).x = (Integer) a[0]; ((Point) o).y = (Integer) a[1]; } return null; });
        on("Color.alpha", (o, a) -> (Integer) a[0] >>> 24);
        on("Base64.decode", (o, a) -> { String s = a[0] instanceof byte[] b ? new String(b, "ISO-8859-1") : (String) a[0]; try { return java.util.Base64.getMimeDecoder().decode(s); } catch (IllegalArgumentException e) { throw new IllegalArgumentException("bad base-64"); } });
        on("Base64.encodeToString", (o, a) -> { byte[] b = (byte[]) a[0]; return java.util.Base64.getEncoder().encodeToString(a.length == 4 ? Arrays.copyOfRange(b, (Integer) a[1], (Integer) a[1] + (Integer) a[2]) : b); });
        on("Uri.parse", (o, a) -> uri((String) a[0]));
        on("Uri.fromParts", (o, a) -> uri(a[0] + ":" + a[1] + (a[2] == null ? "" : "#" + a[2])));
        on("Uri.fromFile", (o, a) -> uri("file://" + ((File) a[0]).getAbsolutePath()));
        on("Uri.toString", (o, a) -> ((Thing) o).$get());
        on("Uri.getPath", (o, a) -> { String s = (String) ((Thing) o).$get(); int i = s.indexOf("://"), j = i < 0 ? -1 : s.indexOf('/', i + 3); return j < 0 ? null : dec(s.substring(j)); });
        on("Uri.hashCode", (o, a) -> ((Thing) o).$get().hashCode());
        on("Uri.equals", (o, a) -> a[0] instanceof Uri && ((Thing) a[0]).$get().equals(((Thing) o).$get()));
        on("Intent.<init>", (o, a) -> { if (a.length > 0 && a[0] instanceof String s) Fake.bag(o).put("$action", s); if (a.length > 1 && a[1] instanceof Uri u) Fake.bag(o).put("$data", u); return null; });
        on("Intent.getAction", (o, a) -> Fake.bag(o).get("$action"));
        on("Intent.getData", (o, a) -> Fake.bag(o).get("$data"));
        on("Intent.setData", (o, a) -> { Fake.bag(o).put("$data", a[0]); return o; });
        on("Intent.setType", (o, a) -> { Fake.bag(o).put("$type", a[0]); return o; });
        on("Intent.addCategory", (o, a) -> { Object was = Fake.bag(o).get("$cats"); Fake.bag(o).put("$cats", was == null ? a[0] : was + " " + a[0]); return o; });
        on("Intent.addFlags", (o, a) -> o);
        on("Intent.getParcelableExtra", (o, a) -> { Object m = Fake.bag(o).get("$extras"); return m == null ? null : ((Map<?, ?>) m).get(a[0]); });
        on("Intent.getClipData", (o, a) -> Fake.bag(o).get("$clip"));
        on("ClipData.getItemCount", (o, a) -> ((List<?>) Fake.bag(o).get("$items")).size());
        on("ClipData.getItemAt", (o, a) -> ((List<?>) Fake.bag(o).get("$items")).get((Integer) a[0]));
        on("ClipData$Item.getUri", (o, a) -> Fake.bag(o).get("$uri"));
        on("BaseBundle.putString BaseBundle.putInt BaseBundle.putBoolean", (o, a) -> { Fake.bag(o).put((String) a[0], a[1]); return null; });
        on("BaseBundle.getString BaseBundle.getInt BaseBundle.getBoolean", (o, a) -> { Object v = Fake.bag(o).get(a[0]); return v == null && a.length > 1 ? a[1] : v; });
        on("Intent.putExtra", (o, a) -> { @SuppressWarnings("unchecked") Map<String, Object> m = (Map<String, Object>) Fake.bag(o).computeIfAbsent("$extras", k -> new HashMap<String, Object>()); m.put((String) a[0], a[1]); return o; });

        // ---- pictures
        on("Bitmap.createBitmap", (o, a) -> { if (a.length == 3 && a[0] instanceof Integer w && a[1] instanceof Integer h) return bitmap(new BufferedImage(w, h, BufferedImage.TYPE_INT_ARGB)); throw new UnsupportedOperationException("createBitmap"); });
        on("Bitmap.createScaledBitmap", (o, a) -> {
            BufferedImage s = im(a[0]), d = new BufferedImage((Integer) a[1], (Integer) a[2], BufferedImage.TYPE_INT_ARGB);
            java.awt.Graphics2D g = d.createGraphics();
            g.setRenderingHint(java.awt.RenderingHints.KEY_INTERPOLATION, (Boolean) a[3] ? java.awt.RenderingHints.VALUE_INTERPOLATION_BILINEAR : java.awt.RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR);
            g.drawImage(s, 0, 0, d.getWidth(), d.getHeight(), null); g.dispose();
            return bitmap(d);
        });
        on("Bitmap.copyPixelsFromBuffer", (o, a) -> {
            BufferedImage m = im(o);
            ByteBuffer b = ((ByteBuffer) a[0]).duplicate().order(ByteOrder.LITTLE_ENDIAN);
            if (b.remaining() < m.getWidth() * m.getHeight() * 2) throw new RuntimeException("Buffer not large enough for pixels");
            for (int y = 0; y < m.getHeight(); y++) for (int x = 0; x < m.getWidth(); x++) m.setRGB(x, y, 0xFF000000 | rgb(b.getShort() & 0xffff));
            ((ByteBuffer) a[0]).position(((ByteBuffer) a[0]).position() + m.getWidth() * m.getHeight() * 2);
            return null;
        });
        on("Bitmap.getWidth", (o, a) -> im(o).getWidth());
        on("Bitmap.getHeight", (o, a) -> im(o).getHeight());
        on("Bitmap.getPixel", (o, a) -> im(o).getRGB((Integer) a[0], (Integer) a[1]));
        on("Bitmap.compress", (o, a) -> {
            BufferedImage s = im(o);
            boolean jpg = a[0] == Bitmap.CompressFormat.JPEG;
            BufferedImage d = new BufferedImage(s.getWidth(), s.getHeight(), jpg ? BufferedImage.TYPE_INT_RGB : BufferedImage.TYPE_INT_ARGB);
            java.awt.Graphics2D g = d.createGraphics(); g.drawImage(s, 0, 0, null); g.dispose();
            return javax.imageio.ImageIO.write(d, jpg ? "jpg" : "png", (OutputStream) a[2]);
        });
        on("BitmapFactory.decodeFile", (o, a) -> { File f = new File((String) a[0]); return f.isFile() ? decoded(javax.imageio.ImageIO.read(f), a.length > 1 ? (BitmapFactory.Options) a[1] : null) : null; });
        on("BitmapFactory.decodeByteArray", (o, a) -> decoded(javax.imageio.ImageIO.read(new ByteArrayInputStream((byte[]) a[0], (Integer) a[1], (Integer) a[2])), null));
    }

    // ---- helpers for the above
    static final DisplayManager DM = new DisplayManager();
    static final InputManager IM = new InputManager();
    static final android.app.ActivityManager ACM = new android.app.ActivityManager();
    static final WindowManager WM = new WindowManager() {
        public Display getDefaultDisplay() { return displays.get(0).d; }
        public void removeViewImmediate(View v) {}
        public void addView(View v, ViewGroup.LayoutParams p) {}
        public void updateViewLayout(View v, ViewGroup.LayoutParams p) {}
        public void removeView(View v) {}
    };
    private static DisplayMetrics metrics(D d, DisplayMetrics m) { m.density = m.scaledDensity = d.density; m.densityDpi = Math.round(160 * d.density); m.widthPixels = d.w; m.heightPixels = d.h; return m; }
    @SuppressWarnings("unchecked") private static java.util.TreeMap<Integer, Integer> ints(Object o) { Thing t = (Thing) o; synchronized (t) { if (!(t.$get() instanceof java.util.TreeMap)) t.$set(new java.util.TreeMap<Integer, Integer>()); return (java.util.TreeMap<Integer, Integer>) t.$get(); } }
    private static void set(Rect r, Object[] a) { r.left = (Integer) a[0]; r.top = (Integer) a[1]; r.right = (Integer) a[2]; r.bottom = (Integer) a[3]; }
    private static Uri uri(String s) { Uri u = new Uri(); ((Thing) u).$set(s); return u; }
    private static Object range(int axis, float[] r) {
        if (r == null) return null;
        InputDevice.MotionRange m = new InputDevice.MotionRange();
        Fake.bag(m).put("$axis", axis); Fake.bag(m).put("$min", r[0]); Fake.bag(m).put("$max", r[1]);
        return m;
    }
    private static Object button(Object o, Object[] a, int which) { Dg s = of(o); s.words.put(which, (CharSequence) a[0]); if (a[1] != null) s.does.put(which, (DialogInterface.OnClickListener) a[1]); return o; }
    private static Bitmap bitmap(BufferedImage m) { Bitmap b = new Bitmap(); ((Thing) b).$set(m); return b; }
    private static BufferedImage im(Object o) { return (BufferedImage) ((Thing) o).$get(); }
    private static Bitmap decoded(BufferedImage m, BitmapFactory.Options p) {
        if (p != null) { p.outWidth = m == null ? -1 : m.getWidth(); p.outHeight = m == null ? -1 : m.getHeight(); if (p.inJustDecodeBounds) return null; }
        return m == null ? null : bitmap(m);
    }
    /** a view asked to be drawn again: its own drawing runs on the next frame with a canvas that shows nothing, so an error in it is seen */
    private static final Set<View> dirty = Collections.newSetFromMap(new IdentityHashMap<>());
    static final Canvas CANVAS = new Canvas();
    static void redraw(View v, long delay) {
        synchronized (dirty) { if (delay == 0 && !dirty.add(v)) return; }
        post(Phone.class, () -> { synchronized (dirty) { dirty.remove(v); } if (seen(v) && V.of(v).w() > 0 && V.of(v).h() > 0) { Canvas c = show.canvas(v); v.onDraw(c); show.drawn(v, c); drawn++; } }, Math.max(16, delay));
    }
    static volatile long drawn;

    /** a text box's text */
    static final class Ed implements android.text.Editable {
        private final StringBuilder b;
        Ed(CharSequence s) { b = new StringBuilder(s); }
        public int length() { return b.length(); }
        public char charAt(int i) { return b.charAt(i); }
        public CharSequence subSequence(int s, int e) { return b.subSequence(s, e); }
        @Override public String toString() { return b.toString(); }
        public android.text.Editable replace(int s, int e, CharSequence t, int ts, int te) { b.replace(s, e, t.subSequence(ts, te).toString()); return this; }
        public android.text.Editable replace(int s, int e, CharSequence t) { b.replace(s, e, t.toString()); return this; }
        public android.text.Editable insert(int w, CharSequence t, int s, int e) { b.insert(w, t.subSequence(s, e)); return this; }
        public android.text.Editable insert(int w, CharSequence t) { b.insert(w, t); return this; }
        public android.text.Editable delete(int s, int e) { b.delete(s, e); return this; }
        public android.text.Editable append(CharSequence t) { b.append(t); return this; }
        public android.text.Editable append(CharSequence t, int s, int e) { b.append(t, s, e); return this; }
        public android.text.Editable append(char c) { b.append(c); return this; }
        public void clear() { b.setLength(0); }
        public void clearSpans() {}
        public void setFilters(android.text.InputFilter[] f) {}
        public android.text.InputFilter[] getFilters() { return new android.text.InputFilter[0]; }
        public void getChars(int s, int e, char[] d, int at) { b.getChars(s, e, d, at); }
        public void setSpan(Object w, int s, int e, int f) {}
        public void removeSpan(Object w) {}
        @SuppressWarnings("unchecked") public <T> T[] getSpans(int s, int e, Class<T> t) { return (T[]) java.lang.reflect.Array.newInstance(t, 0); }
        public int getSpanStart(Object t) { return -1; }
        public int getSpanEnd(Object t) { return -1; }
        public int getSpanFlags(Object t) { return 0; }
        public int nextSpanTransition(int s, int l, Class t) { return l; }
    }

    // ---- the activity's life
    static boolean front;
    static void life(String what) {
        switch (what) {
            case "create" -> {
                mainWin = window(act, displays.get(0), act);
                Bundle b = null; JSONObject was = cfg.optJSONObject("saved");   // made again by Android, after it needed the memory: what the app had kept, and the picker's answer
                if (was != null) { b = new Bundle(); for (Iterator<String> i = was.keys(); i.hasNext();) { String k = i.next(); Fake.bag(b).put(k, was.opt(k)); } }
                act.onCreate(b);
                act.onStart();
                mainWin.shown = true; wins.add(mainWin);
                JSONObject r = cfg.optJSONObject("result");
                if (r != null) answered(r);
                act.onResume(); front = true;
                askLayout();
                post(Phone.class, () -> act.onWindowFocusChanged(true), 30);
            }
            case "pause" -> { if (!front) return; front = false; act.onPause(); act.onStop(); act.onWindowFocusChanged(false); }
            case "resume" -> { if (front) return; front = true; act.onStart(); act.onResume(); post(Phone.class, () -> act.onWindowFocusChanged(true), 30); }
            case "destroy" -> { if (front) { front = false; act.onPause(); act.onStop(); } act.onDestroy(); if (!ears.isEmpty()) fault("Activity has leaked IntentReceiver " + ears.keySet(), null); mainWin.shown = false; wins.remove(mainWin); for (GL g : new ArrayList<>(GL.all)) g.look(); over = true; }
            case "again" -> {                                               // Android closes the screen and makes it anew in the same process, as it may while another app's page (its file picker) is up.
                Bundle b = new Bundle();                                    // Left as it is before the answer comes: the command "result" brings it back to the front
                if (front) { front = false; act.onPause(); act.onStop(); act.onWindowFocusChanged(false); }
                act.onSaveInstanceState(b);
                act.onDestroy(); if (!ears.isEmpty()) fault("Activity has leaked IntentReceiver " + ears.keySet(), null);
                mainWin.shown = false; wins.remove(mainWin); for (GL g : new ArrayList<>(GL.all)) g.look();
                try { act = act.getClass().getDeclaredConstructor().newInstance(); } catch (ReflectiveOperationException e) { throw new RuntimeException(e); }
                mainWin = window(act, displays.get(0), act);
                act.onCreate(b);
                mainWin.shown = true; wins.add(mainWin);
                askLayout();
            }
            case "focus off" -> act.onWindowFocusChanged(false);
            case "focus on" -> act.onWindowFocusChanged(true);
            default -> throw new IllegalArgumentException(what);
        }
    }
    static volatile boolean over;
    static void turn(int w, int h) {                                    // the main display changes size (a turn, a fold)
        D d = displays.get(0);
        d.w = w; d.h = h; mainWin.w = w; mainWin.h = h;
        askLayout();
        act.onConfigurationChanged(new android.content.res.Configuration());
    }
    static JSONObject tree(View x) throws Exception {
        V s = V.of(x);
        JSONObject o = new JSONObject().put("c", x.getClass().getSimpleName()).put("x", s.l).put("y", s.t).put("w", s.w()).put("h", s.h()).put("on", s.vis == View.VISIBLE);
        Win w = winOf(x);
        if (w != null && w.focus == x) o.put("focus", true);
        if (s.text.length() > 0) o.put("text", s.text.toString());
        W web = web(x);
        if (web != null) o.put("web", web.id);
        if (!s.kids.isEmpty()) { JSONArray a = new JSONArray(); for (View k : s.kids) a.put(tree(k)); o.put("kids", a); }
        return o;
    }
}
