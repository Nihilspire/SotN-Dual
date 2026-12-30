package com.jack.sotndual;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.ContentResolver;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.UriPermission;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.graphics.Point;
import android.hardware.display.DisplayManager;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.provider.DocumentsContract;
import android.util.DisplayMetrics;
import android.view.Display;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.lang.reflect.Method;
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The Android half of CrashReport (0.15, Dual Playbook chapter 15; Mega Man Legends Dual 0.19's, from Vagrant Story Dual 0.33's, from Wario Land 2 Dual 0.18): Android's record of how
 * the last run ended, the device, the settings, the disc, the app's own log lines, the report saved, and the box at the
 * next start. Built with android-23's jar, so everything newer (Android's exit record, API 30) goes through reflection.
 *
 * Next to the disc: Symphony of the Night Dual reads the disc in place by its path, with the storage permission (targetSdk 28, legacy
 * storage), so it can usually write beside it too, with no picker: the report goes there by plain file access first. That
 * fails on a removable SD card (apps can't write there by path), on storage Android has scoped, or without the permission;
 * then the player is offered Android's folder picker, opened at the disc's folder, as in Wario Land 2, and the grant is kept
 * (pref reportTree) for later reports. A copy always goes to the reports folder MainActivity names (SotN/reports, or the
 * app's own folder without the permission), the newest 10 kept.
 */
final class CrashCollect {
    /** The settings worth knowing about a crash, by name. Never disc1 (a path), raHash0 (a disc's key), the bindings, the
     *  RetroAchievements name or token, or anything else the player typed. */
    static final String[] SETTINGS = { "showAtStart", "touchMode", "stickMode", "stickDpad", "smooth", "integer", "hires",
            "hleBios", "link", "linkPanel", "rails", "swapScreens", "muted", "resume", "layout", "padType", "opacity",
            "stickThreshold", "wide", "wideFramed", "wideGilded", "borders", "rewind", "bootDisc", "raOn",
            "fxLight", "fxWater", "fxShadow", "fxAir", "screen", "mapDs" };   // raOn is RetroAchievements' switch: never raUser or raToken

    /** startActivityForResult code of the folder picker (MainActivity.onActivityResult passes it on). */
    static final int PICK_REPORT_DIR = 0x7C15;
    static final String LINE_SAVED = "CRASH REPORT SAVED BY THE DISC";
    private static final String DOCS = "com.android.externalstorage.documents";
    private static final String EXTRA_INITIAL_URI = "android.provider.extra.INITIAL_URI";   // DocumentsContract, API 26

    /** What MainActivity lends the crash report. Both on the UI thread. */
    interface Host {
        /** A line for the launcher, such as "CRASH REPORT SAVED BY THE DISC". */
        void crashLine(String line);
        /** The box closed: immersive mode and the controller's focus back. */
        void crashDialogClosed();
    }

    /** The last run's report, while the player may still pick a folder for it. */
    static CrashReport.Report pending;
    private static String pendingDiscDir;

    /** At a fresh start (CrashReport.begin returned true): off the UI thread, the last run's report if it ended badly, saved,
     *  then the box (or only the launcher line, when it went to a folder the player picked before). */
    static void checkLastRun(final Activity a, final SharedPreferences prefs, final File reportsDir, final String version, final Host host) {
        new Thread(new Runnable() { public void run() {
            final CrashReport.Report r;
            try {
                r = CrashCollect.run(a, prefs, reportsDir, version);
                if (r == null) return;
                CrashReport.step("last run's report: " + r.fileName + " (" + r.headline + ")");
                saveBeside(a, prefs, r);
            } catch (Throwable t) { CrashReport.step("the last run's report failed", t); return; }
            new Handler(Looper.getMainLooper()).postDelayed(new Runnable() { public void run() { show(a, r, host); } }, 700);
        } }, "crash-report").start();
    }

    /** Gathers the report and saves its copy in reportsDir (else the app's own folders); null when the last run ended well. */
    static CrashReport.Report run(Context a, SharedPreferences prefs, File reportsDir, String version) {
        CrashReport.Inputs in = new CrashReport.Inputs();
        in.version = version;
        in.now = System.currentTimeMillis();
        in.lastTrail = CrashReport.read(CrashReport.lastTrail, 512 * 1024);
        in.javaCrash = CrashReport.read(CrashReport.javaFile, 256 * 1024);
        in.nativeCrash = CrashReport.read(CrashReport.nativeFile, 256 * 1024);
        if (Build.VERSION.SDK_INT >= 30) {
            try { exitInfo(a, prefs, in); } catch (Throwable t) { CrashReport.step("Android's exit record unreadable", t); }
        }
        if (CrashReport.build(in) == null) { clear(); return null; }      // ended well: nothing more to gather

        String d1 = prefs.getString("disc1", ""), d2 = prefs.getString("disc2", "");
        try { in.device = device(a); } catch (Throwable t) { in.device = "(unreadable: " + t + ")\n"; }
        try { in.settings = CrashReport.settings(prefs.getAll(), SETTINGS); } catch (Throwable t) { in.settings = "(unreadable: " + t + ")\n"; }
        try { in.disc = CrashReport.disc(d1, d2, CrashReport.gameIdIn(in.lastTrail)); } catch (Throwable t) { in.disc = "(unreadable: " + t + ")\n"; }
        try { in.log = log(prevPid(in.lastTrail)); } catch (Throwable t) { in.log = "(unreadable: " + t + ")\n"; }
        in.lastTrail = CrashReport.scrub(in.lastTrail, d1, d2);
        in.javaCrash = CrashReport.scrub(in.javaCrash, d1, d2);
        in.nativeCrash = CrashReport.scrub(in.nativeCrash, d1, d2);
        in.log = CrashReport.scrub(in.log, d1, d2);
        CrashReport.Report r = CrashReport.build(in);
        File[] dirs = { reportsDir, a.getExternalFilesDir("reports"), new File(a.getFilesDir(), "reports") };
        for (File d : dirs) {
            if (d == null) continue;
            d.mkdirs();
            File f = new File(d, r.fileName);
            try {
                CrashReport.write(f, r.text);
                r.saved = f;
                CrashReport.prune(d, 10);
                break;
            } catch (Exception e) { f.delete(); CrashReport.step("report not saved in " + d.getName(), e); }
        }
        clear();
        return r;
    }

    /** The last run's crash files are in the report now (or it ended well). */
    private static void clear() { CrashReport.javaFile.delete(); CrashReport.nativeFile.delete(); }

    /** A copy beside the disc: by plain file access, else into the folder the player picked before. */
    static void saveBeside(Context c, SharedPreferences prefs, CrashReport.Report r) {
        String disc = prefs.getString("disc1", "");
        if (disc.isEmpty()) disc = prefs.getString("disc2", "");
        File dir = disc.isEmpty() ? null : new File(disc).getParentFile();
        pendingDiscDir = dir == null ? null : dir.getAbsolutePath();
        if (dir != null && dir.isDirectory()) {
            File f = new File(dir, r.fileName);
            try {
                CrashReport.write(f, r.text);
                r.besideDisc = dir.getName();
                CrashReport.step("report saved beside the disc");
                return;
            } catch (Exception e) { f.delete(); CrashReport.step("report not written beside the disc: " + e); }
        }
        Uri tree = reportTree(c, prefs);
        if (tree == null) return;
        String err = saveToTree(c, tree, r);
        if (err == null) { r.inPickedFolder = true; CrashReport.step("report saved in the picked folder"); }
        else CrashReport.step("report not saved in the picked folder: " + err);
    }

    /** UI thread: the launcher line, and the box unless the report went to a folder the player picked before. */
    static void show(final Activity a, final CrashReport.Report r, final Host host) {
        if (a.isFinishing()) return;
        pending = r;
        boolean beside = r.besideDisc != null || r.inPickedFolder;
        host.crashLine(beside ? LINE_SAVED : r.saved == null ? "CRASH REPORT NOT SAVED" : "CRASH REPORT IN " + shortPath(r.saved.getParentFile()).toUpperCase(Locale.US));
        if (r.inPickedFolder) return;
        AlertDialog.Builder b = new AlertDialog.Builder(a, android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle(CrashReport.APP + " closed unexpectedly");
        if (r.besideDisc != null) {
            b.setMessage("Last time, the app stopped: " + r.headline + ".\n\nA report of what went wrong is saved next to your disc, in "
                    + "the folder " + r.besideDisc + ", as \"" + r.fileName + "\".\n\nPlease send that file to the developer.")
                    .setPositiveButton("OK", null);
        } else {
            String where = r.saved != null ? shortPath(r.saved.getParentFile()) : "no folder (it couldn't be saved)";
            b.setMessage("Last time, the app stopped: " + r.headline + ".\n\nA report of what went wrong is saved in " + where
                    + ".\n\nSave a copy next to your disc, where it's easy to find and send? Pick the folder your disc is in; "
                    + "later reports will go there by themselves.")
                    .setPositiveButton("Save next to disc", new DialogInterface.OnClickListener() {
                        public void onClick(DialogInterface d, int w) { pickFolder(a); }
                    })
                    .setNegativeButton("Not now", null);
        }
        try {
            AlertDialog d = b.create();
            d.setOnDismissListener(new DialogInterface.OnDismissListener() {
                public void onDismiss(DialogInterface di) { host.crashDialogClosed(); }
            });
            d.show();
        } catch (Exception e) { CrashReport.step("crash dialog not shown", e); }
    }

    /** Android's folder picker, opened at the disc's folder where it can be (Android 8+). */
    static void pickFolder(Activity a) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        String id = CrashReport.docIdFor(pendingDiscDir);
        if (id != null && Build.VERSION.SDK_INT >= 26) i.putExtra(EXTRA_INITIAL_URI, DocumentsContract.buildDocumentUri(DOCS, id));
        try { a.startActivityForResult(i, PICK_REPORT_DIR); }
        catch (Exception e) {
            CrashReport.step("no folder picker", e);
            Toast.makeText(a, "No folder picker on this device", Toast.LENGTH_LONG).show();
        }
    }

    /** From MainActivity.onActivityResult: true when it was the folder picker's answer (then nothing else should take it). */
    static boolean onActivityResult(Activity a, SharedPreferences prefs, int req, int res, Intent data, Host host) {
        if (req != PICK_REPORT_DIR) return false;
        if (res != Activity.RESULT_OK || data == null || data.getData() == null) { CrashReport.step("report folder not picked"); return true; }
        Uri tree = data.getData();
        try {
            a.getContentResolver().takePersistableUriPermission(tree,
                    Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION);
            prefs.edit().putString("reportTree", tree.toString()).apply();
        } catch (Exception e) { CrashReport.step("report folder not kept", e); }
        String err = pending != null ? saveToTree(a, tree, pending) : "no report waiting";
        if (err == null) { CrashReport.step("report saved in the picked folder"); host.crashLine(LINE_SAVED); }
        else CrashReport.step("report not saved in the picked folder: " + err);
        Toast.makeText(a, err == null ? "Crash report saved there" : "Couldn't save it there", Toast.LENGTH_SHORT).show();
        return true;
    }

    /** The folder the player picked for reports, while the app may still write there. */
    static Uri reportTree(Context c, SharedPreferences prefs) {
        String s = prefs.getString("reportTree", null);
        if (s == null) return null;
        Uri u = Uri.parse(s);
        for (UriPermission p : c.getContentResolver().getPersistedUriPermissions())
            if (p.getUri().equals(u) && p.isWritePermission()) return u;
        prefs.edit().remove("reportTree").apply();
        return null;
    }

    /** Null when written. */
    static String saveToTree(Context c, Uri tree, CrashReport.Report r) {
        try {
            ContentResolver cr = c.getContentResolver();
            Uri dir = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
            Uri f = DocumentsContract.createDocument(cr, dir, "text/plain", r.fileName);
            if (f == null) return "the folder refused a new file";
            OutputStream o = cr.openOutputStream(f);
            if (o == null) return "the new file can't be written";
            try { o.write(r.text.getBytes("UTF-8")); } finally { o.close(); }
            return null;
        } catch (Exception e) { return e.toString(); }
    }

    /** A folder as the player sees it: "SotN/reports" on the device's storage, else the whole path. */
    static String shortPath(File f) {
        if (f == null) return "?";
        String p = f.getAbsolutePath(), root = Environment.getExternalStorageDirectory().getAbsolutePath();
        return p.startsWith(root + "/") ? p.substring(root.length() + 1) : p;
    }

    // ------------------------------------------------------------------ Android's record of how the last run ended (API 30+)

    private static void exitInfo(Context a, SharedPreferences prefs, CrashReport.Inputs in) throws Exception {
        ActivityManager am = (ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
        Method m = ActivityManager.class.getMethod("getHistoricalProcessExitReasons", String.class, int.class, int.class);
        List<?> l = (List<?>) m.invoke(am, a.getPackageName(), 0, 16);
        int me = android.os.Process.myPid();
        Object x = null;
        if (l != null) for (Object e : l)        // newest first; not the WebView helper's record, which comes just after the app's (0.20)
            if (CrashReport.ownExit((String) call(e, "getProcessName"), (int) num(e, "getPid"), a.getPackageName(), me)) { x = e; break; }
        if (x == null) return;
        long ts = num(x, "getTimestamp");
        long seen = prefs.getLong("crashExitSeen", 0);
        if (ts <= seen || in.now - ts > 7L * 24 * 3600 * 1000) return;
        prefs.edit().putLong("crashExitSeen", ts).apply();
        int reason = (int) num(x, "getReason"), imp = (int) num(x, "getImportance");
        in.exitReason = reason;
        in.exitStatus = (int) num(x, "getStatus");
        in.exitTime = ts;
        Object desc = call(x, "getDescription");
        in.exitDescription = desc == null ? null : desc.toString();
        in.exitImportance = imp + (imp <= 100 ? " (on screen)" : imp <= 200 ? " (visible)" : " (in the background)");
        in.exitMemory = "pss " + num(x, "getPss") + " KB, rss " + num(x, "getRss") + " KB, pid " + num(x, "getPid");
        if (reason == 5 || reason == 6) {
            InputStream t = null;
            try { t = (InputStream) call(x, "getTraceInputStream"); } catch (Throwable ignored) {}
            if (t != null) {
                ByteArrayOutputStream o = new ByteArrayOutputStream();
                byte[] buf = new byte[65536]; int n;
                try { while ((n = t.read(buf)) > 0 && o.size() < 4 << 20) o.write(buf, 0, n); } finally { t.close(); }
                if (reason == 6) {
                    String[] ls = o.toString("UTF-8").split("\n");
                    StringBuilder b = new StringBuilder("Android's ANR trace (first 400 lines):\n");
                    for (int i = 0; i < ls.length && i < 400; i++) b.append(ls[i]).append('\n');
                    in.exitTrace = b.toString();
                } else in.exitTrace = "Android's crash record (its readable parts):\n" + CrashReport.printable(o.toByteArray(), 500);
            }
        }
    }

    private static Object call(Object o, String name) throws Exception { return o.getClass().getMethod(name).invoke(o); }
    private static long num(Object o, String name) throws Exception { return ((Number) call(o, name)).longValue(); }
    private static String buildField(String name) {
        try { Object v = Build.class.getField(name).get(null); return v == null ? "?" : v.toString(); } catch (Throwable t) { return "?"; }
    }

    // ------------------------------------------------------------------ the device

    static String device(Context a) throws Exception {
        StringBuilder b = new StringBuilder();
        b.append("device: ").append(Build.MANUFACTURER).append(" / ").append(Build.BRAND).append(" / ").append(Build.MODEL)
                .append(" (").append(Build.DEVICE).append(", ").append(Build.PRODUCT).append(")\n");
        b.append("hardware: ").append(Build.HARDWARE).append(", board ").append(Build.BOARD);
        if (Build.VERSION.SDK_INT >= 31) b.append(", chip ").append(buildField("SOC_MANUFACTURER")).append(' ').append(buildField("SOC_MODEL"));
        b.append('\n');
        b.append("Android: ").append(Build.VERSION.RELEASE).append(" (API ").append(Build.VERSION.SDK_INT).append("), patch ")
                .append(Build.VERSION.SECURITY_PATCH).append(", build ").append(Build.DISPLAY).append('\n');
        b.append("ABIs: ").append(Arrays.toString(Build.SUPPORTED_ABIS)).append('\n');
        ActivityManager am = (ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
        am.getMemoryInfo(mi);
        b.append("memory: ").append(mi.totalMem >> 20).append(" MB, free ").append(mi.availMem >> 20).append(" MB, app limit ")
                .append(am.getMemoryClass()).append(" MB (large heap ").append(am.getLargeMemoryClass()).append(" MB)\n");
        DisplayManager dm = (DisplayManager) a.getSystemService(Context.DISPLAY_SERVICE);
        for (Display d : dm.getDisplays()) {
            Point p = new Point(); d.getRealSize(p);
            DisplayMetrics m = new DisplayMetrics(); d.getRealMetrics(m);
            b.append("display ").append(d.getDisplayId()).append(": ").append(d.getName()).append(", ").append(p.x).append(" x ")
                    .append(p.y).append(", ").append(Math.round(d.getRefreshRate() * 10) / 10.0).append(" Hz, ")
                    .append(m.densityDpi).append(" dpi\n");
        }
        b.append("storage permission: ").append(a.checkSelfPermission(android.Manifest.permission.READ_EXTERNAL_STORAGE)
                == PackageManager.PERMISSION_GRANTED ? "allowed" : "not allowed");
        if (Build.VERSION.SDK_INT >= 29) {
            try { b.append(", legacy access ").append(Environment.class.getMethod("isExternalStorageLegacy").invoke(null)); }
            catch (Throwable ignored) {}
        }
        b.append('\n');
        if (Build.VERSION.SDK_INT >= 26) {
            try {
                PackageInfo w = (PackageInfo) android.webkit.WebView.class.getMethod("getCurrentWebViewPackage").invoke(null);
                if (w != null) b.append("WebView: ").append(w.packageName).append(' ').append(w.versionName).append('\n');
            } catch (Throwable ignored) {}
        }
        try {
            PackageInfo me = a.getPackageManager().getPackageInfo(a.getPackageName(), 0);
            b.append("app: ").append(me.versionName).append(" (code ").append(me.versionCode).append(")\n");
        } catch (Throwable ignored) {}
        return b.toString();
    }

    // ------------------------------------------------------------------ the app's log

    static int prevPid(String trail) {
        if (trail == null) return -1;
        Matcher m = Pattern.compile("pid (\\d+)").matcher(trail);
        return m.find() ? Integer.parseInt(m.group(1)) : -1;
    }

    /** The app's own log lines from the last run (Android lets an app read its own), and any crash lines. Last 400. */
    static String log(int pid) throws Exception {
        java.lang.Process p = Runtime.getRuntime().exec(new String[] { "logcat", "-d", "-v", "threadtime", "-b", "main", "-b", "system", "-b", "crash", "-t", "4000" });
        BufferedReader r = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"));
        ArrayDeque<String> keep = new ArrayDeque<String>();
        String line;
        String want = pid > 0 ? String.valueOf(pid) : null;
        while ((line = r.readLine()) != null) {
            String[] t = line.trim().split("\\s+", 4);                 // date, time, pid, tid ...
            boolean mine = want != null && t.length > 2 && t[2].equals(want);
            boolean crash = line.contains(" DEBUG ") || line.contains("crash_dump") || line.contains("Fatal signal") || line.contains("AndroidRuntime");
            if (!mine && !crash) continue;
            keep.add(line);
            if (keep.size() > 400) keep.removeFirst();
        }
        r.close();
        try { p.waitFor(); } catch (InterruptedException ignored) {}
        if (keep.isEmpty()) return "(no lines: the log had moved on, or this device doesn't let apps read their own)\n";
        StringBuilder b = new StringBuilder();
        for (String s : keep) b.append(s).append('\n');
        return b.toString();
    }
}
