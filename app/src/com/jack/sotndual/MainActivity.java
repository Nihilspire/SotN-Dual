package com.jack.sotndual;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.Presentation;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.util.Base64;
import android.view.Display;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * SotN Dual: the game on one screen, the castle map on the other.
 *
 * The one activity. In file order:
 *   start-up                 onCreate, the WebViews
 *   storage and options      the SotN folder, core and input settings
 *   layout                   where the game, Link and the menu go (Duo halves, a second display, or split)
 *   the dev code             the Konami code (nothing is locked behind it since 0.26)
 *   Link on a second display LinkPresentation
 *   window events            displays coming and going, rotation, immersive mode
 *   game                     starting a disc (fresh or CONTINUE)
 *   continue + pictures      the place to CONTINUE from, the 5-minute safety save, save-state pictures
 *   stopping the game
 *   mods and diagnostics     GameShark codes, the diagnostics report
 *   menu and life cycle      showing the menu, pause/resume/destroy
 *   input                    touch pad, controller buttons and sticks, rebinding, hotkeys
 *   helpers, memory card     toasts, the menu's JavaScript, card files, save-state files
 *   bridges                  window.App for the menu, window.XenoLink and window.Native for Link
 * The emulator itself runs on the GL thread (Emu, GameView); jni/psxlink.c is the native side.
 */
public class MainActivity extends Activity implements TouchPad.Listener, Emu.Listener, DisplayManager.DisplayListener {
    /** Android 8+ frames the view that has key focus once buttons are used (this theme: a thin green line), and the game view
     *  keeps the focus, so the line stayed round the picture. Call this on every view that can take focus.
     *  By name: the build's android.jar is API 23's, and the method came in 26. */
    private static void noFocusFrame(android.view.View v) {
        if (android.os.Build.VERSION.SDK_INT < 26) return;
        try { android.view.View.class.getMethod("setDefaultFocusHighlightEnabled", boolean.class).invoke(v, false); }
        catch (Exception e) { android.util.Log.w("Dual", "focus frame stays on", e); }
    }

    static final String VERSION = "0.39";

    /** Kinds of file a disc can be in: what the app's own list offers, and what the menu page may read a disc's ID from. */
    private static final String[] DISC_EXT = { ".cue", ".chd", ".pbp", ".m3u", ".iso", ".bin", ".img", ".ccd", ".ecm" };

    // views and screens
    private final Handler ui = new Handler(Looper.getMainLooper());
    private final Emu emu = new Emu();
    private SharedPreferences prefs;
    private FrameLayout root, gamePane;
    private android.widget.TextView osd;
    private RailPane linkPane;
    private GameView gameView;
    private TouchPad pad;
    private BezelView bezel;
    /** RetroAchievements' cards over the game (0.49) */
    private CardView cards;
    private RelicBox relicBox;
    private WebView menu, link;
    private LinkPresentation presentation;
    private DisplayManager displays;
    // folders: the SotN folder (saves, states, link, bezels, mods.txt) and the app's own system folder (BIOS)
    private File baseDir, sysDir, saveDir, stateDir;
    /** the 3D map's room files, copied off Disc 1 by the menu page (see the 3D maps section of assets/menu/index.html) */
    private RoomFiles roomFiles;
    /** what the copy may fill up: about 122 MB of files, leaving 50 MB of the device free for saves and the like */
    private static final long ROOM3D_ROOM = 175L << 20;
    // where things stand
    private boolean running = false, menuVisible = true, linkOnPhone = false;
    private volatile boolean spanned = false;
    private boolean resumed = false;
    private String gameId = "";


    /** frame count when this game started, and whether it picked up from a save (CONTINUE or a loaded slot) */
    private long sessionStart;
    private volatile boolean sessionFromSave;
    /** a fresh boot played for less than this doesn't replace the place to CONTINUE from (2 minutes) */
    private static final long RESUME_MIN_FRAMES = 60 * 120;
    // save-state pictures: a buffer for the newest frame
    private ByteBuffer shotBuf;
    private final int[] shotSeq = new int[1];

    // input from each source; pushInput() combines them
    private int touchMask, touchLx, touchLy, touchRx, touchRy, keyMask, hatMask, trigMask, padLx, padLy, padRx, padRy;
    /** Link's RAM polls run here, off the UI thread. */
    private final ExecutorService linkIo = Executors.newSingleThreadExecutor();

