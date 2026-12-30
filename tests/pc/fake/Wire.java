package fake;

import com.sun.net.httpserver.HttpExchange;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.*;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URLDecoder;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

/**
 * The way to the window (tests/pc/front.html, in the PC's own browser): a WebSocket for what goes quickly and has to stay in order (the app's GL calls, its sound, its
 * drawings, the layers; back come keys, sticks and touches), and the files the window and its pages load. Only this PC can reach it.
 */
final class Wire {
    private static final int GL = 1, SOUND = 2, PIC = 3, WORDS = 4;
    private final int port;
    private final File here = new File(System.getProperty("rig.pc"));
    private volatile Out out;
    private volatile long lastSeen = System.nanoTime();

    Wire(int port) throws IOException {
        ServerSocket s = new ServerSocket();
        s.setReuseAddress(true);
        s.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), port));
        this.port = s.getLocalPort();
        Thread t = new Thread(() -> { while (true) try { Socket k = s.accept(); k.setTcpNoDelay(true); Thread w = new Thread(() -> serve(k), "wire"); w.setDaemon(true); w.start(); } catch (IOException e) { Phone.fault("the window's door", e); return; } }, "wire door");
        t.setDaemon(true); t.start();
        if (Phone.cfg.optBoolean("alone")) return;
        // the window was shut: the app goes to the back as on a device, then ends
        Thread w = new Thread(() -> {
            while (true) {
                try { Thread.sleep(1000); } catch (InterruptedException e) { return; }
                if (out != null || System.nanoTime() - lastSeen < 1000000000L * Phone.cfg.optInt("wait", 6)) continue;
                try { Phone.onMain(() -> { Phone.life("pause"); return null; }, 15000); } catch (Exception e) { Phone.fault("leaving", e); }
                try { Thread.sleep(400); } catch (InterruptedException e) { return; }
                System.out.println("CLOSED"); System.out.flush();
                Runtime.getRuntime().halt(0);
            }
        }, "wire end");
        w.setDaemon(true); w.start();
    }

    // ---- one window
    private final class Out {
        final Socket s; final BlockingQueue<byte[]> q = new ArrayBlockingQueue<>(400); volatile boolean gone; int behind;
        Out(Socket s) { this.s = s; }
        void run() {
            try (OutputStream o = new BufferedOutputStream(s.getOutputStream(), 1 << 16)) {
                while (!gone) {
                    byte[] b = q.take();
                    int n = b.length - 1, at = 1;
                    o.write(b[0]);                                            // 0x82 data, 0x81 words, 0x8A an answer to a ping
                    if (n < 126) o.write(n); else if (n < 65536) { o.write(126); o.write(n >> 8); o.write(n); } else { o.write(127); for (int i = 56; i >= 0; i -= 8) o.write((int) ((long) n >> i)); }
                    o.write(b, at, n);
                    if (q.isEmpty()) o.flush();
                }
            } catch (IOException | InterruptedException e) { /* shut */ }
            end();
        }
        void end() { if (gone) return; gone = true; lastSeen = System.nanoTime(); if (out == this) out = null; q.clear(); try { s.close(); } catch (IOException ignored) {} }
        boolean send(int op, byte[] b) { byte[] f = new byte[b.length + 1]; f[0] = (byte) op; System.arraycopy(b, 0, f, 1, b.length); return !gone && q.offer(f); }
    }
    private static byte[] all(InputStream in, int n) throws IOException { byte[] b = in.readNBytes(n); if (b.length < n) throw new EOFException(); return b; }

    private void serve(Socket s) {
        Out me = null;
        try {
            InputStream in = new BufferedInputStream(s.getInputStream());
            Map<String, String> h = new HashMap<>();
            ByteArrayOutputStream l = new ByteArrayOutputStream();
            while (true) {
                int c = in.read();
                if (c < 0) return;
                if (c != '\n') { if (c != '\r') l.write(c); continue; }
                String t = l.toString(StandardCharsets.ISO_8859_1); l.reset();
                if (t.isEmpty()) break;
                int i = t.indexOf(':');
                if (i > 0) h.put(t.substring(0, i).toLowerCase(), t.substring(i + 1).trim());
            }
            String o = h.getOrDefault("origin", "");
            if (!h.containsKey("sec-websocket-key") || !o.matches("http://(127\\.0\\.0\\.1|localhost):\\d+")) { s.close(); return; }      // no other site's page may talk to the app
            String key = Base64.getEncoder().encodeToString(MessageDigest.getInstance("SHA-1").digest((h.get("sec-websocket-key") + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").getBytes(StandardCharsets.ISO_8859_1)));
            s.getOutputStream().write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: " + key + "\r\n\r\n").getBytes(StandardCharsets.ISO_8859_1));
            me = new Out(s);
            Out was = out, mine = me;
            out = me;
            if (was != null) was.end();
            Thread w = new Thread(me::run, "wire out"); w.setDaemon(true); w.start();
            // a window that has just come up knows nothing: the picture's makings, the drawings and the layers are sent again
            Phone.onMain(() -> { for (Screen.Pic p : Screen.it.all()) if (p.w > 0) pic(p); Screen.again(); say("L", Screen.it.layers()); return null; }, 30000);
            while (!mine.gone) {
                int a = in.read(), b = in.read();
                if (a < 0 || b < 0) break;
                long n = b & 127;
                if (n == 126) n = (in.read() << 8) | in.read(); else if (n == 127) { n = 0; for (int i = 0; i < 8; i++) n = n << 8 | in.read(); }
                if (n > 1 << 24) break;
                byte[] m = (b & 128) != 0 ? all(in, 4) : new byte[4], d = all(in, (int) n);
                for (int i = 0; i < d.length; i++) d[i] ^= m[i & 3];
                int op = a & 15;
                if (op == 8) break;
                if (op == 9) { mine.send(0x8A, d); continue; }
                if (op != 1) continue;
                JSONObject c = new JSONObject(new String(d, StandardCharsets.UTF_8));
                try {
                    Object r = Server.command(c);
                    if (c.has("n")) say("A", new JSONObject().put("n", c.getInt("n")).put("v", JSONObject.wrap(r)));
                } catch (Throwable t) { Phone.fault("the window's " + c.optString("c"), t); }
            }
        } catch (Exception e) { if (!(e instanceof IOException)) Phone.fault("the window", e); }
        finally { if (me != null) me.end(); else try { s.close(); } catch (IOException ignored) {} }
    }

    // ---- what goes out
    private static ByteBuffer head(int kind, int n, int... v) { ByteBuffer b = ByteBuffer.allocate(4 + 4 * v.length + n).order(ByteOrder.LITTLE_ENDIAN); b.put((byte) kind).put((byte) 0).putShort((short) 0); for (int x : v) b.putInt(x); return b; }
    /** a frame's GL calls. One that only shows something may be left out when the window is behind; one that makes something can't, or everything starts afresh */
    void gl(int w, int h) {
        Out o = out;
        if (o == null) { Tape.wipe(); return; }
        boolean must = Tape.must;
        Tape.must = false;
        byte[] b = Tape.cut(GL, 0, w, h);
        if (o.q.size() > 60 && !must) return;
        if (!o.send(0x82, b) && must) Phone.post(this, Screen::again, 200);
    }
    void sound(int rate, short[] s, int at, int n) {
        Out o = out;
        if (o == null || o.q.size() > 100) return;
        ByteBuffer b = head(SOUND, n * 2, rate);
        for (int i = 0; i < n; i++) b.putShort(s[at + i]);
        o.send(0x82, b.array());
    }
    void pic(Screen.Pic p) {
        Out o = out;
        if (o == null) return;
        byte[] d = p.w > 0 ? Screen.rgba(p) : new byte[0];
        o.send(0x82, head(PIC, d.length, p.id, p.x, p.y, p.w, p.h).put(d).array());
    }
    void say(String what, JSONObject j) { Out o = out; if (o != null) o.send(0x81, (what + j).getBytes(StandardCharsets.UTF_8)); }

    // ---- files: the window itself, the app's pages with their bridge put in, and the phone's own files (a save's picture)
    private static final Map<String, String> KIND = Map.of("html", "text/html; charset=utf-8", "js", "text/javascript; charset=utf-8", "css", "text/css; charset=utf-8", "png", "image/png", "jpg", "image/jpeg", "svg", "image/svg+xml", "txt", "text/plain; charset=utf-8");
    boolean http(HttpExchange x) throws IOException {
        String p = URLDecoder.decode(x.getRequestURI().getRawPath(), StandardCharsets.UTF_8), q = x.getRequestURI().getRawQuery();
        File f;
        byte[] b = null;
        if (p.equals("/") || p.equals("/front.html")) { f = new File(here, "front.html"); b = Files.readString(f.toPath()).replace("%WIRE%", "" + port).replace("%NAME%", Phone.cfg.optString("title", "PC")).getBytes(StandardCharsets.UTF_8); }
        else if (p.equals("/tape.js")) f = new File(here, "tape.js");
        else if (p.startsWith("/asset/")) f = under(Phone.assets, p.substring(7));
        else if (p.startsWith("/home/")) f = under(Phone.home, p.substring(6));
        else return false;
        String end = p.substring(p.lastIndexOf('.') + 1);
        if (f == null || !f.isFile()) { x.sendResponseHeaders(404, -1); x.close(); return true; }
        if (b == null) b = Files.readAllBytes(f.toPath());
        if (p.endsWith(".html") && q != null && q.contains("rigweb=")) b = page(Integer.parseInt(q.replaceAll(".*rigweb=(\\d+).*", "$1")), b);
        x.getResponseHeaders().add("Content-Type", KIND.getOrDefault(end, p.equals("/") ? KIND.get("html") : "application/octet-stream"));
        x.getResponseHeaders().add("Cache-Control", "no-store");
        x.sendResponseHeaders(200, b.length == 0 ? -1 : b.length);
        if (b.length > 0) x.getResponseBody().write(b);
        x.close();
        return true;
    }
    private static File under(File top, String p) throws IOException { File f = new File(top, p); return f.getCanonicalPath().startsWith(top.getCanonicalPath() + "/") ? f : null; }
    /** a page as its WebView would have it: its Java objects are there before its own scripts, and it knows the device's pixels */
    private byte[] page(int id, byte[] b) throws IOException {
        String s = new String(b, StandardCharsets.UTF_8), js;
        try {
            JSONObject o = new JSONObject();
            float density = 2;
            for (Phone.W w : Phone.webs.toArray(new Phone.W[0])) if (w.id == id && !w.dead) {
                for (Map.Entry<String, Object> e : w.js.entrySet()) { JSONArray n = new JSONArray(); for (java.lang.reflect.Method m : e.getValue().getClass().getMethods()) if (m.isAnnotationPresent(android.webkit.JavascriptInterface.class)) n.put(m.getName()); o.put(e.getKey(), n); }
                Phone.Win in = Phone.winOf(w.v);
                if (in != null) density = in.d.density;
            }
            js = Files.readString(new File(here, "bridge.js").toPath()).replace("%WEB%", "" + id).replace("%JAVA%", o.toString()).replace("%DENSITY%", "" + density).replace("%HOME%", new JSONArray().put(Phone.home.getPath()).toString());
        } catch (Exception e) { throw new IOException(e); }
        int i = s.indexOf("<head>");
        String in = "<script>" + js + "</script>";
        return (i >= 0 ? s.substring(0, i + 6) + in + s.substring(i + 6) : in + s).getBytes(StandardCharsets.UTF_8);
    }
}
