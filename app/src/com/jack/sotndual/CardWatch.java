package com.jack.sotndual;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.net.Uri;
import android.os.Handler;
import android.os.SystemClock;

import java.io.File;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * An SD card or a USB drive that goes out, or comes in, while the app is open (0.35, Koudelka Dual 0.19's).
 *
 * Android wants no file open on a card that it takes away, and says so twice: in a message to every app (ACTION_MEDIA_EJECT), and with a signal, SIGINT, to each process that has a
 * file open there. Five seconds after the signal it looks again, and ends whoever still has one. Up to 0.34 the app heard neither. The signal ended it on the spot, the next start
 * took that for a crash, and the launcher went on showing discs that weren't there. Now the signal is caught (jni/cardsig.c; a thread of its own waits for it here) and what's open on
 * the card is closed: the game if its disc is there, with the player's place kept (MainActivity's cardHost), and the files the pages read.
 *
 * The card can still be read during those five seconds, and a file opened there then counts as well. So a card on its way out is remembered until it's gone (leaving), and what's on it
 * counts as not there (going). Android's later messages say when it's gone, and when a card is in.
 *
 * Which card it is, the links of the app's own open files say: Android goes by the same. No path and no card's ID goes into the crash report's trail.
 */
final class CardWatch extends BroadcastReceiver {
    /** What it needs from the app. All of it on the UI thread but closeFiles. */
    interface Host {
        /** Cards are going: nothing on them may stay open, and the search and a copy keep off them. held: with closeFiles done, something there is still open. */
        void cardGoes(boolean held);
        /** Closes the files that the pages read. On a thread of its own, since a read from a card that was pulled out can take its time. */
        void closeFiles();
        /** A card is in, and can be looked into; or one that was going has stayed after all. top: its folder. */
        void cardCame(File top);
        /** A card is gone. */
        void cardGone();
        boolean inFront();
    }

    /** How long a card may take to go (Android gives the processes on it 20 s), and when one that's still in after a signal counts as staying: ms. */
    private static final long LONGEST = 40000, STAYS = 3000;

    /** the cards on their way out, by their IDs, and when Android last said so. The process's, like the signal: a screen made anew finds them here */
    private static final Map<String, Long> leaving = new ConcurrentHashMap<String, Long>();       // a Map: ConcurrentHashMap's own keySet has another type on older Androids
    /** the trail's last state says that a card is going */
    private static volatile boolean said;
    private static volatile CardWatch now;
    private static boolean watching;

    private final Context c;
    private final DocPath where;
    private final Handler ui;
    private final Host host;
    private volatile boolean closed;

    CardWatch(Context c, DocPath where, Handler ui, Host host) { this.c = c; this.where = where; this.ui = ui; this.host = host; }

    /** From onCreate, once the native library is loaded. */
    void start() {
        now = this;
        IntentFilter f = new IntentFilter();
        for (String a : new String[] { Intent.ACTION_MEDIA_MOUNTED, Intent.ACTION_MEDIA_EJECT, Intent.ACTION_MEDIA_UNMOUNTED, Intent.ACTION_MEDIA_REMOVED, Intent.ACTION_MEDIA_BAD_REMOVAL }) f.addAction(a);
        f.addDataScheme("file");
        try { c.registerReceiver(this, f); } catch (Exception e) { CrashReport.step("no word of cards from Android", e); }
        if (!leaving.isEmpty() || said) ui.postDelayed(look, 1000);
        if (watching) return;
        watching = true;
        Thread t = new Thread(new Runnable() { public void run() {
            while (Native.cardAsked()) asked();
            CrashReport.step("a card's signal can't be caught here");
        }}, "card-watch");
        t.setDaemon(true);
        t.start();
    }
    /** From onDestroy. */
    void close() {
        closed = true;
        if (now == this) now = null;
        try { c.unregisterReceiver(this); } catch (Exception ignored) {}
    }