    // ---------------------------------------------------------------- start-up
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON | WindowManager.LayoutParams.FLAG_FULLSCREEN);
        prefs = getSharedPreferences("sotn", MODE_PRIVATE);
        /* crash reports (0.15, Dual Playbook 15; Mega Man Legends Dual 0.19's): the trail of steps starts here; the last run's report is offered at the end */
        freshRun = CrashReport.begin(new File(getFilesDir(), "crash"), "start: Symphony of the Night Dual " + VERSION + ", pid " + android.os.Process.myPid()
                + ", Android " + android.os.Build.VERSION.RELEASE + ", " + android.os.Build.MANUFACTURER + " " + android.os.Build.MODEL);
        if (freshRun) CrashReport.installJavaHandler();
        roomFiles = new RoomFiles(new File(getFilesDir(), "room3d"));

        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        gamePane = new FrameLayout(this);
        linkPane = new RailPane(this);
        linkPane.setBackgroundColor(Color.BLACK);
        gameView = new GameView(this);
        noFocusFrame(gameView);
        pad = new TouchPad(this);
        noFocusFrame(pad);
        pad.setListener(this);
        gamePane.addView(gameView, match());
        bezel = new BezelView(this, gameView);
        gamePane.addView(bezel, match());
        gamePane.addView(pad, match());
        cards = new CardView(this, gameView);   // over the touch pad; it takes no touches
        relicBox = new RelicBox(this, gameView, cards);   // 0.17: what a relic does, as it's picked up
        gamePane.addView(relicBox, match());
        gamePane.addView(cards, match());
        osd = new android.widget.TextView(this);   // 0.5: REWIND, NO FURTHER BACK, FAST FORWARD... (Dual Playbook 05's OSD)
        osd.setTextColor(0xFFF0F0F8);
        osd.setTextSize(android.util.TypedValue.COMPLEX_UNIT_SP, 14);
        osd.setTypeface(android.graphics.Typeface.MONOSPACE, android.graphics.Typeface.BOLD);
        osd.setLetterSpacing(0.12f);
        osd.setShadowLayer(3, 1, 1, 0xFF000000);
        osd.setBackgroundColor(0xB0101838);         // the game's menu navy
        int op = Math.round(8 * getResources().getDisplayMetrics().density);
        osd.setPadding(op * 2, op, op * 2, op);
        osd.setVisibility(View.GONE);
        FrameLayout.LayoutParams olp = new FrameLayout.LayoutParams(FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT, android.view.Gravity.TOP | android.view.Gravity.CENTER_HORIZONTAL);
        olp.topMargin = op * 3;
        gamePane.addView(osd, olp);
        gameView.onPictureChanged = new Runnable() { public void run() { applyLayout(); } };
        root.addView(gamePane, new FrameLayout.LayoutParams(0, 0));
        root.addView(linkPane, new FrameLayout.LayoutParams(0, 0));
        menu = makeWebView(this);
        menu.addJavascriptInterface(new MenuBridge(), "App");
        root.addView(menu, new FrameLayout.LayoutParams(0, 0));
        setContentView(root);
        root.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            public void onLayoutChange(View v, int l, int t, int r, int bt, int ol, int ot, int or, int ob) {
                if (r - l != or - ol || bt - t != ob - ot) ui.post(new Runnable() { public void run() { applyLayout(); } });
            }
        });
        hideSystemUi();

        displays = (DisplayManager) getSystemService(Context.DISPLAY_SERVICE);
        displays.registerDisplayListener(this, ui);
        ((android.hardware.input.InputManager) getSystemService(Context.INPUT_SERVICE)).registerInputDeviceListener(padWatch, ui);
        migrateTouchPrefs();
        access.never = prefs.getBoolean("filesNeverAsk", false);   // SotN 0.32

        setupDirs();
        files = new FilePick(this, prefs, Environment.getExternalStorageDirectory(), pickHost);
        files.tidy();
        if (b != null) { picking = b.getBoolean("picking"); pickNext = b.getInt("pickNext", -1); }   // Android closed the app while its file picker was up (0.35)
        CrashReport.step("loading the native library");
        Native.crashInstall(CrashReport.nativeFile.getAbsolutePath());   // the signal handler before the core starts
        Native.init(sysDir.getAbsolutePath(), saveDir.getAbsolutePath());
        cardWatch = new CardWatch(this, files.where, ui, cardHost);
        cardWatch.start();
        CrashReport.step("core started; storage " + (hasStorage() ? "allowed" : "not allowed"));
        bezel.setFolder(new File(baseDir, "bezels"));
        bezel.setStyle("off");   // 0.8: no bezel option
        applyCoreOptions();
        applyInputOptions();
        emu.setListener(this);
        gameView.emu = emu;
        emu.displayHz = getWindowManager().getDefaultDisplay().getRefreshRate();

        menu.loadUrl("file:///android_asset/menu/index.html");

        // RetroAchievements (0.49): the client at once, the network only once it's on and logged in
        ra = new Ra(raCore, raStore, raUi, "SotNDual/" + VERSION + " (Android " + android.os.Build.VERSION.RELEASE + ")");
        ra.images(new File(getFilesDir(), "ra-badges"), Ra.IMAGE_BASE);   // RA's badges and the game's icon, kept
        ra.start();
        ui.post(raTick);

        ui.postDelayed(safetyTick, 30000);
        if (storageIn) { findDiscs(false); if (!picking) maybeSkipLauncher(); }
        else if (!picking && pickNext < 0) requestStorage(false);
        CrashReport.step("launcher ready: layout " + layoutChoice() + ", link " + prefs.getBoolean("link", true) + ", displays "
                + displays.getDisplays().length + ", RetroAchievements " + (ra.on() ? "on" : "off"));
        if (freshRun) CrashCollect.checkLastRun(this, prefs, new File(baseDir, "reports"), VERSION, crashHost);
    }

    /** A fresh process (CrashReport.begin): only then is the last run's report looked for. */
    private boolean freshRun;
    /** The launcher's line about the last run's crash report (CrashCollect), or null. */
    volatile String crashLine;
    /* crash reports: the launcher's line once a report was saved, and the box's close */
    final CrashCollect.Host crashHost = new CrashCollect.Host() {
        public void crashLine(String s) { crashLine = s; menuJs("refresh()"); }
        public void crashDialogClosed() { hideSystemUi(); if (menuVisible) menu.requestFocus(); else gameView.requestFocus(); }
    };

    /** Android's folder picker for the crash report (Save next to disc) answers here, and its file picker (0.35: PICK DISC, BIOS, IMPORT CARD). */
    @Override protected void onActivityResult(int req, int res, Intent data) {
        if (CrashCollect.onActivityResult(this, prefs, req, res, data, crashHost)) return;
        if (files.result(req, res, data)) { picking = false; return; }
        super.onActivityResult(req, res, data);
    }
    @Override protected void onSaveInstanceState(Bundle b) {
        super.onSaveInstanceState(b);
        b.putBoolean("picking", picking);
        b.putInt("pickNext", pickNext);
    }

    /** Fills its parent. */
    private static FrameLayout.LayoutParams match() {
        return new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
    }

    /** A WebView for the menu or Link: JavaScript and file access on (both pages load other local files), black behind. */
    @SuppressLint("SetJavaScriptEnabled")
    static WebView makeWebView(Context c) {
        WebView w = new WebView(c);
        noFocusFrame(w);
        WebSettings s = w.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowFileAccessFromFileURLs(true);
        s.setAllowUniversalAccessFromFileURLs(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setTextZoom(100);
        w.setWebViewClient(new WebViewClient());
        w.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(android.webkit.ConsoleMessage m) {   // a page's errors go into the crash trail (Dual Playbook 15)
                if (m.messageLevel() == android.webkit.ConsoleMessage.MessageLevel.ERROR) {
                    String src = m.sourceId() == null ? "" : m.sourceId().substring(m.sourceId().lastIndexOf('/') + 1);
                    CrashReport.step("page error: " + m.message() + " (" + src + ":" + m.lineNumber() + ")");
                }
                return false;
            }
        });
        w.setBackgroundColor(Color.BLACK);
        return w;
    }

    // ---------------------------------------------------------------- storage
    // The SotN folder on shared storage when the app may write there (Android 10 and earlier, permission given),
    // else the app's own external files folder. The disc path is kept in prefs ("disc1").
    private boolean hasStorage() {
        return checkSelfPermission(Manifest.permission.READ_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED;
    }

    /** SotN 0.32: what Android's answers mean. Refused twice it no longer asks, and only its settings are left (FileAccess). */
    private final FileAccess access = new FileAccess();
    /** The folders were set up with file access. Without: onResume looks whether it was given since, in Android's settings. */
    private boolean storageIn;

    /** byButton: a press in the menu, not the app's own question at the start. For PICK DISC (0.35) it's false as well: that goes on to Android's file picker, whatever the
     *  answer is, and never to the settings. */
    private void requestStorage(boolean byButton) {
        if (!access.ask(byButton, asksAgain(), android.os.SystemClock.uptimeMillis())) return;
        requestPermissions(new String[] { Manifest.permission.READ_EXTERNAL_STORAGE, Manifest.permission.WRITE_EXTERNAL_STORAGE }, 1);
    }
    /** Refused, but not for good: Android will ask again. */
    private boolean asksAgain() { return shouldShowRequestPermissionRationale(Manifest.permission.READ_EXTERNAL_STORAGE); }

    @Override public void onRequestPermissionsResult(int code, String[] perms, int[] res) {
        final int next = access.answer(perms.length == 0, hasStorage(), asksAgain(), android.os.SystemClock.uptimeMillis());
        prefs.edit().putBoolean("filesNeverAsk", access.never).apply();
        CrashReport.step("storage permission: " + (hasStorage() ? "allowed" : "not allowed") + " after " + access.took + " ms" + (access.over() ? ", Android no longer asks" : ""));
        if (next == FileAccess.GO_ON || pickNext >= 0) {
            int pick = pickNext;
            boolean find = findNext;
            pickNext = -1; findNext = false;
            storageReady(find, pick < 0 && !find);
            if (pick >= 0) choose(pick, false);            // PICK DISC asked for it: now the picker, whatever the answer was (0.35)
            else if (find && !hasStorage()) toast("Allow file access first. Your disc can't be looked for without it.");
            return;
        }
        if (next == FileAccess.SETTINGS) findNext = false; // coming back from there with access given, the app looks by itself while no disc is there
        ui.post(new Runnable() { public void run() {       // not from in here: Android is still bringing this screen back
            if (next == FileAccess.ASK_AGAIN) requestStorage(true); else openFileSettings();
        }});
    }

    /** The app's own page in Android's settings, for a press when Android no longer asks. onResume goes on from there. */
    private void openFileSettings() {
        String row = FileAccess.row(android.os.Build.VERSION.SDK_INT);
        menuJs("refresh()");                               // its words may not say so yet
        try {
            startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.fromParts("package", getPackageName(), null)));
            CrashReport.step("Android's settings opened for file access");
            Toast.makeText(this, "Choose Permissions, then " + row + ", and allow it. Then come back.", Toast.LENGTH_LONG).show();
        } catch (Exception e) {
            CrashReport.step("no settings page for this app", e);
            toast("Allow " + row + " for SotN Dual in Android's settings, under Apps.");
        }
    }

    /** FIND MY DISC was pressed without file access: the search comes after Android's answer (0.35). */
    private boolean findNext;

    /** After Android's answer, and on coming back with access given in its settings: the folders the app may use now, then the disc. find: FIND MY DISC asked for it.
     *  skip: SHOW LAUNCHER AT START may start the game now. */
    private void storageReady(boolean find, boolean skip) {
        setupDirs();
        Native.init(sysDir.getAbsolutePath(), saveDir.getAbsolutePath());
        bezel.setFolder(new File(baseDir, "bezels"));
        bezel.setStyle("off");   // 0.8: no bezel option
        applyLayout();
        menuJs("refresh()");
        findDiscs(find);
        if (skip) maybeSkipLauncher();
    }

    private void setupDirs() {
        File ext = new File(Environment.getExternalStorageDirectory(), "SotN");
        storageIn = hasStorage();
        if (storageIn && (ext.isDirectory() || ext.mkdirs()) && ext.canWrite()) baseDir = ext;
        else baseDir = getExternalFilesDir(null) != null ? getExternalFilesDir(null) : getFilesDir();
        sysDir = new File(getFilesDir(), "system");
        saveDir = new File(baseDir, "saves");
        stateDir = new File(baseDir, "states");
        File[] mk = { sysDir, saveDir, stateDir, new File(baseDir, "link"), new File(baseDir, "bezels") };
        for (File f : mk) f.mkdirs();
        SlotFiles.dropOld(stateDir);   // 0.48: four slots; 5 to 8 of older versions go
        File readme = new File(baseDir, "README.txt");
        if (!readme.exists()) {
            try (OutputStream o = new FileOutputStream(readme)) {
                o.write(("SotN folder\n\nsaves/    memory card\nstates/   save states\n"
                        + "link/index.html   SotN Link page shown on the second screen (replaces the built-in one)\n"
                        + "mods.txt  extra mods, one per line:  Name | 80012345 0001\n").getBytes("UTF-8"));
            } catch (Exception ignored) {}
        }
    }

    private String discPath(int slot) { return slot == 0 ? prefs.getString("disc1", "") : ""; }
    /** It's chosen and there. One on a card that is going out isn't, though it can still be read for a moment (0.35: CardWatch). */
    private boolean discOk(int slot) { String p = discPath(slot); return !p.isEmpty() && !CardWatch.going(files.where, new File(p)) && new File(p).isFile(); }

    /**
     * Looking for the disc (0.35, Koudelka Dual 0.17's way: DiscFinder): by itself while the disc chosen isn't there (first run, or it was moved), and by
     * FIND MY DISC (asked). Through the app's own folder, the device's storage and every card, in the background, and only with file access.
     * What it comes across goes to the menu page, which reads each file's own ID before it's chosen (findTake, index.html's findLoop); a disc the player has
     * chosen is never overwritten. Until 0.34 a disc was found by its name alone, a few folders deep.
     */
    private volatile DiscFinder.Search search;
    private int searchN;
    private void findDiscs(boolean asked) {
        if (!hasStorage() || search != null && !search.over && !search.stop || !asked && (running || discOk(0))) return;
        final DiscFinder.Search s = new DiscFinder.Search();
        s.asked = asked; s.number = ++searchN;
        for (File top : CardWatch.going(files.where)) s.leave(top);
        search = s;
        final File own = baseDir;
        CrashReport.step("looking for the disc" + (asked ? " (FIND MY DISC)" : ""));
        new Thread(new Runnable() { public void run() {
            List<File> roots = new ArrayList<File>();
            roots.add(own);
            roots.addAll(FilePick.storages(MainActivity.this, files.where));
            s.run(roots, DiscFinder.DEPTH, DiscFinder.DIRS, DiscFinder.MILLIS);
            CrashReport.step("the search ended: " + (roots.size() - 1) + (roots.size() == 2 ? " storage, " : " storages, ") + s.dirs + " folders" + (s.stop ? ", called off" : s.cut ? ", not all of them" : ""));
        }}, "disc-finder").start();
        discsMoved();
    }
    private void findStop() { DiscFinder.Search s = search; if (s != null) s.stop = s.told = true; }

    // ---- an SD card or a drive that goes out or comes in while the app is open (0.35, Koudelka Dual 0.19's: CardWatch)
    private CardWatch cardWatch;
    /** The game was closed because the card with its disc went out: for the launcher's line, until that file is there again, another one is chosen in its place, or a game starts. */
    private static final class Cut {
        String path; File data;                                // the file that was chosen, and the one a list (.cue, .m3u) leads to: the list can be there without it
        boolean kept;                                          // the player's place was
    }
    private volatile Cut cut;
    private boolean cutOver(Cut c) { return discOk(0) && (!c.path.equals(discPath(0)) || !CardWatch.going(files.where, c.data) && c.data.isFile()); }
    private final CardWatch.Host cardHost = new CardWatch.Host() {
        public void cardGoes(boolean held) {
            DiscFinder.Search s = search;
            if (s != null) for (File top : CardWatch.going(files.where)) s.leave(top);
            files.cardGoes(held);
            if (running && (held || driveGoes())) closeForCard();
            else discsMoved();
        }
        public void closeFiles() { closeDisc1(); closePick(); for (int i = 0; i < raOpen.length; i++) raClose(i); }
        public void cardCame(File top) {
            DiscFinder.Search s = search;
            if (s == null || !s.also(top)) findDiscs(false);     // the disc may be on it: only while there is none
            discsMoved();
        }
        public void cardGone() { discsMoved(); }
        public boolean inFront() { return resumed; }
    };
    /** The launcher and the disc page show whether the disc is there; the menu's other pages wait, so that nothing typed there is lost. In play the menu isn't up, and it's read
     *  when it comes up. */
    private void discsMoved() { if (menuVisible) menuJs("discsWake()"); }
    /** The disc in the drive is on a card that's going: the file that was chosen, or the one that a list leads to. */
    private boolean driveGoes() {
        File f = new File(discPath(0));
        return CardWatch.going(files.where, f) || CardWatch.going(files.where, DiscFile.data(f));
    }
    /** The card with the disc goes out. Five seconds on, Android ends the app if that file is still open, so the game is closed as QUIT TO TITLE closes it, with the place kept, and
     *  the launcher says why. Up to 0.34 the app was gone at once, with nothing kept but the last safety save. */
    private void closeForCard() {
        Cut c = new Cut();
        c.path = discPath(0);
        c.data = DiscFile.data(new File(c.path));
        boolean kept = c.kept = saveOnLeave();
        stopGame();
        cut = c;
        CrashReport.step("the card with the disc goes out: the game was closed" + (kept ? ", the place kept" : ""));
        showMenu(true);
        menuJs(kept ? "openLauncher('cont')" : "openLauncher()");   // the pointer on CONTINUE, for when the card is back
        if (!resumed) menuJs("sceneSleep()");
    }
    /** The disc isn't there because its card isn't in: then the card has to go back, not another file be picked. */
    private boolean cardOut(int slot) { String p = discPath(slot); return !p.isEmpty() && cardWatch.out(new File(p)); }
    /** What to say of a disc that isn't there: `say`, or that its card is out. */
    private String orCard(int slot, String say) { return cardOut(slot) ? "Your disc is on the SD card, which is out. Put the card back first." : say; }

    // ---- choosing files in Android's own picker (0.35: FilePick)
    private FilePick files;
    /** the picker is up, or its answer hasn't come yet: an app that Android made anew meanwhile stays on the launcher */
    private boolean picking;
    /** what was asked for (a request code of FilePick's), while Android asks about file access; -1 nothing */
    private int pickNext = -1;
    private final FilePick.Host pickHost = new FilePick.Host() {
        public File folder() { return baseDir; }
        public String[] discs() { return new String[] { discPath(0) }; }
        public File likely() { DiscFinder.Search s = search; return s == null ? null : s.likely; }
        public void changed() { menuJs("refresh()"); }
        public void small(int kind, final String name, final byte[] b) {
            if (kind == FilePick.CARD) { ui.post(new Runnable() { public void run() { importCard(b); } }); return; }     // where FORMAT and the app's own list start one
            toast(b == null ? "That file couldn't be read." : importBios(name, b) ? "BIOS added" : "That isn't a 512 KB PlayStation BIOS file.");
            menuJs("refresh()");
        }
    };
    /** PICK DISC, BIOS and IMPORT CARD. A disc is played from where it is, which takes file access: that's asked for first (ask), and the picker opens after the answer
     *  either way, since a disc picked without it can still be copied in. No picker on the device: the menu's own list (pickOwn). A disc is chosen in the launcher
     *  only; a BIOS and a card also while a game is on. */
    private void choose(int code, boolean ask) {
        if (running && code >= FilePick.DISC) return;
        boolean may = hasStorage();
        if (!may && ask && code >= FilePick.DISC) { pickNext = code; requestStorage(false); return; }
        if (files.open(code)) { picking = true; return; }
        if (may) menuJs("pickOwn('" + (code == FilePick.BIOS ? "bios" : code == FilePick.CARD ? "card" : "disc") + "')");
        else if (ask && !running) { pickNext = code; requestStorage(false); }
        else toast("Allow file access first.");
    }

    // Disc 1's sectors for the 3D map and Link's map builder, which read the disc themselves. A .cue or .m3u only points at the file that has them,
    // so this follows it (DiscFile). The file stays open between reads: a .chd takes thousands of small ones, and opening a file on shared storage isn't free.
    private String disc1For;
    private File disc1File;
    private RandomAccessFile disc1Open;
    private synchronized File disc1Data() {
        String p = discPath(0);
        if (CardWatch.going(files.where, new File(p))) return null;
        if (!p.equals(disc1For)) {
            closeDisc1();
            disc1For = p;
            disc1File = p.isEmpty() ? null : DiscFile.data(new File(p));
        }
        return CardWatch.going(files.where, disc1File) ? null : disc1File;
    }
    private synchronized void closeDisc1() {
        try { if (disc1Open != null) disc1Open.close(); } catch (Exception ignored) {}
        disc1Open = null;
        disc1For = null;                                   // a list is followed anew: its disc may have been away with a card (0.35)
    }
    /** The game is closed, or the app goes away: the pages read nothing now, and the next read opens the file again. A card on which nothing is open can go out without a word to the app
     *  (0.35). On a thread of its own, since a read from a card that was pulled out can take its time. */
    private void closeReader() { new Thread(new Runnable() { public void run() { closeDisc1(); } }, "disc-close").start(); }
    /** Base64, or "ERR:why". */
    private synchronized String readDisc1(double off, int len) {
        if (len <= 0 || len > (16 << 20)) return "ERR:bad length";
        try {
            File f = disc1Data();
            if (f == null) return "ERR:no disc chosen";
            if (disc1Open == null) disc1Open = new RandomAccessFile(f, "r");
            byte[] b = new byte[len];
            disc1Open.seek((long) off);
            int n = 0, r;
            while (n < len && (r = disc1Open.read(b, n, len - n)) > 0) n += r;
            return Base64.encodeToString(b, 0, n, Base64.NO_WRAP);
        } catch (Exception e) {
            closeDisc1();
            return "ERR:" + e.getClass().getSimpleName() + ": " + e.getMessage();
        }
    }

    /** Subsequent boots: go straight into the game when the launcher is switched off (picking up where you left off, if on). */
    private void maybeSkipLauncher() {
        if (running || prefs.getBoolean("showAtStart", true)) return;
        if (resumeOn() && resumeInfo() != null) { continueGame(); return; }
        int boot = 0;
        if (discOk(boot)) startGame();
    }

    // ---------------------------------------------------------------- options
    /** The core's settings (pcsx_rearmed_* variables); BIOS and high-res 3D come from Settings, the rest is fixed. */
    private void applyCoreOptions() {
        Native.setVariable("pcsx_rearmed_bios", prefs.getBoolean("hleBios", false) ? "HLE" : "auto");
        Native.setVariable("pcsx_rearmed_drc", "enabled");
        Native.setVariable("pcsx_rearmed_frameskip_type", "disabled");
        Native.setVariable("pcsx_rearmed_neon_enhancement_enable", prefs.getBoolean("hires", false) ? "enabled" : "disabled");
        Native.setVariable("pcsx_rearmed_neon_enhancement_no_main", "disabled");
        Native.setVariable("pcsx_rearmed_memcard1", "libretro");
        Native.setVariable("pcsx_rearmed_memcard2", "disabled");
        Native.setVariable("pcsx_rearmed_display_fps_v2", "disabled");
        Native.setVariable("pcsx_rearmed_show_bios_bootlogo", "disabled");
        Native.setVariable("pcsx_rearmed_spu_interpolation", "simple");
        Native.setVariable("pcsx_rearmed_analog_combo", "l3+r3");
    }

    /**
     * Touch controls and the on-screen stick: AUTO (the default), ON or OFF, prefs touchMode and stickMode (0, 1, 2). AUTO shows
     * them only while no controller is connected; a handheld's own buttons count (the Thor's and the Pocket Duo's do), so there
     * they stay hidden, and a pad that connects or goes hides or brings them back at once (padWatch). The Dual Playbook's standard
     * (05 "Touch pad", should-be-standard item 20), as Vagrant Story Dual 0.26 has it. Until 0.48 both were plain switches, on by
     * default, so the pad sat over the game on handhelds with buttons of their own.
     */
    static final int AUTO = 0, ON = 1, OFF = 2;
    boolean hasController() {
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null || d.isVirtual()) continue;
            int s = d.getSources();
            if ((s & InputDevice.SOURCE_GAMEPAD) == InputDevice.SOURCE_GAMEPAD || (s & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK) return true;
        }
        return false;
    }
    /** 0.48 and before kept two booleans: an explicit OFF carries over, anything else starts on AUTO (once). */
    private void migrateTouchPrefs() {
        SharedPreferences.Editor e = prefs.edit();
        if (!prefs.contains("touchMode")) e.putInt("touchMode", prefs.contains("touch") && !prefs.getBoolean("touch", true) ? OFF : AUTO);
        if (!prefs.contains("stickMode")) e.putInt("stickMode", prefs.contains("stick") && !prefs.getBoolean("stick", true) ? OFF : AUTO);
        e.apply();
    }
    private final android.hardware.input.InputManager.InputDeviceListener padWatch = new android.hardware.input.InputManager.InputDeviceListener() {
        public void onInputDeviceAdded(int id) { padsChanged(); }
        public void onInputDeviceRemoved(int id) { padsChanged(); }
        public void onInputDeviceChanged(int id) { padsChanged(); }
    };
    private void padsChanged() { applyInputOptions(); applyLayout(); menuJs("refresh()"); }

    /** Touch pad, picture and stick settings from prefs (called whenever Settings changes one, and when pads come and go). */
    private void applyInputOptions() {
        boolean pads = hasController();
        int tm = prefs.getInt("touchMode", AUTO), sm = prefs.getInt("stickMode", AUTO);
        pad.setVisibility(tm == ON || (tm == AUTO && !pads) ? View.VISIBLE : View.GONE);
        pad.opacity = prefs.getInt("opacity", 55) / 100f;
        pad.showStick = sm == ON || (sm == AUTO && !pads);
        pad.relayout();
        gameView.smooth = prefs.getBoolean("smooth", true);
        gameView.integerScale = prefs.getBoolean("integer", false);
        gameView.fx.light = prefs.getBoolean("fxLight", false);     // Settings > Picture > EFFECTS, all off unless chosen (0.22 to 0.25: only after the dev code)
        gameView.fx.water = prefs.getBoolean("fxWater", false);
        gameView.fx.shadow = prefs.getBoolean("fxShadow", false);
        gameView.fx.air = prefs.getBoolean("fxAir", false);
        gameView.fx.screen = prefs.getInt("screen", 0);
        Native.setStickDpad(prefs.getBoolean("stickDpad", true), prefs.getInt("stickThreshold", 40) * 32767 / 100);
        emu.muted = prefs.getBoolean("muted", false);
    }

    // ---------------------------------------------------------------- layout
    /**
     * Places the game pane, Link and the menu. Duo spanned: game on one half, Link on the other (Swap screens flips them).
     * A real second display: Link opens there (LinkPresentation). Otherwise the game fills the screen, or shares it with
     * Link when "Link on this screen" is on. Also works out the bezel's picture area and where the touch pad starts.
     */
    void applyLayout() {
        int w = root.getWidth(), h = root.getHeight();
        if (w == 0 || h == 0) return;
        int mode = 0;
        Rect hinge = Duo.hingeInWindow(this);
        spanned = hinge != null;
        boolean swap = prefs.getBoolean("swapScreens", false);
        boolean wantLink = prefs.getBoolean("link", true);
        Rect g, l = null;
        Rect a = null, bb = null;
        boolean gameAway = false;                          // the game's pane on the second display (SWAP SCREENS there; Xenogears Dual 0.58's fix, in SotN 0.3)
        if (hinge != null) {
            boolean vertical = hinge.height() >= hinge.width();
            a = vertical ? new Rect(0, 0, hinge.left, h) : new Rect(0, 0, w, hinge.top);
            bb = vertical ? new Rect(hinge.right, 0, w, h) : new Rect(0, hinge.bottom, w, h);
        }
        // the one screen a single-screen layout has: the whole window, or the chosen half of a spanned Duo
        Rect one = hinge != null ? (swap ? bb : a) : new Rect(0, 0, w, h);
        int want = wantLink ? layoutChoice() : LAYOUT_SECOND;
        if (want != LAYOUT_SECOND) {                       // chosen, so it applies even with a second display connected
            closePresentation();
            mode = 1;
            g = one;                                       // the game as it is without Link (bezel, widescreen), Link's page over it, see-through but for its arrow and panel
            l = one;
        } else if (hinge != null) {
            g = swap ? bb : a;
            l = swap ? a : bb;
            closePresentation();
        } else {
            g = new Rect(0, 0, w, h);
            Display second = secondDisplay();
            if (wantLink && second != null) openPresentation(second);
            else closePresentation();
            if (presentation != null && swap) {
                // SWAP SCREENS with a real second display (the Retroid Pocket Duo, the AYN Thor): the game's pane goes to the second
                // display and Link comes to this one, under the menu. Until 0.3 (as in Xenogears Dual before 0.58) the switch moved
                // things only on a spanned Duo, so here it was saved and did nothing.
                android.graphics.Point p = new android.graphics.Point();
                presentation.getDisplay().getRealSize(p);
                g = new Rect(0, 0, p.x, p.y);
                l = new Rect(0, 0, w, h);
                gameAway = true;
            } else if (presentation != null) {
                ensureLink(presentation.host);             // back from a swap: Link to the second display again
            }
            if (linkOnPhone && presentation == null) {
                if (h > w) { g = new Rect(0, 0, w, h / 2); l = new Rect(0, h / 2, w, h); }
                else { g = new Rect(0, 0, w / 2, h); l = new Rect(w / 2, 0, w, h); }
                if (swap) { Rect t = g; g = l; l = t; }   // the halves trade places
            }
        }
        // 0.16: signing the end card takes the whole display the Link page is on, so beside the game it lies over the game too
        if (padUp && !menuVisible && linkOnPhone && mode == 0 && hinge == null && presentation == null) l = new Rect(0, 0, w, h);
        homeGamePane(gameAway ? presentation.host : root);
        if (!wantLink) l = null;
        setRailMode(mode);
        place(gamePane, g);
        if (l != null) { place(linkPane, l); linkPane.setVisibility(View.VISIBLE); ensureLink(linkPane); }
        else { linkPane.setVisibility(View.GONE); if (link != null && link.getParent() == linkPane) linkPane.removeView(link); }
        place(menu, gameAway ? new Rect(0, 0, w, h) : g);   // the menu stays on this display, over Link when the game is away
        boolean portrait = g.height() > g.width() * 1.15f;
        gameView.alignTop = portrait && pad.getVisibility() == View.VISIBLE;
        // Widescreen only where the game has a wide screen (not a Duo half); Link's panel slides in over it
        // 0.4: SotN drawn 16:9 (294 columns: the game's 256 and the room past them each side, core/ws/sotn_ws.c), with enemies
        // spawning and going away at the wide edges. The title and the menus get sides of their own, movies borders (0.37, core/ws/sotn_sides.c).
        boolean wide = prefs.getBoolean("wide", true) && g.width() >= g.height() * 1.5f;
        Native.setWideFramed(prefs.getBoolean("wideFramed", true));
        Native.setWideBorders(borders());                // 0.7; 0.6: before the width, so the first wide frame is already framed
        // 0.21: the effects need the wide renderer's map of what each pixel is; in 4:3 it draws the game's own 256 columns
        boolean fx = gameView.fx.any();
        Native.setFx(fx);
        Native.setWide(wide ? wideWidth(g.width(), g.height()) : fx ? 256 : 0, wide);
        bezel.setStyle("off");                           // 0.8: no bezel: the borders do that job
        bezel.setVisibility(View.GONE);
        Rect area = null;
        gameView.fitArea = area;
        int[] pic = gameView.gameRect(g.width(), g.height());
        int frameB = area != null && "window".equals(bezel.style()) ? bezel.border(g.width(), g.height()) : 0;
        pad.gameBottom = portrait ? pic[1] + pic[3] + frameB : 0;
        bezel.invalidate();
        pad.relayout();
        menuJs("layoutChanged()");
    }

    /** BORDERS: 0 BLACK, 1 GILDED (the bronze line), 2 GALLERY (0.37, the default). Until 0.36 there were the first two, in "wideGilded": who had chosen BLACK keeps it */
    private int borders() { return Math.max(0, Math.min(2, prefs.getInt("borders", prefs.getBoolean("wideGilded", true) ? 2 : 0))); }

    /** 0.8: the wide width that fills the game's area: play is 207 rows drawn (core: SOTN_ROWS), a column 5/4 of a row
     *  (256 columns are 4:3 of 240 rows), so columns = 207 x shape x 4/5; even, 256 + 2 x 16 at least, 342 at most
     *  (the wide renderer's width). 294 on a 16:9 screen. */
    static int wideWidth(int w, int h) {
        int c = Math.round(207f * w / h * 0.8f) & ~1;
        return Math.max(288, Math.min(342, c));
    }

    // ---------------------------------------------------------------- the single-screen layout (0.23, 0.24, 0.38)
    // Link's whole page in a panel that slides in from the right, over the game laid out as it is without Link; a see-through arrow
    // on the screen's right edge, or the Link panel hotkey, slides it. Mode 2 (Link's quick-info bars either side of a 4:3 game,
    // railDraw in the page) was the 16:9 layout until 0.37; the page still has it, the app no longer asks for it.
    /** SETTINGS > LINK: THIS SCREEN or SECOND SCREEN (16:9 = 2 and 4:3 = 1 before 0.38, both now THIS SCREEN) */
    static final int LAYOUT_SECOND = 0, LAYOUT_THIS = 1;
    private int layoutChoice() {
        int v = prefs.getInt("layout", prefs.getBoolean("rails", false) || prefs.getBoolean("linkPanel", false) ? LAYOUT_THIS : LAYOUT_SECOND);
        return v == LAYOUT_SECOND ? LAYOUT_SECOND : LAYOUT_THIS;
    }
    /** what's showing: 0 off, 1 Link's panel; read by Link's page and by RailPane */
    private volatile int railMode;
    /** the page's panel width and arrow size, as fractions of the screen: its sizes snap to whole pixels, so it reports what they came to */
    private volatile double railPanelW = 2 / 3.0, railArrowW = 0.06, railArrowH = 0.14;
    /** Link's panel is out */
    private volatile boolean railDrawerOpen;

    // ---- the end card's signing field (0.16, Dual Playbook 05 "Tap to sign"; Portrait of Ruin Dual's setPanelFull)
    /** The page's signing field is up, over the whole display the page is on: on one screen it takes every touch. */
    private volatile boolean padUp;
    /** when it last folded: the second tap of a double tap on its SAVE or BACK isn't the game's */
    private volatile long padShutAt;
    private void setPadUp(boolean on) {
        if (padUp == on) return;
        if (!on) padShutAt = android.os.SystemClock.uptimeMillis();
        padUp = on;
        ui.post(new Runnable() { public void run() { if (linkOnPhone && railMode == 0) applyLayout(); } });
    }
    /** Folds the field from the app (BACK, PAUSE MENU, the pause menu opening): the page goes back to the card, the ink kept. */
    private void dropPad() {
        if (!padUp) return;
        setPadUp(false);
        if (link != null) link.evaluateJavascript("window.onPadShut&&onPadShut()", null);
    }

    /** Link's page picks its layout when it loads, so a change reloads it. */
    private void setRailMode(int mode) {
        if (mode == railMode) return;
        boolean on = mode != 0;
        railMode = mode;
        railDrawerOpen = false;
        padUp = false;                                     // the page loads again, without its pad
        linkPane.setBackgroundColor(on ? Color.TRANSPARENT : Color.BLACK);
        if (link != null) { link.setBackgroundColor(on ? Color.TRANSPARENT : Color.BLACK); link.loadUrl(linkUrl()); }
    }

    /**
     * Holds Link's page. Over the game, touches pass through to the touch pad beneath; the page only takes them on the arrow
     * and, when it's out, on the panel.
     */
    private final class RailPane extends FrameLayout {
        RailPane(Context c) { super(c); }
        @Override public boolean dispatchTouchEvent(MotionEvent e) {
            if (railMode != 0 && !padUp && e.getActionMasked() == MotionEvent.ACTION_DOWN) {
                if (android.os.SystemClock.uptimeMillis() - padShutAt < 250) return true;
                int w = getWidth(), h = getHeight();
                float x = e.getX(), y = e.getY();
                int edge = railDrawerOpen ? (int) (w - w * railPanelW) : w;     // Link's #railBtn sits against this edge, half way up
                boolean onArrow = Math.abs(y - h / 2f) <= h * railArrowH / 2 && x >= edge - w * railArrowW && x < edge;
                if (!onArrow && x < edge) return false;
            }
            return super.dispatchTouchEvent(e);
        }
    }

    private static void place(View v, Rect r) {
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(r.width(), r.height());
        lp.leftMargin = r.left; lp.topMargin = r.top;
        v.setLayoutParams(lp);
    }

    private Display secondDisplay() {
        for (Display d : displays.getDisplays(DisplayManager.DISPLAY_CATEGORY_PRESENTATION))
            if (d.getDisplayId() != Display.DEFAULT_DISPLAY) return d;
        return null;
    }

    private void openPresentation(Display d) {
        if (presentation != null && presentation.getDisplay().getDisplayId() == d.getDisplayId()) return;
        closePresentation();
        try {
            presentation = new LinkPresentation(this, d);
            final LinkPresentation mine = presentation;
            presentation.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
                public void onDismiss(android.content.DialogInterface di) {
                    // closed by something other than us (system, other app): put Link back on the bottom screen
                    if (presentation == mine) {
                        if (link != null && link.getParent() == mine.host) mine.host.removeView(link);
                        if (gamePane.getParent() == mine.host) homeGamePane(root);   // the game back on this display
                        presentation = null;
                        if (!isFinishing() && resumed) ui.postDelayed(new Runnable() { public void run() { applyLayout(); } }, 400);
                    }
                }
            });
            presentation.show();
            ensureLink(presentation.host);
        } catch (Throwable t) {
            presentation = null;
            toast("Couldn't open the second screen: " + t.getMessage());
        }
    }

    /** Puts the game's pane (the picture, border, touch pad and cards) in this window's root or in the second display's host
     *  (SWAP SCREENS there). The picture is a GLSurfaceView: moved, its GL thread stops and a new one starts, and
     *  GameView.onSurfaceCreated makes its texture again; the core runs from its frames, so it waits out the move. */
    private void homeGamePane(ViewGroup to) {
        if (gamePane.getParent() == to) return;
        CrashReport.step(to == root ? "game on this display" : "game on the second display (swap screens)");
        if (gamePane.getParent() != null) ((ViewGroup) gamePane.getParent()).removeView(gamePane);
        to.addView(gamePane, 0, new FrameLayout.LayoutParams(0, 0));
    }

    private void closePresentation() {
        if (presentation == null) return;
        LinkPresentation p = presentation;
        presentation = null;                     // first, so onDismiss knows we closed it on purpose
        if (link != null && link.getParent() == p.host) p.host.removeView(link);
        if (gamePane.getParent() == p.host) homeGamePane(root);
        try { p.dismiss(); } catch (Throwable ignored) {}
    }

    private void ensureLink(FrameLayout host) {
        if (link != null && link.getParent() == host) return;
        if (link != null) {
            ViewGroup p = (ViewGroup) link.getParent();
            if (p != null) p.removeView(link);
            if (link.getContext() != host.getContext()) { link.destroy(); link = null; }
        }
        if (link == null) {
            link = makeWebView(host.getContext());
            link.addJavascriptInterface(new LinkBridge(), "XenoLink");
            link.addJavascriptInterface(new LinkNative(), "Native");   // what Xenogears Link's web app talks to
            if (railMode != 0) link.setBackgroundColor(Color.TRANSPARENT);
            padUp = false;                                 // a new page
            link.loadUrl(linkUrl());
        }
        host.addView(link, match());
    }

    /** SotN/link/index.html if the player put their own Link page there, else the built-in one. */
    private String linkUrl() {
        File user = new File(baseDir, "link/index.html");
        return user.isFile() ? "file://" + user.getAbsolutePath() : "file:///android_asset/link/index.html";
    }

    // ---------------------------------------------------------------- the dev code (Konami code)
    private final Konami konami = new Konami();

    /**
     * ↑↑↓↓←→←→ B A on a controller with the menu open. Since 0.26 nothing is locked, so it only says where the effects are: 0.22
     * to 0.25 kept them behind it (pref devUnlock, no longer read). Until 0.21 it set an option of Xenogears' Link page that
     * this one never had, so it always said "Link isn't ready yet. Try again in a moment." It must never ask Link. Playtest codes would go here (Dual Playbook 05).
     */
    private void devCode() {
        CrashReport.step("dev code");
        toast("Nothing is locked now. EFFECTS is in Settings > Picture.");
    }

    // ---------------------------------------------------------------- Link on a second display
    /** Link's window on a second display. It can't be closed by B/BACK and never takes the controller from the game. */
    class LinkPresentation extends Presentation {
        final FrameLayout host;
        LinkPresentation(Context c, Display d) {
            super(c, d);
            host = new FrameLayout(getContext());
            host.setBackgroundColor(Color.BLACK);
        }
        @Override protected void onCreate(Bundle b) {
            super.onCreate(b);
            setCancelable(false);
            setCanceledOnTouchOutside(false);
            // Touch still works on the Link screen, but it never takes keyboard/controller focus from the game,
            // so B (which Android falls back to BACK when nothing handles it) can't close it.
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                    | WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                    | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL);
            setContentView(host);
        }
        // if it does get focus anyway, every button goes to the game
        @Override public boolean dispatchKeyEvent(KeyEvent e) { return MainActivity.this.dispatchKeyEvent(e); }
        @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
            return MainActivity.this.dispatchGenericMotionEvent(e) || super.dispatchGenericMotionEvent(e);
        }
        @Override public void onBackPressed() { }
    }

    // ---------------------------------------------------------------- window events
    // Displays coming and going, rotation and folding, and keeping the app full screen (immersive).
    @Override public void onDisplayAdded(int id) { CrashReport.step("display " + id + " added"); applyLayout(); }
    @Override public void onDisplayRemoved(int id) { CrashReport.step("display " + id + " removed"); applyLayout(); }
    @Override public void onDisplayChanged(int id) { }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        hideSystemUi();
        ui.postDelayed(new Runnable() { public void run() { applyLayout(); } }, 150);
    }

    private void hideSystemUi() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    @Override public void onWindowFocusChanged(boolean f) {
        super.onWindowFocusChanged(f);
        if (f) { hideSystemUi(); if (presentation == null && secondDisplay() != null && prefs.getBoolean("link", true)) applyLayout(); }
    }

    // ---------------------------------------------------------------- game
    /** START: boots the disc picked as "Boot" in the launcher. */
    void startGame() { startGame(0, null, 0); }

    /**
     * Boots disc `boot` (0 or 1); with a state file, jumps straight into it (CONTINUE, or `fromSlot` 1-4: LOAD STATE in the launcher).
     * A slot that won't load leaves the game off and the launcher's SAVE STATES page saying LOAD FAILED.
     */
    void startGame(int boot, File state, int fromSlot) {
        if (changingCard) {
            toast("Finishing memory card operation.");
            if (fromSlot > 0) menuJs("stateDone(" + fromSlot + ",false,'load')");
            return;
        }
        if (running) { showMenu(false); return; }
        CrashReport.step((state == null ? "NEW GAME / START" : fromSlot > 0 ? "LOAD STATE (slot " + fromSlot + ")" : "CONTINUE") + " pressed" + (discOk(boot) ? "" : " (no disc)"));
        if (!discOk(boot)) { toast(orCard(boot, "Pick your disc first.")); menuJs("refresh()"); return; }   // gone since the page was drawn: it's read again (0.35)
        findStop();
        String path = discPath(boot);
        File srm = cardFile();                             // one PS1 memory card
        applyCoreOptions();
        int padType = prefs.getInt("padType", 0);
        CrashReport.step("loading the disc (" + path.substring(path.lastIndexOf('.') + 1) + ", " + new File(path).length() + " bytes, pad " + padType + ")");
        if (!Native.loadGame(path, srm.getAbsolutePath(), padType)) {
            CrashReport.step("disc NOT loaded");
            int status = Native.cardStatus();
            if (status == 4) toast("Choose Symphony of the Night USA (SLUS-00067).");
            else if (status == 3) toast("Cannot read the memory card. Check storage access and retry.");
            else if (status == 2) toast("Invalid card left untouched. Import or format it in Settings > Memory card.");
            else toast("Couldn't load " + new File(path).getName());
            if (fromSlot > 0) menuJs("stateDone(" + fromSlot + ",false,'load')");
            return;
        }
        running = true;
        cut = null;
        applyRewind();                                     // 0.5: a new history (the core cleared it at loadGame)
        gameId = Native.gameId();
        crashLine = null;
        CrashReport.step("disc loaded: game ID " + gameId + ", memory card " + Native.cardStatus());
        applyMods();
        sessionFromSave = false;
        if (state != null) {
            if (Native.loadState(state.getAbsolutePath())) { sessionFromSave = true; CrashReport.step("state loaded"); }
            else if (fromSlot > 0) {
                emu.stop(); Native.unload(); running = false; gameId = "";
                menuJs("stateDone(" + fromSlot + ",false,'load')");
                return;
            }
            else toast("Couldn't pick up where you left off. Starting the disc instead.");
        }
        // RetroAchievements: the set for the disc in the drive now (a state may have put the other one in). Fresh: no state, so
        // the set's counts start again. A disc not read for its hash yet: the menu page reads it, and raHashDone brings it.
        String hash = raHash(currentDisc());
        ra.gameStart(hash, !sessionFromSave);
        if (hash.isEmpty() && ra.on()) menuJs("window.raHashNow&&raHashNow()");
        sessionStart = emu.frameCount;
        lastSafety = emu.frameCount;
        emu.paused = false;
        CrashReport.step("game running: widescreen " + prefs.getBoolean("wide", true) + ", framed " + prefs.getBoolean("wideFramed", true) + ", rewind "
                + prefs.getBoolean("rewind", true) + ", RetroAchievements " + (ra.on() ? "on" : "off"));
        emu.start();
        showMenu(false);
        applyLayout();
        if (link != null) link.loadUrl(linkUrl());
        if (fromSlot > 0) toast("LOADED SLOT " + fromSlot);
    }

    /** LOAD STATE in the launcher (no game on): starts the game from slot n, booting the discs in the order they were in when it was saved. */
    void startFromSlot(int n) {
        if (running) return;   // the page asks loadState then
        File f = statePath(n);
        if (n < 1 || n > SLOTS || !f.isFile()) { menuJs("stateDone(" + n + ",false,'load')"); return; }
        int boot = 0;
        if (!discOk(boot)) { toast(orCard(boot, "Pick your disc first.")); return; }
        startGame(boot, f, n);
    }

    // ---------------------------------------------------------------- continue + save-state pictures
    // The place to CONTINUE from is a save state plus its picture and a small file naming the disc it was on. It's
    // written when the app leaves the game (saveOnLeave) and every 5 minutes of play (safetySave).
    File resumeState() { return new File(stateDir, "SotN.resume.state"); }
    private File resumeMeta() { return new File(stateDir, "SotN.resume.json"); }
    boolean resumeOn() { return prefs.getBoolean("resume", true); }

    /** {disc, t} for the place to CONTINUE from, or null if there isn't one. */
    JSONObject resumeInfo() {
        File f = resumeState();
        if (!f.isFile()) return null;
        JSONObject o;
        try { o = new JSONObject(new String(readAll(resumeMeta()), "UTF-8")); } catch (Exception e) { o = new JSONObject(); }
        try { o.put("t", SlotFiles.savedAt(f)); o.put("img", thumbUrl(f)); o.put("disc", 0); } catch (Exception ignored) {}
        return o;
    }

    void continueGame() {
        JSONObject r = resumeInfo();
        if (r == null) { startGame(); return; }
        startGame(0, resumeState(), 0);
    }

    private int currentDisc() { return 0; }

    /**
     * The app is going to the background, back to the launcher or closing: save the memory card, and where you are
     * for CONTINUE. Runs at once (see Emu.runNow). A fresh boot played under two minutes doesn't replace an existing
     * place to continue from, so starting the disc by mistake can't lose it. True when the place was kept.
     */
    private boolean saveOnLeave() {
        if (!running) return false;
        final boolean resume = resumeOn() && (sessionFromSave || emu.frameCount - sessionStart >= RESUME_MIN_FRAMES || !resumeState().isFile());
        final int disc = currentDisc();
        final boolean[] kept = { false };
        emu.runNow(new Runnable() { public void run() {
            if (resume) synchronized (resumeIo) {
                resumeIo.capture();
                kept[0] = saveSlot(resumeState());
                if (kept[0]) writeResumeMeta(disc);
                else toast("Could not save CONTINUE. Check free space.");
            }
            if (!Native.saveMemcard()) toast("Could not save the memory card. Check free space.");
        }});
        return kept[0];
    }

    /** SotN.resume.json: which disc (0/1) the CONTINUE state was saved on, and (0.48) which was booted first. */
    private void writeResumeMeta(int disc) { SlotFiles.writeNote(resumeState(), 0, disc); }

    /**
     * Safety save (0.20): every 5 minutes of play, where you are is saved for CONTINUE as it is on leaving, in case the app
     * never gets to leave (a crash, a flat battery). Same rules as saveOnLeave. The emulator thread only copies the state and
     * the frame (a few ms); the 4 MB file and the picture are written on saveIo, so the game doesn't hitch.
     */
    private static final long SAFETY_FRAMES = 60 * 60 * 5;
    private long lastSafety;
    private static final SaveFiles.Resume resumeIo = new SaveFiles.Resume();              // one writer of the resume files at a time
    private final ExecutorService saveIo = Executors.newSingleThreadExecutor();
    private final Runnable safetyTick = new Runnable() { public void run() { ui.postDelayed(this, 30000); safetySave(); } };

    private void safetySave() {
        if (!running || emu.paused || menuVisible || !resumeOn()) return;
        if (!(sessionFromSave || emu.frameCount - sessionStart >= RESUME_MIN_FRAMES)) return;
        if (emu.frameCount - lastSafety < SAFETY_FRAMES) return;
        lastSafety = emu.frameCount;
        final int disc = currentDisc();
        emu.post(new Runnable() { public void run() {
            final byte[] st = Native.stateBytes();
            if (st == null) return;
            final long token = resumeIo.capture();
            final File f = resumeState();
            final String staged = f.getPath() + ".pending-" + android.os.Process.myPid() + "-" + token;
            Native.raStateSaved(staged);
            final Bitmap shot = grabFrame();
            saveIo.execute(new Runnable() { public void run() {
                File progress = new File(staged + ".ra");
                synchronized (resumeIo) {
                    if (!resumeIo.current(token)) { progress.delete(); return; }
                    try { SaveFiles.replace(f, st); }
                    catch (Exception e) { progress.delete(); toast("Could not autosave CONTINUE."); return; }
                    SlotFiles.stamp(f);
                    File target = new File(f.getPath() + ".ra");
                    if (!progress.renameTo(target)) { target.delete(); progress.delete(); }
                    if (shot != null) writeJpeg(shot, thumbFile(f));
                    writeResumeMeta(disc);
                }
            }});
        }});
    }

    /** Saves a state and a picture of the current frame beside it (emulator thread). */
    boolean saveSlot(File f) {
        if (!Native.saveState(f.getAbsolutePath())) return false;
        SlotFiles.stamp(f);
        writeThumb(thumbFile(f));
        return true;
    }

    static File thumbFile(File state) { return new File(state.getPath().replaceAll("\\.state$", "") + ".jpg"); }

    /** file:// address of a state's picture for the menu and Link ("" if none); the time stops the WebView reusing an old one. */
    static String thumbUrl(File state) {
        File t = thumbFile(state);
        return t.isFile() ? "file://" + t.getAbsolutePath() + "?" + t.lastModified() : "";
    }

    /** Save-state slots: four, the same files behind the menu's SAVE STATES page and Link's (0.48; 8 until then). */
    static final int SLOTS = SlotFiles.SLOTS;

    /** {t, img, w, h}: when it was saved (0 = empty), its picture and the picture's size (the menu's card takes its shape). */
    private JSONObject slotJson(File f) {
        JSONObject s = new JSONObject();
        try {
            boolean used = f.isFile();
            s.put("t", used ? SlotFiles.savedAt(f) : 0); s.put("img", used ? thumbUrl(f) : "");
            File p = thumbFile(f);
            if (used && p.isFile()) {
                android.graphics.BitmapFactory.Options o = new android.graphics.BitmapFactory.Options();
                o.inJustDecodeBounds = true;
                android.graphics.BitmapFactory.decodeFile(p.getAbsolutePath(), o);
                if (o.outWidth > 0 && o.outHeight > 0) { s.put("w", o.outWidth); s.put("h", o.outHeight); }
            }
        } catch (Exception ignored) {}
        return s;
    }

    /** Saves slot n (emulator thread): the state, its picture (the game's own frame, never the menu) and its note (which disc was booted first). */
    boolean saveToSlot(int n) {
        File f = statePath(n);
        if (!saveSlot(f)) return false;
        SlotFiles.writeNote(f, 0, currentDisc());
        return true;
    }

    /** slotJson per slot 1-SLOTS. */
    JSONArray slotList() {
        JSONArray a = new JSONArray();
        for (int i = 1; i <= SLOTS; i++) a.put(slotJson(statePath(i)));
        return a;
    }

    /** The game's newest frame as a 192-pixel-wide picture, or null (emulator thread; the frame is the game, never the menu). */
    private Bitmap grabFrame() {
        try {
            if (shotBuf == null) shotBuf = ByteBuffer.allocateDirect(2048 * 1024 * 2).order(ByteOrder.nativeOrder());
            int wh = Native.copyFrame(shotBuf, Integer.MIN_VALUE, shotSeq);
            if (wh == 0) return null;
            int w = wh >>> 16, h = wh & 0xffff;
            shotBuf.position(0);
            Bitmap src = Bitmap.createBitmap(w, h, Bitmap.Config.RGB_565);
            src.copyPixelsFromBuffer(shotBuf);
            float aspect = Native.aspect();
            if (aspect <= 0) aspect = 4f / 3f;
            Bitmap t = Bitmap.createScaledBitmap(src, 192, Math.round(192 / aspect), true);
            src.recycle();
            return t;
        } catch (Throwable e) { return null; }
    }

    /** Writes a picture as JPEG (any thread) and frees it. */
    private static void writeJpeg(Bitmap b, File out) {
        try (OutputStream o = new FileOutputStream(out)) { b.compress(Bitmap.CompressFormat.JPEG, 85, o); }
        catch (Throwable e) { out.delete(); }
        b.recycle();
    }

    /** A save state's picture, from the newest frame (emulator thread); no frame, no picture. */
    private void writeThumb(File out) {
        Bitmap b = grabFrame();
        if (b == null) out.delete(); else writeJpeg(b, out);
    }

    // ---------------------------------------------------------------- stopping the game
    /** Stops the emulator (which saves the memory card) and unloads the disc. Link goes back to waiting. */

    void stopGame() {
        if (!running) return;
        emu.stop();
        Native.unload();
        CrashReport.step("game stopped");
        running = false;
        rwKey = rwCombo = false; holdRewind();
        gameId = "";
        ra.gameOver();
        cards.drop();
        relicBox.show(null);
        if (link != null) link.loadUrl(linkUrl());
        closeReader();
    }

    // ---------------------------------------------------------------- GameShark codes
    JSONArray modList() {
        JSONArray out = new JSONArray();
        try {
            readMods(new FileInputStream(new File(baseDir, "mods.txt")), "mods.txt", out);
        } catch (Exception ignored) {}
        try {
            JSONArray user = new JSONArray(prefs.getString("userMods", "[]"));
            for (int i = 0; i < user.length(); i++) {
                JSONObject m = user.getJSONObject(i);
                m.put("id", "mod:" + m.optString("name"));
                m.put("source", "Added here"); m.put("removable", true);
                m.put("on", prefs.getBoolean("mod:" + m.optString("name"), false));
                out.put(m);
            }
        } catch (Exception ignored) {}
        return out;
    }

    private void readMods(InputStream in, String src, JSONArray out) {
        try (BufferedReader r = new BufferedReader(new InputStreamReader(in, "UTF-8"))) {
            String line;
            while ((line = r.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                int bar = line.indexOf('|');
                String name = bar > 0 ? line.substring(0, bar).trim() : "Mod " + (out.length() + 1);
                String code = bar > 0 ? line.substring(bar + 1).trim() : line;
                JSONObject m = new JSONObject();
                m.put("id", "mod:" + name); m.put("name", name); m.put("code", code); m.put("source", src);
                m.put("on", prefs.getBoolean("mod:" + name, false));
                out.put(m);
            }
        } catch (Exception ignored) {}
    }

    /**
     * What the emulator and memory card look like right now, also written to diagnostics.txt.
     * Settings > Diagnostics showed it up to 0.16; it has no menu entry since 0.17, but App.diagnostics() still returns
     * it for when a report is needed again.
     */
    String diagnosticsReport() {
        StringBuilder r = new StringBuilder();
        r.append("SotN Dual ").append(VERSION).append("  ").append(new java.util.Date()).append('\n');
        r.append("device ").append(android.os.Build.MANUFACTURER).append(' ').append(android.os.Build.MODEL).append("  Android ").append(android.os.Build.VERSION.RELEASE).append('\n');
        File[] bs = sysDir.listFiles();
        r.append("system folder ").append(sysDir).append(": ");
        if (bs != null) for (File f : bs) r.append(f.getName()).append(" (").append(f.length()).append(") ");
        r.append("\nbuilt-in BIOS only ").append(prefs.getBoolean("hleBios", false)).append("  running ").append(running).append("  disc ").append(discOk(0) ? new File(discPath(0)).getName() : "-").append('\n');
        File cf = cardFile();
        r.append("card file ").append(cf).append(" exists ").append(cf.isFile()).append(" size ").append(cf.length()).append('\n');
        try { r.append("card info ").append(cardInfo().toString()).append('\n'); } catch (Exception e) { r.append("card info error ").append(e).append('\n'); }
        JSONArray mods = modList();
        for (int i = 0; i < mods.length(); i++) {
            JSONObject m = mods.optJSONObject(i);
            if (m == null || "analog".equals(m.optString("group")) || !m.optBoolean("on")) continue;
            String c = m.optString("code");
            r.append("mod on: ").append(m.optString("name")).append(" [").append(m.optString("source")).append("] ").append(c.length() > 60 ? c.substring(0, 60) + "..." : c).append('\n');
        }
        r.append("sticks now: L ").append(padLx).append(',').append(padLy).append("  R ").append(padRx).append(',').append(padRy).append('\n');
        for (int id : InputDevice.getDeviceIds()) {
            InputDevice d = InputDevice.getDevice(id);
            if (d == null || (d.getSources() & InputDevice.SOURCE_JOYSTICK) != InputDevice.SOURCE_JOYSTICK) continue;
            r.append("pad ").append(d.getName()).append(" axes:");
            for (InputDevice.MotionRange mr : d.getMotionRanges()) r.append(' ').append(MotionEvent.axisToString(mr.getAxis()).replace("AXIS_", ""));
            r.append('\n');
        }
        r.append(Native.diagnostics());
        try (FileOutputStream o = new FileOutputStream(new File(baseDir, "diagnostics.txt"))) { o.write(r.toString().getBytes("UTF-8")); }
        catch (Exception e) { r.append("\n(couldn't write diagnostics.txt: ").append(e.getMessage()).append(")"); }
        return r.toString();
    }

    private void applyMods() {
        if (!running) return;
        final List<String> codes = new ArrayList<>();
        JSONArray extra = modList();
        for (int i = 0; i < extra.length(); i++) {
            JSONObject m = extra.optJSONObject(i);
            if (m == null || "analog".equals(m.optString("group"))) continue;
            if (!m.optBoolean("on")) continue;
            codes.add(m.optString("code"));
        }
        emu.post(new Runnable() { public void run() {
            Native.clearCheats();
            for (int i = 0; i < codes.size(); i++) Native.setCheat(i, true, codes.get(i));
        }});
    }

    // ---------------------------------------------------------------- menu and life cycle
    /** Shows or hides the menu page (launcher, settings, pause); the game is paused while it's up. */
    void showMenu(boolean show) {
        if (show != menuVisible) CrashReport.step(show ? "menu opened" : "menu closed");
        menuVisible = show;
        if (show) dropPad();
        if (!show) bindWait = -1;
        if (show) { combos().releaseAll(); rwKey = rwCombo = false; keyMask = 0; pushInput(); }   // a key's release may never come
        holdRewind();
        menu.setVisibility(show ? View.VISIBLE : View.GONE);
        if (running) emu.paused = show;
        relicBox.hold(show);
        cards.hold(show);                   // RetroAchievements' cards wait for the game
        if (!show && running) ra.resumed(); // a set that couldn't be fetched is asked for again
        // the menu's backdrop (sotnscene.js) is told only while the menu is up: a hidden WebView needn't tell the page it's hidden
        if (show) { menu.requestFocus(); menuJs("refresh()"); menuJs("sceneWake()"); }
        else { gameView.requestFocus(); menuJs("sceneSleep()"); }
        applyLayout();
    }

    /** BACK and PAUSE MENU go one step a press (Dual Playbook 05): fold the signing field, shut Link's panel, open the menu (0.16). */
    @Override public void onMenu() {
        if (padUp && !menuVisible) { dropPad(); return; }
        if (railMode != 0 && railDrawerOpen && !menuVisible && link != null) { link.evaluateJavascript("window.railOpen&&railOpen(false)", null); return; }
        showMenu(true); menuJs("openPause()");
    }
    /** What the core has to say, as a short message. Its line about a missing BIOS file ("No PlayStation BIOS file found - add for better compatibility", at the first
     *  game after every start of the app) is kept back (0.34): one is built in and no file is needed, so it told most players of a fault that isn't there.
     *  SETTINGS > SYSTEM > BIOS says which one there is, and so does the core's log, for a report. */
    @Override public void onCoreMessage(String msg) { if (msg.indexOf("BIOS") < 0) toast(msg); }
    @Override public void onRelic(String[] text) { if (running) relicBox.show(text); }

    /** Leaving the app: pause, then save the memory card and where you are, at once (see saveOnLeave). */
    @Override protected void onPause() {
        super.onPause();
        CrashReport.step(CrashReport.BG);
        resumed = false;
        combos().releaseAll(); rwKey = rwCombo = false; holdRewind();
        gameView.onPause();
        if (running) { emu.paused = true; saveOnLeave(); }
        closeReader();
        menuJs("sceneSleep()");
        access.away(android.os.SystemClock.uptimeMillis());   // last: Android's question comes up after this
    }

    @Override protected void onResume() {
        super.onResume();
        CrashReport.step(CrashReport.FG);
        cardWatch.resumed();
        resumed = true;
        gameView.onResume();
        hideSystemUi();
        if (running && !menuVisible) emu.paused = false;
        if (menuVisible) { menuJs("discsWake()"); menuJs("sceneWake()"); }   // discsWake (0.35): the disc may have come or gone meanwhile, with a card
        if (access.never && hasStorage()) { access.never = false; prefs.edit().remove("filesNeverAsk").apply(); }   // SotN 0.32: should it be taken away again, Android asks
        if (!storageIn && hasStorage()) {                  // file access given in Android's settings meanwhile
            if (running) menuJs("refresh()");              // a game that is on keeps its folders until the next start
            else { CrashReport.step("storage permission: allowed in Android's settings"); storageReady(false, !picking); }
        }
        ui.postDelayed(new Runnable() { public void run() { applyLayout(); } }, 200);
    }

    @Override protected void onDestroy() {
        cardWatch.close();
        displays.unregisterDisplayListener(this);
        ((android.hardware.input.InputManager) getSystemService(Context.INPUT_SERVICE)).unregisterInputDeviceListener(padWatch);
        findStop();
        files.stopCopy();
        closePresentation();
        stopGame();
        ui.removeCallbacksAndMessages(null);
        saveIo.shutdown();
        synchronized (linkIo) { linkIo.shutdownNow(); }
        if (ra != null) ra.close();
        closeDisc1();
        closePick();
        raClose(0);
        raClose(1);
        /* the pages end with this screen (0.35, as in Koudelka Dual): Android can make it again in the same process while the file picker is up, and the old page went on beside the new one */
        if (link != null) { ViewGroup p = (ViewGroup) link.getParent(); if (p != null) p.removeView(link); link.destroy(); link = null; }
        root.removeView(menu);
        menu.destroy();
        CrashReport.step(CrashReport.CLOSED);
        super.onDestroy();
    }

    // ---------------------------------------------------------------- input
    // Port 1 gets the touch pad, controller buttons, the d-pad hat, analog triggers and both sticks, combined in
    // pushInput(). A controller stick that's pushed wins over the touch stick.
    @Override public void onPadChanged(int mask, int lx, int ly, int rx, int ry) {
        touchMask = mask; touchLx = lx; touchLy = ly; touchRx = rx; touchRy = ry; pushInput();
    }

    private void pushInput() {
        Native.setButtons(0, touchMask | keyMask | hatMask | trigMask);
        boolean padStick = Math.abs(padLx) > 3000 || Math.abs(padLy) > 3000;
        boolean padR = Math.abs(padRx) > 3000 || Math.abs(padRy) > 3000;
        Native.setAxes(0, padStick ? padLx : touchLx, padStick ? padLy : touchLy, padR ? padRx : touchRx, padR ? padRy : touchRy);
    }

    // ---------------------------------------------------------------- button rebinding
    // keycode -> PlayStation button, kept in prefs "keyBinds"; Settings > Controls > Controller buttons > REBIND.
    static final int[] BIND_BITS = { Native.CROSS, Native.CIRCLE, Native.SQUARE, Native.TRIANGLE, Native.L, Native.R, Native.L2, Native.R2,
            Native.L3, Native.R3, Native.START, Native.SELECT, Native.UP, Native.DOWN, Native.LEFT, Native.RIGHT };
    static final String[] BIND_NAMES = { "Cross", "Circle", "Square", "Triangle", "L1", "R1", "L2", "R2",
            "L3", "R3", "Start", "Select", "Up", "Down", "Left", "Right" };
    private android.util.SparseIntArray binds;    // keycode -> button bit
    volatile int bindWait = -1;                   // button waiting for a key press in Settings, or -1
    private int swallowUp = -1;                   // the key that was just captured: its release is not a menu press

    private android.util.SparseIntArray defaultBinds() {
        android.util.SparseIntArray m = new android.util.SparseIntArray();
        for (int code = 0; code <= KeyEvent.getMaxKeyCode(); code++) { int b = keyBit(code); if (b >= 0) m.put(code, b); }
        return m;
    }
    private android.util.SparseIntArray binds() {
        if (binds != null) return binds;
        binds = defaultBinds();
        try {
            String js = prefs.getString("keyBinds", "");
            if (!js.isEmpty()) {
                JSONObject o = new JSONObject(js);
                android.util.SparseIntArray m = new android.util.SparseIntArray();
                java.util.Iterator<String> it = o.keys();
                while (it.hasNext()) { String k = it.next(); m.put(Integer.parseInt(k), o.getInt(k)); }
                binds = m;
            }
        } catch (Exception ignored) {}
        return binds;
    }
    private void saveBinds() {
        try {
            JSONObject o = new JSONObject();
            for (int i = 0; i < binds.size(); i++) o.put(String.valueOf(binds.keyAt(i)), binds.valueAt(i));
            prefs.edit().putString("keyBinds", o.toString()).apply();
        } catch (Exception ignored) {}
    }
    /** Gives button `bit` to key `code`. The key's old button takes over this button's old key, so nothing is lost. */
    void bindKey(int bit, int code) {
        android.util.SparseIntArray m = binds();
        int oldBit = m.get(code, -1);
        int oldKey = -1;
        for (int i = m.size() - 1; i >= 0; i--) if (m.valueAt(i) == bit) { if (oldKey < 0) oldKey = m.keyAt(i); m.removeAt(i); }
        m.put(code, bit);
        if (oldBit >= 0 && oldBit != bit && oldKey >= 0 && oldKey != code) m.put(oldKey, oldBit);
        saveBinds();
        int hi = hot().indexOfKey(code);                      // a key does one job: it stops being a hotkey
        if (hi >= 0) { hot.removeAt(hi); saveHot(); }
    }

    // ---------------------------------------------------------------- hotkeys (0.20): a controller button each, off until set
    static final String[] HOT_NAMES = { "Quick save", "Quick load", "Fast forward", "Link panel", "Rewind" };   // 0.5: Rewind, held (Dual Playbook 05)
    static final int HOT_WAIT = 100;                         // bindWait 100+i: Settings waits for hotkey i's button
    private android.util.SparseIntArray hot;                 // keycode -> hotkey index

    private android.util.SparseIntArray hot() {
        if (hot != null) return hot;
        hot = new android.util.SparseIntArray();
        try {
            JSONObject o = new JSONObject(prefs.getString("hotkeys", "{}"));
            java.util.Iterator<String> it = o.keys();
            while (it.hasNext()) { String k = it.next(); hot.put(Integer.parseInt(k), o.getInt(k)); }
        } catch (Exception ignored) {}
        return hot;
    }
    private void saveHot() {
        try {
            JSONObject o = new JSONObject();
            for (int i = 0; i < hot.size(); i++) o.put(String.valueOf(hot.keyAt(i)), hot.valueAt(i));
            prefs.edit().putString("hotkeys", o.toString()).apply();
        } catch (Exception ignored) {}
    }
    /** Gives hotkey i to key `code`. The key stops pressing its PlayStation button (one key, one job). */
    void bindHot(int i, int code) {
        android.util.SparseIntArray h = hot();
        for (int j = h.size() - 1; j >= 0; j--) if (h.valueAt(j) == i) h.removeAt(j);
        h.put(code, i);
        saveHot();
        int bi = binds().indexOfKey(code);
        if (bi >= 0) { binds.removeAt(bi); saveBinds(); }
    }
    void clearHot(int i) {
        android.util.SparseIntArray h = hot();
        for (int j = h.size() - 1; j >= 0; j--) if (h.valueAt(j) == i) h.removeAt(j);
        saveHot();
    }
    JSONArray hotList() throws Exception {
        JSONArray out = new JSONArray();
        for (int i = 0; i < HOT_NAMES.length; i++) {
            String key = "";
            for (int k = 0; k < hot().size(); k++) if (hot.valueAt(k) == i) key = keyLabel(hot.keyAt(k));
            JSONObject b = new JSONObject();
            b.put("i", i); b.put("name", HOT_NAMES[i]); b.put("key", key);
            out.put(b);
        }
        return out;
    }
    private void doHotkey(int i) {
        if (!running) return;
        final File q = quickState();
        if (i == 0) emu.post(new Runnable() { public void run() { toast(saveSlot(q) ? "Quick saved" : "Quick save failed"); menuJs("refresh()"); } });
        else if (i == 1) {
            if (!q.isFile()) { toast("No quick save yet"); return; }
            emu.post(new Runnable() { public void run() {
                boolean ok = Native.loadState(q.getAbsolutePath());
                if (ok) { sessionFromSave = true; raAfterLoad(true); }
                toast(ok ? "Quick loaded" : "Quick load failed");
            }});
        } else if (i == 2) toggleFast();
        else if (i == 3 && railMode != 0) ui.post(new Runnable() { public void run() { if (link != null) link.evaluateJavascript("window.railToggle&&railToggle()", null); } });
    }
    // ---------------------------------------------------------------- L3 combos (0.5, Dual Playbook 05 "Combos"; Combos.java, from Mega Man Legends Dual 0.19)
    static final int COMBO_WAIT = 200;                       // bindWait 200: the COMBO KEY; 201+i: combo i's key
    private Combos combos;
    /** a word for the Combos rows after a bind ("Not changed: that is the combo key"), "" when none */
    volatile String bindMsg = "";
    private final boolean[] trigDown = new boolean[2];        // L2, R2 past half way, as the axes last said
    private final boolean[] trigEaten = new boolean[2];       // ... and that press made a combo, so the game doesn't get it

    Combos combos() {
        if (combos == null) combos = Combos.load(prefs.getString("comboBinds", ""));
        return combos;
    }
    private void saveCombos() { prefs.edit().putString("comboBinds", combos().save()).apply(); }
    /** i -1: the COMBO KEY; else combo i's second key. */
    void bindCombo(int i, int code) {
        if (i < 0) { combos().setComboKey(code); bindMsg = ""; }
        else bindMsg = combos().setKey(i, code) ? "" : "Not changed: that is the combo key";
        saveCombos();
    }
    /** A trigger read as an axis goes through the same path as its key (pads that send L2 only as an axis): answers whether
     *  the game should see it pressed. */
    private boolean trigCombo(int code, boolean down, int k, long now) {
        if (down != trigDown[k]) {
            trigDown[k] = down;
            if (!down && rwCombo && (code == combos().keys[Combos.REWIND] || code == combos().comboKey)) { rwCombo = false; holdRewind(); }
            int cr = combos().key(code, down, false, now, running && !menuVisible);
            if (down) { trigEaten[k] = cr != Combos.PASS; if (cr >= 0) doCombo(cr); }
            else trigEaten[k] = false;
        }
        return down && !trigEaten[k];
    }
    private void doCombo(int i) {
        if (!running) return;
        if (i == Combos.SAVE1) {
            final File f = statePath(1);
            emu.post(new Runnable() { public void run() { osd(saveSlot(f) ? "SAVED TO SLOT 1" : "SAVE FAILED"); menuJs("refresh()"); } });
        } else if (i == Combos.LOAD1) {
            final File f = statePath(1);
            if (!f.isFile()) { osd("SLOT 1 IS EMPTY"); return; }
            emu.post(new Runnable() { public void run() {
                boolean ok = Native.loadState(f.getAbsolutePath());
                if (ok) { sessionFromSave = true; raAfterLoad(true); }
                osd(ok ? "LOADED SLOT 1" : "LOAD FAILED");
            }});
        } else if (i == Combos.FAST) toggleFast();
        else if (i == Combos.REWIND) { rwCombo = true; rewindStart(); }
        else if (i >= Combos.SPELL0 && i < Combos.SPELL0 + Combos.SPELLS) castSpell(i - Combos.SPELL0);
    }

    // ---------------------------------------------------------------- one-button spells (0.9)
    // A spell's motion played into the game by the core (Native.castSpell), from its combo (SPELL BUTTONS, L3 & a key) or a
    // tap on the map screen's SPELLS page. The game checks it as ever: MP, form, on the ground. A refusal says why on the OSD.
    void castSpell(final int id) {
        if (!running || emu.paused || menuVisible) return;
        final int before = Native.spellState() >> 8 & 0xFFFF;
        Native.castSpell(id);
        ui.postDelayed(new Runnable() {
            int tries;
            public void run() {
                int s = Native.spellState();
                if ((s >> 8 & 0xFFFF) == before) { if (++tries < 10) ui.postDelayed(this, 30); return; }
                int a = (byte) (s & 0xFF);
                String n = Combos.NAMES[Combos.SPELL0 + id].toUpperCase(java.util.Locale.ROOT);
                if (a == 1) osd(n);
                else if (a == -3) osd(id == 6 ? n + ": AS A BAT" : id == 4 ? n + ": AS A WOLF" : n + ": ON THE GROUND, IN YOUR OWN FORM");
                else if (a == -4) osd(n + ": NOT ENOUGH MP");
                else if (a == -2) osd(n + ": NOT NOW");
            }
        }, 40);
    }

    /** For Settings > CONTROLS > Combos: {i, name, key}; i -1 is the COMBO KEY. */
    JSONArray comboList() throws Exception {
        Combos c = combos();
        JSONArray out = new JSONArray();
        String ck = keyLabel(c.comboKey);
        JSONObject k0 = new JSONObject(); k0.put("i", -1); k0.put("name", "Combo key"); k0.put("key", ck); out.put(k0);
        for (int i = 0; i < Combos.NAMES.length; i++) {
            JSONObject b = new JSONObject();
            if (i >= Combos.SPELL0) b.put("spell", i - Combos.SPELL0);   // 0.9: on SPELL BUTTONS, not with the combos
            b.put("i", i); b.put("name", Combos.NAMES[i]); b.put("key", c.keys[i] < 0 ? "" : ck + " & " + keyLabel(c.keys[i]));
            out.put(b);
        }
        return out;
    }

    /** FAST FORWARD on or off (its hotkey, its combo), with the OSD saying which. */
    void toggleFast() { emu.fastForward = !emu.fastForward; osd(emu.fastForward ? "FAST FORWARD" : "NORMAL SPEED"); menuJs("refresh()"); }

    // ---------------------------------------------------------------- REWIND (0.5)
    // Portrait of Ruin Dual 0.24's: held by its hotkey (CONTROLLER BUTTONS, none at first) or its combo (L3 & X). The core
    // (app/jni/psxlink.c) keeps a state every 2 frames in 64 MB (about 100 s in play) and, while held, goes a state back each
    // frame with no buttons to the game; the sound is off meanwhile. Only in play, with the menu shut and the setting on.
    static final int REWIND_EVERY = 2, REWIND_MB = 64;
    private boolean rwKey, rwCombo;                           // held by the hotkey / by the combo
    private boolean rwHeld, rwEnd;                             // told the core; NO FURTHER BACK shown
    private final int[] rwInfo = new int[10];
    boolean rewindOn() { return prefs.getBoolean("rewind", true); }
    void applyRewind() { Native.rewind(running && rewindOn(), REWIND_EVERY, REWIND_MB); holdRewind(); }
    void rewindStart() {
        if (!rewindOn()) { osd("REWIND IS OFF"); return; }
        rwEnd = false;
        osd("REWIND");
        holdRewind();
    }
    /** Tells the core whether REWIND is held now; while it is, the OSD keeps saying REWIND or NO FURTHER BACK. */
    void holdRewind() {
        boolean held = (rwKey || rwCombo) && running && !menuVisible && rewindOn();
        emu.rewinding = held;
        if (held == rwHeld) return;
        rwHeld = held;
        Native.rewindHold(held);
        if (held) ui.postDelayed(rwWatch, 100);
        else if (osd != null && ("REWIND".contentEquals(osd.getText()) || "NO FURTHER BACK".contentEquals(osd.getText()))) osdHide.run();
    }
    private final Runnable rwWatch = new Runnable() { public void run() {
        if (!rwHeld) return;
        Native.rewindInfo(rwInfo);
        boolean end = rwInfo[8] <= 0;
        if (end != rwEnd) rwEnd = end;
        osd(end ? "NO FURTHER BACK" : "REWIND");
        ui.postDelayed(this, 100);
    }};

    // ---------------------------------------------------------------- the OSD: one line over the game, for a moment
    private final Runnable osdHide = new Runnable() { public void run() { if (osd != null) osd.setVisibility(View.GONE); } };
    void osd(final String s) {
        ui.post(new Runnable() { public void run() {
            if (osd == null) return;
            osd.setText(s);
            osd.setVisibility(View.VISIBLE);
            ui.removeCallbacks(osdHide);
            ui.postDelayed(osdHide, 1500);
        }});
    }

    static String keyLabel(int code) {
        String n = KeyEvent.keyCodeToString(code);
        return n.replace("KEYCODE_BUTTON_THUMBL", "L3").replace("KEYCODE_BUTTON_THUMBR", "R3").replace("KEYCODE_BUTTON_", "").replace("KEYCODE_DPAD_", "DPAD ").replace("KEYCODE_", "").replace('_', ' ');
    }
    JSONArray bindList() throws Exception {
        android.util.SparseIntArray m = binds();
        JSONArray out = new JSONArray();
        for (int i = 0; i < BIND_BITS.length; i++) {
            StringBuilder keys = new StringBuilder();
            for (int k = 0; k < m.size(); k++) if (m.valueAt(k) == BIND_BITS[i]) { if (keys.length() > 0) keys.append(" + "); keys.append(keyLabel(m.keyAt(k))); }
            JSONObject b = new JSONObject();
            b.put("bit", BIND_BITS[i]); b.put("name", BIND_NAMES[i]); b.put("key", keys.toString());
            out.put(b);
        }
        return out;
    }

    /** The default binding: Android's gamepad keycodes to PlayStation buttons (A = Cross, B = Circle, ...). */
    private static int keyBit(int code) {
        switch (code) {
            case KeyEvent.KEYCODE_BUTTON_A: return Native.CROSS;
            case KeyEvent.KEYCODE_BUTTON_B: return Native.CIRCLE;
            case KeyEvent.KEYCODE_BUTTON_X: return Native.SQUARE;
            case KeyEvent.KEYCODE_BUTTON_Y: return Native.TRIANGLE;
            case KeyEvent.KEYCODE_BUTTON_L1: return Native.L;
            case KeyEvent.KEYCODE_BUTTON_R1: return Native.R;
            case KeyEvent.KEYCODE_BUTTON_L2: return Native.L2;
            case KeyEvent.KEYCODE_BUTTON_R2: return Native.R2;
            case KeyEvent.KEYCODE_BUTTON_THUMBL: return Native.L3;
            case KeyEvent.KEYCODE_BUTTON_THUMBR: return Native.R3;
            case KeyEvent.KEYCODE_BUTTON_START: return Native.START;
            case KeyEvent.KEYCODE_BUTTON_SELECT: return Native.SELECT;
            case KeyEvent.KEYCODE_DPAD_UP: return Native.UP;
            case KeyEvent.KEYCODE_DPAD_DOWN: return Native.DOWN;
            case KeyEvent.KEYCODE_DPAD_LEFT: return Native.LEFT;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return Native.RIGHT;
        }
        return -1;
    }

    // ---------------------------------------------------------------- controller and keyboard events
    /**
     * Every key, in this order: a key Settings is waiting for (rebinding, hotkeys); with the menu open, the Konami code
     * check; BACK / the controller's home button (menu back, or open the pause menu); while the menu is up, the d-pad and
     * A/B/START move around it; in the game, a hotkey, else the bound PlayStation button. SELECT + START together open
     * the pause menu.
     */
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        int code = e.getKeyCode();
        if (bindWait >= 0 && menuVisible && e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) {
            // Settings > Controller buttons / Hotkeys > SET: the next key pressed becomes the binding (BACK cancels)
            if (code != KeyEvent.KEYCODE_BACK && code != KeyEvent.KEYCODE_BUTTON_MODE) {
                if (bindWait >= COMBO_WAIT) bindCombo(bindWait - COMBO_WAIT - 1, code);
                else if (bindWait >= HOT_WAIT) bindHot(bindWait - HOT_WAIT, code); else bindKey(bindWait, code);
            }
            bindWait = -1;
            swallowUp = code;
            menuJs("refresh()");
            return true;
        }
        if (code == swallowUp) { if (e.getAction() == KeyEvent.ACTION_UP) swallowUp = -1; return true; }
        if (e.getAction() == KeyEvent.ACTION_UP && rwCombo && (code == combos().keys[Combos.REWIND] || code == combos().comboKey)) {
            rwCombo = false; holdRewind();               // REWIND's combo ends with either of its keys
        }
        if (e.getAction() == KeyEvent.ACTION_DOWN || e.getAction() == KeyEvent.ACTION_UP) {     // L3 combos (0.5): in play only
            int cr = combos().key(code, e.getAction() == KeyEvent.ACTION_DOWN, e.getRepeatCount() > 0, e.getEventTime(), running && !menuVisible);
            if (cr == Combos.EAT) return true;
            if (cr >= 0) { doCombo(cr); return true; }
        }
        if (menuVisible && e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) {
            int kc = konami.feed(code);                      // ↑↑↓↓←→←→ B A with the menu open: the dev code
            if (kc == Konami.HOLD) return true;
            if (kc == Konami.DONE) { devCode(); return true; }
            if (kc == Konami.RELEASE) menuJs("navKey('back')");
        }
        if (code == KeyEvent.KEYCODE_BACK || code == KeyEvent.KEYCODE_BUTTON_MODE) {
            if (e.getAction() == KeyEvent.ACTION_UP) { if (menuVisible) menuJs("back()"); else onMenu(); }
            return true;
        }
        if (menuVisible) {
            String k = null;
            switch (code) {
                case KeyEvent.KEYCODE_DPAD_UP: k = "up"; break;
                case KeyEvent.KEYCODE_DPAD_DOWN: k = "down"; break;
                case KeyEvent.KEYCODE_DPAD_LEFT: k = "left"; break;
                case KeyEvent.KEYCODE_DPAD_RIGHT: k = "right"; break;
                case KeyEvent.KEYCODE_BUTTON_A: case KeyEvent.KEYCODE_DPAD_CENTER: case KeyEvent.KEYCODE_ENTER: k = "ok"; break;
                case KeyEvent.KEYCODE_BUTTON_B: k = "back"; break;
                case KeyEvent.KEYCODE_BUTTON_START: k = "start"; break;
            }
            if (k == null) return super.dispatchKeyEvent(e);
            if (e.getAction() == KeyEvent.ACTION_DOWN) menuJs("navKey('" + k + "'" + (e.getRepeatCount() > 0 ? ",true)" : ")"));   // true: held down (the tour takes one step a press)
            return true;
        }
        int hk = hot().get(code, -1);
        if (hk == 4) {                                  // REWIND (0.5): held, not once a press
            if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) { rwKey = true; if (running) rewindStart(); }
            else if (e.getAction() == KeyEvent.ACTION_UP) { rwKey = false; holdRewind(); }
            return true;
        }
        if (hk >= 0) { if (e.getAction() == KeyEvent.ACTION_DOWN && e.getRepeatCount() == 0) doHotkey(hk); return true; }
        int bit = binds().get(code, -1);
        if (bit < 0) return super.dispatchKeyEvent(e);
        if (e.getAction() == KeyEvent.ACTION_DOWN) keyMask |= 1 << bit;
        else if (e.getAction() == KeyEvent.ACTION_UP) keyMask &= ~(1 << bit);
        int both = (1 << Native.SELECT) | (1 << Native.START);
        if ((keyMask & both) == both) { keyMask = 0; pushInput(); onMenu(); return true; }
        pushInput();
        return true;
    }

    /** Controller sticks, the d-pad hat and analog triggers (L2/R2 past half way), while playing. */
    @Override public boolean dispatchGenericMotionEvent(MotionEvent e) {
        if (!menuVisible && (e.getSource() & InputDevice.SOURCE_JOYSTICK) == InputDevice.SOURCE_JOYSTICK
                && e.getAction() == MotionEvent.ACTION_MOVE) {
            padLx = axis(e, MotionEvent.AXIS_X); padLy = axis(e, MotionEvent.AXIS_Y);
            InputDevice dev = e.getDevice();
            // right stick: Z/RZ on most pads; some report it on RX/RY instead (only used when the pad has no Z axis,
            // because pads like the DualShock 4 put their analog triggers on RX/RY)
            boolean zr = dev == null || dev.getMotionRange(MotionEvent.AXIS_Z, e.getSource()) != null;
            padRx = axis(e, zr ? MotionEvent.AXIS_Z : MotionEvent.AXIS_RX); padRy = axis(e, zr ? MotionEvent.AXIS_RZ : MotionEvent.AXIS_RY);
            float hx = e.getAxisValue(MotionEvent.AXIS_HAT_X), hy = e.getAxisValue(MotionEvent.AXIS_HAT_Y);
            hatMask = (hx < -0.5f ? 1 << Native.LEFT : 0) | (hx > 0.5f ? 1 << Native.RIGHT : 0)
                    | (hy < -0.5f ? 1 << Native.UP : 0) | (hy > 0.5f ? 1 << Native.DOWN : 0);
            float lt = Math.max(e.getAxisValue(MotionEvent.AXIS_LTRIGGER), e.getAxisValue(MotionEvent.AXIS_BRAKE));
            float rt = Math.max(e.getAxisValue(MotionEvent.AXIS_RTRIGGER), e.getAxisValue(MotionEvent.AXIS_GAS));
            boolean l2 = trigCombo(KeyEvent.KEYCODE_BUTTON_L2, lt > 0.5f, 0, e.getEventTime());   // L3 & L2 from a trigger axis too (0.5)
            boolean r2 = trigCombo(KeyEvent.KEYCODE_BUTTON_R2, rt > 0.5f, 1, e.getEventTime());
            trigMask = (l2 ? 1 << Native.L2 : 0) | (r2 ? 1 << Native.R2 : 0);
            pushInput();
            return true;
        }
        return super.dispatchGenericMotionEvent(e);
    }

    private static int axis(MotionEvent e, int a) {
        float v = e.getAxisValue(a);
        if (Math.abs(v) < 0.12f) v = 0;
        return Math.max(-32767, Math.min(32767, Math.round(v * 32767)));
    }

    // ---------------------------------------------------------------- helpers
    /** A short message, from any thread. A whole sentence stays for Android's long time (0.35): the short one is over after two seconds. */
    void toast(final String s) {
        final int time = s != null && s.length() > 40 ? Toast.LENGTH_LONG : Toast.LENGTH_SHORT;
        ui.post(new Runnable() { public void run() { Toast.makeText(MainActivity.this, s, time).show(); } });
    }

    /** Calls a function on the menu page, e.g. menuJs("refresh()"), only if the page has it (it may still be loading). */
    void menuJs(final String js) {
        ui.post(new Runnable() { public void run() {
            if (menu != null) menu.evaluateJavascript("window." + js.replaceAll("\\(.*", "") + "&&" + js, null);
        }});
    }

    // ---------------------------------------------------------------- memory card
    // One card, saves/SotN.srm, for this game. Settings > Card shows it and can format, import and export.
    File cardFile() { return new File(saveDir, "SotN.srm"); }

    /** Accepts raw cards (.srm/.mcr/.mcd, 128 KB) and the two common headered ones (.gme / DexDrive, VGS). */
    static byte[] normalizeCard(byte[] raw) {
        if (raw == null) return null;
        int n = 131072, off = raw.length == n ? 0 : raw.length == n + 64 ? 64 : raw.length == n + 3904 ? 3904 : -1;
        if (off < 0) return null;
        byte[] b = Arrays.copyOfRange(raw, off, off + n);
        return b[0] == 'M' && b[1] == 'C' ? b : null;
    }

    /** A freshly formatted card (the same layout psxlink.c's format_card writes). */
    static byte[] blankCard() {
        byte[] d = new byte[131072];
        int off = 0;
        d[off++] = 'M'; d[off++] = 'C'; off += 0x7d; d[off++] = 0x0e;
        for (int i = 0; i < 15; i++) { d[off++] = (byte) 0xa0; off += 7; d[off++] = (byte) 0xff; d[off++] = (byte) 0xff; off += 0x75; d[off++] = (byte) 0xa0; }
        for (int i = 0; i < 20; i++) { for (int k = 0; k < 4; k++) d[off++] = (byte) 0xff; off += 4; d[off++] = (byte) 0xff; d[off++] = (byte) 0xff; off += 0x76; }
        return d;
    }

    /** A small file's bytes (up to 1 MB), or null. */
    private static byte[] readAll(File f) {
        if (!f.isFile() || f.length() > (1 << 20)) return null;
        byte[] b = new byte[(int) f.length()];
        try (FileInputStream in = new FileInputStream(f)) { int n = 0, r; while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r; return n == b.length && in.read() == -1 ? b : null; }
        catch (Exception e) { return null; }
    }

    /** The card as the game sees it right now (live while playing, otherwise the file). */
    byte[] currentCard() {
        byte[] live = running ? Native.readMemcard() : null;
        if (live != null) return live;
        return readAll(cardFile());
    }

    /** Menu actions submit one transaction between frames. No UI wait or timeout. */
    private static volatile boolean changingCard;
    private void installCard(final byte[] card, final String action) {
        if (isDestroyed()) return;
        if (changingCard) { toast("A memory card operation is already in progress."); return; }
        changingCard = true;
        final boolean live = running;
        Runnable transaction = new Runnable() { public void run() {
            String message = "Could not " + action + " the memory card. Check storage and backup access.";
            try {
                File f = cardFile(), dir = new File(saveDir, "backup");
                byte[] old = live ? Native.readMemcard() : f.exists() ? readAll(f) : null;
                if (old == null && (live || f.exists())) throw new java.io.IOException("Cannot read old card");
                if (old != null) SaveFiles.backup(dir, old);
                if (live) {
                    if (!Native.writeMemcard(card)) throw new java.io.IOException("Cannot save card");
                } else SaveFiles.replace(f, card);
                message = "Memory card " + ("format".equals(action) ? "formatted." : "imported.")
                        + (old == null ? "" : " Backup in saves/backup.");
            } catch (Exception e) { android.util.Log.e("SotN", "Card change failed", e); }
            final String result = message;
            changingCard = false;
            ui.post(new Runnable() { public void run() {
                if (!isDestroyed()) { toast(result); menuJs("refresh()"); }
            }});
        }};
        if (live) emu.betweenFrames(transaction);
        else saveIo.execute(transaction);
    }

    /** IMPORT CARD: a picked file's bytes (null when it couldn't be read) go in as the memory card. installCard says what came of it. UI thread. */
    private void importCard(byte[] raw) {
        byte[] c = normalizeCard(raw);
        if (c == null) { toast(raw == null ? "That file couldn't be read." : "That file isn't a PS1 memory card (128 KB .srm / .mcr / .mcd / .gme)"); return; }
        installCard(c, "import");
    }

    private static final int BIOS_SIZE = 512 << 10;
    /** A BIOS file goes into the app's own system folder under its own name; false when it isn't one by the core's own test (libretro.c, try_use_bios). */
    private boolean importBios(String name, byte[] b) {
        if (b == null || b.length != BIOS_SIZE) return false;
        if (!(b[1] == 0 && b[2] == 8 && b[3] == 0x3c && b[4] == 0x3f) && !new String(b, 0x12c, 13, java.nio.charset.StandardCharsets.ISO_8859_1).equals("PS compatible")) return false;
        try (OutputStream o = new FileOutputStream(new File(sysDir, FilePick.safe(name)))) { o.write(b); }
        catch (Exception e) { CrashReport.step("the BIOS wasn't added", e); return false; }
        CrashReport.step("BIOS added");
        return true;
    }

    /** For Settings > Card: whether the card exists and is formatted, blocks used, and the saves' names. */
    JSONObject cardInfo() throws Exception {
        JSONObject o = new JSONObject();
        byte[] b = currentCard();
        o.put("exists", b != null);
        boolean fmt = b != null && b.length == 131072 && b[0] == 'M' && b[1] == 'C';
        o.put("formatted", fmt);
        JSONArray saves = new JSONArray();
        int used = 0;
        if (fmt) for (int i = 1; i <= 15; i++) {
            int base = i * 128, st = b[base] & 0xff;
            if (st >= 0x51 && st <= 0x53) used++;
            if (st == 0x51) {
                StringBuilder nm = new StringBuilder();
                for (int k = 0x0a; k < 0x1e && b[base + k] != 0; k++) nm.append((char) (b[base + k] & 0x7f));
                saves.put(nm.toString());
            }
        }
        o.put("blocksUsed", used);
        o.put("saves", saves);
        o.put("file", cardFile().getAbsolutePath());
        return o;
    }

    // ---------------------------------------------------------------- save-state files
    /** states/SotN.slotN.state for slots 1-4 (SlotFiles); slot 0 is the hotkeys' hidden quick state. Each has a .jpg picture beside it. */
    private File statePath(int slot) { return slot == 0 ? quickState() : SlotFiles.state(stateDir, slot); }
    File quickState() { return new File(stateDir, "SotN.quick.state"); }

    // ---------------------------------------------------------------- a disc file being picked (0.35, Koudelka Dual 0.14's)
    // The menu page reads the file's own ID (menu/rahash.js, RH.id) before it's put in the disc's place, so another game never replaces the disc that's
    // there. One file is kept open: a .chd takes hundreds of small reads.
    private RandomAccessFile pickOpen;
    private String pickFor;
    private static boolean discName(String n) { n = n.toLowerCase(Locale.US); for (String x : DISC_EXT) if (n.endsWith(x)) return true; return false; }
    private synchronized RandomAccessFile pickFile(String path) throws Exception {
        if (path == null || !discName(path)) throw new Exception("not a disc file");
        if (CardWatch.going(files.where, new File(path))) throw new Exception("the SD card is out");
        if (pickOpen == null || !path.equals(pickFor)) {
            closePick();
            File f = DiscFile.data(new File(path));
            if (CardWatch.going(files.where, f)) throw new Exception("the SD card is out");
            pickOpen = new RandomAccessFile(f, "r");
            pickFor = path;
        }
        return pickOpen;
    }
    synchronized double pickSize(String path) { try { return pickFile(path).length(); } catch (Exception e) { return 0; } }
    /** Base64, or "ERR:why". */
    synchronized String pickRead(String path, double off, int len) {
        if (len <= 0 || len > (16 << 20)) return "ERR:bad length";
        try {
            RandomAccessFile f = pickFile(path);
            byte[] b = new byte[len];
            f.seek((long) off);
            int n = 0, r;
            while (n < len && (r = f.read(b, n, len - n)) > 0) n += r;
            return Base64.encodeToString(b, 0, n, Base64.NO_WRAP);
        } catch (Exception e) { closePick(); return "ERR:" + (e.getClass() == Exception.class ? "" : e.getClass().getSimpleName() + ": ") + e.getMessage(); }   // a plain one: this app's own words
    }
    synchronized void closePick() {
        try { if (pickOpen != null) pickOpen.close(); } catch (Exception ignored) {}
        pickOpen = null;
        pickFor = null;
    }

    // ---------------------------------------------------------------- RetroAchievements (0.49, softcore only)
    // Fire Emblem Dual 0.43's way (Dual Playbook 13): Ra.java drives jni/ra.c (the login, the set at each game, the network,
    // the messages); this gives it the native calls, the preferences, the cards, the login box and the disc's hash. The frames
    // are runFrame's own (psxlink.c), and progress goes beside each state there ("<state>.ra"); the safety save's in safetySave.
    Ra ra;

    // The set is asked for by the disc's hash (rcheevos' PlayStation hash: the boot file's name and its contents). The menu page
    // works it out from the disc file (menu/rahash.js; it reads a .chd too, which nothing in Java does) and hands it back with the
    // file's key. Kept per disc slot in prefs ("raHash0", "raHash1": the key, a new line, the hash), so each file is read once.
    /** The file a disc slot's sectors are in (a .cue or .m3u followed), or null. */
    File raData(int slot) {
        if (slot != 0 && slot != 1 || !discOk(slot)) return null;
        File f = DiscFile.data(new File(discPath(slot)));
        return CardWatch.going(files.where, f) ? null : f;
    }
    /** The disc file's key: its path, size and time, so another file (or the same one changed) is read again. */
    String raKey(int slot) { File f = raData(slot); return f == null ? "" : f.getAbsolutePath() + "|" + f.length() + "|" + f.lastModified(); }
    /** The slot's disc hash, "" if it hasn't been read (or the file has changed since). */
    String raHash(int slot) {
        String k = raKey(slot), v = prefs.getString("raHash" + slot, "");
        int nl = v.indexOf('\n');
        return !k.isEmpty() && nl > 0 && v.substring(0, nl).equals(k) ? v.substring(nl + 1) : "";
    }
    /** The page's hash for a slot's file (UI thread): kept, and given to the set in play if that disc is in. */
    void raHashSet(int slot, String key, String hash) {
        raClose(slot);
        if (slot < 0 || slot > 1 || key == null || hash == null || !hash.matches("[0-9a-f]{32}") || !key.equals(raKey(slot))) return;
        prefs.edit().putString("raHash" + slot, key + "\n" + hash).apply();
        if (running && slot == currentDisc()) ra.disc(hash);
        menuJs("refresh()");
    }
    /** After a state loads (state) or a disc goes in while playing (emulator thread): the disc in the drive may be the other
     *  one, and after a state the game is no longer a fresh one (Ra.stateLoaded). */
    void raAfterLoad(final boolean state) { ui.post(new Runnable() { public void run() {
        if (!running) return;
        if (state) ra.stateLoaded();
        ra.disc(raHash(currentDisc()));
    } }); }

    private final RandomAccessFile[] raOpen = new RandomAccessFile[2];
    private final String[] raOpenFor = new String[2];
    /** The page's reads of a disc file for its hash: base64, or "ERR:why". The file stays open until the hash is in. */
    synchronized String raRead(int slot, double off, int len) {
        if (slot < 0 || slot > 1) return "ERR:no such disc";
        if (len <= 0 || len > (16 << 20)) return "ERR:bad length";
        try {
            File f = raData(slot);
            if (f == null) return "ERR:no disc chosen";
            if (raOpen[slot] == null || !f.getAbsolutePath().equals(raOpenFor[slot])) {
                raClose(slot);
                raOpen[slot] = new RandomAccessFile(f, "r");
                raOpenFor[slot] = f.getAbsolutePath();
            }
            byte[] b = new byte[len];
            raOpen[slot].seek((long) off);
            int n = 0, r;
            while (n < len && (r = raOpen[slot].read(b, n, len - n)) > 0) n += r;
            return Base64.encodeToString(b, 0, n, Base64.NO_WRAP);
        } catch (Exception e) {
            raClose(slot);
            return "ERR:" + e.getClass().getSimpleName() + ": " + e.getMessage();
        }
    }
    private synchronized void raClose(int slot) {
        if (slot < 0 || slot > 1) return;
        try { if (raOpen[slot] != null) raOpen[slot].close(); } catch (Exception ignored) {}
        raOpen[slot] = null;
        raOpenFor[slot] = null;
    }

    final Ra.Core raCore = new Ra.Core() {
        public boolean init() { return Native.raInit(); }
        public void login(byte[] u, byte[] s, boolean token) { Native.raLogin(u, s, token); }
        public void logout() { Native.raLogout(); }
        public void load(String hash) { Native.raLoad(hash); }
        public void media(String hash) { Native.raMedia(hash); }
        public void unload() { Native.raUnload(); }
        public void reset() { Native.raReset(); }
        public void idle() { Native.raIdle(); }
        public String[] next(int ms) { return Native.raNext(ms); }
        public void reply(int id, int status, byte[] body) { Native.raReply(id, status, body); }
        public byte[] poll() { return Native.raPoll(); }
        public byte[] user() { return Native.raUser(); }
        public byte[] game() { return Native.raGame(); }
        public byte[] list() { return Native.raList(); }
        public String agentClause() { return Native.raUserAgent(); }
    };

    final Ra.Store raStore = new Ra.Store() {
        public boolean flag(String k) { return prefs.getBoolean(k, false); }
        public void flag(String k, boolean v) { prefs.edit().putBoolean(k, v).apply(); }
        public String str(String k) { return prefs.getString(k, null); }
        public void str(String k, String v) {
            if (v == null) prefs.edit().remove(k).apply(); else prefs.edit().putString(k, v).apply();
        }
    };

    final Ra.Ui raUi = new Ra.Ui() {
        /** Cards over the game: only while a game runs (the menu says the rest in its own lines). */
        public void card(String head, String title, String desc, String image) { if (running) cards.show(head, title, desc, image); }
        /** A line on the menu page; a toast while the menu isn't up. */
        public void say(String m) {
            String p = Ra.plain(m);
            if (menuVisible) menuJs("window.raSay&&raSay(" + JSONObject.quote(p) + ")"); else toast(p);
        }
        public void refresh() { if (menuVisible) menuJs("window.raRefresh&&raRefresh()"); }
    };

    /** Five times a second, the events as messages; once a second rc_client's pings and retries while no frames run
     *  (the menu, paused, the launcher, the app behind another). */
    private int raTicks;
    private final Runnable raTick = new Runnable() { public void run() {
        ra.pump();
        if (++raTicks % 5 == 0 && !(running && !menuVisible && resumed)) ra.idle();
        ui.postDelayed(this, 200);
    } };

    private android.app.AlertDialog raDialog;

    /** SETTINGS > RETROACHIEVEMENTS > LOG IN: the player's RetroAchievements.org name and password, typed here (the
     *  password field never reaches the menu page). The password goes to Ra.login once and the field is cleared. */
    void showRaLogin() {
        if (raDialog != null) return;
        float dp = getResources().getDisplayMetrics().density;
        int padPx = (int) (20 * dp);
        android.widget.LinearLayout box = new android.widget.LinearLayout(this);
        box.setOrientation(android.widget.LinearLayout.VERTICAL);
        box.setPadding(padPx, padPx / 2, padPx, 0);
        android.widget.TextView note = new android.widget.TextView(this);
        note.setText("Your RetroAchievements.org account. The password is sent once, to retroachievements.org, and "
                + "not kept: the app keeps the login token it gets back. Softcore only.");
        note.setPadding(0, 0, 0, padPx / 2);
        final android.widget.EditText name = new android.widget.EditText(this);
        name.setHint("User name");
        name.setSingleLine(true);
        name.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        autofill(name, "username");
        name.setText(ra.savedName());
        final android.widget.EditText pass = new android.widget.EditText(this);
        pass.setHint("Password");
        pass.setSingleLine(true);
        pass.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        autofill(pass, "password");
        box.addView(note);
        box.addView(name);
        box.addView(pass);
        final android.app.AlertDialog d = new android.app.AlertDialog.Builder(this,
                android.R.style.Theme_DeviceDefault_Dialog_Alert)
                .setTitle("RetroAchievements")
                .setView(box)
                .setPositiveButton("Log in", null)
                .setNegativeButton("Cancel", null)
                .create();
        d.setOnShowListener(new android.content.DialogInterface.OnShowListener() {
            public void onShow(android.content.DialogInterface di) {
                d.getButton(android.app.AlertDialog.BUTTON_POSITIVE).setOnClickListener(new View.OnClickListener() {
                    public void onClick(View v) {
                        String n = name.getText().toString().trim();
                        android.text.Editable e = pass.getText();
                        if (n.isEmpty() || e.length() == 0) return;
                        char[] pw = new char[e.length()];
                        e.getChars(0, e.length(), pw, 0);
                        e.clear();
                        ra.login(n, pw);   // wipes pw
                        d.dismiss();
                    }
                });
                (name.length() == 0 ? name : pass).requestFocus();
            }
        });
        d.setOnDismissListener(new android.content.DialogInterface.OnDismissListener() {
            public void onDismiss(android.content.DialogInterface di) {
                pass.getText().clear();
                raDialog = null;
                hideSystemUi();
                if (menuVisible) menu.requestFocus();
                menuJs("refresh()");
            }
        });
        d.getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_STATE_VISIBLE);
        raDialog = d;
        d.show();
    }

    /** View.setAutofillHints (Android 8 and up; View.AUTOFILL_HINT_USERNAME is "username"), by reflection: the app builds
     *  against Android 6's library. A password manager can then fill the login box. */
    private static void autofill(View v, String hint) {
        if (android.os.Build.VERSION.SDK_INT < 26) return;
        try { View.class.getMethod("setAutofillHints", String[].class).invoke(v, (Object) new String[] { hint }); }
        catch (Throwable ignored) {}
    }

    /** The menu's view of RetroAchievements (App.state()'s "ra"), its text in the game's letters (Ra.plain). Any thread. */
    JSONObject raJson() throws Exception {
        JSONObject r = new JSONObject();
        if (ra == null) return r;
        r.put("on", ra.on());
        String[] u = ra.userInfo();
        r.put("user", u != null ? Ra.plain(u[0]) : "");
        r.put("points", u != null ? u[1] : "");
        r.put("saved", Ra.plain(ra.savedName()));
        r.put("state", ra.user == Ra.USER_LOGGING_IN ? "busy" : ra.user == Ra.USER_FAILED ? "failed"
                : ra.user == Ra.USER_IN ? "in" : "none");
        r.put("err", Ra.plain(ra.userErr));
        String[] g = ra.gameInfo();
        if (g != null) { r.put("game", Ra.plain(g[0])); r.put("unlocked", g[1]); r.put("total", g[2]); }
        r.put("loading", ra.game == Ra.GAME_LOADING);
        r.put("noSet", ra.game == Ra.GAME_NO_SET);
        r.put("noSetWhy", ra.game == Ra.GAME_NO_SET ? Ra.plain(ra.noSetWhy) : "");
        r.put("gameErr", ra.game == Ra.GAME_FAILED ? Ra.plain(ra.gameErr) : "");
        r.put("reading", ra.playing && ra.playHash.isEmpty());   // the disc in play hasn't been read for its hash yet
        r.put("hashErr", Ra.plain(ra.hashErr));
        return r;
    }

    // ---------------------------------------------------------------- bridges
    // The two pages talk to the app through JavaScript interfaces: the menu through window.App (MenuBridge), Link through
    // window.XenoLink (LinkBridge, this app's own API) and window.Native (LinkNative, the API Link's own app gives it).
    /** window.App — launcher, settings and pause menu (assets/menu/index.html). */
    final class MenuBridge {
        // ---- what the menu shows: everything in one JSON object, re-read on every refresh()
        @JavascriptInterface public String state() {
            try {
                JSONObject o = new JSONObject();
                o.put("version", VERSION);
                o.put("storage", hasStorage());
                // SotN 0.32: Android no longer asks for it, so ALLOW FILE ACCESS opens its settings: what to allow there ("" while it asks)
                o.put("allowIn", !hasStorage() && access.over() ? FileAccess.row(android.os.Build.VERSION.SDK_INT) : "");
                o.put("folder", baseDir.getAbsolutePath());
                o.put("running", running);
                o.put("gameId", gameId);
                JSONArray discs = new JSONArray();
                for (int s = 0; s < 2; s++) {
                    JSONObject d = new JSONObject();
                    String p = discPath(s);
                    boolean ok = discOk(s);
                    d.put("path", p); d.put("name", p.isEmpty() ? "" : new File(p).getName()); d.put("ok", ok);
                    if (CardWatch.vol(files.where, new File(p)) != null) { d.put("card", true); if (!ok && cardOut(s)) d.put("out", true); }   // 0.35: on an SD card or a drive, and that isn't in
                    d.put("raKey", raKey(s)); d.put("raHash", !raHash(s).isEmpty());   // RetroAchievements: read for its hash yet?
                    discs.put(d);
                }
                o.put("discs", discs);
                o.put("bootDisc", 0);
                o.put("inserted", running ? 0 : -1);
                o.put("discCount", running ? 1 : 0);
                JSONArray bios = new JSONArray();
                File[] bs = sysDir.listFiles();
                if (bs != null) for (File f : bs) if (f.length() == 524288) bios.put(f.getName());
                o.put("bios", bios);
                o.put("spanned", spanned);
                o.put("secondScreen", secondDisplay() != null);
                o.put("linkOnPhone", linkOnPhone);
                o.put("panel", railMode != 0);   // 0.53: Link's panel is over the game, so the pause menu has LINK PANEL
                o.put("customLink", new File(baseDir, "link/index.html").isFile());
                o.put("fastForward", emu.fastForward);
                JSONObject opts = new JSONObject();
                String[] bools = { "showAtStart:true", "stickDpad:true", "smooth:true", "integer:false",
                        "hires:false", "wide:true", "wideFramed:true", "rewind:true", "hleBios:false", "link:true", "swapScreens:false", "muted:false", "resume:true", "maps3d:true",
                        "fxLight:false", "fxWater:false", "fxShadow:false", "fxAir:false", "mapDs:true" };
                for (String bb : bools) { String[] kv = bb.split(":"); opts.put(kv[0], prefs.getBoolean(kv[0], Boolean.parseBoolean(kv[1]))); }
                opts.put("touchMode", prefs.getInt("touchMode", AUTO));
                opts.put("stickMode", prefs.getInt("stickMode", AUTO));
                o.put("controller", hasController());
                opts.put("opacity", prefs.getInt("opacity", 55));
                opts.put("padType", prefs.getInt("padType", 0));
                opts.put("screen", prefs.getInt("screen", 0));
                opts.put("borders", borders());
                o.put("fxFailed", gameView.fx.failed != null);
                opts.put("layout", layoutChoice());
                opts.put("stickThreshold", prefs.getInt("stickThreshold", 40));
                o.put("opts", opts);
                o.put("mods", modList());
                o.put("binds", bindList());
                o.put("hotkeys", hotList());
                o.put("combos", comboList());               // Settings > CONTROLS > Combos (0.5)
                o.put("bindMsg", bindMsg);
                o.put("bindWait", bindWait);
                try { o.put("card", cardInfo()); } catch (Exception ignored) {}
                o.put("bezel", bezel.style());
                JSONArray bz = new JSONArray();
                File[] bf = new File(baseDir, "bezels").listFiles();
                if (bf != null) { Arrays.sort(bf); for (File f : bf) if (f.getName().toLowerCase(Locale.US).endsWith(".png")) bz.put(f.getName()); }
                o.put("bezels", bz);
                o.put("slots", slotList());
                JSONObject r = resumeInfo();
                if (r != null) o.put("resume", r);
                JSONObject rooms = new JSONObject();
                rooms.put("ready", roomFiles.ready());
                if (roomFiles.ready()) rooms.put("bytes", roomFiles.bytes());
                o.put("room3d", rooms);
                o.put("ra", raJson());
                o.put("crash", crashLine == null ? "" : crashLine);   // the launcher's line after a crash report was saved (0.15)
                Cut cu = cut;
                if (cu != null) { if (cutOver(cu)) cut = null; else o.put("cut", new JSONObject().put("kept", cu.kept)); }
                files.state(o);                                    // 0.35: picked, picking, copy
                DiscFinder.Search se = search;
                if (se != null && !se.told) o.put("find", new JSONObject().put("n", se.number).put("asked", se.asked));
                return o.toString();
            } catch (Exception e) { return "{}"; }
        }

        // ---- the 3D map's room files: this page copies them off Disc 1 while it's up, the first time there's a Disc 1
        @JavascriptInterface public boolean menuUp() { return menuVisible; }
        @JavascriptInterface public double disc1Size() { File f = discOk(0) ? disc1Data() : null; return f == null ? 0 : f.length(); }
        @JavascriptInterface public String disc1Read(double off, int len) { return readDisc1(off, len); }
        @JavascriptInterface public boolean room3dFits() { return getFilesDir().getUsableSpace() + roomFiles.bytes() >= ROOM3D_ROOM; }
        @JavascriptInterface public boolean room3dHas(int i) { return roomFiles.has(i); }
        @JavascriptInterface public String room3dPut(int i, String b64) {
            try { roomFiles.put(i, Base64.decode(b64, Base64.DEFAULT)); return "ok"; }
            catch (Exception e) { return "ERR:" + e.getMessage(); }
        }
        @JavascriptInterface public String room3dFinish() {
            try { roomFiles.finish(); return "ok"; }
            catch (Exception e) { return "ERR:" + e.getMessage(); }
        }
        @JavascriptInterface public void room3dClear() { roomFiles.clear(); }

        // ---- RetroAchievements (0.49, softcore only): on / off, the login box (the password never reaches this page), log
        // out, the ACHIEVEMENTS page's list (Ra.achievementsJson) or "null", the font for the cards, and the disc's hash:
        // this page reads each disc file (menu/rahash.js) and hands the hash back with the file's key (raKey)
        @JavascriptInterface public void raOn(final boolean on) { ui.post(new Runnable() { public void run() { ra.setOn(on); } }); }
        @JavascriptInterface public void raLogin() { ui.post(new Runnable() { public void run() { showRaLogin(); } }); }
        @JavascriptInterface public void raLogout() { ui.post(new Runnable() { public void run() { ra.logout(); } }); }
        @JavascriptInterface public String raList() { return ra.achievementsJson(); }
        @JavascriptInterface public void raFont(String dataUrl) { cards.setFont(dataUrl); }
        /** 0.37: a border's picture, which this page makes from the disc (sotnart.js, ART.border), for the core to draw; empty: it has none */
        @JavascriptInterface public void borderArt(int which, String b64) {
            try { Native.setBorderArt(which, b64 == null || b64.isEmpty() ? null : Base64.decode(b64, Base64.DEFAULT)); } catch (Exception ignored) {}
        }
        @JavascriptInterface public double raDiscSize(int slot) { File f = raData(slot); return f != null ? f.length() : 0; }
        @JavascriptInterface public String raDiscRead(int slot, double off, int len) { return raRead(slot, off, len); }
        @JavascriptInterface public void raHashDone(final int slot, final String key, final String hash) {
            ui.post(new Runnable() { public void run() { raHashSet(slot, key, hash); } });
        }
        @JavascriptInterface public void raHashFailed(final int slot, final String key, final String why) {
            ui.post(new Runnable() { public void run() {
                raClose(slot);
                if (running && slot == currentDisc() && key.equals(raKey(slot))) ra.hashFailed(why);
            }});
        }

        // ---- choosing files (0.35): "disc", "bios" or "card" in Android's own picker. A picked disc waits in state() ("picked") until pickedTaken; one with
        // no path the app can read is copied in once the page has asked (copyPicked: [{uri, name, size}]), and copyDrop throws away a copy that turns out wrong
        @JavascriptInterface public void pickFile(String kind) {
            final int code = "bios".equals(kind) ? FilePick.BIOS : "card".equals(kind) ? FilePick.CARD : FilePick.DISC;
            ui.post(new Runnable() { public void run() { choose(code, true); } });
        }
        @JavascriptInterface public void pickedTaken(int n) { files.taken(n); }
        @JavascriptInterface public void copyPicked(String list) { files.copy(0, list); }
        @JavascriptInterface public String copyState() { return files.copyState(); }
        @JavascriptInterface public void copyStop() { files.stopCopy(); }
        @JavascriptInterface public void copyDrop(String path) { files.drop(path); }
        @JavascriptInterface public double copyRoom() { return files.room(); }
        // ---- FIND MY DISC, and what the search under way has found since the last time: {over, dirs, cut, packed, groups: a folder's files each}; "off" when it was called off
        @JavascriptInterface public void findDiscs() { ui.post(new Runnable() { public void run() {
            if (hasStorage()) MainActivity.this.findDiscs(true);
            else { findNext = true; MainActivity.this.requestStorage(true); }
        } }); }
        @JavascriptInterface public String findTake(int n) {
            try {
                DiscFinder.Search s = search;
                JSONObject o = new JSONObject();
                if (s == null || s.stop || n != s.number) { if (s != null && s.stop) s.told = true; return o.put("over", true).put("off", true).toString(); }   // another number: a new search has begun, and has its own loop
                boolean over = s.over;                             // asked before what it found: nothing can come after it
                JSONArray gs = new JSONArray();
                for (List<File> l : s.take()) { JSONArray g = new JSONArray(); for (File f : l) g.put(files.json(f)); gs.put(g); }
                if (over) s.told = true;
                return o.put("over", over).put("cut", s.cut).put("dirs", s.dirs).put("packed", s.packed == null ? "" : s.packed).put("groups", gs).toString();
            } catch (Exception e) { CrashReport.step("the search's finds", e); return "{\"over\":true,\"off\":true}"; }
        }
        @JavascriptInterface public void findStop() { MainActivity.this.findStop(); }

        // ---- the menu's own file list, for a device without a picker: from the device's storage, or from a list of the storages where there's a card too (path ":")
        @JavascriptInterface public String listDir(String path) {
            try {
                List<File> all = FilePick.storages(MainActivity.this, files.where);
                File dir = path == null || path.isEmpty() || path.equals(":") ? null : new File(path);
                if (dir != null && !dir.isDirectory()) dir = null;
                boolean top = dir == null && all.size() > 1;
                if (dir == null) dir = Environment.getExternalStorageDirectory();
                JSONObject o = new JSONObject();
                JSONArray arr = new JSONArray();
                if (top) {
                    for (File f : all) arr.put(new JSONObject().put("name", files.where.onCard(f) ? "SD CARD " + f.getName() : "THIS DEVICE").put("path", f.getAbsolutePath()).put("dir", true).put("size", 0));
                    return o.put("path", "").put("parent", "").put("entries", arr).toString();
                }
                o.put("path", dir.getAbsolutePath());
                File parent = dir.getParentFile();
                o.put("parent", all.contains(dir) ? (all.size() > 1 ? ":" : "") : parent != null && parent.canRead() ? parent.getAbsolutePath() : "");
                File[] fs = dir.listFiles();
                if (fs != null) {
                    Arrays.sort(fs, new Comparator<File>() { public int compare(File a, File b) {
                        if (a.isDirectory() != b.isDirectory()) return a.isDirectory() ? -1 : 1;
                        return a.getName().compareToIgnoreCase(b.getName()); } });
                    for (File f : fs) {
                        if (f.getName().startsWith(".")) continue;
                        JSONObject e = new JSONObject();
                        e.put("name", f.getName()); e.put("path", f.getAbsolutePath());
                        e.put("dir", f.isDirectory()); e.put("size", f.isDirectory() ? 0 : f.length());
                        e.put("disc", discName(f.getName()));
                        e.put("bios", !f.isDirectory() && f.length() == BIOS_SIZE);
                        long L = f.length();
                        e.put("card", !f.isDirectory() && (L == 131072 || L == 131072 + 64 || L == 131072 + 3904));
                        arr.put(e);
                    }
                }
                o.put("entries", arr);
                return o.toString();
            } catch (Exception e) { return "{\"entries\":[]}"; }
        }

        /** A disc image picked in that list, as findTake hands one over: a .bin that a .cue beside it has, by that .cue (DiscFinder.lister). */
        @JavascriptInterface public String discAt(String path) { try { return files.json(DiscFinder.lister(new File(path))).toString(); } catch (Exception e) { return ""; } }

        /** LICENCES (0.29): a text in assets/licenses by its file name, "" if there's none of that name. */
        @JavascriptInterface public String licence(String name) {
            if (name == null || !name.matches("[\\w.-]+\\.txt")) return "";
            try (InputStream in = getAssets().open("licenses/" + name)) {
                java.io.ByteArrayOutputStream b = new java.io.ByteArrayOutputStream(); byte[] buf = new byte[8192]; int n;
                while ((n = in.read(buf)) > 0) b.write(buf, 0, n);
                return b.toString("UTF-8");
            } catch (Exception e) { return ""; }
        }

        @JavascriptInterface public void requestStorage() { ui.post(new Runnable() { public void run() { MainActivity.this.requestStorage(true); } }); }

        @JavascriptInterface public void setDisc(int slot, String path) {
            if (slot != 0) return;
            prefs.edit().putString("disc1", path == null ? "" : path).apply();
            CrashReport.step(path == null || path.isEmpty() ? "the disc cleared" : "the disc chosen");
        }
        // the page reads a file's own disc ID before it calls setDisc (0.35)
        @JavascriptInterface public double pickSize(String path) { return MainActivity.this.pickSize(path); }
        @JavascriptInterface public String pickRead(String path, double off, int len) { return MainActivity.this.pickRead(path, off, len); }
        @JavascriptInterface public void pickDone() { closePick(); }

        @JavascriptInterface public boolean importBios(String path) {
            File src = new File(path);
            return src.isFile() && src.length() == BIOS_SIZE && MainActivity.this.importBios(src.getName(), readAll(src));
        }

        @JavascriptInterface public void removeBios(String name) { new File(sysDir, new File(name).getName()).delete(); }

        // ---- playing: START / CONTINUE / RESUME, back to the launcher, reset, save states, disc swap
        @JavascriptInterface public void start() { ui.post(new Runnable() { public void run() { startGame(); } }); }
        @JavascriptInterface public void continueGame() { ui.post(new Runnable() { public void run() { MainActivity.this.continueGame(); } }); }
        @JavascriptInterface public void resume() { ui.post(new Runnable() { public void run() { if (running) showMenu(false); } }); }
        @JavascriptInterface public void toLauncher() { ui.post(new Runnable() { public void run() { saveOnLeave(); stopGame(); showMenu(true); menuJs("openLauncher()"); } }); }
        @JavascriptInterface public void reset() { emu.post(new Runnable() { public void run() { Native.reset(); } }); resume(); }
        /** The pause menu's LINK PANEL (0.53, the standard layout): back to the game with Link's panel slid out (or in), as the hotkey does. */
        @JavascriptInterface public void linkPanel() { ui.post(new Runnable() { public void run() {
            if (running) showMenu(false);
            if (railMode != 0 && link != null) link.evaluateJavascript("window.railToggle&&railToggle()", null);
        } }); }

        // SAVE STATES (0.48): the page asks only once it has its second tap (or for a save to an empty slot), and says what came of it
        // (stateDone). After a save the page stays with the new picture; after a load the menu closes and the game plays on.
        @JavascriptInterface public void saveState(final int slot) {
            if (slot < 1 || slot > SLOTS || !running) { menuJs("stateDone(" + slot + ",false,'save')"); return; }
            emu.post(new Runnable() { public void run() {
                menuJs("stateDone(" + slot + "," + saveToSlot(slot) + ",'save')");
            }});
        }

        @JavascriptInterface public void loadState(final int slot) {
            final File f = statePath(slot);
            if (slot < 1 || slot > SLOTS || !f.isFile() || !running) { menuJs("stateDone(" + slot + ",false,'load')"); return; }
            emu.post(new Runnable() { public void run() {
                final boolean ok = Native.loadState(f.getAbsolutePath());
                if (ok) { sessionFromSave = true; raAfterLoad(true); }
                ui.post(new Runnable() { public void run() {
                    if (!ok) { menuJs("stateDone(" + slot + ",false,'load')"); return; }
                    if (running) showMenu(false);
                    toast("LOADED SLOT " + slot);
                }});
            }});
        }

        /** LOAD STATE in the launcher with no game on: start the game from that slot. */
        @JavascriptInterface public void startFromSlot(final int slot) {
            ui.post(new Runnable() { public void run() { MainActivity.this.startFromSlot(slot); } });
        }

        // ---- settings (prefs), fast forward, rebinding and hotkeys
        @JavascriptInterface public void setBool(final String key, final boolean v) {
            prefs.edit().putBoolean(key, v).apply();

            ui.post(new Runnable() { public void run() {
                applyInputOptions();
                if (key.equals("hires") || key.equals("hleBios")) applyCoreOptions();
                if (key.equals("link") || key.equals("swapScreens") || key.equals("touch") || key.equals("wide") || key.equals("wideFramed") || key.equals("hires") || key.startsWith("fx")) applyLayout();
                if (key.equals("rewind")) applyRewind();   // OFF frees the history
                if (key.equals("mapDs") && link != null) link.evaluateJavascript("window.mapLookIs&&mapLookIs(" + v + ")", null);   // 0.33: the castle map's colours, at once
            }});
        }

        @JavascriptInterface public void setInt(final String key, final int v) {
            prefs.edit().putInt(key, v).apply();
            ui.post(new Runnable() { public void run() {
                applyInputOptions();
                if (key.equals("padType") && running) Native.setPadType(v);
                if (key.equals("layout") || key.equals("touchMode") || key.equals("borders")) applyLayout();
                if (key.equals("screen") && link != null) link.evaluateJavascript("window.lookIs&&lookIs(" + v + ")", null);   // the map screen, at once
            }});
        }

        @JavascriptInterface public void setFastForward(boolean on) { emu.fastForward = on; }

        @JavascriptInterface public void bindStart(int bit) { bindWait = bit; }
        @JavascriptInterface public void bindCancel() { bindWait = -1; }
        @JavascriptInterface public void hotStart(int i) { bindWait = HOT_WAIT + i; bindMsg = ""; }
        /** Combos (0.5): i -1 waits for the COMBO KEY; else combo i's second key */
        @JavascriptInterface public void comboStart(int i) { bindWait = COMBO_WAIT + 1 + Math.max(-1, i); bindMsg = ""; }
        @JavascriptInterface public void comboReset() { ui.post(new Runnable() { public void run() { bindWait = -1; bindMsg = ""; combos().reset(); saveCombos(); menuJs("refresh()"); } }); }
        @JavascriptInterface public void hotClear(final int i) { ui.post(new Runnable() { public void run() { bindWait = -1; clearHot(i); menuJs("refresh()"); } }); }

        /** Settings > Card > EXPORT: the card as the game has it now, as a .srm in saves/export/ (RetroArch, DuckStation and others read it). */
        @JavascriptInterface public void exportCard() {
            ui.post(new Runnable() { public void run() {
                byte[] c = currentCard();
                if (c == null) { toast("There's no memory card yet. It's made the first time the game starts."); return; }
                try {
                    File dir = new File(saveDir, "export");
                    dir.mkdirs();
                    File f = new File(dir, "SotN-" + new java.text.SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(new java.util.Date()) + ".srm");
                    try (OutputStream o = new FileOutputStream(f)) { o.write(c); }
                    toast("Memory card saved as " + baseDir.getName() + "/saves/export/" + f.getName());
                } catch (Exception e) { toast("Couldn't save the memory card: " + e.getMessage()); }
            }});
        }
        @JavascriptInterface public void bindReset() { ui.post(new Runnable() { public void run() {
            bindWait = -1; binds = defaultBinds(); prefs.edit().remove("keyBinds").apply(); menuJs("refresh()"); } }); }

        // ---- the diagnostics report, memory card tools, bezels, Link on this screen, mods, quitting
        @JavascriptInterface public String diagnostics() { try { return diagnosticsReport(); } catch (Throwable t) { return "report failed: " + t; } }

        /** Memory card tools (Settings > Memory card). */
        @JavascriptInterface public void formatCard() {
            ui.post(new Runnable() { public void run() {
                installCard(blankCard(), "format");
            }});
        }
        @JavascriptInterface public void importCard(final String path) {
            ui.post(new Runnable() { public void run() { MainActivity.this.importCard(readAll(new File(path))); }});
        }

        /** off | window | a PNG in the bezels folder */
        @JavascriptInterface public void setBezel(final String style) {
            prefs.edit().putString("bezel", style).apply();
            ui.post(new Runnable() { public void run() { bezel.setStyle(style); applyLayout(); menuJs("refresh()"); } });
        }

        @JavascriptInterface public void toggleLinkOnPhone() {
            ui.post(new Runnable() { public void run() { linkOnPhone = !linkOnPhone; applyLayout(); menuJs("refresh()"); } });
        }

        @JavascriptInterface public void setMod(String id, boolean on) {
            prefs.edit().putBoolean(id, on).apply();
            ui.post(new Runnable() { public void run() { applyMods(); } });
        }

        @JavascriptInterface public boolean addMod(String name, String code) {
            try {
                if (name == null || name.trim().isEmpty() || code == null || code.trim().isEmpty()) return false;
                JSONArray user = new JSONArray(prefs.getString("userMods", "[]"));
                JSONObject m = new JSONObject();
                m.put("name", name.trim()); m.put("code", code.trim());
                user.put(m);
                prefs.edit().putString("userMods", user.toString()).putBoolean("mod:" + name.trim(), true).apply();
                ui.post(new Runnable() { public void run() { applyMods(); } });
                return true;
            } catch (Exception e) { return false; }
        }

        @JavascriptInterface public void removeMod(String name) {
            try {
                JSONArray user = new JSONArray(prefs.getString("userMods", "[]")), keep = new JSONArray();
                for (int i = 0; i < user.length(); i++) if (!user.getJSONObject(i).optString("name").equals(name)) keep.put(user.get(i));
                prefs.edit().putString("userMods", keep.toString()).remove("mod:" + name).apply();
                ui.post(new Runnable() { public void run() { applyMods(); } });
            } catch (Exception ignored) {}
        }

        @JavascriptInterface public void exitApp() { ui.post(new Runnable() { public void run() { saveOnLeave(); stopGame(); finish(); } }); }
        @JavascriptInterface public void toast(String s) { MainActivity.this.toast(s); }
    }

    /** window.XenoLink — live RAM for the SotN Link screen. */
    final class LinkBridge {
        @JavascriptInterface public String gameId() { return gameId; }
        @JavascriptInterface public boolean running() { return running && !emu.paused; }
        @JavascriptInterface public int disc() {
            if (!running) return 0;
            return 1;
        }
        @JavascriptInterface public double frame() { return emu.frameCount; }
        @JavascriptInterface public int screenLook() { return prefs.getInt("screen", 0); }   // 0.21
        @JavascriptInterface public boolean mapDs() { return prefs.getBoolean("mapDs", true); }   // 0.33: the castle map in the DS games' colours, or this game's own
        @JavascriptInterface public String version() { return VERSION; }

        @JavascriptInterface public String readHex(int addr, int len) {
            byte[] b = running ? Native.readRam(addr, len) : null;
            if (b == null) return "";
            StringBuilder sb = new StringBuilder(len * 2);
            for (byte x : b) sb.append(Character.forDigit((x >> 4) & 15, 16)).append(Character.forDigit(x & 15, 16));
            return sb.toString();
        }
        @JavascriptInterface public int u8(int addr) { byte[] b = running ? Native.readRam(addr, 1) : null; return b == null ? -1 : b[0] & 0xff; }
        @JavascriptInterface public int u16(int addr) { byte[] b = running ? Native.readRam(addr, 2) : null; return b == null ? -1 : (b[0] & 0xff) | (b[1] & 0xff) << 8; }
        @JavascriptInterface public double u32(int addr) {
            byte[] b = running ? Native.readRam(addr, 4) : null;
            if (b == null) return -1;
            return (double) (((long) (b[0] & 0xff)) | ((long) (b[1] & 0xff) << 8) | ((long) (b[2] & 0xff) << 16) | ((long) (b[3] & 0xff) << 24));
        }
        /** 0.9: the map screen's SPELLS page; the same as a spell's combo (MainActivity.castSpell, which says on the OSD why not). */
        @JavascriptInterface public void castSpell(final int id) {
            if (id >= 0 && id < Combos.SPELLS) ui.post(new Runnable() { public void run() { MainActivity.this.castSpell(id); } });
        }
        @JavascriptInterface public boolean writeHex(int addr, String hex) {
            if (!running || hex == null || (hex.length() & 1) != 0) return false;
            byte[] b = new byte[hex.length() / 2];
            for (int i = 0; i < b.length; i++) b[i] = (byte) Integer.parseInt(hex.substring(i * 2, i * 2 + 2), 16);
            return Native.writeRam(addr, b);
        }

        /** Same reply text as RetroArch's UDP commands, so existing Link code keeps working. */
        @JavascriptInterface public String command(String cmd) {
            if (cmd == null) return "";
            String[] p = cmd.trim().split("\\s+");
            if (p.length == 0) return "";
            String c = p[0].toUpperCase(Locale.US);
            try {
                if ((c.equals("READ_CORE_MEMORY") || c.equals("READ_CORE_RAM")) && p.length >= 3) {
                    int addr = (int) Long.parseLong(p[1].replace("0x", ""), 16);
                    byte[] b = running ? Native.readRam(addr, Integer.parseInt(p[2])) : null;
                    if (b == null) return c + " " + p[1] + " -1";
                    StringBuilder sb = new StringBuilder(c).append(' ').append(p[1]);
                    for (byte x : b) sb.append(' ').append(Character.forDigit((x >> 4) & 15, 16)).append(Character.forDigit(x & 15, 16));
                    return sb.toString();
                }
                if ((c.equals("WRITE_CORE_MEMORY") || c.equals("WRITE_CORE_RAM")) && p.length >= 3) {
                    int addr = (int) Long.parseLong(p[1].replace("0x", ""), 16);
                    byte[] b = new byte[p.length - 2];
                    for (int i = 2; i < p.length; i++) b[i - 2] = (byte) Integer.parseInt(p[i], 16);
                    return c + " " + p[1] + " " + (running && Native.writeRam(addr, b) ? b.length : -1);
                }
                if (c.equals("GET_STATUS")) {
                    if (!running) return "GET_STATUS CONTENTLESS";
                    return "GET_STATUS " + (emu.paused ? "PAUSED" : "PLAYING") + " playstation,Symphony of the Night,crc32=0";
                }
                if (c.equals("VERSION")) return "1.19.1";
            } catch (Exception ignored) {}
            return "";
        }
    }

    /**
     * window.Native — the same bridge Xenogears Link's Android app gives its web page, answered from the
     * emulator instead of RetroArch's UDP port. poll() replies through onMem() in the exact format of Link's
     * own Link.poll: {seq, sent, got, err, ok: {pageHex: 512 hex chars}}.
     */
    final class LinkNative {
        private File gen() { File d = new File(getFilesDir(), "gen"); d.mkdirs(); return d; }
        private File genFile(String p) throws Exception {
            if (p == null || p.contains("..") || p.startsWith("/")) throw new Exception("bad path");
            return new File(gen(), p);
        }
        private void js(final String code) {
            ui.post(new Runnable() { public void run() { if (link != null) link.evaluateJavascript(code, null); } });
        }
        private String q(String v) { return "'" + v.replace("\\", "\\\\").replace("'", "\\'") + "'"; }

        // ---- the single-screen layout: which the page should draw (never its quick-info bars from 0.38), and its panel going in and out
        @JavascriptInterface public boolean railOn() { return false; }
        @JavascriptInterface public boolean panelOn() { return railMode == 1; }
        @JavascriptInterface public void railDrawer(boolean open) { railDrawerOpen = open; }
        @JavascriptInterface public void panelFull(boolean on) { setPadUp(on); }   // the end card's signing field, up or folded (0.16)
        @JavascriptInterface public void railGeom(double panelW, double arrowW, double arrowH) { railPanelW = panelW; railArrowW = arrowW; railArrowH = arrowH; }

        // ---- RAM polls and commands: what Link's own app does over RetroArch's UDP port, answered from the emulator
        @JavascriptInterface public void poll(String host, int port, final String mode, final String pagesCsv, final int seq) {
            synchronized (linkIo) {
            if (linkIo.isShutdown()) return;
            linkIo.execute(new Runnable() { public void run() {
                String[] pages = pagesCsv == null || pagesCsv.isEmpty() ? new String[0] : pagesCsv.split(",");
                StringBuilder ok = new StringBuilder();
                int got = 0;
                String err = "";
                for (String ph : pages) {
                    try {
                        long page = Long.parseLong(ph.trim(), 16) & 0x1FFF;
                        byte[] b = running ? Native.readRam((int) (0x80000000L + (page << 8)), 256) : null;
                        if (b == null) { err = "timeout"; continue; }
                        if (ok.length() > 0) ok.append(',');
                        ok.append('"').append(Long.toHexString(page)).append("\":\"");
                        for (byte x : b) ok.append(Character.forDigit((x >> 4) & 15, 16)).append(Character.forDigit(x & 15, 16));
                        ok.append('"');
                        got++;
                    } catch (Exception e) { err = "short"; }
                }
                if (!running && pages.length > 0) {      // like a link with nothing on the other end
                    try { Thread.sleep(400); } catch (InterruptedException ignored) {}
                    err = "timeout"; got = 0; ok.setLength(0);
                }
                js("window.onMem&&onMem({seq:" + seq + ",sent:" + pages.length + ",got:" + got + ",err:\"" + err + "\",ok:{" + ok + "}})");
            }});
            }
        }

        /** Link's FF button and other RetroArch commands. */
        @JavascriptInterface public void send(String host, int port, String cmd) {
            String c = cmd == null ? "" : cmd.trim().toUpperCase(Locale.US);
            if (c.equals("FAST_FORWARD")) emu.fastForward = !emu.fastForward;
            else if (c.equals("PAUSE_TOGGLE")) ui.post(new Runnable() { public void run() { if (running) { if (menuVisible) showMenu(false); else onMenu(); } } });
            else if (c.equals("RESET")) emu.post(new Runnable() { public void run() { Native.reset(); } });
        }

        // ---- the disc, for a page that reads it: this app already knows where it is, so no file picker
        @JavascriptInterface public String discName() { File f = discOk(0) ? disc1Data() : null; return f == null ? "" : f.getName(); }
        @JavascriptInterface public double discSize() { File f = discOk(0) ? disc1Data() : null; return f == null ? 0 : f.length(); }
        @JavascriptInterface public void discPick() {
            File f = discOk(0) ? disc1Data() : null;
            if (f == null) { toast(orCard(0, "Pick your disc in the launcher first.")); js("window.onDiscPicked&&onDiscPicked(null)"); return; }
            js("window.onDiscPicked&&onDiscPicked(" + q(f.getName()) + "," + f.length() + ")");
        }
        @JavascriptInterface public String discRead(double off, int len) { return readDisc1(off, len); }

        // ---- Xenogears' 3D map (none here): the copy of a room file, "" if it hasn't got one
        @JavascriptInterface public boolean room3dReady() { return roomFiles.ready(); }
        @JavascriptInterface public String room3d(int i) {
            byte[] b = roomFiles.get(i);
            return b == null ? "" : Base64.encodeToString(b, Base64.NO_WRAP);
        }

        // ---- files Link builds from the disc (room maps and pictures), kept in the app's files/gen folder
        @JavascriptInterface public String genDir() { return gen().getAbsolutePath(); }
        @JavascriptInterface public boolean genHas(String p) { try { return genFile(p).isFile(); } catch (Exception e) { return false; } }
        @JavascriptInterface public String genRead(String p) {
            try {
                File f = genFile(p);
                if (!f.isFile() || f.length() > (1 << 20)) return "";
                byte[] b = new byte[(int) f.length()];
                try (FileInputStream in = new FileInputStream(f)) { int n = 0, r; while (n < b.length && (r = in.read(b, n, b.length - n)) > 0) n += r; }
                return new String(b, "UTF-8");
            } catch (Exception e) { return ""; }
        }
        @JavascriptInterface public String genWrite(String p, String b64) {
            try {
                File f = genFile(p), part = new File(f.getPath() + ".part");
                f.getParentFile().mkdirs();
                try (FileOutputStream o = new FileOutputStream(part)) { o.write(Base64.decode(b64, Base64.DEFAULT)); }
                if (!part.renameTo(f)) { f.delete(); if (!part.renameTo(f)) return "ERR:rename"; }
                return "ok";
            } catch (Exception e) { return "ERR:" + e.getMessage(); }
        }
        @JavascriptInterface public void genClear() { del(gen()); }
        private void del(File f) { File[] k = f.listFiles(); if (k != null) for (File x : k) del(x); f.delete(); }

        // ---- Link's room log (SETTINGS > DEV > ROOM LOG), and keyboard focus for its text fields
        private File roomLog() { return new File(baseDir, "link/room log.jsonl"); }
        @JavascriptInterface public String exitLog(String line) {
            try (FileOutputStream o = new FileOutputStream(roomLog(), true)) { o.write((line + "\r\n").getBytes("UTF-8")); return "ok"; }
            catch (Exception e) { return "ERR:" + e.getMessage(); }
        }
        @JavascriptInterface public void exitLogClear() { roomLog().delete(); }
        @JavascriptInterface public void exitLogShare() {
            ui.post(new Runnable() { public void run() {
                try {
                    File f = roomLog();
                    byte[] b = new byte[(int) Math.min(f.length(), 900000)];
                    try (FileInputStream in = new FileInputStream(f)) { in.read(b); }
                    Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain")
                            .putExtra(Intent.EXTRA_SUBJECT, "room log.jsonl").putExtra(Intent.EXTRA_TEXT, new String(b, "UTF-8"));
                    startActivity(Intent.createChooser(i, "Share the room log"));
                } catch (Exception e) { toast("No room log yet"); }
            }});
        }
        @JavascriptInterface public void focusable(final boolean on) {
            ui.post(new Runnable() { public void run() { if (link != null && on) link.requestFocus(); } });
        }
        // ---- save states from Link's settings panel (same 4 slots as the pause menu) ----
        @JavascriptInterface public String stateInfo() {
            JSONArray a = new JSONArray();
            for (int i = 1; i <= 4; i++) { File f = statePath(i); a.put(f.isFile() ? SlotFiles.savedAt(f) : 0); }
            return a.toString();
        }
        /** the slot's picture ("" if none), from 0.18 */
        @JavascriptInterface public String stateThumb(int slot) { return slot >= 1 && slot <= 4 && statePath(slot).isFile() ? thumbUrl(statePath(slot)) : ""; }
        @JavascriptInterface public void stateSave(final int slot) { stateOp(slot, false); }
        @JavascriptInterface public void stateLoad(final int slot) { stateOp(slot, true); }
        private void stateOp(final int slot, final boolean load) {
            if (!running || slot < 1 || slot > 4) { js("window.onStateDone&&onStateDone(" + slot + ",false,'" + (load ? "load" : "save") + "')"); return; }
            final File f = statePath(slot);
            emu.post(new Runnable() { public void run() {
                boolean ok = load ? f.isFile() && Native.loadState(f.getAbsolutePath()) : saveToSlot(slot);
                if (ok && load) { sessionFromSave = true; raAfterLoad(true); }
                js("window.onStateDone&&onStateDone(" + slot + "," + ok + ",'" + (load ? "load" : "save") + "')");
                menuJs("refresh()");
            }});
        }

        // ---- Link's app watches for freezes with these; nothing to do here
        @JavascriptInterface public void beat(String stage) { }
        @JavascriptInterface public String lastHang() { return ""; }
    }
}
