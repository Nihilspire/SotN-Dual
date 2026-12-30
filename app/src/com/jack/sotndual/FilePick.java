package com.jack.sotndual;

import android.app.Activity;
import android.content.ClipData;
import android.content.ContentResolver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;

/**
 * Choosing files in Android's own file picker (0.35, Koudelka Dual 0.17's). PICK DISC, BIOS and IMPORT CARD open it; to 0.34 they opened a list of the app's own that
 * began at the device's storage and couldn't leave it, so an SD card was out of reach (a tester's Thor, with Koudelka Dual). That list is still there for a device with no picker.
 *
 * The picker hands over an address, not a path, and the emulator reads discs by path. DocPath says where the file can be, and a place counts only when
 * the app can open it there and it's as long as the document. A file with no such place (a USB drive Android keeps to itself, a cloud, file access not allowed)
 * can be copied into the app's folder, which the menu page asks first. A BIOS and a memory card are small and are read from the address itself.
 *
 * The page hears of all this through state(): what was picked waits there until the page has taken it, so nothing is lost when Android had to make the app
 * anew while the picker was up. The request code says which disc was asked for.
 */
final class FilePick {
    static final int BIOS = 17, CARD = 18, DISC = 32;      // DISC + 0 for Disc 1, + 1 for the next, as many as DiscFinder.DISCS
    private static final String SHOW_ADVANCED = "android.content.extra.SHOW_ADVANCED", SHOW_ADVANCED_10 = "android.provider.extra.SHOW_ADVANCED",
            INITIAL_URI = "android.provider.extra.INITIAL_URI";
    /** a copy that isn't whole yet has this at its end; one left by an app that was closed is thrown away at the next start */
    static final String PART = ".copying";
    /** the most of a picked BIOS or memory card that's read: longer than either, so that a longer file shows as one */
    private static final int SMALL = 1 << 20;

    interface Host {
        /** the app's own folder: where a copy goes */
        File folder();
        /** every file a disc is chosen from, by place, "" for a place with none: where the picker opens, and what drop() leaves alone */
        String[] discs();
        /** the PlayStation folder the search came across, or null */
        File likely();
        /** state() has something new (any thread) */
        void changed();
        /** a BIOS or a memory card, whole; null when it can't be read (a thread of its own) */
        void small(int kind, String name, byte[] data);
    }

    private final Activity a;
    private final SharedPreferences prefs;
    private final Host host;
    final DocPath where;

    FilePick(Activity a, SharedPreferences prefs, File primary, Host host) { this.a = a; this.prefs = prefs; this.host = host; where = new DocPath(primary); }

    // ---------------------------------------------------------------- opening it
    /** code: BIOS, CARD or DISC + a disc's place. False when the device has no picker of any kind. UI thread. */
    boolean open(int code) {
        int kind = code >= DISC ? DISC : code;
        Uri at = Build.VERSION.SDK_INT >= 26 ? start(kind, code - DISC) : null;
        for (String action : new String[] { Intent.ACTION_OPEN_DOCUMENT, Intent.ACTION_GET_CONTENT }) {
            Intent i = new Intent(action).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(SHOW_ADVANCED, true).putExtra(SHOW_ADVANCED_10, true);
            if (kind == DISC && DiscFinder.DISCS > 1) i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
            if (at != null) i.putExtra(INITIAL_URI, at);
            try { a.startActivityForResult(i, code); CrashReport.step("file picker opened: " + name(code)); return true; }
            catch (Exception e) { CrashReport.step("no file picker for " + action, e); }
        }
        return false;
    }
    private static String name(int code) { return code == BIOS ? "BIOS" : code == CARD ? "memory card" : DiscFinder.DISCS > 1 ? "Disc " + (code - DISC + 1) : "the disc"; }

