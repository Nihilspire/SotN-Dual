package fake;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.widget.EditText;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import org.json.JSONArray;
import org.json.JSONObject;

import java.awt.image.BufferedImage;
import java.io.File;
import java.io.IOException;
import java.lang.reflect.Array;
import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.*;

/**
 * Starts the app on the phone (Phone) and answers on 127.0.0.1: the pages' calls to their Java objects (/js/WEB/OBJECT/METHOD, one at a time on a
 * thread called JavaBridge as on Android), the JavaScript the app wants run in them (/ev/WEB, waits), and the test's own commands (/do).
 *   java ... fake.Server config.json     prints READY and the port; ends when its input closes
 */
public final class Server {
    private static final ExecutorService BRIDGE = Executors.newSingleThreadExecutor(r -> { Thread t = new Thread(r, "JavaBridge"); t.setDaemon(true); return t; });
    private static final Map<String, Method> methods = new ConcurrentHashMap<>();
    static final Map<String, Integer> asked = new ConcurrentSkipListMap<>();       // how often each bridge method was called

    public static void main(String[] a) throws Exception {
        JSONObject c = new JSONObject(Files.readString(Path.of(a[0])));
        Phone.cfg = c;
        Phone.home = new File(c.getString("home"));
        Phone.assets = new File(c.getString("assets"));
        Phone.pkg = c.getString("package");
        Phone.storage = c.optBoolean("storage", true);
        Thread.setDefaultUncaughtExceptionHandler((t, x) -> Phone.fault("uncaught on " + t.getName(), x));
        JSONObject b = c.optJSONObject("build");
        build("MANUFACTURER", b, "Test"); build("MODEL", b, "PC"); build("BRAND", b, "test"); build("DEVICE", b, "pc"); build("PRODUCT", b, "pc"); build("BOARD", b, "pc"); build("HARDWARE", b, "pc"); build("DISPLAY", b, "test");
        Build.SUPPORTED_ABIS = new String[] { "x86_64" };
        Build.VERSION.SDK_INT = c.optInt("sdk", 33);
        Build.VERSION.RELEASE = c.optString("android", "13");
        Build.VERSION.SECURITY_PATCH = "";
        Phone.install();
        if (c.has("show")) Phone.show = (Phone.Show) Class.forName("fake." + c.getString("show")).getDeclaredConstructor().newInstance();
        JSONArray d = c.optJSONArray("displays");
        for (int i = 0; i < d.length(); i++) Phone.displays.add(Phone.display(d.getJSONObject(i)));
        JSONArray p = c.optJSONArray("pads");
        for (int i = 0; p != null && i < p.length(); i++) Phone.pads.add(Phone.pad(p.getJSONObject(i)));
        HttpServer s = HttpServer.create(new InetSocketAddress("127.0.0.1", c.optInt("port", 0)), 100);
        s.setExecutor(Executors.newCachedThreadPool(r -> { Thread t = new Thread(r, "http"); t.setDaemon(true); return t; }));
        s.createContext("/", Server::answer);
        s.start();
        Phone.main = new Thread(Phone::loop, "main");
        Phone.main.start();
        Phone.onMain(() -> {
            Phone.act = (Activity) Class.forName(c.getString("activity")).getDeclaredConstructor().newInstance();
            Phone.life("create");
            return null;
        }, 60000);
        System.out.println("READY " + s.getAddress().getPort());
        System.out.flush();
        while (System.in.read() >= 0) { }
        Runtime.getRuntime().halt(0);
    }
    private static void build(String f, JSONObject b, String d) throws Exception { Build.class.getField(f).set(null, b == null ? d : b.optString(f, d)); }

    private static void answer(HttpExchange x) throws IOException {
        String out;
        int code = 200;
        if (Phone.show.http(x)) return;
        try {
            String[] p = x.getRequestURI().getPath().split("/");
            String body = new String(x.getRequestBody().readAllBytes(), StandardCharsets.UTF_8);
            out = switch (p[1]) {
                case "js" -> js(Integer.parseInt(p[2]), p[3], p[4], new JSONArray(body));
                case "ev" -> ev(Integer.parseInt(p[2]), x.getRequestURI().getQuery());
                case "do" -> { Object r = command(new JSONObject(body)); yield new JSONObject().put("v", JSONObject.wrap(r)).toString(); }
                default -> throw new IOException("no " + p[1]);
            };
        } catch (Throwable t) {
            code = 500;
            Throwable r = t;
            while (r.getCause() != null) r = r.getCause();
            out = r.getClass().getSimpleName() + ": " + r.getMessage();
        }
        byte[] b = out.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().add("Access-Control-Allow-Origin", "*");
        x.getResponseHeaders().add("Content-Type", "text/plain; charset=utf-8");
        try { x.sendResponseHeaders(code, b.length == 0 ? -1 : b.length); if (b.length > 0) x.getResponseBody().write(b); } catch (IOException gone) { /* the page went away */ }
        x.close();
    }

