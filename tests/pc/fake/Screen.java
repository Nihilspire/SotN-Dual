package fake;

import android.graphics.*;
import android.opengl.GLSurfaceView;
import android.view.View;
import android.webkit.WebView;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.awt.AlphaComposite;
import java.awt.BasicStroke;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.LinearGradientPaint;
import java.awt.RenderingHints;
import java.awt.Shape;
import java.awt.font.FontRenderContext;
import java.awt.font.GlyphVector;
import java.awt.geom.AffineTransform;
import java.awt.geom.Ellipse2D;
import java.awt.geom.Rectangle2D;
import java.awt.geom.RoundRectangle2D;
import java.awt.image.BufferedImage;
import java.awt.image.DataBufferInt;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.lang.reflect.Field;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.*;
import java.util.concurrent.TimeUnit;

/**
 * What the phone's screens show, in the device's own pixels (tests/pc). Every view of the app that shows something is a layer, in the order Android draws them:
 *   gl     the game's picture: a real driver's (Gl), or the app's GL calls for the window to play back (Tape, Wire)
 *   web    a page; it runs in a browser, and whoever puts the screens together has its picture
 *   pic    what a view drew itself: Android's Canvas and Paint, done with Java2D; or a TextView's text
 *   fill   a plain colour
 * The command "show" {do: "shot", to: folder} writes the ones that are here as raw RGBA files and lists all; the window gets the same as it changes.
 * Android's own boxes and toasts are only named: they look different on every device.
 */
public final class Screen extends Phone.Show {
    static Screen it;
    private final Wire wire;

    public Screen() throws Exception {
        it = this;
        drawing();
        wire = Gl.TAPE ? new Wire(Phone.cfg.optInt("wire", 0)) : null;
    }

    // ================================================================ the game's picture
    private final Object lock = new Object();
    private boolean want;
    private ByteBuffer shot;
    private int shotW, shotH;
    private static void check(String what, int r) throws Exception { if (r != 0) throw new IOException("GL " + what + ": " + r); }
    @Override void open(Phone.GL g) throws Exception { if (Gl.TAPE) { Tape.wipe(); Tape.op(0); Tape.must = true; } else check("open", Gl.open()); }
    @Override void size(Phone.GL g, int w, int h) throws Exception { if (!Gl.TAPE) check("size", Gl.size(Math.max(1, w), Math.max(1, h))); }
    @Override void close(Phone.GL g) { if (!Gl.TAPE) Gl.close(); }
    @Override void frame(Phone.GL g, int w, int h) throws Exception {
        if (Gl.TAPE) { wire.gl(w, h); return; }
        boolean stop = Film.frame(w, h);
        synchronized (lock) {
            if (!want && !stop) return;
            if (shot == null || shot.capacity() < w * h * 4) shot = ByteBuffer.allocateDirect(w * h * 4).order(ByteOrder.nativeOrder());
            int e = Gl.read(w, h, shot);
            if (e != 0) Phone.fault("GL error " + Integer.toHexString(e), null);
            shotW = w; shotH = h; want = false;
            lock.notifyAll();
        }
        if (stop) Film.hold();
    }
    /** the GL view's next frame into a file of raw RGBA; {w, h}, or null when nothing is drawn */
    private int[] gl(File to) throws Exception {
        synchronized (lock) {
            want = Film.held < 0;                                 // a recording that stands still at a frame: that frame is here already
            long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(5);
            while (want) { long left = (end - System.nanoTime()) / 1000000; if (left <= 0) { want = false; return null; } lock.wait(left); }
            ByteBuffer b = shot.duplicate(); b.clear().limit(shotW * shotH * 4);
            try (FileOutputStream o = new FileOutputStream(to)) { while (b.hasRemaining()) o.getChannel().write(b); }
            return new int[] { shotW, shotH };
        }
    }
    /** the GL view starts afresh, as after the app was away: its thread ends, and a new one makes everything again */
    static void again() { for (Phone.GL g : new ArrayList<>(Phone.GL.all)) if (!g.paused) { g.paused = true; g.look(); g.paused = false; g.look(); } }