    /** Where it opens: for a disc, where that disc is now, else another one; then where the last of its kind was picked, while that's still there; then, for a disc, the
     *  PlayStation folder the search came across, or a card. Never a place that has gone meanwhile: Android would open its picker wherever it had been last (seen on a
     *  Pocket Duo with Koudelka Dual 0.17, which didn't look). */
    private Uri start(int kind, int slot) {
        String id = null;
        if (kind == DISC) {
            String[] now = host.discs();
            for (int s = -1; s < now.length && id == null; s++) {
                File f = new File(now[s < 0 ? slot : s]);
                if (f.isFile() && !CardWatch.going(where, f)) id = where.id(f.getParentFile());
            }
        }
        String last = prefs.getString("pickAt" + kind, "");
        if (id == null && !last.isEmpty()) {
            List<File> at = where.of(last);
            if (at.isEmpty()) return Uri.parse(last);                                        // a cloud, or a drive with a provider of its own: only Android can tell
            for (File f : at) if (id == null && still(f.getParentFile())) id = where.id(f.getParentFile());
        }
        File ps = id == null && kind == DISC ? host.likely() : null;
        if (ps != null && still(ps)) id = where.id(ps);
        if (id == null && kind == DISC) for (String v : cards(a)) { id = v + ":"; break; }
        return DocumentsContract.buildDocumentUri(DocPath.STORAGE, id == null ? "primary:" : id);
    }

    /** A folder that's there; or that can be, on a storage that Android has and the app can't look into. (A card that's out but still in the slot is none of those: cards.) */
    private boolean still(File dir) {
        String id = where.id(dir);
        if (id == null || CardWatch.going(where, dir)) return false;
        if (dir.isDirectory()) return true;
        String vol = id.substring(0, id.indexOf(':'));
        boolean own = vol.equals("primary");
        return (own || cards(a).contains(vol)) && (own ? where.primary : new File(where.top, vol)).list() == null;
    }

    // ---------------------------------------------------------------- what storage there is
    /** The IDs of the cards and drives that are in ("1A2B-3C4D"), also of one that Android doesn't let apps look into. Android also lists a card that was ejected and is still in the
     *  slot: that one isn't among them here, or the picker would be sent to a folder on it. */
    static List<String> cards(Context c) {
        List<String> l = new ArrayList<String>();
        Map<String, String> all = CardWatch.states(c);
        if (all != null) for (Map.Entry<String, String> e : all.entrySet()) if (CardWatch.in(e.getValue())) l.add(e.getKey());
        return l;
    }

