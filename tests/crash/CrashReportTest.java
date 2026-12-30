package com.jack.sotndual;

import java.io.File;
import java.text.SimpleDateFormat;
import java.util.Arrays;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;

/** test/crash: CrashReport.java (the app's own file) on the PC's JVM, and CrashCollect's settings list (Dual Playbook chapter 15;
 *  after Wario Land 2 Dual 0.18's test). run.sh compiles them together as build.sh does (javac --release 8, android-23's jar). */
public class CrashReportTest {
    static int checks, fails;
    static void check(boolean ok, String what) { checks++; if (!ok) fails++; System.out.println((ok ? "ok   " : "FAIL ") + what); }

    static CrashReport.Inputs in(String trail) {
        CrashReport.Inputs i = new CrashReport.Inputs();
        i.version = "0.20.0"; i.now = 1765200000000L; i.lastTrail = trail;
        i.device = "device: test\n"; i.settings = "raOn = true\n"; i.disc = "disc 1: the file is there (.cue, 87 bytes)\n"; i.log = "a log line\n";
        return i;
    }
    static String trail(String... lines) {
        StringBuilder b = new StringBuilder("12:00:00.000 [main] start: Symphony of the Night Dual 0.15, pid 4321\n");
        for (String l : lines) b.append("12:00:01.000 [main] ").append(l).append('\n');
        return b.toString();
    }
    static boolean reported(String state, int reason) {
        CrashReport.Inputs i = in(trail(CrashReport.FG, "START: disc 1", state)); i.exitReason = reason;
        return CrashReport.build(i) != null;
    }

    public static void main(String[] a) throws Exception {
        File dir = new File(a[0]);
        dir.mkdirs();
        // ---- the trail: one per process, the last run's kept
        CrashReport.write(new File(dir, "trail.txt"), "old run\n");
        check(CrashReport.begin(dir, "start: test, pid 99"), "begin: first time in a process");
        check("old run\n".equals(CrashReport.read(CrashReport.lastTrail, 1000)), "begin: the last run's trail is kept");
        check(!CrashReport.begin(dir, "again"), "begin: not twice in one process");
        CrashReport.step(CrashReport.FG);
        String t = CrashReport.read(CrashReport.trail, 10000);
        check(t != null && t.contains("start: test, pid 99") && t.contains("the screen was made again") && t.endsWith(CrashReport.FG + "\n"), "step: lines in order");

        // ---- a long run: the trail starts again, keeping its first line (the pid) and the newest steps
        CrashReport.trailMax = 2000;
        for (int k = 0; k < 200; k++) CrashReport.step("picture 320 x 240, step " + k);
        t = CrashReport.read(CrashReport.trail, 100000);
        check(CrashReport.trail.length() < 2000 + 200, "rotation: the trail stays near its limit (" + CrashReport.trail.length() + " bytes)");
        check(t.split("\n")[0].endsWith("start: test, pid 99") && t.split("\n")[1].contains("earlier steps cut"), "rotation: the first line kept, the cut said");
        check(t.endsWith("step 199\n") && CollectPid.prevPid(t) == 99, "rotation: the newest step kept, and the pid still found");
        CrashReport.trailMax = 256 * 1024;

        // ---- Java errors on any thread
        final boolean[] passed = { false };
        Thread.setDefaultUncaughtExceptionHandler(new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(Thread th, Throwable e) { passed[0] = true; }
        });
        CrashReport.installJavaHandler();
        Thread th = new Thread(new Runnable() { public void run() { throw new IllegalStateException("AudioTrack not ready"); } }, "GLThread 12");
        th.start(); th.join();
        String j = CrashReport.read(CrashReport.javaFile, 100000);
        check(j != null && j.startsWith("thread GLThread 12\n") && j.contains("IllegalStateException: AudioTrack not ready") && j.contains("at com.jack.sotndual.CrashReportTest"), "Java handler: thread, error and stack written");
        check(passed[0], "Java handler: the earlier handler still runs (Android ends the app)");
        check(CrashReport.read(CrashReport.trail, 100000).contains("UNCAUGHT java.lang.IllegalStateException"), "Java handler: in the trail");

        // ---- whose exit record: the Duo's own list after a force stop (Dec 23 2026), newest first
        String app = "com.jack.sotndual", web = "com.android.webview:sandboxed_process0:org.chromium.content.app.SandboxedProcessService0:0";
        String[] procs = { web, app, web, app }; int[] pids = { 31533, 31507, 30250, 30224 }, why = { 13, 10, 13, 10 };
        int pick = -1;
        for (int k = 0; k < procs.length && pick < 0; k++) if (CrashReport.ownExit(procs[k], pids[k], app, 31742)) pick = k;
        check(pick == 1, "exit record: the app's own, not the WebView helper's");
        check(pick == 1 && !reported(CrashReport.FG, why[pick]), "exit record: a force stop on screen makes no report");
        check(reported(CrashReport.FG, why[0]), "exit record: the helper's, read as the app's, would have (the 0.19 bug)");
        check(!CrashReport.ownExit(app, 31742, app, 31742) && !CrashReport.ownExit(null, 1, app, 31742), "exit record: not this run's, nor a nameless one");
        check(CrashReport.ownExit(app, 5, app, 31742) && reported(CrashReport.FG, 5), "exit record: a real native crash is still reported");