    // ---- the pages
    private static Phone.W web(int id) throws IOException { for (Phone.W w : Phone.webs.toArray(new Phone.W[0])) if (w.id == id && !w.dead) return w; throw new IOException("no such page any more"); }

    /**
     * what the app wants run, in order; waits up to 20 s for some. doc: when the document that asks was born. One that is loaded over another leaves the other's question
     * standing here, and that one would take what is meant for the new one and lose it. So only the youngest gets anything.
     */
    private static String ev(int id, String doc) throws Exception {
        Phone.W w;
        try { w = web(id); } catch (IOException gone) { return "null"; }
        JSONArray a = new JSONArray();
        double born = doc == null ? 0 : Double.parseDouble(doc);
        synchronized (w) { if (born > w.doc) w.doc = born; }
        for (long end = System.nanoTime() + 20_000_000_000L; a.length() == 0 && System.nanoTime() < end; ) {
            synchronized (w) { if (born < w.doc) { w.wait(100); continue; } }
            String s = w.say.poll(100, TimeUnit.MILLISECONDS);
            if (s == null) continue;
            synchronized (w) { if (born < w.doc) { w.say.addFirst(s); continue; } }
            a.put(s);
            while ((s = w.say.poll()) != null) a.put(s);
        }
        return a.toString();
    }

    private static String js(int id, String iface, String name, JSONArray a) throws Exception {
        Phone.W w = web(id);
        Object o = w.js.get(iface);
        if (o == null) throw new IOException("no object " + iface);
        String k = o.getClass().getName() + '.' + name + '/' + a.length();
        asked.merge(iface + '.' + name, 1, Integer::sum);
        Method m = methods.get(k);
        if (m == null) {
            for (Method q : o.getClass().getMethods()) if (q.getName().equals(name) && q.getParameterCount() == a.length() && q.isAnnotationPresent(JavascriptInterface.class)) m = q;
            if (m == null) { Phone.fault("the page called " + iface + '.' + name + " with " + a.length() + " arguments: there is no such method", null); throw new IOException("Method not found"); }
            m.setAccessible(true);
            methods.put(k, m);
        }
        Object[] v = new Object[a.length()];
        for (int i = 0; i < v.length; i++) v[i] = arg(a.get(i), m.getParameterTypes()[i], iface + '.' + name);
        final Method q = m;
        try {
            Object r = BRIDGE.submit(() -> q.invoke(o, v)).get();
            return q.getReturnType() == void.class ? "{\"u\":1}" : new JSONObject().put("v", r == null ? JSONObject.NULL : r).toString();
        } catch (ExecutionException e) {
            Throwable t = e.getCause() instanceof InvocationTargetException i ? i.getCause() : e.getCause();
            Phone.fault("in " + iface + '.' + name, t);
            throw new IOException("Java exception was raised during method invocation");
        }
    }
    /** a JavaScript value as the method wants it; one of the wrong kind is what a slip in the page looks like */
    private static Object arg(Object v, Class<?> t, String where) {
        if (v instanceof JSONObject j && j.has("undefined")) { Phone.fault(where + " was given undefined", null); return t == String.class ? "undefined" : t == boolean.class ? false : t == int.class ? (Object) 0 : t == double.class ? (Object) Double.NaN : null; }
        if (v == JSONObject.NULL) { if (t.isPrimitive()) { Phone.fault(where + " was given null for a number or a yes/no", null); return t == boolean.class ? (Object) false : t == int.class ? (Object) 0 : t == double.class ? (Object) 0.0 : (Object) 0L; } return null; }
        if (t == String.class) return v instanceof Double d && d == Math.rint(d) ? Long.toString(d.longValue()) : v.toString();
        if (t == boolean.class) { if (v instanceof Boolean) return v; Phone.fault(where + " was given " + v + " for a yes/no", null); return false; }
        if (!(v instanceof Number)) { Phone.fault(where + " was given " + v + " for a number", null); v = 0; }
        Number n = (Number) v;
        return t == int.class ? (Object) (int) n.doubleValue() : t == long.class ? (Object) (long) n.doubleValue() : t == float.class ? (Object) n.floatValue() : (Object) n.doubleValue();
    }

