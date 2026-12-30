package com.jack.sotndual;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * What went wrong last run (0.15, Dual Playbook chapter 15; Mega Man Legends Dual 0.19's, from Vagrant Story Dual 0.33's, which came from Wario Land 2 Dual 0.18). Plain Java, no Android classes,
 * so test/crash runs it on the PC; CrashCollect.java does the Android parts (Android's own record of how the app ended, the
 * device, the log, saving and the box at the next start).
 *
 * While the app runs it keeps a trail: one line per step that matters (START, the disc loading, the sound starting, a new
 * picture size, the menu, going to the background), never one per frame. A Java error on any thread writes java.txt; a
 * native crash writes native.txt (jni/crashlog.c). At the next start the last run's trail and those files, with Android's
 * record, become one report when the run ended badly: a crash, or the app gone while it was on screen.
 *
 * Changes from Wario Land 2's: the trail starts again past 256 KB, keeping its first line (the pid); the report's ROM
 * section is the disc's (whether it's there and its size, never its path or name); the time of a native crash comes from
 * native.txt; pruning only touches this app's report files (the folder may be the player's); and the helpers for the
 * disc section, the settings list, the game ID and the folder picker's starting place are here, so the PC test covers them.
 */
final class CrashReport {
    static final String APP = "Symphony of the Night Dual";
    /** The disc Link reads (Castlevania: Symphony of the Night, USA). */
    static final String GAME_ID = "SLUS00067";
    static final String STATE = "[state] ";
    static final String FG = STATE + "foreground", BG = STATE + "background", CLOSED = STATE + "closed";
    /** A card is going out, and Android may end the app for a file it has open there (0.35, CardWatch): FG or BG again once it's gone. */
    static final String CARD = STATE + "a card is going out";

    static File dir, trail, lastTrail, javaFile, nativeFile;
    /** Past this the trail starts again with its first line kept (not final: the test makes it small). */
    static long trailMax = 256 * 1024;
    private static boolean begun;
    private static String firstLine;
    private static final SimpleDateFormat CLOCK = new SimpleDateFormat("HH:mm:ss.SSS", Locale.US);

    /** First thing at start. Once per process: the last run's trail becomes lastTrail, a new one starts. */
    static synchronized boolean begin(File crashDir, String first) {
        if (begun) { step("the screen was made again (same run)"); return false; }
        begun = true;
        dir = crashDir; dir.mkdirs();
        trail = new File(dir, "trail.txt");
        lastTrail = new File(dir, "trail-last.txt");
        javaFile = new File(dir, "java.txt");
        nativeFile = new File(dir, "native.txt");
        lastTrail.delete();
        if (trail.exists()) trail.renameTo(lastTrail);
        firstLine = line(first);
        append(firstLine);
        return true;
    }

    /** One line in this run's trail. Any thread; a few a second at most (not per frame). */
    static synchronized void step(String s) {
        if (trail == null) return;
        if (trail.length() > trailMax) {
            try { write(trail, firstLine + line("(earlier steps cut: the trail passed " + (trailMax >> 10) + " KB)")); }
            catch (Exception ignored) {}
        }
        append(line(s));
    }

    static void step(String s, Throwable t) { step(s + ": " + t); }

    private static String line(String s) {
        return CLOCK.format(new Date()) + " [" + Thread.currentThread().getName() + "] " + s + "\n";
    }

    private static void append(String l) {
        try {
            FileOutputStream o = new FileOutputStream(trail, true);
            o.write(l.getBytes("UTF-8"));
            o.close();
        } catch (Exception ignored) {}
    }