        // ---- which runs make a report
        check(CrashReport.build(in(trail(CrashReport.FG, "menu closed", CrashReport.BG, CrashReport.CLOSED))) == null, "ended well (closed): no report");
        check(!reported(CrashReport.BG, 13), "killed in the background by the system: no report");
        check(!reported(CrashReport.BG, 3), "low memory in the background: no report");
        boolean benignOk = true;
        for (int r : new int[] { 1, 8, 10, 11, 15, 16 }) benignOk &= !reported(CrashReport.FG, r);
        check(benignOk, "benign ends (1, 8, 10, 11, 15, 16) while on screen: no report");
        boolean faultyOk = true;
        for (int r : new int[] { 4, 5, 6, 7 }) faultyOk &= reported(CrashReport.BG, r);
        check(faultyOk, "faulty ends (4, 5, 6, 7) even in the background: reported");
        check(reported(CrashReport.FG, 3) && reported(CrashReport.FG, 2) && reported(CrashReport.FG, 13), "low memory, a signal or the system while on screen: reported");
        CrashReport.Inputs i = in(trail(CrashReport.FG, "START: disc 1", "loading the disc (.cue)"));
        CrashReport.Report r = CrashReport.build(i);
        check(r != null && r.headline.contains("on screen, with no error caught"), "gone while on screen, nothing caught (old Android): reported");
        check(r != null && r.text.contains("Last step: loading the disc (.cue)") && r.text.contains("(found at the next start)"), "  the last step named, the time marked as found later");
        i = in(trail(CrashReport.FG, "START: disc 1")); i.exitReason = 2; i.exitDescription = "killed";
        r = CrashReport.build(i);
        check(r != null && r.headline.contains("stopped by a signal") && r.headline.contains("(killed)"), "signalled while on screen: Android's reason and description");
        // a card that goes out (0.35): Android ends whoever still has a file open there, and that is no crash
        check(!reported(CrashReport.CARD, 2) && !reported(CrashReport.CARD, 13) && !reported(CrashReport.CARD, -1), "ended while a card was going out: no report");
        check(reported(CrashReport.CARD, 5) && reported(CrashReport.CARD, 6), "a real crash or a hang just then: still reported");
        CrashReport.Inputs q = in(trail(CrashReport.FG, "START: disc 1", CrashReport.CARD, CrashReport.FG)); q.exitReason = 2; q.exitStatus = 9;
        check(CrashReport.build(q) != null, "stopped on screen after the card was gone: reported");
        q = in(trail(CrashReport.FG, "START: disc 1")); q.exitReason = 2; q.exitStatus = 2;
        check(CrashReport.build(q) == null, "a run of 0.34 or before that Android ended for its card (SIGINT): no report");
        q.exitStatus = 9; check(CrashReport.build(q) != null, "any other signal: reported");
        i = in(trail(CrashReport.FG, CrashReport.BG)); i.exitReason = 6; i.exitTime = 1765190000000L; i.exitTrace = "\"main\" prio=5\n";
        r = CrashReport.build(i);
        check(r != null && r.headline.contains("not responding") && r.text.contains("\"main\" prio=5"), "ANR even in the background: reported with its trace");
        check(r != null && r.fileName.equals("Symphony of the Night Dual crash " + new SimpleDateFormat("yyyy-MM-dd HH-mm-ss").format(new Date(1765190000000L)) + ".txt"), "  file named by Android's time");

        i = in(trail(CrashReport.FG, "START: disc 1", "sound: AudioTrack 44100 Hz")); i.javaCrash = j;
        r = CrashReport.build(i);
        check(r != null && r.headline.equals("a Java error: java.lang.IllegalStateException: AudioTrack not ready"), "Java crash: headline");
        check(r != null && r.text.contains("--- Java error ---\nthread GLThread 12"), "Java crash: the stack in its section");
        check(r != null && r.text.contains("--- The last steps ---") && r.text.contains("sound: AudioTrack 44100 Hz"), "Java crash: the last steps");
        String title = "Symphony of the Night Dual: what went wrong last time";
        check(r != null && r.text.startsWith(title + "\n" + CrashReport.rep('=', title.length()) + "\n\n"), "the title and its rule");
        check(r != null && r.text.contains("--- Device ---\ndevice: test") && r.text.contains("--- Settings ---") && r.text.contains("--- Disc ---\ndisc 1:")
                && r.text.contains("--- The whole trail of the last run ---") && r.text.contains("--- The app's log from the last run ---"), "sections: device, settings, disc, trail, log");
        check(r != null && r.text.contains("no passwords, account names or saves"), "says what it doesn't hold");

