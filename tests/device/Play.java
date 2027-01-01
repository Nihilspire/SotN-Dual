package com.jack.sotndual;

import android.content.SharedPreferences;
import android.net.LocalServerSocket;
import android.net.LocalSocket;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.util.Log;
import android.view.WindowManager;
import android.webkit.ValueCallback;
import android.webkit.WebView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.util.Arrays;
import java.util.Iterator;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/**
 * tests/device, not part of the app: it plays a recording of tests/playthrough into the running app and answers questions over adb (duo.py), one line of JSON for one line of JSON
 * through a local socket. build.sh puts it into a copy of the app with a name of its own.
 */
final class Play implements Runnable {
    static native int load(String path, int whence);
    static native int at();
    static native int differs(String path);
    static native int sums(String path);
    static native long[] took();

    private static volatile MainActivity a;
    private static Thread server;
    private static final Handler ui = new Handler(Looper.getMainLooper());

    // ---- the recording: Emu asks before each frame
    /** the milliseconds a refresh may spend on frames; 0: the app's own pace, one frame a refresh */
    static volatile int budget;
    static volatile int size = -1, held = -1;
    private static volatile int[] stops = {};
    private static volatile int next;
    private static long began;

    /** once a refresh, first thing: the time since the last one */
    static void tick() {
        long t = System.nanoTime(), d = t - began;
        if (began != 0 && gapN < gaps.length) gaps[gapN++] = (int) (d / 1000);
        began = t;
    }
    /** how many frames this refresh may run; 0: as many as the app would. One at a time close to a stop, so that what goes by the picture before is as on the PC */
    static int frames() {
        if (budget == 0 || size < 0) return 0;
        int f = at(), s = next < stops.length ? stops[next] : size;
        return f < 0 || s - f <= 40 ? 1 : s - f - 40;
    }
    /** whether the game stands still now: at a stop, at the recording's end, or for this refresh because its time is up */
    static boolean still() {
        if (size < 0) return false;
        if (held >= 0) return true;
        int f = at();
        if (f < 0) return false;
        while (next < stops.length && stops[next] < f) next++;
        if (f > 0 && next < stops.length && stops[next] == f || f >= size) { next++; held = f; return true; }
        return budget > 0 && System.nanoTime() - began > budget * 1000000L;
    }
    /** sound only at the app's own pace */
    static boolean loud() { return budget == 0; }

    // ---- the time between refreshes, in microseconds
    private static final int[] gaps = new int[1 << 17];
    private static volatile int gapN;
    private static JSONObject pace() throws Exception {
        int n = gapN; int[] g = Arrays.copyOf(gaps, n); gapN = 0;
        long s = 0; int late = 0, later = 0;
        for (int v : g) { s += v; if (v > 25000) late++; if (v > 42000) later++; }
        Arrays.sort(g);
        JSONObject r = new JSONObject().put("n", n);
        if (n > 0) r.put("mean", s / n).put("p50", g[n / 2]).put("p95", g[(int) (n * .95)]).put("p99", g[(int) (n * .99)]).put("most", g[n - 1]).put("late", late).put("later", later);
        long[] t = took(); JSONArray h = new JSONArray();
        for (int i = 3; i < t.length; i++) h.put(t[i]);
        return r.put("core", new JSONObject().put("n", t[0]).put("mean", t[0] == 0 ? 0 : t[1] / t[0] / 1000).put("most", t[2] / 1000).put("half", h));
    }

    // ---- questions
    static void begin(MainActivity m) {
        a = m;
        if (server == null) { server = new Thread(new Play(), "play"); server.setDaemon(true); server.start(); }
    }
    public void run() {
        try {
            LocalServerSocket s = new LocalServerSocket("sotnplay");
            while (true) {
                final LocalSocket c = s.accept();
                Thread t = new Thread(new Runnable() { public void run() { serve(c); } }, "play-talk");
                t.setDaemon(true); t.start();
            }
        } catch (Exception e) { Log.e("play", "no socket", e); }
    }
    private static void serve(LocalSocket c) {
        try {
            BufferedReader r = new BufferedReader(new InputStreamReader(c.getInputStream(), "UTF-8"));
            OutputStream o = c.getOutputStream(); String l;
            while ((l = r.readLine()) != null) {
                JSONObject b;
                try { b = answer(new JSONObject(l)); } catch (Throwable e) { Log.e("play", l, e); b = new JSONObject().put("error", e.toString()); }
                o.write((b.toString() + "\n").getBytes("UTF-8")); o.flush();
            }
        } catch (Exception e) { Log.w("play", "talk over: " + e); }
        finally { try { c.close(); } catch (Exception ignored) {} }
    }

    private interface Work { void run() throws Exception; }
    /** on the UI thread, or between two frames; back when it's done */
    private static void on(boolean frames, final Work w) throws Exception {
        final CountDownLatch d = new CountDownLatch(1); final Throwable[] bad = new Throwable[1];
        Runnable r = new Runnable() { public void run() { try { w.run(); } catch (Throwable e) { bad[0] = e; } d.countDown(); } };
        if (frames) a.emu.post(r); else ui.post(r);
        if (!d.await(20, TimeUnit.SECONDS)) throw new Exception("no time for it");
        if (bad[0] != null) throw new Exception(bad[0]);
    }
    private static void copy(File from, File to) throws Exception {
        try (InputStream i = new FileInputStream(from); OutputStream o = new FileOutputStream(to)) { byte[] b = new byte[1 << 16]; int n; while ((n = i.read(b)) > 0) o.write(b, 0, n); }
    }
    private static JSONObject where() throws Exception { return new JSONObject().put("at", size < 0 ? -1 : at()).put("size", size).put("held", held).put("running", a.running).put("menu", a.menuVisible); }