    /** Every storage the app can look through: the device's own, then cards and drives. Asked in every way there is, since not each finds them all. */
    static List<File> storages(Context c, DocPath where) {
        List<File> l = new ArrayList<File>(), out = new ArrayList<File>();
        l.add(where.primary);
        try {
            File[] ext = c.getExternalFilesDirs(null);                                       // .../Android/data/<app>/files on each: the root is what's above Android/
            if (ext != null) for (File f : ext) {
                int i = f == null ? -1 : f.getAbsolutePath().indexOf("/Android/data/");
                if (i > 0) l.add(new File(f.getAbsolutePath().substring(0, i)));
            }
        } catch (Exception ignored) {}
        for (String id : cards(c)) l.add(new File(where.top, id));
        String[] in = where.top.list();
        if (in != null) { Arrays.sort(in); for (String s : in) l.add(new File(where.top, s)); }
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream("/proc/mounts"), "UTF-8"))) {
            String s, top = where.top.getAbsolutePath() + "/";
            while ((s = r.readLine()) != null) { String[] p = s.split(" "); if (p.length > 1 && p[1].startsWith(top) && p[1].indexOf('/', top.length()) < 0) l.add(new File(p[1].replace("\\040", " "))); }
        } catch (Exception ignored) {}
        for (File f : l) {
            String n = f.getName();
            if (!f.equals(where.primary) && (n.equals("emulated") || n.equals("self") || n.equals("sdcard0") && where.primary.isDirectory()) || CardWatch.going(where, f)) continue;
            if (!out.contains(f) && f.isDirectory() && f.list() != null) out.add(f);
        }
        return out;
    }

    // ---------------------------------------------------------------- what came back
    /** A picked file: the name and size Android gives, its address, and its path when the app can read it there. */
    static final class Item {
        String name = "", uri = "", path = "";
        long size;
        JSONObject json() throws Exception {
            return new JSONObject().put("name", name).put("uri", uri).put("path", path).put("size", size).put("slot", path.isEmpty() ? DiscFinder.slot(name) : DiscFinder.slot(new File(path)));
        }
    }
    /** A file the app came across itself, for the page: its name, its path, which disc it seems to be (-1: can't tell), whether it's the names that say so and not
     *  its length alone, and its folder as the player knows it. */
    JSONObject json(File f) throws Exception {
        return new JSONObject().put("name", f.getName()).put("path", f.getAbsolutePath()).put("size", f.length()).put("slot", DiscFinder.slot(f)).put("named", DiscFinder.named(f))
                .put("where", where.say(f.getParentFile()));
    }
    private JSONObject picked;                               // waits here for the page
    private int n;
    private volatile boolean looking;

    /** From onActivityResult: true when the answer was this one's. */
    boolean result(final int code, int res, Intent data) {
        if (code != BIOS && code != CARD && (code < DISC || code >= DISC + DiscFinder.DISCS)) return false;
        final List<Uri> us = new ArrayList<Uri>();
        if (res == Activity.RESULT_OK && data != null) {
            ClipData c = data.getClipData();
            if (c != null) for (int i = 0; i < c.getItemCount(); i++) { Uri u = c.getItemAt(i).getUri(); if (u != null && !us.contains(u)) us.add(u); }
            if (us.isEmpty() && data.getData() != null) us.add(data.getData());
        }
        if (us.isEmpty()) { CrashReport.step("file picker closed, nothing picked: " + name(code)); return true; }
        prefs.edit().putString("pickAt" + (code >= DISC ? DISC : code), us.get(0).toString()).apply();
        looking = true;
        host.changed();
        new Thread(new Runnable() { public void run() {
            if (code < DISC) {
                Item t = new Item();
                byte[] b = null;
                try { t = look(us.get(0), false); b = whole(a.getContentResolver().openInputStream(us.get(0))); }
                catch (Exception e) { CrashReport.step("the picked file can't be read: " + name(code) + ": " + why(e)); }
                looking = false;
                host.small(code, t.name, b);
                return;
            }
            JSONArray fs = new JSONArray();
            int by = 0, card = 0;
            String at = "";
            for (Uri u : us) try {
                Item t = look(u, true);
                if (!t.path.isEmpty()) { by++; if (at.isEmpty()) at = t.path; if (where.onCard(new File(t.path))) card++; }
                fs.put(t.json());
            } catch (Exception e) { CrashReport.step("a picked file can't be looked at: " + why(e)); }
            if (!at.isEmpty()) prefs.edit().putString("pickAt" + DISC, DocPath.file(at)).apply();   // by its path: an address from Downloads is a number, which doesn't say where that was
            CrashReport.step("picked for " + name(code) + ": " + us.size() + (us.size() == 1 ? " file, " : " files, ") + by + " with a path" + (card > 0 ? ", " + card + " on a card" : ""));
            hand(code - DISC, fs, false, "");
        }}, "picked").start();
        return true;
    }

    /** A small file whole; of one that's longer than SMALL, a byte more than that. */
    private static byte[] whole(InputStream in) throws IOException {
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        byte[] b = new byte[65536];
        try { int r; while (o.size() <= SMALL && (r = in.read(b, 0, Math.min(b.length, SMALL + 1 - o.size()))) > 0) o.write(b, 0, r); }
        finally { in.close(); }
        return o.toByteArray();
    }

    private void hand(int slot, JSONArray files, boolean copied, String err) {
        synchronized (this) {
            looking = false;
            try { picked = new JSONObject().put("n", ++n).put("slot", slot).put("files", files).put("copied", copied).put("err", err); } catch (Exception ignored) {}
        }
        host.changed();
    }
    /** For state(). */
    synchronized void state(JSONObject o) throws Exception {
        if (picked != null) o.put("picked", picked);
        if (looking) o.put("picking", true);
        if (run != 0) o.put("copy", copyNow());
    }
    /** The page has it. */
    synchronized void taken(int which) { if (picked != null && picked.optInt("n") == which) picked = null; }

    private Item look(Uri u, boolean path) throws Exception {
        Item t = new Item();
        t.uri = u.toString();
        ContentResolver cr = a.getContentResolver();
        try {
            Cursor c = cr.query(u, new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE }, null, null, null);
            if (c != null) try {
                if (c.moveToFirst()) {
                    int i = c.getColumnIndex(OpenableColumns.DISPLAY_NAME), j = c.getColumnIndex(OpenableColumns.SIZE);
                    if (i >= 0 && !c.isNull(i)) t.name = c.getString(i);
                    if (j >= 0 && !c.isNull(j)) t.size = c.getLong(j);
                }
            } finally { c.close(); }
        } catch (Exception e) { CrashReport.step("the picked file has no name: " + why(e)); }
        if (path) {
            for (File f : where.of(t.uri)) if (t.path.isEmpty() && there(f, t.size)) t.path = f.getAbsolutePath();
            if (t.path.isEmpty()) opened(u, t);
            File list = t.path.isEmpty() ? null : DiscFinder.lister(new File(t.path));        // a file of a set (.bin, .cue, .iso): the one the emulator starts from
            if (list != null && !list.getPath().equals(t.path)) { t.path = list.getPath(); t.name = list.getName(); t.size = list.length(); CrashReport.step("a file of a set was picked: the " + DiscFinder.ext(t.name) + " is taken"); }
        }
        if (t.name.isEmpty() || !t.path.isEmpty() && DiscFinder.ext(t.name).isEmpty()) {
            String s = t.path.isEmpty() ? DocPath.decode(t.uri) : t.path;
            t.name = s.substring(Math.max(s.lastIndexOf('/'), t.path.isEmpty() ? s.lastIndexOf(':') : -1) + 1);
        }
        return t;
    }
    /** how long a picked file may take to open: a cloud's provider fetches it whole first. After that it's one to be copied in, which can be watched and stopped */
    private static final int OPEN_MS = 6000;
    /** The open file itself says where it is, and how long. */
    private void opened(final Uri u, Item t) {
        final long[] size = { 0 };
        final String[] link = { null };
        Thread w = new Thread(new Runnable() { public void run() {
            try {
                ParcelFileDescriptor p = a.getContentResolver().openFileDescriptor(u, "r");
                if (p != null) try { size[0] = p.getStatSize(); link[0] = android.system.Os.readlink("/proc/self/fd/" + p.getFd()); } finally { p.close(); }
            } catch (Exception e) { CrashReport.step("the picked file doesn't open: " + why(e)); }
        }}, "picked-open");
        w.start();
        try { w.join(OPEN_MS); } catch (InterruptedException ignored) {}
        if (w.isAlive()) { CrashReport.step("the picked file takes long to open"); return; }
        if (size[0] > 0) t.size = size[0];
        File f = where.placed(link[0]);
        if (f != null && there(f, t.size)) t.path = f.getAbsolutePath();
    }
    /** The app can read it there, and it's the same file by its length. */
    private static boolean there(File f, long size) {
        if (!f.isFile() || size > 0 && f.length() != size) return false;
        try { FileInputStream in = new FileInputStream(f); try { in.read(); } finally { in.close(); } return true; }
        catch (IOException e) { return false; }
    }

    // ---------------------------------------------------------------- a copy, for a file with no path
    /** copies so far, of every screen this process had: one that was stopped can still be waiting on a cloud, and must not take a later one for its own */
    private static final AtomicInteger COUNT = new AtomicInteger();
    /** the number of the copy that's on, 0 when none is; one with another number was stopped, and gives up as soon as it gets to look */
    private volatile int run;
    private volatile long done, total;
    private volatile int at, of;
    private volatile String copyName = "", copyFrom = "";       // the file being copied: its name and its address
    private int copySlot;
    private JSONArray copied;                                // what's in whole so far
    /** what the last copy made, and is the app's to throw away again if it turns out to be of no use. Not a file that was there before and served again. */
    private final List<String> mine = new ArrayList<String>();

    private JSONObject copyNow() throws Exception { return new JSONObject().put("name", copyName).put("at", at).put("of", of).put("done", done).put("total", total); }
    /** "" when none is on. */
    String copyState() { try { return run != 0 ? copyNow().toString() : ""; } catch (Exception e) { return ""; } }
    void stopCopy() { end(run, "STOPPED."); }
    private static final String CARD_OUT = "THE SD CARD OR DRIVE CAME OUT.";
    private boolean going(String uri) { for (File f : where.of(uri)) if (CardWatch.going(where, f)) return true; return false; }
    /** Cards are going out: a copy from one stops, so that its file is closed. held: something on them is still open, so a copy that doesn't say where it's from is. */
    void cardGoes(boolean held) { if (run != 0 && (going(copyFrom) || held && where.of(copyFrom).isEmpty())) end(run, CARD_OUT); }
    /** The copy is over, by itself or by STOP COPYING, once: what's in whole goes to the page like picked files. */
    private void end(int my, String err) {
        JSONArray l;
        synchronized (this) {
            if (my == 0 || my != run) return;
            run = 0; l = copied;
        }
        CrashReport.step("copied: " + l.length() + " of " + of + (err.isEmpty() ? "" : ", " + err));
        hand(copySlot, l, true, err);
    }
    long room() { return host.folder().getUsableSpace(); }

    /** Copies picked files ([{uri, name, size}]) into the app's folder, one after another; then they come back like picked ones, with their paths. */
    void copy(int slot, String files) {
        final List<Item> l = new ArrayList<Item>();
        try {
            JSONArray fs = new JSONArray(files);
            for (int i = 0; i < fs.length(); i++) { JSONObject f = fs.getJSONObject(i); Item t = new Item(); t.uri = f.getString("uri"); t.name = f.optString("name"); t.size = f.optLong("size", 0); l.add(t); }
        } catch (Exception e) { return; }
        if (l.isEmpty()) return;
        final int my;
        synchronized (this) {
            if (run != 0) return;
            at = 1; of = l.size(); done = 0; total = l.get(0).size; copyName = l.get(0).name; copyFrom = l.get(0).uri; copySlot = slot; copied = new JSONArray();
            run = my = COUNT.incrementAndGet();
        }
        synchronized (mine) { mine.clear(); }
        CrashReport.step("copying " + l.size() + (l.size() == 1 ? " disc" : " discs") + " into the app's folder");
        new Thread(new Runnable() { public void run() {
            for (int i = 0; i < l.size(); i++) {
                Item t = l.get(i);
                synchronized (FilePick.this) { if (run != my) return; at = i + 1; done = 0; total = t.size; copyName = t.name; copyFrom = t.uri; }
                String err = one(t, my);
                if (!err.isEmpty()) { end(my, err); return; }
                synchronized (FilePick.this) { if (run != my) return; try { copied.put(t.json()); } catch (Exception ignored) {} }
            }
            end(my, "");
        }}, "copy").start();
        host.changed();
    }
    /** One file; "" or why not. */
    private String one(Item t, int my) {
        File dir = host.folder(), to = new File(dir, safe(t.name));
        if (to.isFile() && t.size > 0 && to.length() == t.size) { t.path = to.getAbsolutePath(); return ""; }   // it's there from an earlier time
        String base = to.getName(), x = DiscFinder.ext(base);
        for (int k = 2; to.exists(); k++) to = new File(dir, base.substring(0, base.length() - x.length()) + " (" + k + ")" + x);
        long room = dir.getUsableSpace();
        if (t.size > 0 && room < t.size + (32 << 20)) return "NOT ENOUGH ROOM: " + mb(t.size) + " NEEDED, " + mb(room) + " FREE.";
        File part = new File(dir, to.getName() + "." + my + PART);
        if (going(t.uri)) return CARD_OUT;
        try {
            InputStream in = a.getContentResolver().openInputStream(Uri.parse(t.uri));
            if (in == null) throw new IOException("no stream");
            try {
                if (run != my) return "STOPPED.";
                FileOutputStream o = new FileOutputStream(part);
                try {
                    byte[] b = new byte[1 << 18]; int r;
                    while (run == my && (r = in.read(b)) > 0 && run == my) { o.write(b, 0, r); done += r; }
                    if (run == my) o.getFD().sync();
                } finally { o.close(); }
            } finally { in.close(); }
            if (run != my) { part.delete(); return "STOPPED."; }
            if (t.size > 0 && part.length() != t.size) throw new IOException("it ended early");
            if (!part.renameTo(to)) throw new IOException("it can't be put in place");
        } catch (Exception e) {
            part.delete();
            if (run != my) return "STOPPED.";
            CrashReport.step("the copy failed: " + why(e));
            for (File f : where.of(t.uri)) if (CardWatch.lost(a, where, f)) return run == my ? CARD_OUT : "STOPPED.";
            return String.valueOf(e.getMessage()).contains("ENOSPC") ? "THE DEVICE IS FULL." : "THE FILE COULD NOT BE READ TO THE END.";
        }
        t.path = to.getAbsolutePath();
        t.name = to.getName();
        synchronized (mine) { mine.add(t.path); }
        return "";
    }
    /** A copy that isn't the disc it should be goes again. Never one that a disc is chosen from, and nothing else is ever deleted here. */
    void drop(String path) {
        for (String d : host.discs()) if (same(path, d)) return;
        synchronized (mine) { if (mine.remove(path)) new File(path).delete(); }
    }
    /** The same file, however its path is written (/sdcard/... and /storage/emulated/0/...). */
    private static boolean same(String a, String b) {
        if (a.isEmpty() || b.isEmpty() || a.equals(b)) return a.equals(b);
        try { return new File(a).getCanonicalPath().equals(new File(b).getCanonicalPath()); } catch (IOException e) { return true; }   // can't tell: it stays
    }

    /** Halves of copies that an app that was closed left behind, in its folder now or in the one it has without file access. */
    void tidy() {
        if (run != 0) return;
        for (File d : new File[] { host.folder(), a.getExternalFilesDir(null) }) {
            File[] fs = d == null ? null : d.listFiles();
            if (fs != null) for (File f : fs) if (f.getName().endsWith(PART) && f.isFile()) f.delete();
        }
    }

    /** What went wrong, for the crash report's trail: without addresses and paths, which say what the player calls their files and folders. */
    static String why(Throwable e) { return String.valueOf(e).replaceAll("(?:content://|file://|/(?:storage|mnt|data|sdcard)/).*?(?=: |$)", "(a file)"); }
    static String safe(String name) {
        String s = name.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_").trim();
        while (s.startsWith(".")) s = s.substring(1);
        if (s.length() > 120) { String x = DiscFinder.ext(s); s = s.substring(0, 120 - Math.min(x.length(), 20)) + (x.length() > 20 ? "" : x); }
        return s.isEmpty() ? "disc" : s;
    }
    static String mb(long n) { return n >= 1000000000L ? String.format(Locale.US, "%.1f GB", n / 1e9) : Math.round(n / 1e6) + " MB"; }
}