    // ---------------------------------------------------------------- which card
    /** The ID of the card or drive that a file is on ("1A2B-3C4D"), or null: the device's own storage, or no place at all. */
    static String vol(DocPath where, File f) {
        String i = f == null ? null : where.id(where.placed(f.getPath()));
        return i == null || i.startsWith("primary:") ? null : i.substring(0, i.indexOf(':'));
    }
    /** It's on a card that is on its way out: it can perhaps still be read, but mustn't be. Any thread. */
    static boolean going(DocPath where, File f) {
        if (leaving.isEmpty()) return false;
        String v = vol(where, f);
        return v != null && leaving.containsKey(v);
    }
    /** The folders of the cards on their way out. */
    static List<File> going(DocPath where) {
        List<File> l = new ArrayList<File>();
        for (String v : leaving.keySet()) l.add(new File(where.top, v));
        return l;
    }
    /** It's on a card that isn't in, or is going. */
    boolean out(File f) {
        String v = vol(where, f);
        return v != null && (leaving.containsKey(v) || !FilePick.cards(c).contains(v) && new File(where.top, v).list() == null);
    }

    /** What Android says of each card and drive ("mounted", "ejecting", "unmounted" ...), by its ID; null when it can't be asked (Android 6). */
    static Map<String, String> states(Context c) {
        try {
            Map<String, String> m = new LinkedHashMap<String, String>();
            Object sm = c.getSystemService(Context.STORAGE_SERVICE);
            for (Object v : (List<?>) sm.getClass().getMethod("getStorageVolumes").invoke(sm)) {
                Object id = v.getClass().getMethod("getUuid").invoke(v);
                if (id != null) m.put(id.toString(), String.valueOf(v.getClass().getMethod("getState").invoke(v)));
            }
            return m;
        } catch (Exception e) { return null; }
    }
    static boolean in(String state) { return "mounted".equals(state) || "mounted_ro".equals(state); }
    /** A read of a file failed: because its card or drive is out, or on its way? Android's word of it can come a moment after. Waits for it, so not on the UI thread. */
    static boolean lost(Context c, DocPath where, File f) {
        String v = vol(where, f);
        for (int k = 0; v != null && k < 10; k++) {
            if (k > 0) SystemClock.sleep(250);
            Map<String, String> m = states(c);
            if (leaving.containsKey(v) || m != null && !in(m.get(v))) return true;
        }
        return false;
    }
    private Set<String> ejecting() {
        Set<String> l = new HashSet<String>();
        Map<String, String> m = states(c);
        if (m != null) for (Map.Entry<String, String> e : m.entrySet()) if ("ejecting".equals(e.getValue())) l.add(e.getKey());
        return l;
    }

    /** The cards this app has a file open on. */
    private Set<String> open() {
        Set<String> l = new HashSet<String>();
        String[] fds = new File("/proc/self/fd").list();
        if (fds != null) for (String n : fds) {
            try { String v = vol(where, new File(android.system.Os.readlink("/proc/self/fd/" + n))); if (v != null) l.add(v); }
            catch (Exception ignored) {}                       // closed meanwhile
        }
        return l;
    }

    // ---------------------------------------------------------------- it goes
    private static void mark() { said = true; CrashReport.step(CrashReport.CARD); }

    /** The signal came: this app has a file open on a card that's going. The card-watch thread. */
    private static void asked() {
        mark();                                                // before anything else: if Android ends the app after all, that's no crash
        for (int k = 0; k < 4; k++) {                          // more than one look: the file can have been closed a moment ago, before Android's word of the card is here
            CardWatch w = now;
            if (w != null && w.known()) return;
            SystemClock.sleep(300);
        }
        Native.cardNot();
    }
    /** Finds the card the signal is about, and has everything on it closed. False when it's about none. */
    private boolean known() {
        Set<String> on = open();
        if (on.isEmpty()) on = ejecting();
        if (on.isEmpty() && leaving.isEmpty()) return false;   // else it was closed already, after the message
        goes(on);
        return true;
    }
    private void goes(Set<String> vols) {
        for (String v : vols) leaving.put(v, SystemClock.uptimeMillis());
        if (closed) return;
        ui.post(tell);
        shut(false);
    }
    private volatile boolean shutting;
    /** Closes what the pages have open. With ask: what's open there after that is the game's or a copy's, whatever their names and lists say, and the host hears of it. */
    private void shut(final boolean ask) {
        if (shutting) return;                                  // the last one still waits for a read to come back
        shutting = true;
        new Thread(new Runnable() { public void run() {
            try { host.closeFiles(); } finally { shutting = false; }
            if (ask && held()) ui.post(new Runnable() { public void run() { if (!closed && !leaving.isEmpty()) host.cardGoes(true); } });
        }}, "card-close").start();
    }
    /** A file is open on a card that's going. */
    private boolean held() { Set<String> on = open(); on.retainAll(leaving.keySet()); return !on.isEmpty(); }
    private final Runnable tell = new Runnable() { public void run() {
        if (closed) return;
        if (!leaving.isEmpty()) host.cardGoes(false);
        ui.removeCallbacks(look);
        ui.postDelayed(look, 1000);
    } };