    private static JSONObject answer(final JSONObject q) throws Exception {
        final JSONObject r = new JSONObject();
        String w = q.getString("do");
        switch (w) {
            case "hello":                                          // the app, its folder, its screens
                on(false, new Work() { public void run() throws Exception {
                    r.put("version", MainActivity.VERSION).put("package", a.getPackageName()).put("files", a.getExternalFilesDir(null).getAbsolutePath()).put("pid", android.os.Process.myPid())
                            .put("running", a.running).put("menu", a.menuVisible).put("hz", a.emu.displayHz).put("link", a.link != null).put("second", a.presentation != null)
                            .put("root", a.getWindow().getDecorView().getWidth() + "x" + a.getWindow().getDecorView().getHeight())
                            .put("page", a.link == null ? "" : a.link.getWidth() + "x" + a.link.getHeight()).put("game", a.gameView.getWidth() + "x" + a.gameView.getHeight());
                }});
                return r;
            case "prefs": {                                        // settings, for the app's next start
                SharedPreferences.Editor e = a.prefs.edit(); JSONObject s = q.getJSONObject("set");
                for (Iterator<String> i = s.keys(); i.hasNext(); ) {
                    String k = i.next(); Object v = s.get(k);
                    if (v == JSONObject.NULL) e.remove(k); else if (v instanceof Boolean) e.putBoolean(k, (Boolean) v); else if (v instanceof Integer) e.putInt(k, (Integer) v); else e.putString(k, v.toString());
                }
                return r.put("ok", e.commit()).put("all", new JSONObject(a.prefs.getAll()));
            }
            case "js": {                                           // in one of its pages
                final CountDownLatch d = new CountDownLatch(1); final String[] s = new String[1]; final boolean link = "link".equals(q.optString("page", "link"));
                ui.post(new Runnable() { public void run() {
                    WebView v = link ? a.link : a.menu;
                    if (v == null) { d.countDown(); return; }
                    v.evaluateJavascript(q.optString("code"), new ValueCallback<String>() { public void onReceiveValue(String x) { s[0] = x; d.countDown(); } });
                }});
                r.put("came", d.await(q.optInt("ms", 10000), TimeUnit.MILLISECONDS));
                return r.put("is", s[0] == null ? JSONObject.NULL : s[0]);
            }
            case "bright":                                         // this app's windows only: the device's own setting stays
                on(false, new Work() { public void run() throws Exception {
                    float v = (float) q.getDouble("v");
                    WindowManager.LayoutParams p = a.getWindow().getAttributes(); p.screenBrightness = v; a.getWindow().setAttributes(p);
                    if (a.presentation != null) { p = a.presentation.getWindow().getAttributes(); p.screenBrightness = v; a.presentation.getWindow().setAttributes(p); }
                }});
                return r.put("ok", true);
            case "load": {                                         // a recording, and where to stand still
                JSONArray s = q.optJSONArray("stops"); int[] v = new int[s == null ? 0 : s.length()];
                for (int i = 0; i < v.length; i++) v[i] = s.getInt(i);
                size = -1; held = -1; next = 0; stops = v;
                size = load(q.getString("rec"), q.optInt("whence", 1));
                return r.put("size", size);
            }
            case "start": {                                        // a game, from a state or from the disc
                final File state = q.has("state") ? new File(q.getString("state")) : null, card = q.has("card") ? new File(q.getString("card")) : null;
                on(false, new Work() { public void run() throws Exception {
                    a.stopGame(); a.cardFile().delete();
                    if (card != null) copy(card, a.cardFile());
                    a.startGame(0, state, 0);
                }});
                return where();
            }
            case "menu": on(false, new Work() { public void run() { a.showMenu(q.optBoolean("up")); }}); return where();
            case "budget": budget = q.getInt("ms"); return where();
            case "go": held = -1; return where();
            case "free": size = -1; held = -1; return where();     // no recording any more: the game goes on by itself
            case "at": return where();
            case "wait": {
                long end = System.nanoTime() + q.optInt("ms", 20000) * 1000000L;
                while (held < 0 && System.nanoTime() < end) Thread.sleep(4);
                return where();
            }
            case "ram":                                            // pieces of the game's memory, all of one moment
                on(true, new Work() { public void run() throws Exception {
                    JSONArray o = q.getJSONArray("of"), b = new JSONArray();
                    for (int i = 0; i < o.length(); i++) { byte[] x = Native.readRam((int) o.getJSONArray(i).getLong(0), o.getJSONArray(i).getInt(1)); b.put(x == null ? JSONObject.NULL : Base64.encodeToString(x, Base64.NO_WRAP)); }
                    r.put("is", b);
                }});
                return r;
            case "poke": on(true, new Work() { public void run() throws Exception { r.put("ok", Native.writeRam((int) q.getLong("a"), Base64.decode(q.getString("b"), Base64.DEFAULT))); }}); return r;
            case "keep": on(true, new Work() { public void run() throws Exception { r.put("ok", Native.saveState(q.getString("to"))); }}); return r;
            case "back": on(true, new Work() { public void run() throws Exception { r.put("ok", Native.loadState(q.getString("from"))); }}); return r;
            case "differs": on(true, new Work() { public void run() throws Exception { r.put("n", differs(q.getString("from"))); }}); return r;
            case "sums": on(true, new Work() { public void run() throws Exception { r.put("n", sums(q.getString("to"))); }}); return r;
            case "pace": return pace();
            case "stop": on(false, new Work() { public void run() { a.stopGame(); a.showMenu(true); }}); size = -1; held = -1; return where();
            default: throw new Exception("what is " + w);
        }
    }
}