    // ================================================================ the layers
    /** what a view drew last: its picture, a number that goes up with each, and the part that isn't empty */
    static final class Pic { final int id; BufferedImage im; int n, x, y, w, h; Pic(int id) { this.id = id; } }
    private final Map<View, Pic> pics = new IdentityHashMap<>();
    private int ids;
    List<Pic> all() { return new ArrayList<>(pics.values()); }
    private Pic pic(View v) { return pics.computeIfAbsent(v, k -> new Pic(++ids)); }
    private final Map<Class<?>, Boolean> own = new HashMap<>();
    /** whether a view draws itself: its class, or one above that is the app's, has an onDraw */
    private boolean draws(View v) {
        return own.computeIfAbsent(v.getClass(), k -> { for (Class<?> c = k; !c.getName().startsWith("android."); c = c.getSuperclass()) try { c.getDeclaredMethod("onDraw", Canvas.class); return true; } catch (NoSuchMethodException e) { /* one above */ } return false; });
    }
    @Override Canvas canvas(View v) {
        Phone.V s = Phone.V.of(v);
        Canvas c = new Canvas();
        ((Thing) c).$set(new Cv(new BufferedImage(Math.max(1, s.w()), Math.max(1, s.h()), BufferedImage.TYPE_INT_ARGB)));
        return c;
    }
    @Override void drawn(View v, Canvas c) {
        Pic p = pic(v);
        Cv k = (Cv) ((Thing) c).$get();
        boolean was = p.w > 0;
        p.im = k.im; p.n++;
        bounds(p, k.any);
        if (was || p.w > 0) { if (wire != null) wire.pic(p); if (was != p.w > 0) moved(); }
    }
    private static void bounds(Pic p, boolean any) {
        p.x = p.y = p.w = p.h = 0;
        if (!any) return;
        int W = p.im.getWidth(), H = p.im.getHeight(), x0 = W, y0 = H, x1 = -1, y1 = -1;
        int[] d = ((DataBufferInt) p.im.getRaster().getDataBuffer()).getData();
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) if (d[y * W + x] >>> 24 != 0) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; y1 = y; }
        if (x1 >= 0) { p.x = x0; p.y = y0; p.w = x1 - x0 + 1; p.h = y1 - y0 + 1; }
    }
    private static int color(Phone.V s, String k) { Object c = s.bag().get(k); return c instanceof Integer i ? i : 0; }
    private void walk(View v, int x, int y, int W, int H, float alpha, JSONArray a) throws Exception {
        Phone.V s = Phone.V.of(v);
        if (s.vis != View.VISIBLE || s.w() <= 0 || s.h() <= 0) return;
        x += s.l; y += s.t;
        if (x >= W || y >= H || x + s.w() <= 0 || y + s.h() <= 0) return;
        if (s.bag().get("Alpha") instanceof Float f) alpha *= f;
        if (alpha <= 0) return;
        int back = color(s, "BackgroundColor");
        JSONObject o = new JSONObject().put("x", x).put("y", y).put("w", s.w()).put("h", s.h());
        if (alpha < 1) o.put("alpha", alpha);
        if (v instanceof WebView) a.put(o.put("k", "web").put("id", Phone.web(v).id).put("clear", s.bag().containsKey("BackgroundColor") && back >>> 24 == 0));
        else if (v instanceof GLSurfaceView) a.put(o.put("k", "gl"));
        else {
            if (back >>> 24 != 0) a.put(new JSONObject(o.toString()).put("k", "fill").put("c", Integer.toHexString(back)));
            if (v instanceof TextView && s.text.length() > 0) {
                Pic p = pic(v);
                String is = s.text + "|" + s.w() + "x" + s.h() + "|" + color(s, "TextColor");
                if (!is.equals(s.bag().get("$drawn"))) { s.bag().put("$drawn", is); p.im = words((TextView) v, s); p.n++; bounds(p, true); if (wire != null) wire.pic(p); }
                if (p.w > 0) a.put(o.put("k", "pic").put("id", p.id).put("n", p.n));
            } else if (draws(v)) {
                Pic p = pic(v);
                if (p.im == null || p.im.getWidth() != s.w() || p.im.getHeight() != s.h()) { if (p.im == null) p.im = new BufferedImage(1, 1, BufferedImage.TYPE_INT_ARGB); Phone.redraw(v, 0); }   // a new size: Android has it drawn again
                if (p.w > 0) a.put(o.put("k", "pic").put("id", p.id).put("n", p.n));
            }
        }
        for (View k : s.kids.toArray(new View[0])) walk(k, x, y, W, H, alpha, a);
    }
    /** on the main thread: each display with its layers, from the back to the front */
    JSONObject layers() throws Exception {
        JSONArray ds = new JSONArray();
        for (Phone.D d : Phone.displays.toArray(new Phone.D[0])) {
            JSONArray a = new JSONArray();
            for (Phone.Win w : Phone.wins.toArray(new Phone.Win[0])) if (w.shown && w.d == d) walk(w.decor, 0, 0, d.w, d.h, 1, a);
            ds.put(new JSONObject().put("id", d.id).put("w", d.w).put("h", d.h).put("density", d.density).put("layers", a));
        }
        JSONObject r = new JSONObject().put("displays", ds).put("device", Phone.cfg.optString("hand"));
        if (Phone.dialog != null) {
            Phone.Dg s = Phone.of(Phone.dialog);
            JSONArray f = new JSONArray(), b = new JSONArray();
            if (s.view != null) fields(s.view, f);
            for (Map.Entry<Integer, CharSequence> e : s.words.entrySet()) b.put(new JSONObject().put("b", (int) e.getKey()).put("text", e.getValue().toString()));
            r.put("box", new JSONObject().put("title", s.title.toString()).put("text", s.msg.toString()).put("fields", f).put("buttons", b));
        } else if (wants != null) {
            boolean dir = wants.optString("action").endsWith("_TREE");
            JSONArray b = new JSONArray();
            if (!dir) b.put(new JSONObject().put("b", 1).put("text", "OPEN"));
            r.put("box", new JSONObject().put("pick", true).put("title", "Android's file picker").put("buttons", b.put(new JSONObject().put("b", 0).put("text", "CANCEL")))
                    .put("text", dir ? "Here the app asks for a folder. This window can't give it one." : "Here the app asks for a file. Type or paste the path of one on this PC.")
                    .put("fields", dir ? new JSONArray() : new JSONArray().put(new JSONObject().put("edit", true).put("hint", "C:\\folder\\file").put("text", ""))));
        }
        return r;
    }
    private static void fields(View v, JSONArray a) throws Exception {
        Phone.V s = Phone.V.of(v);
        if (v instanceof android.widget.EditText) a.put(new JSONObject().put("edit", true).put("hint", String.valueOf(s.bag().getOrDefault("Hint", ""))).put("text", s.text.toString()));
        else if (v instanceof TextView && s.text.length() > 0) a.put(new JSONObject().put("text", s.text.toString()));
        for (View k : s.kids) fields(k, a);
    }
    // ---- Android's file picker, for the window: it covers the app as on a device, and hands back the address of a file of this PC
    private volatile JSONObject wants;
    @Override void asked(JSONObject q) { if (wire == null || Phone.cfg.optBoolean("alone")) return; wants = q; Phone.post(this, () -> { Phone.life("pause"); moved(); }, 0); }
    /** true, or why not */
    private Object picked(String path) throws Exception {
        JSONObject q = wants;
        if (q == null) return true;
        String p = path.trim().replaceAll("^\"|\"$", "");
        if (p.matches("[A-Za-z]:[\\\\/].*")) p = "/mnt/" + Character.toLowerCase(p.charAt(0)) + p.substring(2).replace('\\', '/');
        if (!p.isEmpty() && !new File(p).isFile()) return "There is no such file.";
        JSONObject c = new JSONObject().put("code", q.getInt("code"));
        if (p.isEmpty()) c.put("ok", false);
        else {
            String u = "content://pc/" + Phone.enc(p);
            JSONObject docs = Phone.cfg.optJSONObject("docs");
            if (docs == null) Phone.cfg.put("docs", docs = new JSONObject());
            docs.put(u, new JSONObject().put("file", p).put("link", p));
            c.put("uri", u);
        }
        wants = null;
        Object r = Server.command(c.put("c", "result"));
        Phone.onMain(() -> { moved(); return null; }, 60000);
        return r;
    }
    private boolean telling;
    @Override void moved() {
        if (wire == null || telling || Thread.currentThread() != Phone.main) return;
        telling = true;
        Phone.post(this, () -> { telling = false; try { wire.say("L", layers()); } catch (Exception e) { Phone.fault("the window's layers", e); } }, 0);
    }
    @Override void toast(String s, boolean longer) { if (wire != null) try { wire.say("T", new JSONObject().put("text", s).put("ms", longer ? 3500 : 2000)); } catch (Exception e) { Phone.fault("toast", e); } }
    @Override void sound(int rate, short[] b, int at, int n) { if (wire != null) wire.sound(rate, b, at, n); }
    @Override boolean http(com.sun.net.httpserver.HttpExchange x) throws IOException { return wire != null && wire.http(x); }

    @Override Object command(String what, JSONObject c) throws Exception {
        if (what.equals("layers")) return Phone.onMain(this::layers, 20000);
        if (what.equals("shot")) {
            String to = c.getString("to");
            JSONObject r = Phone.onMain(() -> {
                JSONObject l = layers();
                for (Pic p : pics.values()) if (p.w > 0) raw(p, new File(to, "pic" + p.id));
                for (Object d : list(l.getJSONArray("displays"))) for (Object o : list(((JSONObject) d).getJSONArray("layers"))) {
                    JSONObject q = (JSONObject) o;
                    if (!q.getString("k").equals("pic")) continue;
                    for (Pic p : pics.values()) if (p.id == q.getInt("id")) q.put("part", new JSONArray().put(p.x).put(p.y).put(p.w).put(p.h));
                }
                return l;
            }, 20000);
            boolean any = false;
            for (Object d : list(r.getJSONArray("displays"))) for (Object o : list(((JSONObject) d).getJSONArray("layers"))) any |= ((JSONObject) o).getString("k").equals("gl");
            int[] z = any && !c.optBoolean("noGl") ? gl(new File(to, "gl")) : null;
            if (z != null) r.put("gl", new JSONArray().put(z[0]).put(z[1]));
            return r;
        }
        if (what.equals("film")) return Film.command(c);
        if (what.equals("picked")) return picked(c.optString("path"));
        if (what.equals("device")) {                              // another handheld: whoever started the app starts it again as that one
            Phone.onMain(() -> { Phone.life("pause"); return null; }, 15000);
            System.out.println("DEVICE " + c.getString("to")); System.out.flush();
            new Thread(() -> { try { Thread.sleep(200); } catch (InterruptedException ignored) {} Runtime.getRuntime().halt(0); }).start();
            return true;
        }
        return super.command(what, c);
    }
    private static List<Object> list(JSONArray a) throws Exception { List<Object> l = new ArrayList<>(); for (int i = 0; i < a.length(); i++) l.add(a.get(i)); return l; }
    /** the part of a picture that isn't empty, as RGBA */
    static byte[] rgba(Pic p) {
        byte[] b = new byte[p.w * p.h * 4];
        int W = p.im.getWidth(), i = 0;
        int[] d = ((DataBufferInt) p.im.getRaster().getDataBuffer()).getData();
        for (int y = p.y; y < p.y + p.h; y++) for (int x = p.x; x < p.x + p.w; x++) { int v = d[y * W + x]; b[i++] = (byte) (v >> 16); b[i++] = (byte) (v >> 8); b[i++] = (byte) v; b[i++] = (byte) (v >>> 24); }
        return b;
    }
    private static void raw(Pic p, File to) throws IOException { java.nio.file.Files.write(to.toPath(), rgba(p)); }

    // ================================================================ Android's Canvas and Paint, on Java2D
    static final class Cv {
        final BufferedImage im; Graphics2D g; BufferedImage top; boolean any; final ArrayList<Object[]> stack = new ArrayList<>();
        Cv(BufferedImage im) { this.im = top = im; g = im.createGraphics(); }
    }
    static final class Pt { int argb = 0xFF000000; boolean aa, smooth, line; float stroke, size = 12, wide = 1; String align = "LEFT"; Object face, shader, filter; }
    private static Cv cv(Object c) { Object k = ((Thing) c).$get(); if (!(k instanceof Cv)) ((Thing) c).$set(k = new Cv(new BufferedImage(1, 1, BufferedImage.TYPE_INT_ARGB))); return (Cv) k; }
    private static Pt pt(Object p) { Object k = ((Thing) p).$get(); if (!(k instanceof Pt)) ((Thing) p).$set(k = new Pt()); return (Pt) k; }
    private static void fill(Cv c, Object paint, Shape s) {
        Pt p = pt(paint);
        c.any = true;
        c.g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, p.aa ? RenderingHints.VALUE_ANTIALIAS_ON : RenderingHints.VALUE_ANTIALIAS_OFF);
        c.g.setRenderingHint(RenderingHints.KEY_STROKE_CONTROL, RenderingHints.VALUE_STROKE_PURE);
        if (p.shader != null) {
            java.awt.Paint q = (java.awt.Paint) ((Thing) p.shader).$get();
            java.awt.Composite was = c.g.getComposite();
            if (p.argb >>> 24 < 255) c.g.setComposite(AlphaComposite.SrcOver.derive((p.argb >>> 24) / 255f));
            c.g.setPaint(q);
            draw(c, p, s);
            c.g.setComposite(was);
        } else { c.g.setPaint(new java.awt.Color(p.argb, true)); draw(c, p, s); }
    }
    private static void draw(Cv c, Pt p, Shape s) { if (p.line) { c.g.setStroke(new BasicStroke(p.stroke, BasicStroke.CAP_BUTT, BasicStroke.JOIN_MITER)); c.g.draw(s); } else c.g.fill(s); }
    private static int restore(Cv c) {
        if (c.stack.isEmpty()) return 0;
        Object[] s = c.stack.remove(c.stack.size() - 1);
        Graphics2D up = (Graphics2D) s[0];
        if (s[2] != null) {
            Graphics2D q = (Graphics2D) up.create();
            q.setTransform(new AffineTransform());
            q.setComposite(AlphaComposite.SrcOver.derive((Integer) s[2] / 255f));
            q.drawImage(c.top, 0, 0, null);
            q.dispose();
        }
        c.g.dispose(); c.g = up; c.top = (BufferedImage) s[1];
        return 0;
    }
    /** a picture with a colour multiplied into it, as PorterDuff's MULTIPLY filter does; kept, as letters come by the hundred */
    private final Map<String, BufferedImage> tinted = new LinkedHashMap<>() { @Override protected boolean removeEldestEntry(Map.Entry<String, BufferedImage> e) { return size() > 40; } };
    private BufferedImage tint(BufferedImage m, Object filter) {
        if (filter == null) return m;
        Object[] f = (Object[]) ((Thing) filter).$get();
        if (f[1] != PorterDuff.Mode.MULTIPLY) { Phone.fault("no such colour filter here: " + f[1], null); return m; }
        int c = (Integer) f[0];
        return tinted.computeIfAbsent(System.identityHashCode(m) + "/" + c, k -> {
            BufferedImage o = new BufferedImage(m.getWidth(), m.getHeight(), BufferedImage.TYPE_INT_ARGB);
            for (int y = 0; y < m.getHeight(); y++) for (int x = 0; x < m.getWidth(); x++) { int v = m.getRGB(x, y), r = 0; for (int s = 0; s < 32; s += 8) r |= Math.round((v >>> s & 255) * (c >>> s & 255) / 255f) << s; o.setRGB(x, y, r); }
            return o;
        });
    }

    // ---- letters. Android's own fonts aren't on a PC: the folder RIG_FONTS may have them (Roboto-Regular.ttf, Roboto-Bold.ttf, DroidSansMono.ttf), else the nearest that is here
    private static final FontRenderContext FRC = new FontRenderContext(null, true, true);
    private static final Map<String, Font> FONTS = new HashMap<>();
    private static Font font(String family, int style) {
        return FONTS.computeIfAbsent(family + style, k -> {
            boolean mono = family.startsWith("mono");
            String dir = System.getenv("RIG_FONTS");
            for (String f : mono ? new String[] { "DroidSansMono.ttf" } : style == 1 ? new String[] { "Roboto-Bold.ttf", "Roboto-Regular.ttf" } : new String[] { "Roboto-Regular.ttf" }) {
                File t = dir == null ? null : new File(dir, f);
                if (t != null && t.isFile()) try { Font x = Font.createFont(Font.TRUETYPE_FONT, t); return f.contains("Bold") ? x : x.deriveFont(style); } catch (Exception e) { Phone.fault("font " + f, e); }
            }
            for (String n : mono ? new String[] { "Noto Sans Mono", "DejaVu Sans Mono" } : new String[] { "Noto Sans", "Liberation Sans", "DejaVu Sans" }) { Font x = new Font(n, style, 12); if (x.getFamily().equals(n)) return x; }
            return new Font(mono ? "Monospaced" : "SansSerif", style, 12);
        });
    }
    private static Font face(Object face, float size, float wide) {
        Font f = face != null && ((Thing) face).$get() instanceof Font x ? x : font("sans-serif", 0);
        f = f.deriveFont(size);
        return wide == 1 ? f : f.deriveFont(AffineTransform.getScaleInstance(wide, 1));
    }
    private static float width(String s, Font f) { return (float) f.getStringBounds(s, FRC).getWidth(); }
    private static Object text(Object o, Object[] a) {
        Cv c = cv(o);
        int n = a.length;
        String s = String.valueOf(a[0]);
        if (a[0] instanceof char[] q) s = new String(q, (Integer) a[1], (Integer) a[2]); else if (n == 6) s = s.substring((Integer) a[1], (Integer) a[2]);
        float x = (Float) a[n - 3], y = (Float) a[n - 2];
        Pt p = pt(a[n - 1]);
        Font f = face(p.face, p.size, p.wide);
        if (!p.align.equals("LEFT")) x -= width(s, f) / (p.align.equals("CENTER") ? 2 : 1);
        fill(c, a[n - 1], f.createGlyphVector(FRC, s).getOutline(x, y));
        return null;
    }

    // ---- a TextView: one line, as much of it as the apps here use. The heights are Roboto's and Droid Sans Mono's own, whichever font stands in
    private static final float TOP = 1.0562f, BOTTOM = .2710f, MONO_TOP = 1.0488f, MONO_BOTTOM = .2710f;
    private static Object[] style(Phone.V s) {
        Object f = s.bag().get("$face"), g = s.bag().get("LetterSpacing");
        return new Object[] { face(f, s.size * Phone.density(s.ctx), 1), g instanceof Float x ? x : 0f, f != null && Boolean.TRUE.equals(Fake.bag(f).get("$mono")) };
    }
    @Override int[] text(Phone.V s, int most) {
        if (!(s.v instanceof TextView)) return null;
        Object[] f = style(s);
        float px = ((Font) f[0]).getSize2D();
        boolean mono = (Boolean) f[2];
        return new int[] { (int) Math.ceil(width(s.text.toString(), (Font) f[0]) + s.text.length() * (Float) f[1] * px), (int) (Math.ceil(px * (mono ? MONO_TOP : TOP)) + Math.ceil(px * (mono ? MONO_BOTTOM : BOTTOM))) };
    }
    private BufferedImage words(TextView v, Phone.V s) {
        BufferedImage m = new BufferedImage(s.w(), s.h(), BufferedImage.TYPE_INT_ARGB);
        Object[] f = style(s);
        Font t = (Font) f[0];
        float px = t.getSize2D(), gap = (Float) f[1] * px, x = s.pad[0] + gap / 2, y = s.pad[1] + (float) Math.ceil(px * ((Boolean) f[2] ? MONO_TOP : TOP));
        java.awt.geom.Path2D all = new java.awt.geom.Path2D.Float();
        for (char c : s.text.toString().toCharArray()) { GlyphVector q = t.createGlyphVector(FRC, new char[] { c }); all.append(q.getOutline(x, y), false); x += q.getGlyphMetrics(0).getAdvanceX() + gap; }
        Object[] sh = (Object[]) s.bag().get("$shadow");
        if (sh != null && (Float) sh[0] > 0) m = shadow(m, all, (Float) sh[0], (Float) sh[1], (Float) sh[2], (Integer) sh[3]);
        Graphics2D g = m.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.setPaint(new java.awt.Color(s.bag().containsKey("TextColor") ? color(s, "TextColor") : 0xDE000000, true));
        g.fill(all); g.dispose();
        return m;
    }
    private static BufferedImage shadow(BufferedImage m, Shape s, float r, float dx, float dy, int argb) {
        Graphics2D g = m.createGraphics();
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
        g.translate(dx, dy); g.setPaint(new java.awt.Color(argb, true)); g.fill(s); g.dispose();
        float sd = r * .57735f + .5f;                              // Skia's blur for a shadow of this radius
        int n = (int) Math.ceil(3 * sd);
        float[] k = new float[2 * n + 1]; float sum = 0;
        for (int i = -n; i <= n; i++) sum += k[i + n] = (float) Math.exp(-i * i / (2 * sd * sd));
        for (int i = 0; i < k.length; i++) k[i] /= sum;
        java.awt.image.ConvolveOp a = new java.awt.image.ConvolveOp(new java.awt.image.Kernel(k.length, 1, k), java.awt.image.ConvolveOp.EDGE_NO_OP, null), b = new java.awt.image.ConvolveOp(new java.awt.image.Kernel(1, k.length, k), java.awt.image.ConvolveOp.EDGE_NO_OP, null);
        return b.filter(a.filter(m, null), null);
    }

    private static Rectangle2D.Float rect(Object l, Object t, Object r, Object b) { float x = ((Number) l).floatValue(), y = ((Number) t).floatValue(); return new Rectangle2D.Float(x, y, ((Number) r).floatValue() - x, ((Number) b).floatValue() - y); }
    private static Rectangle2D.Float rect(Object o) { return o instanceof Rect r ? rect(r.left, r.top, r.right, r.bottom) : rect(((RectF) o).left, ((RectF) o).top, ((RectF) o).right, ((RectF) o).bottom); }

    private void drawing() throws Exception {
        for (String[] f : new String[][] { { "DEFAULT", "sans-serif", "0" }, { "DEFAULT_BOLD", "sans-serif", "1" }, { "SANS_SERIF", "sans-serif", "0" }, { "SERIF", "serif", "0" }, { "MONOSPACE", "monospace", "0" } }) {
            Field k = Typeface.class.getField(f[0]);
            k.set(null, typeface(f[1], Integer.parseInt(f[2])));
        }
        Fake.on("Typeface.create", (o, a) -> typeface(a[0] instanceof Typeface t && Boolean.TRUE.equals(Fake.bag(t).get("$mono")) || "monospace".equals(a[0]) ? "monospace" : "sans-serif", (Integer) a[1]));
        Fake.on("TextView.setTypeface", (o, a) -> { Phone.V.of((View) o).bag().put("$face", a.length > 1 && (Integer) a[1] != 0 ? typeface(a[0] != null && Boolean.TRUE.equals(Fake.bag(a[0]).get("$mono")) ? "monospace" : "sans-serif", (Integer) a[1]) : a[0]); return null; });
        Fake.on("TextView.setShadowLayer", (o, a) -> { Phone.V.of((View) o).bag().put("$shadow", a.clone()); return null; });

        // ---- Paint
        Fake.on("Paint.<init>", (o, a) -> {
            Pt p = new Pt();
            if (a.length == 1 && a[0] instanceof Integer f) { p.aa = (f & 1) != 0; p.smooth = (f & 2) != 0; }
            if (a.length == 1 && a[0] instanceof Paint q) { Pt s = pt(q); p.argb = s.argb; p.aa = s.aa; p.smooth = s.smooth; p.line = s.line; p.stroke = s.stroke; p.size = s.size; p.wide = s.wide; p.align = s.align; p.face = s.face; p.shader = s.shader; p.filter = s.filter; }
            ((Thing) o).$set(p);
            return null;
        });
        Fake.on("Paint.setColor", (o, a) -> { pt(o).argb = (Integer) a[0]; return null; });
        Fake.on("Paint.getColor", (o, a) -> pt(o).argb);
        Fake.on("Paint.setAlpha", (o, a) -> { Pt p = pt(o); p.argb = p.argb & 0xFFFFFF | (Integer) a[0] << 24; return null; });
        Fake.on("Paint.getAlpha", (o, a) -> pt(o).argb >>> 24);
        Fake.on("Paint.setStyle", (o, a) -> { pt(o).line = a[0] == Paint.Style.STROKE; return null; });
        Fake.on("Paint.setStrokeWidth", (o, a) -> { pt(o).stroke = (Float) a[0]; return null; });
        Fake.on("Paint.setAntiAlias", (o, a) -> { pt(o).aa = (Boolean) a[0]; return null; });
        Fake.on("Paint.setFilterBitmap", (o, a) -> { pt(o).smooth = (Boolean) a[0]; return null; });
        Fake.on("Paint.setShader", (o, a) -> pt(o).shader = a[0]);
        Fake.on("Paint.setColorFilter", (o, a) -> pt(o).filter = a[0]);
        Fake.on("Paint.setTypeface", (o, a) -> pt(o).face = a[0]);
        Fake.on("Paint.setTextSize", (o, a) -> { pt(o).size = (Float) a[0]; return null; });
        Fake.on("Paint.getTextSize", (o, a) -> pt(o).size);
        Fake.on("Paint.setTextScaleX", (o, a) -> { pt(o).wide = (Float) a[0]; return null; });
        Fake.on("Paint.setTextAlign", (o, a) -> { pt(o).align = a[0].toString(); return null; });
        Fake.on("Paint.measureText", (o, a) -> { Pt p = pt(o); String s = String.valueOf(a[0]); return width(a.length == 3 ? s.substring((Integer) a[1], (Integer) a[2]) : s, face(p.face, p.size, p.wide)); });
        Fake.on("LinearGradient.<init>", (o, a) -> {
            float x0 = (Float) a[0], y0 = (Float) a[1], x1 = (Float) a[2], y1 = (Float) a[3];
            java.awt.Color[] c; float[] at;
            if (a[4] instanceof int[] v) { c = new java.awt.Color[v.length]; for (int i = 0; i < v.length; i++) c[i] = new java.awt.Color(v[i], true); at = (float[]) a[5]; if (at == null) { at = new float[v.length]; for (int i = 0; i < v.length; i++) at[i] = i / (float) (v.length - 1); } }
            else { c = new java.awt.Color[] { new java.awt.Color((Integer) a[4], true), new java.awt.Color((Integer) a[5], true) }; at = new float[] { 0, 1 }; }
            ((Thing) o).$set(x0 == x1 && y0 == y1 ? c[0] : new LinearGradientPaint(x0, y0, x1, y1, at, c));
            return null;
        });
        Fake.on("PorterDuffColorFilter.<init>", (o, a) -> { ((Thing) o).$set(a.clone()); return null; });

        // ---- Canvas
        Fake.on("Canvas.<init>", (o, a) -> { if (a.length == 1 && a[0] instanceof Bitmap b) ((Thing) o).$set(new Cv((BufferedImage) ((Thing) b).$get())); return null; });
        Fake.on("Canvas.getWidth", (o, a) -> cv(o).im.getWidth());
        Fake.on("Canvas.getHeight", (o, a) -> cv(o).im.getHeight());
        Fake.on("Canvas.save", (o, a) -> { Cv c = cv(o); c.stack.add(new Object[] { c.g, c.top, null }); c.g = (Graphics2D) c.g.create(); return c.stack.size(); });
        Fake.on("Canvas.saveLayerAlpha", (o, a) -> {
            Cv c = cv(o);
            BufferedImage t = new BufferedImage(c.im.getWidth(), c.im.getHeight(), BufferedImage.TYPE_INT_ARGB);
            int alpha = (Integer) (a[0] instanceof RectF ? a[1] : a[4]);
            c.stack.add(new Object[] { c.g, c.top, alpha });
            Graphics2D g = t.createGraphics();
            g.setTransform(c.g.getTransform()); g.setClip(c.g.getClip());
            g.clip(a[0] instanceof RectF ? rect(a[0]) : rect(a[0], a[1], a[2], a[3]));
            c.g = g; c.top = t;
            return c.stack.size();
        });
        Fake.on("Canvas.getSaveCount", (o, a) -> cv(o).stack.size() + 1);
        Fake.on("Canvas.restore", (o, a) -> { restore(cv(o)); return null; });
        Fake.on("Canvas.restoreToCount", (o, a) -> { Cv c = cv(o); while (c.stack.size() >= (Integer) a[0] && !c.stack.isEmpty()) restore(c); return null; });
        Fake.on("Canvas.translate", (o, a) -> { cv(o).g.translate((Float) a[0], (Float) a[1]); return null; });
        Fake.on("Canvas.scale", (o, a) -> { cv(o).g.scale((Float) a[0], (Float) a[1]); return null; });
        Fake.on("Canvas.rotate", (o, a) -> { cv(o).g.rotate(Math.toRadians((Float) a[0])); return null; });
        Fake.on("Canvas.clipRect", (o, a) -> { cv(o).g.clip(a.length >= 4 ? rect(a[0], a[1], a[2], a[3]) : rect(a[0])); return true; });
        Fake.on("Canvas.drawColor", (o, a) -> { Cv c = cv(o); c.any = true; c.g.setPaint(new java.awt.Color((Integer) a[0], true)); c.g.fill(new Rectangle2D.Float(-1e6f, -1e6f, 2e6f, 2e6f)); return null; });
        Fake.on("Canvas.drawRect", (o, a) -> { fill(cv(o), a[a.length - 1], a.length == 5 ? rect(a[0], a[1], a[2], a[3]) : rect(a[0])); return null; });
        Fake.on("Canvas.drawRoundRect", (o, a) -> {
            Rectangle2D.Float r = a.length == 4 ? rect(a[0]) : rect(a[0], a[1], a[2], a[3]);
            fill(cv(o), a[a.length - 1], new RoundRectangle2D.Float(r.x, r.y, r.width, r.height, 2 * (Float) a[a.length - 3], 2 * (Float) a[a.length - 2]));
            return null;
        });
        Fake.on("Canvas.drawCircle", (o, a) -> { float r = (Float) a[2]; fill(cv(o), a[3], new Ellipse2D.Float((Float) a[0] - r, (Float) a[1] - r, 2 * r, 2 * r)); return null; });
        Fake.on("Canvas.drawLine", (o, a) -> { Pt p = pt(a[4]); boolean was = p.line; p.line = true; fill(cv(o), a[4], new java.awt.geom.Line2D.Float((Float) a[0], (Float) a[1], (Float) a[2], (Float) a[3])); p.line = was; return null; });
        Fake.on("Canvas.drawText", Screen::text);
        Fake.on("Canvas.drawBitmap", (o, a) -> {
            Cv c = cv(o);
            Pt p = a[a.length - 1] == null ? new Pt() : pt(a[a.length - 1]);
            BufferedImage m = tint((BufferedImage) ((Thing) a[0]).$get(), p.filter);
            Rectangle2D.Float s, d;
            if (a[1] instanceof Float x) { s = new Rectangle2D.Float(0, 0, m.getWidth(), m.getHeight()); d = new Rectangle2D.Float(x, (Float) a[2], m.getWidth(), m.getHeight()); }
            else { s = a[1] == null ? new Rectangle2D.Float(0, 0, m.getWidth(), m.getHeight()) : rect(a[1]); d = rect(a[2]); }
            c.any = true;
            Graphics2D g = (Graphics2D) c.g.create();
            g.setRenderingHint(RenderingHints.KEY_INTERPOLATION, p.smooth ? RenderingHints.VALUE_INTERPOLATION_BILINEAR : RenderingHints.VALUE_INTERPOLATION_NEAREST_NEIGHBOR);
            if (p.argb >>> 24 < 255) g.setComposite(AlphaComposite.SrcOver.derive((p.argb >>> 24) / 255f));
            if (p.smooth) {                                      // scaled down a long way, a smooth picture is made of all its dots here as well
                g.setRenderingHint(RenderingHints.KEY_RENDERING, RenderingHints.VALUE_RENDER_QUALITY);
                g.transform(new AffineTransform(d.width / s.width, 0, 0, d.height / s.height, d.x, d.y));
                g.drawImage(m.getSubimage((int) s.x, (int) s.y, (int) s.width, (int) s.height), 0, 0, null);
            } else dots(g, m, s, d);
            g.dispose();
            return null;
        });
    }
    private static Typeface typeface(String family, int style) { Typeface t = new Typeface(); ((Thing) t).$set(font(family, style)); if (family.equals("monospace")) Fake.bag(t).put("$mono", true); return t; }
    /** a picture's dots as plain squares: a screen pixel takes the dot its middle lies in */
    private static void dots(Graphics2D g, BufferedImage m, Rectangle2D.Float s, Rectangle2D.Float d) {
        int x0 = (int) Math.ceil(d.x - .5f), x1 = (int) Math.ceil(d.x + d.width - .5f), y0 = (int) Math.ceil(d.y - .5f), y1 = (int) Math.ceil(d.y + d.height - .5f);
        if (x1 <= x0 || y1 <= y0) return;
        BufferedImage o = new BufferedImage(x1 - x0, y1 - y0, BufferedImage.TYPE_INT_ARGB);
        for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) {
            int u = (int) (s.x + (x + .5f - d.x) * s.width / d.width), v = (int) (s.y + (y + .5f - d.y) * s.height / d.height);
            if (u >= 0 && v >= 0 && u < m.getWidth() && v < m.getHeight()) o.setRGB(x - x0, y - y0, m.getRGB(u, v));
        }
        g.drawImage(o, x0, y0, null);
    }
}