    /** Once a second while a card is going: is it gone, or does it stay after all? And is everything on it closed? */
    private final Runnable look = new Runnable() { public void run() {
        if (closed) return;
        ui.removeCallbacks(look);
        Map<String, String> m = leaving.isEmpty() ? null : states(c);
        long t = SystemClock.uptimeMillis();
        boolean gone = false;
        for (Map.Entry<String, Long> e : leaving.entrySet()) {
            String s = m == null ? null : m.get(e.getKey());
            long past = t - e.getValue();
            if (past < LONGEST && (m == null || (in(s) ? past < STAYS : "ejecting".equals(s)))) continue;
            leaving.remove(e.getKey());
            if (in(s)) came(e.getKey()); else gone = true;
        }
        if (gone) host.cardGone();
        if (!leaving.isEmpty()) {
            if (held()) shut(true);
            ui.postDelayed(look, 1000);
        } else if (said) {
            said = false;
            CrashReport.step(host.inFront() ? CrashReport.FG : CrashReport.BG);
        }
    } };
    /** From onResume, which has just written that the app is in front: with a card going, an end now is no crash. */
    void resumed() { if (said) CrashReport.step(CrashReport.CARD); }

    // ---------------------------------------------------------------- Android's messages. UI thread
    /** The card a message is about: by its folder, or by what Android sends along when the folder is gone already. Null for the device's own storage. */
    private String card(Intent i) {
        Uri u = i.getData();
        String v = u == null || u.getPath() == null ? null : vol(where, new File(u.getPath()));
        if (v == null) try {
            Object s = i.getParcelableExtra("android.os.storage.extra.STORAGE_VOLUME"), id = s == null ? null : s.getClass().getMethod("getUuid").invoke(s);    // Android 7
            if (id != null) v = id.toString();
        } catch (Exception ignored) {}
        return v;
    }
    @Override public void onReceive(Context x, Intent i) {
        if (closed) return;
        String a = String.valueOf(i.getAction()), v = card(i);
        if (Intent.ACTION_MEDIA_MOUNTED.equals(a)) {
            if (v == null) return;
            leaving.remove(v);
            came(v);
        } else if (Intent.ACTION_MEDIA_EJECT.equals(a)) {
            Set<String> vs = new HashSet<String>();
            if (v != null) vs.add(v); else vs = ejecting();
            if (vs.isEmpty()) return;
            Set<String> on = open();
            on.retainAll(vs);
            CrashReport.step("a card is going out" + (on.isEmpty() ? "" : ", with a file of ours open on it"));
            if (!on.isEmpty()) mark();
            goes(vs);
        } else {
            CrashReport.step("a card is out");
            if (v != null) {
                leaving.put(v, SystemClock.uptimeMillis());    // also when the word of its going was missed, or hasn't been seen to yet: nothing on it goes on now
                host.cardGoes(false);
                leaving.remove(v);
            }
            host.cardGone();
            look.run();
        }
    }

    /** Android says that a card is in a moment before the app can look into it. */
    private void came(final String v) {
        final File top = new File(where.top, v);
        new Thread(new Runnable() { public void run() {
            int n = 0;
            while (top.list() == null && ++n < 10) try { Thread.sleep(500); } catch (InterruptedException e) { return; }
            CrashReport.step("a card is in" + (n < 10 ? "" : ", and the app can't look into it"));
            ui.post(new Runnable() { public void run() { if (!closed && !leaving.containsKey(v)) host.cardCame(top); } });
        }}, "card-came").start();
    }
}