    // ---- the test's commands
    static Object command(JSONObject c) throws Exception {
        String what = c.getString("c");
        switch (what) {                                                        // the ones that don't need the main thread
            case "get": return field(c.getString("f"));
            case "faults": return Phone.faults.toArray();
            case "past": { Object[] r = Phone.past.toArray(); if (c.optBoolean("clear")) Phone.past.clear(); return r; }
            case "toasts": { Object[] r = Phone.toasts.toArray(); if (c.optBoolean("clear")) Phone.toasts.clear(); return r; }
            case "slow": return Phone.slow.toArray();
            case "log": return Phone.log.toArray();
            case "plain": return Fake.plain.toArray();
            case "asked": return new JSONObject(asked);
            case "stacks": return Phone.stacks();
            case "question": { JSONObject q = Phone.asked1; if (c.optBoolean("clear")) Phone.asked1 = null; return q; }
            case "prefs": return new JSONObject(Phone.act.getSharedPreferences(c.getString("name"), 0).getAll());
            case "ram": return hex((byte[]) nativ("readRam", new Class<?>[] { int.class, int.class }, (int) (long) c.optLong("a", 0), c.optInt("n", 4)));
            case "poke": return nativ("writeRam", new Class<?>[] { int.class, byte[].class }, (int) (long) c.optLong("a", 0), HexFormat.of().parseHex(c.getString("h")));
            case "sent": return pad();
            case "native": return nativ(c.getString("m"), new Class<?>[0]);
            case "frame": return frame(c);
            case "sound": { long w = 0, u = 0; for (Phone.Au s : Phone.Au.all.toArray(new Phone.Au[0])) { s.head(); w += s.written; u += s.under; } return new JSONObject().put("tracks", Phone.Au.all.size()).put("written", w).put("under", u); }
            case "player": {                                                             // every MediaPlayer made, the last one last; near: its time runs on to so many ms before the end
                if (c.has("near") && !Phone.Mp.all.isEmpty()) Phone.Mp.all.get(Phone.Mp.all.size() - 1).near(c.getInt("near"));
                JSONArray a = new JSONArray(); for (Phone.Mp m : Phone.Mp.all.toArray(new Phone.Mp[0])) a.put(m.json()); return a;
            }
            case "show": return Phone.show.command(c.getString("do"), c);
            case "exit": new Thread(() -> { try { Thread.sleep(50); } catch (InterruptedException ignored) {} Runtime.getRuntime().halt(0); }).start(); return true;
            default:
        }
        return Phone.onMain(() -> onMain(what, c), c.optInt("wait", 30000));
    }
    private static Object onMain(String what, JSONObject c) throws Exception {
        switch (what) {
            case "idle": return Phone.waiting();
            case "card": {                                                               // an achievement's card over the game, as RetroAchievements' part of the app asks for one
                Field f = Phone.act.getClass().getDeclaredField("cards"); f.setAccessible(true); Object v = f.get(Phone.act); Method m = v.getClass().getDeclaredMethod("show", String.class, String.class, String.class, String.class); m.setAccessible(true);
                m.invoke(v, c.getString("head"), c.getString("title"), c.getString("desc"), c.has("image") ? c.getString("image") : null); return true;
            }
            case "storage": Phone.storage = c.optBoolean("yes"); return true;            // allowed, or not, in Android's settings
            case "docs": Phone.cfg.put("docs", c.getJSONObject("map")); return true;     // what content addresses stand for (Phone.doc)
            case "vols": Phone.cfg.put("vols", c.getJSONArray("ids")); return true;      // a card put in, or taken out
            case "drives": Phone.cfg.put("drives", c.getJSONArray("ids")); return true;  // the same for a drive that apps can't read
            case "volstate": Phone.volState.put(c.getString("id"), c.getString("state")); return true;   // what Android says of a card: mounted, ejecting, unmounted
            case "say": return Phone.say(c.getString("a"), c.getString("uri"), c.has("uuid") ? c.getString("uuid") : null);   // Android's message about a card, to the apps that listen
            case "asks": return Phone.asks;
            case "set": {                                                                // a number or a yes/no of the app's, for what a test can't wait for (the five-minute save)
                Field f = Phone.act.getClass().getDeclaredField(c.getString("f"));
                f.setAccessible(true);
                if (f.getType() == boolean.class) f.setBoolean(Phone.act, c.optBoolean("v")); else if (f.getType() == int.class) f.setInt(Phone.act, c.getInt("v")); else f.setLong(Phone.act, c.optLong("v", 0));
                return true;
            }
            case "webs": {
                JSONArray a = new JSONArray();
                for (Phone.W w : Phone.webs.toArray(new Phone.W[0])) {
                    if (w.dead || w.gen == 0) continue;
                    JSONObject o = new JSONObject().put("id", w.id).put("gen", w.gen).put("url", w.url), js = new JSONObject();
                    for (Map.Entry<String, Object> e : w.js.entrySet()) {
                        TreeSet<String> n = new TreeSet<>();
                        for (Method m : e.getValue().getClass().getMethods()) if (m.isAnnotationPresent(JavascriptInterface.class)) n.add(m.getName());
                        js.put(e.getKey(), new JSONArray(n));
                    }
                    Phone.V v = Phone.V.of(w.v);
                    Phone.Win in = Phone.winOf(w.v);
                    int[] at = new int[2];
                    w.v.getLocationOnScreen(at);
                    a.put(o.put("js", js).put("w", v.w()).put("h", v.h()).put("x", at[0]).put("y", at[1]).put("density", in == null ? 2 : in.d.density).put("display", in == null ? -1 : in.d.id)
                            .put("seen", Phone.seen(w.v)).put("focus", in != null && in.focus == w.v));
                }
                return a;
            }
            case "key": {
                Integer k = Phone.CODES.get(c.getString("k"));
                if (k == null) throw new IOException("no key " + c.getString("k"));
                return Phone.key(k, c.optBoolean("down", true) ? KeyEvent.ACTION_DOWN : KeyEvent.ACTION_UP, c.optInt("repeat", 0), 0);
            }
            case "axes": return Phone.motion(c.getJSONObject("to"));
            case "touch": {
                Phone.Win w = null;
                for (Phone.Win q : Phone.wins) if (q.shown && q.d.id == c.optInt("display", 0)) w = q;
                if (w == null) throw new IOException("no window on display " + c.optInt("display", 0));
                JSONArray p = c.getJSONArray("p");
                int n = p.length();
                int[] ids = new int[n]; float[] x = new float[n], y = new float[n];
                for (int i = 0; i < n; i++) { JSONArray q = (JSONArray) p.get(i); ids[i] = q.getInt(0); x[i] = (float) q.optDouble(1, 0); y[i] = (float) q.optDouble(2, 0); }
                Phone.webTouch = null;
                String t = c.getString("t");
                boolean did = Phone.touch(w, t.equals("down") ? MotionEvent.ACTION_DOWN : t.equals("up") ? MotionEvent.ACTION_UP : t.equals("move") ? MotionEvent.ACTION_MOVE : t.equals("down2") ? MotionEvent.ACTION_POINTER_DOWN
                        : t.equals("up2") ? MotionEvent.ACTION_POINTER_UP : MotionEvent.ACTION_CANCEL, c.optInt("i", 0), ids, x, y);
                return new JSONObject().put("did", did).put("web", Phone.webTouch == null ? JSONObject.NULL : Phone.webTouch);
            }
            case "pad": if (c.has("add")) Phone.addPad(c.getJSONObject("add")); else Phone.removePad(c.getInt("remove")); return true;
            case "display": if (c.has("add")) Phone.addDisplay(c.getJSONObject("add")); else Phone.removeDisplay(c.getInt("remove")); return true;
            case "turn": Phone.turn(c.getInt("w"), c.getInt("h")); return true;
            case "life": Phone.life(c.getString("to")); return true;
            case "keep": { android.os.Bundle b = new android.os.Bundle(); Phone.act.onSaveInstanceState(b); return new JSONObject(new HashMap<>(Fake.bag(b))); }   // what the app would find again
            case "permit": {
                Phone.storage = c.optBoolean("yes");
                JSONArray p = Phone.asked1.getJSONArray("permission");
                String[] n = new String[p.length()]; int[] r = new int[n.length];
                for (int i = 0; i < n.length; i++) { n[i] = p.getString(i); r[i] = Phone.storage ? 0 : -1; }
                Phone.act.onRequestPermissionsResult(Phone.asked1.getInt("code"), n, r);
                return true;
            }
            case "result": {
                boolean away = !Phone.front;                                                // back from the picker: Android gives the answer before onResume
                if (away) Phone.act.onStart();
                Phone.answered(c);
                if (away) { Phone.front = true; Phone.act.onResume(); Phone.post(Phone.class, () -> Phone.act.onWindowFocusChanged(true), 30); }
                return true;
            }
            case "tree": { JSONArray a = new JSONArray(); for (Phone.Win w : Phone.wins) a.put(new JSONObject().put("display", w.d.id).put("root", Phone.tree(w.decor)).put("focus", w.focus == null ? "" : w.focus.getClass().getSimpleName())); return a; }
            case "box": {
                if (Phone.dialog == null) return null;
                Phone.Dg s = Phone.of(Phone.dialog);
                return new JSONObject().put("title", s.title.toString()).put("text", s.msg.toString()).put("buttons", new JSONObject(s.words)).put("view", s.view == null ? JSONObject.NULL : Phone.tree(s.view));
            }
            case "press": Phone.press(Phone.dialog, c.getInt("b")); return true;
            case "type": { int n = c.getInt("i"); for (Object k : Phone.V.of(((Phone.Dg) Phone.of(Phone.dialog)).view).kids) if (k instanceof EditText && n-- == 0) { ((EditText) k).setText(c.getString("text")); return true; } return false; }   // the i-th text field
            case "console": {
                Phone.W w = web(c.getInt("web"));
                ConsoleMessage m = new ConsoleMessage(c.getString("s"), c.optString("src"), c.optInt("line", 0), ConsoleMessage.MessageLevel.ERROR);
                Fake.bag(m).put("message", c.getString("s"));
                return w.chrome != null && w.chrome.onConsoleMessage(m);
            }
            default: throw new IOException("no command " + what);
        }
    }