    /** Any thread's uncaught error: written to java.txt, then the usual handling (Android ends the app and records it). */
    static void installJavaHandler() {
        final Thread.UncaughtExceptionHandler prev = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler(new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(Thread th, Throwable e) {
                try {
                    StringWriter sw = new StringWriter();
                    PrintWriter pw = new PrintWriter(sw);
                    pw.println("thread " + th.getName());
                    pw.println("time " + System.currentTimeMillis());
                    e.printStackTrace(pw);
                    pw.flush();
                    FileOutputStream o = new FileOutputStream(javaFile);
                    o.write(sw.toString().getBytes("UTF-8"));
                    o.close();
                    step("UNCAUGHT " + e);
                } catch (Throwable ignored) {}
                if (prev != null) prev.uncaughtException(th, e);
                else System.exit(10);
            }
        });
    }

    // ------------------------------------------------------------------ the report

    /** What CrashCollect gathers. Strings may be null. */
    static final class Inputs {
        String version;                 // this run's
        long now;
        String lastTrail, javaCrash, nativeCrash;
        // Android's record of how the last run ended (Android 11+), or reason -1
        int exitReason = -1, exitStatus;
        long exitTime;
        String exitDescription, exitTrace, exitImportance, exitMemory;
        String device, settings, disc, log;
    }

    static final class Report {
        String text, fileName, headline;
        File saved;                     // the copy in the app's reports folder
        String besideDisc;              // the folder's name, when a copy went beside the disc by plain file access
        boolean inPickedFolder;         // a copy went to the folder the player picked before (Android's folder grant)
    }

    /** Is this exit record the app's own, from an earlier run? Android lists the WebView's helper process under the app's
     *  package too ("com.android.webview:sandboxed_process0:..."), ended a moment after the app: read as the app's, a plain
     *  force stop became "closed unexpectedly" (0.19 on the Duo, Dec 23 2026), and a real crash's record could be missed. */
    static boolean ownExit(String process, int pid, String pkg, int me) { return pid != me && pkg.equals(process); }

    /** ApplicationExitInfo.REASON_*: ints, so android-23's jar compiles it and the PC test needs no Android. */
    static String reasonName(int r) {
        switch (r) {
            case 0: return "unknown";
            case 1: return "the app ended itself";
            case 2: return "stopped by a signal (killed)";
            case 3: return "the system ran low on memory";
            case 4: return "Java crash";
            case 5: return "native crash";
            case 6: return "not responding (ANR)";
            case 7: return "failed while starting";
            case 8: return "a permission changed";
            case 9: return "used too much of a resource";
            case 10: return "the user stopped it";
            case 11: return "the user stopped it (device setting)";
            case 12: return "something it depends on stopped";
            case 13: return "other (the system)";
            case 14: return "frozen";
            case 15: return "the app was disabled or changed";
            case 16: return "the app was updated";
        }
        return "reason " + r;
    }
    /** Ends that are always a fault. */
    static boolean faulty(int r) { return r == 4 || r == 5 || r == 6 || r == 7; }
    /** Ends that are never one: the user, the app itself, an update. */
    static boolean benign(int r) { return r == 1 || r == 8 || r == 10 || r == 11 || r == 15 || r == 16; }

    /** Ended by SIGINT, which on Android only means a file open on a card that went out. From 0.35 the app closes the file and stays (CardWatch); a run of 0.34 or before
     *  ended so, and was taken for a crash. */
    static boolean byCard(int r, int status) { return r == 2 && status == 2; }

    /** The last "[state]" line of a trail: FG, BG, CLOSED, CARD or null. */
    static String lastState(String trailText) {
        if (trailText == null) return null;
        String st = null;
        for (String l : trailText.split("\n")) {
            int i = l.indexOf(STATE);
            if (i >= 0) st = l.substring(i).trim();
        }
        return st;
    }

    /** Null when the last run ended well. */
    static Report build(Inputs in) {
        String state = lastState(in.lastTrail);
        boolean onScreen = FG.equals(state);
        boolean haveExit = in.exitReason >= 0;
        boolean bad = in.javaCrash != null || in.nativeCrash != null
                || (haveExit && faulty(in.exitReason))
                || (onScreen && !(haveExit && (benign(in.exitReason) || byCard(in.exitReason, in.exitStatus))));
        if (!bad) return null;

        String what;
        if (in.nativeCrash != null) {
            String sig = field(in.nativeCrash, "signal ");            // "11 (SIGSEGV, a bad memory access)"
            int o = sig == null ? -1 : sig.indexOf('('), c = sig == null ? -1 : sig.lastIndexOf(')');
            what = "a crash in the app's native code (" + (o >= 0 && c > o ? sig.substring(o + 1, c) : sig) + ")";
        }
        else if (in.javaCrash != null) what = "a Java error: " + firstErrorLine(in.javaCrash);
        else if (haveExit && faulty(in.exitReason)) what = "Android says: " + reasonName(in.exitReason)
                + (in.exitDescription != null && !in.exitDescription.isEmpty() ? " (" + in.exitDescription + ")" : "");
        else if (haveExit) what = "the app stopped while on screen. Android says: " + reasonName(in.exitReason)
                + (in.exitDescription != null && !in.exitDescription.isEmpty() ? " (" + in.exitDescription + ")" : "");
        else what = "the app stopped while on screen, with no error caught";

        long when = in.exitTime > 0 ? in.exitTime : in.now;
        boolean exact = in.exitTime > 0;
        if (in.javaCrash != null) { long t = parseLong(field(in.javaCrash, "time ")); if (t > 0) { when = t; exact = true; } }
        else if (in.nativeCrash != null) { long t = parseLong(field(in.nativeCrash, "time ")); if (t > 0) { when = t; exact = true; } }
        String doing = lastSteps(in.lastTrail, 1);
        String nativeDoing = in.nativeCrash != null ? field(in.nativeCrash, "doing ") : null;

        StringBuilder b = new StringBuilder(16384);
        String title = APP + ": what went wrong last time";
        b.append(title).append('\n').append(rep('=', title.length())).append("\n\n");
        b.append("The last run ended badly: ").append(what).append(".\n");
        b.append("When: ").append(date(when)).append(in.exitTime > 0 ? " (Android's record)" : exact ? "" : " (found at the next start)").append('\n');
        if (doing != null) b.append("Last step: ").append(stripClock(doing)).append('\n');
        if (nativeDoing != null) b.append("Native code was: ").append(nativeDoing).append('\n');
        b.append("This report was written by version ").append(in.version).append(" at its next start, ").append(date(in.now)).append(".\n");
        if (in.lastTrail == null) b.append("(The run that ended was a version without crash reports, so there is no trail of its steps.)\n");
        b.append("\nSend this whole file to the developer. It holds no passwords, account names or saves.\n");

        section(b, "The last steps", lastSteps(in.lastTrail, 25));
        section(b, "Java error", in.javaCrash);
        section(b, "Native crash (offsets from each library's load address: llvm-symbolizer --obj=libsotnlink.so or libpcsx_rearmed.so)", in.nativeCrash);
        if (haveExit) {
            StringBuilder e = new StringBuilder();
            e.append("reason: ").append(reasonName(in.exitReason)).append(" (").append(in.exitReason).append(")\n");
            if (in.exitDescription != null) e.append("description: ").append(in.exitDescription).append('\n');
            e.append("status: ").append(in.exitStatus).append('\n');
            e.append("time: ").append(date(in.exitTime)).append('\n');
            if (in.exitImportance != null) e.append("importance: ").append(in.exitImportance).append('\n');
            if (in.exitMemory != null) e.append("memory: ").append(in.exitMemory).append('\n');
            if (in.exitTrace != null) e.append("\n").append(in.exitTrace);
            section(b, "Android's record of how the app ended", e.toString());
        }
        section(b, "Device", in.device);
        section(b, "Settings", in.settings);
        section(b, "Disc", in.disc);
        section(b, "The whole trail of the last run", in.lastTrail);
        section(b, "The app's log from the last run", in.log);

        Report r = new Report();
        r.text = b.toString();
        r.fileName = APP + " crash " + new SimpleDateFormat("yyyy-MM-dd HH-mm-ss", Locale.US).format(new Date(when)) + ".txt";
        r.headline = what;
        return r;
    }

    // ------------------------------------------------------------------ the report's parts that need no Android

    /** The settings named in names, and only those (never the disc paths or anything the player typed). */
    static String settings(Map<String, ?> all, String[] names) {
        TreeMap<String, Object> pick = new TreeMap<String, Object>();
        for (String k : names) if (all.containsKey(k)) pick.put(k, all.get(k));
        StringBuilder b = new StringBuilder();
        for (Map.Entry<String, Object> e : pick.entrySet()) b.append(e.getKey()).append(" = ").append(e.getValue()).append('\n');
        if (pick.isEmpty()) b.append("(all at their defaults)\n");
        return b.toString();
    }

    /** The disc section: whether each chosen disc file is there, its kind and size, and the game ID the last run saw.
     *  Never a path or a file name (they can hold the player's own names). */
    static String disc(String disc1, String disc2, String gameId) {
        StringBuilder b = new StringBuilder();
        discLine(b, "disc 1", disc1);
        if (disc2 != null && !disc2.isEmpty()) discLine(b, "disc 2", disc2);
        if (gameId != null && !gameId.isEmpty())
            b.append("game ID (from the last run's steps): ").append(gameId).append(GAME_ID.equalsIgnoreCase(gameId)
                    ? " (Symphony of the Night, USA: the disc Link reads)\n" : " (NOT Symphony of the Night USA, " + GAME_ID + ", the disc Link reads)\n");
        else b.append("game ID: not seen in the last run's steps (the disc may not have been started)\n");
        return b.toString();
    }

    private static void discLine(StringBuilder b, String label, String path) {
        if (path == null || path.isEmpty()) { b.append(label).append(": none chosen\n"); return; }
        File f = new File(path);
        String n = f.getName(), ext = n.lastIndexOf('.') > 0 ? n.substring(n.lastIndexOf('.')).toLowerCase(Locale.US) : "(no extension)";
        if (!f.isFile()) { b.append(label).append(": chosen, but the file isn't there now (").append(ext).append(")\n"); return; }
        b.append(label).append(": the file is there (").append(ext).append(", ").append(size(f.length())).append(")\n");
        if (!ext.equals(".cue") && !ext.equals(".m3u") || f.length() > 65536) return;
        // a cue sheet or playlist: are the files it names there too?
        int named = 0, there = 0; long total = 0;
        try {
            BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(f), "ISO-8859-1"));
            String l;
            Pattern cue = Pattern.compile("^\\s*FILE\\s+(?:\"([^\"]+)\"|(\\S+))", Pattern.CASE_INSENSITIVE);
            while ((l = r.readLine()) != null) {
                String name = null;
                if (ext.equals(".cue")) { Matcher m = cue.matcher(l); if (m.find()) name = m.group(1) != null ? m.group(1) : m.group(2); }
                else if (!l.trim().isEmpty() && !l.trim().startsWith("#")) name = l.trim();
                if (name == null) continue;
                named++;
                File t = new File(name.replace('\\', '/'));
                if (!t.isAbsolute()) t = new File(f.getParentFile(), name.replace('\\', '/'));
                if (t.isFile()) { there++; total += t.length(); }
            }
            r.close();
        } catch (Exception e) { b.append("  (couldn't read it: ").append(e.getClass().getSimpleName()).append(")\n"); return; }
        b.append("  it names ").append(named).append(named == 1 ? " file: " : " files: ")
                .append(there == named ? "all there" : (named - there) + " MISSING").append(", ").append(size(total)).append(" in all\n");
    }

    static String size(long n) {
        return n >= 1 << 20 ? String.format(Locale.US, "%.1f MB (%d bytes)", n / 1048576.0, n) : n + " bytes";
    }

    /** text with each disc's path, and then its folder, put as "(the disc)" and "(the disc's folder)": psxlink.c logs the
     *  path it loads, and the log goes into the report. */
    static String scrub(String text, String... discs) {
        if (text == null) return null;
        for (String p : discs) {
            if (p == null || p.length() < 2) continue;
            text = text.replace(p, "(the disc)");
            String d = new File(p).getParent();
            if (d != null && d.length() > 1) text = text.replace(d + "/", "(the disc's folder)/");
        }
        return text;
    }

    /** The game ID the last run's trail saw ("... game ID SLUS00067 ..."), or null. */
    static String gameIdIn(String trailText) {
        if (trailText == null) return null;
        Matcher m = Pattern.compile("game ID ([A-Za-z0-9_.-]+)").matcher(trailText);
        String id = null;
        while (m.find()) id = m.group(1);
        return id;
    }

    /** The folder picker's starting place for a folder on the device's storage: Android's document ID
     *  ("primary:Games/PSX", "1A2B-3C4D:PSX"), or null when the path isn't on shared or removable storage. */
    static String docIdFor(String dirPath) {
        if (dirPath == null) return null;
        String p = dirPath.replaceAll("/+$", "");
        String[][] primary = { { "/storage/emulated/0", "primary" }, { "/sdcard", "primary" }, { "/storage/self/primary", "primary" } };
        for (String[] r : primary)
            if (p.equals(r[0]) || p.startsWith(r[0] + "/")) return r[1] + ":" + (p.length() > r[0].length() ? p.substring(r[0].length() + 1) : "");
        Matcher m = Pattern.compile("^(?:/storage|/mnt/media_rw)/([0-9A-Fa-f]{4}-[0-9A-Fa-f]{4})(?:/(.*))?$").matcher(p);
        if (m.find()) return m.group(1).toUpperCase(Locale.US) + ":" + (m.group(2) == null ? "" : m.group(2));
        return null;
    }

    // ------------------------------------------------------------------ helpers

    static String read(File f, int max) {
        if (f == null || !f.exists()) return null;
        try {
            FileInputStream in = new FileInputStream(f);
            ByteArrayOutputStream o = new ByteArrayOutputStream();
            byte[] buf = new byte[8192]; int n;
            while ((n = in.read(buf)) > 0 && o.size() < max) o.write(buf, 0, n);
            in.close();
            String s = o.toString("UTF-8");
            return s.isEmpty() ? null : s;
        } catch (Exception e) { return null; }
    }

    static void write(File f, String text) throws Exception {
        FileOutputStream o = new FileOutputStream(f);
        try { o.write(text.getBytes("UTF-8")); } finally { o.close(); }
    }

    /** Keeps the newest n of this app's report files in d ("Symphony of the Night Dual crash *.txt"); nothing else there is touched. */
    static void prune(File d, int n) {
        File[] all = d.listFiles();
        if (all == null) return;
        List<File> fs = new ArrayList<File>();
        for (File f : all) if (f.isFile() && f.getName().startsWith(APP + " crash ") && f.getName().endsWith(".txt")) fs.add(f);
        if (fs.size() <= n) return;
        File[] a = fs.toArray(new File[0]);
        Arrays.sort(a, new Comparator<File>() {
            public int compare(File x, File y) { return Long.compare(y.lastModified(), x.lastModified()); }
        });
        for (int i = n; i < a.length; i++) a[i].delete();
    }

    /** Runs of printable characters (4 or more) from bytes: the readable parts of Android's tombstone record. */
    static String printable(byte[] data, int maxLines) {
        List<String> out = new ArrayList<String>();
        StringBuilder cur = new StringBuilder();
        String last = null;
        for (int i = 0; i <= data.length && out.size() < maxLines; i++) {
            int c = i < data.length ? data[i] & 255 : 0;
            if (c >= 32 && c < 127) { cur.append((char) c); continue; }
            if (cur.length() >= 4) { String s = cur.toString(); if (!s.equals(last)) out.add(s); last = s; }
            cur.setLength(0);
        }
        StringBuilder b = new StringBuilder();
        for (String s : out) b.append(s).append('\n');
        return b.toString();
    }

    static String field(String text, String key) {
        for (String l : text.split("\n")) if (l.startsWith(key)) return l.substring(key.length()).trim();
        return null;
    }

    static String firstErrorLine(String java) {
        for (String l : java.split("\n")) if (!l.startsWith("thread ") && !l.startsWith("time ") && !l.trim().isEmpty()) return l.trim();
        return "?";
    }

    /** The last n lines of a trail. */
    static String lastSteps(String trailText, int n) {
        if (trailText == null) return null;
        String[] ls = trailText.split("\n");
        StringBuilder b = new StringBuilder();
        for (int i = Math.max(0, ls.length - n); i < ls.length; i++) b.append(ls[i]).append('\n');
        return n == 1 ? b.toString().trim() : b.toString();
    }

    static String stripClock(String line) {
        int i = line.indexOf("] ");
        return i >= 0 ? line.substring(i + 2) : line;
    }

    static long parseLong(String s) { try { return s == null ? 0 : Long.parseLong(s.trim()); } catch (Exception e) { return 0; } }
    static String date(long ms) { return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss", Locale.US).format(new Date(ms)); }
    static String rep(char c, int n) { StringBuilder b = new StringBuilder(); for (int i = 0; i < n; i++) b.append(c); return b.toString(); }

    private static void section(StringBuilder b, String head, String body) {
        if (body == null || body.trim().isEmpty()) return;
        b.append("\n--- ").append(head).append(" ---\n").append(body);
        if (!body.endsWith("\n")) b.append('\n');
    }
}