        i = in(trail(CrashReport.FG, "START: disc 1"));
        i.nativeCrash = "signal 11 (SIGSEGV, a bad memory access)\ncode 1\nfault address 0x0\nthread GLThread 12 (tid 5)\npid 4321\ntime 1765195000000\n"
                + "doing running a frame (the core)\nframes run 4000\nbacktrace:\n  #00 0x1  libpcsx_rearmed.so+0x5678\n  #01 0x2  libsotnlink.so+0x1234\nend\n";
        i.exitTrace = "Android's crash record (its readable parts):\nbacktrace\n";
        r = CrashReport.build(i);
        check(r != null && r.headline.equals("a crash in the app's native code (SIGSEGV, a bad memory access)"), "native crash: headline");
        check(r != null && r.text.contains("Native code was: running a frame (the core)"), "native crash: what native code was doing");
        check(r != null && r.text.contains("When: " + CrashReport.date(1765195000000L) + "\n"), "native crash: its own time, on Android before 11 too");
        check(r != null && r.text.contains("libsotnlink.so+0x1234") && r.text.contains("libpcsx_rearmed.so+0x5678") && r.text.contains("llvm-symbolizer"), "native crash: its frames, and how to name them");
        i.exitReason = 5; r = CrashReport.build(i);
        check(r != null && r.text.contains("Android's crash record") && r.text.contains("reason: native crash (5)"), "native crash: with Android's record");

        i = in(null); i.exitReason = 5;
        r = CrashReport.build(i);
        check(r != null && r.text.contains("a version without crash reports"), "a crash of a version before this one (no trail): reported, and says so");

        // ---- the tombstone's readable parts
        byte[] tomb = "\u0001\u0002libsotnlink.so\u0000\u0007x\u0003Java_com_jack_sotndual_Native_runFrame\u0000\u0000ab\u0000libsotnlink.so\u0000".getBytes("ISO-8859-1");
        String p = CrashReport.printable(tomb, 10);
        check(p.equals("libsotnlink.so\nJava_com_jack_sotndual_Native_runFrame\nlibsotnlink.so\n"), "printable: runs of 4 or more, in order");

        // ---- pruning the reports folder: only this app's reports, the newest 10
        File rd = new File(dir, "reports"); rd.mkdirs();
        for (File f : rd.listFiles()) f.delete();
        for (int k = 0; k < 13; k++) { File f = new File(rd, "Symphony of the Night Dual crash 2026-12-" + (10 + k) + " 10-00-00.txt"); CrashReport.write(f, "x"); f.setLastModified(1000000000L * (k + 1)); }
        File mine = new File(rd, "my notes.txt"); CrashReport.write(mine, "the player's"); mine.setLastModified(1000L);
        CrashReport.prune(rd, 10);
        check(rd.list().length == 11 && !new File(rd, "Symphony of the Night Dual crash 2026-12-10 10-00-00.txt").exists()
                && new File(rd, "Symphony of the Night Dual crash 2026-12-22 10-00-00.txt").exists() && mine.exists(), "prune: the 10 newest reports kept, other files left alone");

        // ---- the settings: CrashCollect's list only
        String[] want = { "showAtStart", "touchMode", "stickMode", "stickDpad", "smooth", "integer", "hires", "hleBios", "link", "linkPanel",
                "rails", "swapScreens", "muted", "resume", "layout", "padType", "opacity", "stickThreshold", "wide", "wideFramed", "wideGilded", "borders",
                "rewind", "bootDisc", "raOn", "fxLight", "fxWater", "fxShadow", "fxAir", "screen", "mapDs" };
        check(Arrays.equals(CrashCollect.SETTINGS, want), "SETTINGS: exactly Symphony of the Night Dual's " + want.length + " names");
        Map<String, Object> prefs = new HashMap<String, Object>();
        prefs.put("disc1", "/storage/emulated/0/Games/PSX/Symphony of the Night.chd"); prefs.put("raHash0", "/storage/x 123\nabc");
        prefs.put("reportTree", "content://x"); prefs.put("crashExitSeen", 5L); prefs.put("raOn", true); prefs.put("layout", 2);
        prefs.put("raUser", "TESTER"); prefs.put("raToken", "Zx9tokenvalue"); prefs.put("keyBinds", "{\"96\":4}");
        String s = CrashReport.settings(prefs, CrashCollect.SETTINGS);
        check(s.equals("layout = 2\nraOn = true\n"), "settings: only listed names, in order");
        check(!s.contains("TESTER") && !s.contains("Zx9token") && !s.contains("Symphony of the Night.chd") && !s.contains("abc"), "settings: never the RetroAchievements name or token, the disc or its key");
        for (String k : CrashCollect.SETTINGS) check(!k.equals("raUser") && !k.equals("raToken") && !k.startsWith("disc") && !k.startsWith("raHash"), "SETTINGS: no account or path field (" + k + ")");
        check(CrashReport.settings(new HashMap<String, Object>(), CrashCollect.SETTINGS).equals("(all at their defaults)\n"), "settings: none set");