    private static native int[] pad();          // glue.c
    private static Object nativ(String name, Class<?>[] t, Object... a) throws Exception {
        Method m = Class.forName(Phone.pkg + ".Native").getDeclaredMethod(name, t);
        m.setAccessible(true);
        return m.invoke(null, a);
    }
    private static String hex(byte[] b) { return b == null ? null : HexFormat.of().formatHex(b); }

    /** the newest picture given to GL: its size, how light it is (0-255), a hash; f writes it as a PNG */
    private static Object frame(JSONObject c) throws Exception {
        BufferedImage m = Phone.picture();
        if (m == null) return null;
        long sum = 0, h = 1469598103934665603L;
        for (int y = 0; y < m.getHeight(); y++) for (int x = 0; x < m.getWidth(); x++) { int p = m.getRGB(x, y) & 0xffffff; sum += (p >> 16) * 299 + (p >> 8 & 255) * 587 + (p & 255) * 114; h = (h ^ p) * 1099511628211L; }
        if (c.has("f")) javax.imageio.ImageIO.write(m, "png", new File(c.getString("f")));
        return new JSONObject().put("w", m.getWidth()).put("h", m.getHeight()).put("n", Phone.pics).put("light", sum / 1000.0 / m.getWidth() / m.getHeight()).put("hash", Long.toHexString(h));
    }

    /** a value inside the app, by the names of its fields from the activity down: "emu.fastForward" */
    static Object field(String path) throws Exception {
        Object o = Phone.act;
        for (String n : path.split("\\.")) {
            if (o == null) return null;
            Class<?> k = o.getClass();
            Field f = null;
            while (k != null && f == null) { try { f = k.getDeclaredField(n); } catch (NoSuchFieldException e) { k = k.getSuperclass(); } }
            if (f == null) throw new IOException("no field " + n + " in " + path);
            f.setAccessible(true);
            o = f.get(o);
        }
        if (o == null || o instanceof Boolean || o instanceof Number || o instanceof String) return o;
        if (o instanceof android.graphics.Bitmap) {                                             // a picture: as a page would have it
            java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream(); javax.imageio.ImageIO.write((BufferedImage) ((Thing) o).$get(), "png", b);
            return "data:image/png;base64," + java.util.Base64.getEncoder().encodeToString(b.toByteArray());
        }
        if (o.getClass().isArray()) { JSONArray a = new JSONArray(); for (int i = 0; i < Math.min(5000, Array.getLength(o)); i++) a.put(JSONObject.wrap(Array.get(o, i))); return a; }
        if (o instanceof Collection || o instanceof Map) return JSONObject.wrap(o);
        return o.getClass().getSimpleName();
    }
}