        // ---- the disc: there or not, its size and kind, never its path or name
        File games = new File(dir, "Games PSX"); games.mkdirs();
        File cue = new File(games, "Symphony of the Night (USA).cue"), bin = new File(games, "Symphony of the Night (USA) (Track 1).bin");
        CrashReport.write(bin, "0123456789");
        CrashReport.write(cue, "FILE \"Symphony of the Night (USA) (Track 1).bin\" BINARY\n  TRACK 01 MODE2/2352\nFILE \"Symphony of the Night (USA) (Track 2).bin\" BINARY\n  TRACK 02 AUDIO\n");
        String d = CrashReport.disc(cue.getPath(), "", "SLUS00067");
        check(d.contains("disc 1: the file is there (.cue, ") && d.contains("it names 2 files: 1 MISSING, 10 bytes in all"), "disc: a cue sheet and whether its tracks are there");
        check(!d.contains("Games PSX") && !d.contains("Symphony of the Night (USA)") && !d.contains(dir.getPath()), "disc: no path or file name");
        check(d.contains("game ID (from the last run's steps): SLUS00067 (Symphony of the Night, USA: the disc Link reads)") && !d.contains("disc 2"), "disc: the right game ID; no disc 2 line when none");
        d = CrashReport.disc(new File(games, "gone.chd").getPath(), null, "SLES00024");
        check(d.contains("disc 1: chosen, but the file isn't there now (.chd)") && d.contains("SLES00024 (NOT Symphony of the Night USA"), "disc: a missing file, another game");
        check(CrashReport.disc("", "", null).startsWith("disc 1: none chosen\ngame ID: not seen"), "disc: none chosen");
        check("SLUS00067".equals(CrashReport.gameIdIn(trail("disc loaded: game ID SLES00024", "quit to the launcher", "disc loaded: game ID SLUS00067, memory card 0"))), "game ID: the trail's last one");
        check(CrashReport.gameIdIn(trail("START: disc 1")) == null, "game ID: none in the trail");

        // ---- the disc's path kept out of the log and the trail
        String log = "12-09 10:00:00.000  4321  4400 I SotNDual: loaded /storage/emulated/0/Games/PSX/Symphony of the Night.chd id=SLUS00067\n"
                + "12-09 10:00:00.100  4321  4400 I SotNDual: memory card loaded: /storage/emulated/0/Games/PSX/SotN.srm\n";
        String sc = CrashReport.scrub(log, "/storage/emulated/0/Games/PSX/Symphony of the Night.chd", "");
        check(sc.contains("loaded (the disc) id=SLUS00067") && sc.contains("loaded: (the disc's folder)/SotN.srm") && !sc.contains("Games/PSX"), "scrub: the disc and its folder taken out of the log");
        check(CrashReport.scrub(null, "x") == null && CrashReport.scrub("abc", (String) null).equals("abc"), "scrub: nothing to scrub");

        // ---- where the folder picker opens
        check("primary:Games/PSX".equals(CrashReport.docIdFor("/storage/emulated/0/Games/PSX")), "picker: a folder on the device's storage");
        check("primary:PSX".equals(CrashReport.docIdFor("/sdcard/PSX/")) && "primary:".equals(CrashReport.docIdFor("/storage/emulated/0")), "picker: /sdcard and the storage's top");
        check("1A2B-3C4D:PSX/Symphony of the Night".equals(CrashReport.docIdFor("/storage/1a2b-3C4D/PSX/Symphony of the Night")) && "1A2B-3C4D:".equals(CrashReport.docIdFor("/storage/1A2B-3C4D")), "picker: a removable SD card");
        check(CrashReport.docIdFor("/data/user/0/com.jack.sotndual/files") == null && CrashReport.docIdFor(null) == null, "picker: nowhere it can open");

        System.out.println(checks + " checks, " + fails + " failed");
        System.exit(fails == 0 ? 0 : 1);
    }

    /** CrashCollect.prevPid needs no Android either; reached through a name of its own so a failure here is clear. */
    static final class CollectPid { static int prevPid(String t) { return CrashCollect.prevPid(t); } }
}
