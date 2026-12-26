package com.jack.sotndual;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.function.BooleanSupplier;

/** Xenogears Dual's RetroAchievements (0.49) on the PC: Ra.java and Native.java as they are in the APK, over
 *  app/jni/rajni.c + ra.c + rcheevos built for the PC (testlib.c standing in for psxlink.c's memory), talking HTTP to
 *  mockserver.py (never RA's server). The main thread plays the UI thread. Ported from Fire Emblem Dual 0.43's test (the
 *  closest in API: Xenogears' ra.c and Ra.java are FE's), with Parasite Eve Dual 0.30's PlayStation memory, disc swap and
 *  RA's stand-in, and this game's made-up set (tests/ra/mock, "MOCK SET (not RA's)", under both real disc hashes, RA game
 *  11248). Xenogears asks for its set by the disc's hash, which the menu page works out (tests/ra/rahash_test.js), so no
 *  disc is read here. Checks: the text in the menu font (Ra.plain: no ; $ @ _ or middle dot); the password login, only the
 *  token kept, the token's login, an expired token, the logout; a game whose hash comes later (Ra.disc), or can't be read
 *  (Ra.hashFailed); RA's pictures (made-up PNGs) fetched once, kept, on the cards and the page; RA's warning entries out of
 *  the list, the counts and the cards; unlocks from main RAM, both ends of the scratchpad, 32 bits across the two, and one
 *  past RA's map unsupported; no memory (xg_mem_ram / xg_mem_scratch NULL) read as zeros; the bonus set's card; a disc swap
 *  as a media change (EV_MEDIA, r=gameid once for Disc 2, the set kept, unlocks and pings on Disc 2), a disc RA doesn't
 *  know swapped in (the set kept too), and a swap while the set loads; a state's progress through psxlink.c's state hooks
 *  and Native.raStateSaved (the safety save's), "<state>.ra": loaded in play, after a fresh start, the game's reset, and
 *  CONTINUE (put back once its set has come, through a failed fetch and the retry's unload), dropped at the game's end;
 *  a disc RA doesn't know at the start; RA's stand-in: no set, its own words, nothing of it; offline and back online, in
 *  play and paused (Ra.idle sending what waits, and a ping); the ACHIEVEMENTS page's JSON. tests/ra/jvm/jvm.sh builds
 *  and runs it.
 *  java -Djava.library.path=LIB com.jack.sotndual.RaJniTest URL WORKDIR VERSION */
public class RaJniTest {
    static native void host(String url);
    static native void clock(boolean frames);
    static native void live(boolean on);
    static native void mem(boolean on);
    static native int pending();
    static native void frames(int n);
    static native void poke(int addr, byte[] b);
    static native void stateSaved(String path);
    static native void stateLoaded(String path);
    static native void reset();

    static int checks, fails;
    static final List<String[]> cards = Collections.synchronizedList(new ArrayList<String[]>());
    static final List<String> says = Collections.synchronizedList(new ArrayList<String>());
    /** Every card and menu line of the run (cards and says are cleared between steps). */
    static final List<String> shown = Collections.synchronizedList(new ArrayList<String>());
    /** Every event ra.c gave (Native.raPoll, as Ra.pump takes them), and every request rc_client made (its URL). */
    static final List<String> events = Collections.synchronizedList(new ArrayList<String>());
    static final List<String> urls = Collections.synchronizedList(new ArrayList<String>());
    static int refreshes;
    static final Map<String, Object> prefs = new HashMap<String, Object>();
    static Path work;
    static final String PASSWORD = "testpass-not-real";
    // The made-up set is filed under Xenogears' two discs, where this test comes from. The app only passes a hash on.
    static final String HASH1 = "1bde22c83a069c43cb32b8521bfdf7ae";     // Disc 1 (SLUS_006.64), RA game 11248
    static final String HASH2 = "02ba8ee8c226923babe876bdf3a8f401";     // Disc 2 (SLUS_006.69), RA game 11248
    static final String OTHER = "00112233445566778899aabbccddeeff";     // made up: a disc RA doesn't know
    static final String STANDIN = "ffeeddccbbaa99887766554433221100";   // made up: RA's stand-in, "not tested"
    static String UA;
    static final String HEAD = "RETROACHIEVEMENTS";
    static final String SET = "MOCK SET (not RA's)";
    // the menu font (sotnfont.js with its marks): letters, digits, the space and / . % + - ! : ' , ( ) & ? * " # < > [ ] =
    static final String MARKS = "/.%+-!:',()&?*\"#<>[]=";
    static final String FONT = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 " + MARKS;

    // RA's PlayStation addresses (0x000000-0x1FFFFF main RAM at 0x80000000, 0x200000-0x2003FF the scratchpad at
    // 0x1F800000): the play time's low byte (0x80059488), the room (0x8006F94E); made-up test bytes for a level, a fight,
    // the disc and any disc; main RAM's first byte; 32 bits across main RAM's end into the scratchpad; the scratchpad's
    // first and last bytes
    static final int CLOCK = 0x059488, ROOM = 0x06F94E, LEVEL = 0x0A0000, FIGHT = 0x0AFD10, DISC = 0x0B0000, ANY = 0x0B0004,
            RAM_FIRST = 0x000000, ACROSS = 0x1FFFFE, SCRATCH_FIRST = 0x200000, SCRATCH_LAST = 0x2003FF;

    static void check(boolean ok, String what) {
        checks++;
        if (!ok) fails++;
        System.out.println((ok ? "PASS " : "FAIL ") + what);
    }

    static final Ra.Core CORE = new Ra.Core() {   // as MainActivity's raCore, but for keeping what passes
        public boolean init() { return Native.raInit(); }
        public void login(byte[] u, byte[] s, boolean token) { Native.raLogin(u, s, token); }
        public void logout() { Native.raLogout(); }
        public void load(String hash) { Native.raLoad(hash); }
        public void media(String hash) { Native.raMedia(hash); }
        public void unload() { Native.raUnload(); }
        public void reset() { Native.raReset(); }
        public void idle() { Native.raIdle(); }
        public String[] next(int ms) {
            String[] r = Native.raNext(ms);
            if (r != null) urls.add(r[1]);
            return r;
        }
        public void reply(int id, int status, byte[] body) { Native.raReply(id, status, body); }
        public byte[] poll() {
            byte[] b = Native.raPoll();
            if (b != null) events.add(new String(b, StandardCharsets.UTF_8));
            return b;
        }
        public byte[] user() { return Native.raUser(); }
        public byte[] game() { return Native.raGame(); }
        public byte[] list() { return Native.raList(); }
        public String agentClause() { return Native.raUserAgent(); }
    };
    static final Ra.Store STORE = new Ra.Store() {
        public boolean flag(String k) { return Boolean.TRUE.equals(prefs.get(k)); }
        public void flag(String k, boolean v) { prefs.put(k, v); }
        public String str(String k) { Object v = prefs.get(k); return v instanceof String ? (String) v : null; }
        public void str(String k, String v) { if (v == null) prefs.remove(k); else prefs.put(k, v); }
    };
    static final Ra.Ui UI = new Ra.Ui() {
        public void card(String head, String title, String desc, String image) {
            cards.add(new String[] { head, title, desc, image });
            shown.add(head);
            shown.add(title);
            shown.add(desc);
            System.out.println("  card: " + head + " | " + title + " | " + desc + (image != null ? " | picture " + image : ""));
        }
        public void say(String m) { says.add(m); shown.add(m); System.out.println("  say: " + m); }
        public void refresh() { refreshes++; }
    };

    static Ra ra;

    /** Pumps (and runs frames, `perStep` each 10 ms, 0 = none) until cond or the time is up. */
    static boolean until(BooleanSupplier cond, int ms, int perStep) throws Exception {
        long end = System.currentTimeMillis() + ms;
        while (System.currentTimeMillis() < end) {
            if (perStep > 0) frames(perStep);
            ra.pump();
            if (cond.getAsBoolean()) return true;
            Thread.sleep(10);
        }
        ra.pump();
        return cond.getAsBoolean();
    }

    /** Paused: no frames, only Ra.idle and the pump (MainActivity's tick while not in play), until cond. */
    static boolean idleUntil(BooleanSupplier cond, int ms) throws Exception {
        long end = System.currentTimeMillis() + ms;
        while (System.currentTimeMillis() < end) {
            ra.idle();
            ra.pump();
            if (cond.getAsBoolean()) return true;
            Thread.sleep(50);
        }
        ra.pump();
        return cond.getAsBoolean();
    }

    static boolean hasCard(String head, String title) {
        synchronized (cards) {
            for (String[] c : cards) if (c[0].startsWith(head) && (title == null || c[1].equals(title))) return true;
        }
        return false;
    }

    static String[] lastCard() { synchronized (cards) { return cards.isEmpty() ? null : cards.get(cards.size() - 1); } }

    static String[] cardOf(String title) {
        synchronized (cards) { for (String[] c : cards) if (c[1].equals(title)) return c; }
        return null;
    }

    /** The last event of this type (ra.h: "type\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fframe\x1fbadge") with this id
     *  and description (null: any), or null. */
    static String[] eventOf(int type, String id, String desc) {
        synchronized (events) {
            for (int i = events.size() - 1; i >= 0; i--) {
                String[] f = events.get(i).split("\u001f", -1);
                if (f.length >= 7 && f[0].equals(String.valueOf(type)) && (id == null || f[1].equals(id))
                        && (desc == null || f[4].equals(desc))) return f;
            }
        }
        return null;
    }

    static String show(String[] f) { return f == null ? "-" : String.join(" | ", f); }

    /** RA's pictures: where the test keeps them, a kept one, its path as a card has it, the GETs for one. */
    static Path badges() { return work.resolve("badges"); }
    static boolean kept(String name) {
        try { Path p = badges().resolve(name); return Files.isRegularFile(p) && Ra.png(Files.readAllBytes(p)); }
        catch (Exception e) { return false; }
    }
    static String pic(String name) { return badges().resolve(name).toAbsolutePath().toString(); }
    static int gets(String path) {
        try { return count("\"get\": \"" + path + "\""); } catch (Exception e) { return -1; }
    }
    static int tmpFiles() {
        java.io.File[] fs = badges().toFile().listFiles();
        int n = 0;
        if (fs != null) for (java.io.File f : fs) if (f.getName().endsWith(".tmp")) n++;
        return n;
    }
    static final String[] KEPT = { "b_90001.png", "b_90002.png", "b_90004.png", "b_90005.png", "b_90006.png", "b_90007.png",
            "b_90008.png", "b_90009.png", "b_90101.png", "g_90000.png" };
    static boolean allKept() { for (String k : KEPT) if (!kept(k)) return false; return true; }

    static List<String> requests() throws Exception {
        Path p = work.resolve("requests.log");
        return Files.exists(p) ? Files.readAllLines(p, StandardCharsets.UTF_8) : new ArrayList<String>();
    }

    static int count(String... parts) throws Exception {
        int n = 0;
        for (String l : requests()) {
            boolean all = true;
            for (String s : parts) all &= l.contains(s);
            if (all) n++;
        }
        return n;
    }

    static boolean counted(int want, String... parts) {
        try { return count(parts) == want; } catch (Exception e) { return false; }
    }

    static boolean atLeast(int want, String... parts) {
        try { return count(parts) >= want; } catch (Exception e) { return false; }
    }

    /** The last request logged with all these parts, or null. */
    static String last(String... parts) throws Exception {
        String m = null;
        for (String l : requests()) {
            boolean all = true;
            for (String s : parts) all &= l.contains(s);
            if (all) m = l;
        }
        return m;
    }

    static String r(String name) { return "\"r\": \"" + name + "\""; }
    static String f(String key, Object v) { return "\"" + key + "\": \"" + v + "\""; }

    static Ra.Ach achOf(Ra.AchSet s, long id) {
        if (s != null) for (Ra.Ach a : s.list) if (a.id == id) return a;
        return null;
    }

    static String desc(Ra.Ach a) {
        return a == null ? "none" : a.id + " b" + a.bucket + " " + a.progress + " " + a.percent + "% t" + a.time + " type" + a.type;
    }

    static boolean inFont(String s) {
        for (int i = 0; i < s.length(); i++) if (FONT.indexOf(s.charAt(i)) < 0) return false;
        return true;
    }

    static TreeSet<Character> chars(String s) {
        TreeSet<Character> t = new TreeSet<Character>();
        for (int i = 0; i < s.length(); i++) t.add(s.charAt(i));
        return t;
    }

    /** The set's disc as rc_client has it now (Native.raGame's hash), "" with no set. */
    static String gameHash() {
        String[] g = new String(Native.raGame(), StandardCharsets.UTF_8).split("\u001f", -1);
        return g.length >= 5 ? g[4] : "";
    }

    /** The JSON the menu page gets, kept for jvm.sh's check that it parses. */
    static void saveList(String name) throws Exception {
        Files.write(work.resolve(name), ra.achievementsJson().getBytes(StandardCharsets.UTF_8));
    }

    static void sw(String name, boolean on) throws Exception {
        Path p = work.resolve(name);
        if (on) Files.write(p, new byte[0]); else Files.deleteIfExists(p);
    }

    static byte[] b1(int v) { return new byte[] { (byte) v }; }
    static byte[] b2(int v) { return new byte[] { (byte) v, (byte) (v >> 8) }; }

    public static void main(String[] a) throws Exception {
        String url = a[0];
        work = Paths.get(a[1]);
        String version = a[2];
        UA = "SotNDual/" + version + " (Android 14)";   // as MainActivity makes it, on Android 14

        ra = new Ra(CORE, STORE, UI, UA);
        ra.images(badges().toFile(), url + "/");   // pictures from the mock, never RA's
        ra.start();
        host(url);
        clock(true);   // rc_client's retries and pings count frames (60 a second), until step 10
        live(true);
        check(Ra.plainName("012345") && !Ra.plainName("../x") && !Ra.plainName("") && !Ra.plainName("a/b"), "plainName: digits yes, paths no");
        check(Native.raUserAgent().equals("rcheevos/12.3"), "rcheevos' User-Agent clause: " + Native.raUserAgent());

        // 0. The text in Xenogears' menu font: letters, digits, the space and / . % + - ! : ' , ( ) & ? * " # < > [ ] =;
        // no ; $ @ _ or middle dot
        check(chars(Ra.MARKS).equals(chars(MARKS)), "Ra.MARKS is the menu font's marks (" + Ra.MARKS + ")");
        String p0 = Ra.plain("Pok\u00e9mon \u2013 \u201cRing\u201d (Level 10+) \u2026 Stra\u00dfe; HP+MP");
        check(p0.equals("Pokemon - \"Ring\" (Level 10+)... Strasse, HP+MP"), "plain: accents, quotes, dashes, ... and ; as a comma (" + p0 + ")");
        String p1 = Ra.plain("#1 <Boss>*  [Hard] {x} a|b ~ $5 @ C:\\");
        check(p1.equals("#1 <Boss>* [Hard] (x) a/b - 5 at C:/") && Ra.plain(null).isEmpty(),
                "plain: # < > * [ ] kept, { } | ~ \\ made the font's, $ left out, @ as at (" + p1 + ")");
        String p2 = Ra.plain("\u00c6sir \u00d8rb \u00bd \u2192 \u00a9 \u4e2d \u00d7 ^ _ \u00b7 end"), p3 = Ra.plain("A & B , C ; D .");
        check(p2.equals("AEsir Orb x -, end") && p3.equals("A & B, C, D."),
                "plain: AE, O, x, _ as -, the middle dot as a comma, the rest left out; & kept; no space before , . (" + p2 + " / " + p3 + ")");
        String p4 = Ra.plain("me@home_base $10 \u00b7 ok;");
        check(p4.equals("me at home-base 10, ok,"), "plain: @ _ $ middle dot ; (" + p4 + ")");
        boolean noBad = true;
        for (String p : new String[] { p0, p1, p2, p3, p4 }) for (char x : ";$@_\u00b7".toCharArray()) noBad &= p.indexOf(x) < 0;
        check(noBad && inFont(p0) && inFont(p1) && inFont(p2) && inFont(p3) && inFont(p4), "plain: only the font's letters, none of ; $ @ _ middle dot");
        boolean ownWords = true;
        for (int k = -1; k <= 3; k++) ownWords &= Ra.plain(Ra.noSetText(k)).equals(Ra.noSetText(k)) && inFont(Ra.noSetText(k));
        check(ownWords, "the app's own reasons for no set are in the font as they are");

        // 1. RetroAchievements off (the default): a game starts, a disc swap, and nothing is asked for
        check(!ra.on(), "off at first");
        ra.gameStart(HASH1, true);
        ra.disc(HASH2);
        frames(30);
        Thread.sleep(400);
        ra.pump();
        check(requests().isEmpty() && pending() == 0, "off: nothing sent at a game's start or a disc swap");
        check(cards.isEmpty(), "off: no cards");
        ra.gameOver();

        // 2. On with no login: the game says so, nothing sent
        ra.setOn(true);
        ra.gameStart(HASH1, true);
        ra.pump();
        String[] c = lastCard();
        check(hasCard(HEAD, "Not logged in") && c != null && c[2].equals("Log in from SETTINGS > RETROACHIEVEMENTS to earn achievements."),
                "on, no login: 'Not logged in' card, where to log in (" + (c != null ? c[2] : "-") + ")");
        check(requests().isEmpty(), "on, no login: nothing sent");
        check("null".equals(ra.achievementsJson()) && Native.raList().length == 0 && Native.raGame().length == 0,
                "no set: no list for ACHIEVEMENTS");
        check(Ra.quote("a\"b\\c\u0001\u2028").equals("\"a\\\"b\\\\c\\u0001\\u2028\""), "the page's JSON strings escaped");
        ra.gameOver();

        // 3. Log in with the name and password (as the dialog passes them)
        char[] pw = PASSWORD.toCharArray();
        ra.login("TestUser", pw);
        check(new String(pw).equals(new String(new char[pw.length])), "the password's chars wiped after login()");
        check(says.contains("Logging in..."), "menu: Logging in...");
        check(until(() -> ra.user == Ra.USER_IN, 5000, 0), "logged in");
        check(says.contains("Logged in as TestUser"), "menu: Logged in as TestUser");
        check("mocktoken123".equals(prefs.get("raToken")) && "TestUser".equals(prefs.get("raUser")), "the token and name kept");
        boolean pwKept = false;
        for (Object v : prefs.values()) pwKept |= String.valueOf(v).contains(PASSWORD);
        check(!pwKept, "the password not kept");
        check(count(r("login2"), f("p", PASSWORD)) == 1, "one login2 with the password");
        String[] ev = eventOf(Ra.EV_LOGIN, null, null);
        check(ev != null && ev[1].equals("0") && ev[3].equals("TestUser"), "EV_LOGIN (100): no error, the name (" + show(ev) + ")");
        String[] ui = ra.userInfo();
        check(ui != null && ui[0].equals("TestUser"), "userInfo: TestUser");

        // 4. A game whose disc hasn't been read for its hash yet (MainActivity asks the menu page): nothing asked for. A
        // read that fails says so; the hash coming later (Ra.disc) asks for the set by it: Disc 1, a softcore session. The
        // test's fight byte at 1 for now (Test 600 frames counts frames with it at 0: step 5 lets it)
        cards.clear();
        check(count("\"get\"") == 0, "no pictures asked for before a set loads");
        poke(FIGHT, b1(1));
        ra.gameStart("", true);
        ra.pump();
        Thread.sleep(300);
        ra.pump();
        check(ra.game == Ra.GAME_NONE && count(r("achievementsets")) == 0 && cards.isEmpty() && pending() == 0,
                "a game whose disc hasn't been read yet: nothing asked for, no card");
        ra.hashFailed("Made up: no SYSTEM.CNF on this disc");
        c = lastCard();
        check(c != null && c[0].equals(HEAD) && c[1].equals("Could not read the disc") && c[2].equals("Made up: no SYSTEM.CNF on this disc")
                && ra.hashErr.equals(c[2]), "the disc couldn't be read: its card and the menu's line (" + show(c) + ")");
        cards.clear();
        ra.disc(HASH1);
        check(ra.hashErr.isEmpty() && ra.playHash.equals(HASH1), "its hash came later (Ra.disc): the read's error gone");
        check(until(() -> ra.game == Ra.GAME_IN, 8000, 1), "the set loaded once the hash came");
        c = lastCard();
        check(c != null && c[0].equals("RETROACHIEVEMENTS: SOFTCORE") && c[1].equals(SET)
                && c[2].equals("0 of 9 achievements unlocked."), "card: the set, 0 of 9, RA's warning entries not counted (" + show(c) + ")");
        check(c != null && c[3] == null, "the first load's card: no picture yet");
        check(count(r("achievementsets"), f("m", HASH1)) == 1 && count(r("achievementsets")) == 1, "achievementsets by Disc 1's hash, once");
        check(count(r("startsession"), f("h", 0)) == 1, "startsession softcore (h=0)");
        check(gameHash().equals(HASH1) && ra.gameHash.equals(HASH1), "the set's disc: Disc 1");
        ev = eventOf(Ra.EV_LOAD, null, null);
        check(ev != null && ev[1].equals("0") && ev[2].equals("11248") && ev[4].equals("0/9") && ev[6].equals("90000"),
                "EV_LOAD (101): RA game 11248, 0/9, the icon's name (" + show(ev) + ")");
        ra.hashFailed("too late");
        check(cards.size() == 1 && ra.hashErr.isEmpty(), "a read failing once the hash is known: nothing");

        // 4a. RA's pictures: fetched once the set loads, kept, the menu drawn again
        int refreshed = refreshes;
        check(until(() -> ra.imagesBusy() == 0 && allKept(), 5000, 0), "pictures kept: nine badges and the game's icon");
        check(until(() -> refreshes > refreshed, 3000, 0), "the menu drawn again once they came");
        boolean once = gets("/Images/90000.png") == 1;
        for (String b : new String[] { "90001", "90002", "90004", "90005", "90006", "90007", "90008", "90009", "90101" })
            once &= gets("/Badge/" + b + ".png") == 1;
        check(once, "each asked for once, from the image host by its name (not the set's BadgeURL elsewhere)");
        check(count("\"get\"") == 10, "nothing else asked for: not the badge named \"../x\", not the warning entries' 00000 (" + count("\"get\"") + ")");
        check(count("\"get\"", "\"ua\": \"" + UA + " rcheevos/12.3\"") == 10, "the pictures' User-Agent is ours");
        check(tmpFiles() == 0 && badges().toFile().list().length == 10, "only the ten files in the pictures' folder");

        // 4b. The ACHIEVEMENTS page's list: the core set's 9 and the bonus set's 1; the one past RA's map unsupported
        Ra.AchSet as = ra.achievements();
        check(as != null && as.title.equals(SET) && as.unlocked == 0 && as.total == 9 && as.points == 0
                && as.pointsTotal == 45 && as.unsupported == 1 && as.list.size() == 10,
                "list: the set, 0 of 9, 0 of 45 points, 1 unsupported (0x200400, past RA's PlayStation map), 10 listed");
        boolean allLocked = as != null;
        if (as != null) for (Ra.Ach x : as.list) allLocked &= x.time == 0 && x.bucket == (x.id == 900006 ? Ra.B_UNSUPPORTED : Ra.B_LOCKED);
        check(allLocked, "list: every one locked, 900006 unsupported; the scratchpad's ends and 32 bits across into it checked");
        check(achOf(as, 900101) != null && achOf(as, 900101).points == 1, "list: the bonus set's Test bonus (main RAM's first byte)");
        Ra.Ach l1 = achOf(as, 900001), l2 = achOf(as, 900002), l3 = achOf(as, 900003);
        check(l1 != null && Math.abs(l1.rarity - 3.25f) < 0.01f && l2 != null && l2.type == Ra.T_MISSABLE
                && achOf(as, 900004).type == Ra.T_PROGRESSION && achOf(as, 900007).type == Ra.T_WIN, "list: the server's rarity and types");
        check(as != null && as.icon.equals("90000") && l1.badge.equals("90001") && l3.badge.equals("../x")
                && achOf(as, 900101).badge.equals("90101"), "list: the icon's and badges' names");
        String js = ra.achievementsJson(), bdir = "file://" + badges().toAbsolutePath();
        check(js.contains("\"title\":\"" + SET + "\"")
                && js.contains("\"desc\":\"Level 20 [the byte at 0x0A0000 is 19] & a \\\"quote\\\" - cafe, 50% #1 (x) <y> * - 9 at home-base, end\"")
                && js.contains("\"title\":\"Test Disc 2, win\"")
                && js.contains("\"desc\":\"The room (16 bits at 0x06F94E) is 307, the story's map, for 2 frames\""),
                "the page's JSON: the text in the menu font");
        check(js.contains("\"icon\":\"" + bdir + "/g_90000.png\"") && js.contains("\"badge\":\"" + bdir + "/b_90001.png\"")
                && js.contains("\"badge\":\"" + bdir + "/b_90101.png\"") && js.contains("\"badge\":\"\""),
                "the page's JSON: the kept pictures as file:// URLs, none for \"../x\"");
        check(achOf(as, 101000001) == null && achOf(as, 101000002) == null && !js.contains("Warning") && !js.contains("mulator"),
                "RA's warning entries (by ID, and by title) not on the list or the page");
        saveList("list_loaded.json");

        // 5. Unlocks from the game's memory: the room (16 bits); main RAM's first byte for the bonus set's one; both ends of
        // the scratchpad
        poke(ROOM, b2(307));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test room 307"), 5000, 1), "unlock card: Test room 307 (16 bits at 0x06F94E)");
        c = cardOf("Test room 307");
        check(c != null && c[0].equals("ACHIEVEMENT UNLOCKED: 5 POINTS")
                && c[2].equals("The room (16 bits at 0x06F94E) is 307, the story's map, for 2 frames"), "its head and description");
        check(c != null && pic("b_90002.png").equals(c[3]), "its card shows its badge, kept");
        check(until(() -> counted(1, r("awardachievement"), f("a", 900002), f("h", 0), "\"answer\": 200"), 5000, 0),
                "award 900002 sent softcore, answered");
        poke(ROOM, b2(308));
        poke(RAM_FIRST, b1(1));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test bonus"), 5000, 1), "unlock card: Test bonus (the bonus set, main RAM's first byte 0x000000)");
        c = cardOf("Test bonus");
        check(c != null && c[0].equals("ACHIEVEMENT UNLOCKED: 1 POINT"), "one point: POINT");
        // rc_client raises it at a frame once the server's answer says none of that set is left
        check(until(() -> hasCard(HEAD, "Bonus set complete"), 5000, 1), "card: Bonus set complete");
        check(pic("b_90101.png").equals(cardOf("Test bonus")[3]) && pic("g_90000.png").equals(cardOf("Bonus set complete")[3]),
                "Test bonus's card has its badge, the bonus set's the game's icon");
        check(!hasCard(HEAD, "Set complete"), "the core set not complete");
        as = ra.achievements();
        Ra.Ach a2 = achOf(as, 900002), a4 = achOf(as, 900004);
        long now = System.currentTimeMillis() / 1000;
        check(a2 != null && a2.bucket == Ra.B_RECENT && Math.abs(a2.time - now) < 120, "list: Test room 307 recently unlocked, now (" + desc(a2) + ")");
        check(as != null && as.unlocked == 1 && as.points == 5, "list: 1 of 9 (the bonus set's not counted), 5 points");
        poke(SCRATCH_LAST, b1(0x5A));
        frames(10);
        ra.pump();
        check(!hasCard("ACHIEVEMENT UNLOCKED", "Test scratchpad"), "the scratchpad's last byte alone: not yet");
        poke(SCRATCH_FIRST, b1(0xA5));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test scratchpad"), 5000, 1),
                "unlock card: Test scratchpad (RA 0x200000 and 0x2003FF, the scratchpad's first and last bytes)");
        as = ra.achievements();
        check(as != null && as.unlocked == 2 && as.points == 10, "list: 2 of 9, 10 points");
        // the fight over: frames with the byte at 0 counted toward 600, almost there at 80%
        poke(FIGHT, b1(0));
        frames(5);
        ra.pump();
        a4 = achOf(ra.achievements(), 900004);
        check(a4 != null && a4.bucket == Ra.B_LOCKED && a4.progress.matches("\\d+/600"), "list: Test 600 frames counting (" + desc(a4) + ")");
        boolean almost = false;
        for (int i = 0; i < 80 && !almost; i++) {
            frames(10);
            ra.pump();
            Ra.Ach x = achOf(ra.achievements(), 900004);
            almost = x != null && x.percent >= 80;
        }
        a4 = achOf(ra.achievements(), 900004);
        check(almost && a4.bucket == Ra.B_ALMOST && a4.progress.matches("4[89]\\d/600") && a4.percent < 85,
                "list: Test 600 frames almost there (" + desc(a4) + ")");
        saveList("list_almost.json");

        // 6. Offline: Test 600 frames unlocks with the server gone; the card at once, Offline, then Back online
        sw("offline", true);
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test 600 frames"), 20000, 10), "unlock card offline: Test 600 frames");
        check(pic("b_90004.png").equals(cardOf("Test 600 frames")[3]), "its card shows its badge, kept (offline: nothing fetched)");
        check(until(() -> hasCard(HEAD, "Offline"), 30000, 10), "card: Offline");
        check(count(f("a", 900004), "\"answer\": \"dropped\"") >= 2, "the award tried and dropped (" + count(f("a", 900004), "dropped") + "x)");
        sw("offline", false);
        check(until(() -> hasCard(HEAD, "Back online"), 30000, 10), "card: Back online");
        check(count(f("a", 900004), f("h", 0), "\"answer\": 200") == 1, "award 900004 through once");
        String[] gi = ra.gameInfo();
        check(gi != null && gi[0].equals(SET) && gi[1].equals("3") && gi[2].equals("9"), "gameInfo: 3 of 9");
        as = ra.achievements();
        check(as != null && as.unlocked == 3 && as.points == 15 && achOf(as, 900004).bucket == Ra.B_RECENT
                && achOf(as, 900004).progress.isEmpty(), "list: 3 of 9, Test 600 frames recently unlocked (" + desc(achOf(as, 900004)) + ")");
        // by now RA's warning entries have unlocked themselves (300 and 360 frames) and their unlocks went to the
        // server as rc_client sends them, but no card, and the counts above are the set's own
        check(until(() -> counted(1, r("awardachievement"), f("a", 101000001), "\"answer\": 200")
                && counted(1, r("awardachievement"), f("a", 101000002), "\"answer\": 200"), 5000, 0),
                "the warning entries unlocked, their awards sent as rc_client does");
        boolean warnCard = false;
        synchronized (cards) { for (String[] x : cards) warnCard |= String.valueOf(x[1]).startsWith("Warning") || String.valueOf(x[2]).contains("mulator"); }
        as = ra.achievements();
        check(!warnCard && as.total == 9 && as.unlocked == 3 && as.list.size() == 10 && as.pointsTotal == 45,
                "no card for them, still 3 of 9, 10 listed, 45 points");
        check(eventOf(Ra.EV_TRIGGERED, "101000001", null) == null && eventOf(Ra.EV_TRIGGERED, "101000002", null) == null,
                "no event for them from ra.c either");
        check(!hasCard(HEAD, "Set complete") && eventOf(Ra.EV_GAME_COMPLETED, null, null) == null,
                "their awards don't complete the set (Test past the scratchpad never can)");

        // 6b. 32 bits across main RAM's last two bytes and the scratchpad's first two (0x1FFFFE: 0x44332211). One byte
        // short: no. Then no memory at all (psxlink.c with no game: xg_mem_ram / xg_mem_scratch NULL): read as zeros,
        // nothing made unsupported. The memory back: it unlocks
        poke(ACROSS, new byte[] { 0x11, 0x22, 0x33, 0x00 });
        frames(10);
        ra.pump();
        check(!hasCard("ACHIEVEMENT UNLOCKED", "Test across"), "32 bits across with the last byte wrong: not yet");
        mem(false);
        poke(ACROSS + 3, b1(0x44));
        frames(60);
        ra.pump();
        as = ra.achievements();
        check(!hasCard("ACHIEVEMENT UNLOCKED", "Test across") && as.unsupported == 1 && achOf(as, 900008).bucket == Ra.B_LOCKED,
                "no memory (NULL): read as zeros, Test across not unlocked, nothing more unsupported");
        mem(true);
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test across"), 5000, 1),
                "the memory back: Test across unlocks (32 bits from 0x1FFFFE, across main RAM's end into the scratchpad)");
        check(until(() -> counted(1, r("awardachievement"), f("a", 900008), "\"answer\": 200"), 5000, 0), "award 900008 sent");

        // 6c. Disc 2 in the drive (a swap, or a state made on it): told to rc_client as a change of media; RA asked once
        // which game Disc 2's hash is (r=gameid: 11248, the same), then the set's disc is Disc 2, the set kept and playing:
        // Test Disc 2 unlocks, and the pings (every two minutes of play) carry Disc 2's hash. Disc 1 back needs no asking
        int sets0 = count(r("achievementsets")), gid0 = count(r("gameid"));
        cards.clear();
        events.clear();
        ra.disc(HASH2);
        check(until(() -> eventOf(Ra.EV_MEDIA, "0", HASH2) != null, 8000, 1),
                "Disc 2 in: EV_MEDIA (103) for its hash, no error (" + show(eventOf(Ra.EV_MEDIA, null, null)) + ")");
        check(Ra.EV_MEDIA == 103 && gameHash().equals(HASH2) && ra.gameHash.equals(HASH2), "the set's disc is Disc 2 (" + gameHash() + ")");
        check(count(r("gameid"), f("m", HASH2), "\"answer\": 200") == 1 && count(r("gameid")) == gid0 + 1
                && count(r("achievementsets")) == sets0, "asked once which game Disc 2 is (r=gameid), the set not fetched again");
        as = ra.achievements();
        check(cards.isEmpty() && ra.game == Ra.GAME_IN && as != null && as.list.size() == 10 && as.unlocked == 4,
                "no card for a disc swap; the set stays, 4 of 9 (softcore takes any disc)");
        poke(DISC, b1(2));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test Disc 2 \u00b7 win"), 5000, 1), "unlock card on Disc 2: Test Disc 2");
        c = cardOf("Test Disc 2 \u00b7 win");
        check(c != null && Ra.plain(c[1]).equals("Test Disc 2, win") && inFont(Ra.plain(c[1])),
                "its title as the card draws it, in the font (" + (c != null ? Ra.plain(c[1]) : "-") + ")");
        int pings0 = count(r("ping"));
        frames(7300);   // a ping is at most two minutes of frames away
        check(until(() -> atLeast(1, r("ping"), f("g", 11248), f("h", 0), f("x", HASH2)), 5000, 0) && count(r("ping")) > pings0,
                "a ping in play on Disc 2: game 11248, softcore, Disc 2's hash");
        events.clear();
        ra.disc(HASH2);   // the same disc again: nothing
        ra.pump();
        check(events.isEmpty() && count(r("gameid")) == gid0 + 1, "the same disc again: nothing");
        ra.disc(HASH1);
        check(until(() -> eventOf(Ra.EV_MEDIA, "0", HASH1) != null && gameHash().equals(HASH1), 8000, 1)
                && count(r("gameid")) == gid0 + 1, "Disc 1 back: EV_MEDIA, its hash, nothing asked (" + gameHash() + ")");

        // 6d. A disc RA doesn't know swapped in: rc_client asks which game it is (none), and softcore keeps the set
        // playing on it. Then Disc 1 back
        cards.clear();
        events.clear();
        ra.disc(OTHER);
        check(until(() -> eventOf(Ra.EV_MEDIA, "0", OTHER) != null, 8000, 1),
                "a disc RA doesn't know in: EV_MEDIA, no error (" + show(eventOf(Ra.EV_MEDIA, null, null)) + ")");
        check(count(r("gameid"), f("m", OTHER), "\"answer\": 200") == 1 && count(r("achievementsets")) == sets0,
                "asked once which game it is (r=gameid: 0, none), the set not fetched again");
        as = ra.achievements();
        check(cards.isEmpty() && ra.game == Ra.GAME_IN && gameHash().equals(OTHER) && as != null && as.list.size() == 10
                && as.unlocked == 5, "no card; the set stays on it, 5 of 9 (" + cards.size() + " cards, game " + ra.game
                + ", disc " + gameHash() + ", " + (as != null ? as.unlocked + " of " + as.total : "no list") + ")");
        poke(ANY, b1(9));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test any disc"), 5000, 1), "unlock card on it: Test any disc");
        check(until(() -> counted(1, r("awardachievement"), f("a", 900009), f("h", 0), "\"answer\": 200"), 5000, 0), "award 900009 sent");
        events.clear();
        int gid1 = count(r("gameid"));
        ra.disc(HASH1);
        check(until(() -> eventOf(Ra.EV_MEDIA, "0", HASH1) != null && gameHash().equals(HASH1), 8000, 1)
                && count(r("gameid")) == gid1, "Disc 1 back: nothing asked");
        poke(DISC, b1(0));
        poke(ANY, b1(0));

        // 7. New session on the same disc: progress reset, the set not fetched again
        ra.gameOver();
        int sets = count(r("achievementsets"));
        ra.gameStart(HASH1, true);
        ra.pump();
        check(ra.game == Ra.GAME_IN && count(r("achievementsets")) == sets, "same disc: no new fetch");

        // 8a. A state loaded in play, the set there: its counts come back. Test clock ticked 10 of its 20 frames and
        // saved (slot 3), on to 15 and saved (slot 4), then slot 3 loaded: a state saved at once has slot 3's bytes. The
        // safety save (MainActivity writes the state's file, Native.raStateSaved puts the progress beside it) the same
        for (int i = 1; i <= 10; i++) { poke(CLOCK, b1(i)); frames(1); }
        ra.pump();
        Path s3 = work.resolve("XG.slot3.state"), s4 = work.resolve("XG.slot4.state"), s4ra = work.resolve("XG.slot4.state.ra");
        Path safe = work.resolve("SotN.resume.state"), safeRa = work.resolve("SotN.resume.state.ra");
        Files.write(s3, new byte[] { 3 });
        Files.write(s4, new byte[] { 4 });
        Files.write(safe, new byte[] { 5 });
        stateSaved(s3.toString());
        byte[] at10 = Files.readAllBytes(work.resolve("XG.slot3.state.ra"));
        Native.raStateSaved(safe.toString());
        check(Files.exists(safeRa) && Arrays.equals(at10, Files.readAllBytes(safeRa)),
                "Native.raStateSaved (the safety save's) writes what psxlink.c's saveState hook does (" + at10.length + " bytes)");
        Native.raStateSaved("");
        check(!Files.exists(work.resolve(".ra")), "Native.raStateSaved with no path: nothing written");
        for (int i = 11; i <= 15; i++) { poke(CLOCK, b1(i)); frames(1); }
        ra.pump();
        stateSaved(s4.toString());
        byte[] at15 = Files.readAllBytes(s4ra);
        stateLoaded(s3.toString());
        stateSaved(s4.toString());
        check(!Arrays.equals(at10, at15) && Arrays.equals(at10, Files.readAllBytes(s4ra)),
                "a state loaded in play: its counts back (Test clock at 10 again, not 15)");
        // the pause menu's RESET (psxlink.c: retro_reset, then xg_ra_reset): every count starts again
        stateLoaded(s4.toString());
        reset();
        stateSaved(s4.toString());
        byte[] afterReset = Files.readAllBytes(s4ra);

        // 8b. The launcher's LOAD STATE after a game this run: MainActivity starts the game, the set's progress reset for
        // a fresh start (Ra.gameStart fresh: Native.raReset), then the slot's counts come back as it loads (not 0)
        ra.gameOver();
        ra.gameStart(HASH1, true);
        stateSaved(s4.toString());
        byte[] fresh = Files.readAllBytes(s4ra);
        check(Arrays.equals(afterReset, fresh) && !Arrays.equals(afterReset, at15), "the game's RESET: every count started again, as a new session's");
        stateLoaded(s3.toString());
        stateSaved(s4.toString());
        check(!Arrays.equals(at10, fresh) && Arrays.equals(at10, Files.readAllBytes(s4ra)),
                "a state loaded after a fresh start: reset at the start, then the slot's counts (10, not 0)");

        // 8c. A fresh start whose disc hash comes late (the menu page still reading it: gameStart(""), then disc()): reset
        // as in 8b. Until this test, the last session's counts (10) carried on, the hash taken as a disc swap. And a state
        // loaded before the hash came (MainActivity.raAfterLoad(true): Ra.stateLoaded) keeps that state's counts
        ra.gameOver();
        ra.gameStart("", true);
        ra.disc(HASH1);
        ra.pump();
        stateSaved(s4.toString());
        check(ra.game == Ra.GAME_IN && Arrays.equals(fresh, Files.readAllBytes(s4ra)),
                "a fresh start whose hash came late: every count started again, as 8b's (not the last session's 10)");
        ra.gameOver();
        ra.gameStart("", true);
        stateLoaded(s3.toString());
        ra.stateLoaded();
        ra.disc(HASH1);
        ra.pump();
        stateSaved(s4.toString());
        check(ra.game == Ra.GAME_IN && Arrays.equals(at10, Files.readAllBytes(s4ra)),
                "a fresh start with a state loaded before its hash came: the state's counts kept (10, not 0)");

        // 8. CONTINUE at the app's start: a state's progress (psxlink.c's "<state>.ra" beside it) put back before the set
        // has come, through a failed fetch and the retry as the menu closes (Ra.ensure unloads the failed set first).
        // Test clock at 10 of its 20 frames (8b); the state saved; the set put away (as a new start of the app); the
        // state loaded first; the set's fetch dropped; asked again after the menu
        Path st = work.resolve("XG.cont.state"), stRa = work.resolve("XG.cont.state.ra");
        Files.write(st, new byte[] { 1 });
        stateSaved(st.toString());
        byte[] prog = Files.exists(stRa) ? Files.readAllBytes(stRa) : null;
        check(prog != null && prog.length > 0 && !Files.exists(work.resolve("XG.cont.state.ra.tmp")),
                "a state's progress written beside it: XG.cont.state.ra (" + (prog != null ? prog.length : 0) + " bytes), no .tmp left");
        ra.setOn(false);
        check(ra.game == Ra.GAME_NONE && Native.raList().length == 0, "the set put away");
        stateLoaded(st.toString());
        // a state saved while that progress waits for its set gets the same bytes beside it (nothing counts without a set)
        Path st2 = work.resolve("XG.slot2.state"), st2ra = work.resolve("XG.slot2.state.ra");
        Files.write(st2, new byte[] { 2 });
        stateSaved(st2.toString());
        Native.raStateSaved(safe.toString());
        check(Files.exists(st2ra) && Arrays.equals(prog, Files.readAllBytes(st2ra)) && Arrays.equals(prog, Files.readAllBytes(safeRa)),
                "a state saved before the set came (and the safety save): the waiting progress beside it");
        cards.clear();
        sw("offline_sets", true);
        ra.setOn(true);
        check(until(() -> ra.game == Ra.GAME_FAILED, 8000, 0), "the set's fetch dropped: failed");
        stateSaved(s4.toString());
        check(Files.exists(s4ra) && Arrays.equals(prog, Files.readAllBytes(s4ra)),
                "a state saved after the failed fetch: the waiting progress beside it");
        sw("offline_sets", false);
        cards.clear();
        ra.resumed();
        check(until(() -> ra.game == Ra.GAME_IN, 8000, 0), "the set loaded again (asked again as the menu closed)");
        c = lastCard();
        check(c != null && c[2].equals("6 of 9 achievements unlocked."), "card: 6 of 9 (the server's unlocks)");
        int ticked = 0;
        while (ticked < 30 && !hasCard("ACHIEVEMENT UNLOCKED", "Test clock")) {
            ticked++;
            poke(CLOCK, b1(10 + ticked));
            frames(1);
            ra.pump();
        }
        check(ticked >= 9 && ticked <= 11, "Test clock counted on from 10: unlocked after " + ticked + " more frames (20 without)");

        // 8c. CONTINUE with Disc 2 in the drive (a state made on it, the app started again): the set asked for by Disc 2's
        // own hash; Disc 1 put in before the set came: the media change made once it has (rc_client knows Disc 1)
        ra.gameOver();
        ra.setOn(false);
        ra.setOn(true);
        events.clear();
        int gid2 = count(r("gameid"));
        ra.gameStart(HASH2, false);
        ra.disc(HASH1);
        check(until(() -> ra.game == Ra.GAME_IN && eventOf(Ra.EV_MEDIA, "0", HASH1) != null, 8000, 1)
                && count(r("achievementsets"), f("m", HASH2)) == 1, "Disc 2 at the start: the set by Disc 2's hash");
        check(gameHash().equals(HASH1) && ra.gameHash.equals(HASH1) && count(r("gameid")) == gid2,
                "Disc 1 in while it loaded: the set's disc Disc 1 once it came, nothing asked (" + gameHash() + ")");

        // 9. A disc RA doesn't know at the start (the one swapped in at 6d): no set, not asked about again (rc_client
        // remembers RA's answer); a state saved then has no progress beside it. A state's progress loaded with no set waits,
        // and the game's end (xg_ra_live 0) drops it
        ra.gameOver();
        cards.clear();
        int otherAsked = count(f("m", OTHER));
        ra.gameStart(OTHER, false);
        check(until(() -> ra.game == Ra.GAME_NO_SET, 8000, 1), "a disc RA doesn't know at the start: no set");
        c = lastCard();
        check(c != null && c[0].equals(HEAD) && c[1].equals("No achievements for this disc")
                && c[2].equals("RetroAchievements has no set for this disc.") && ra.noSetWhy.equals(c[2]),
                "card: no set, RA's reason (" + show(c) + ")");
        check(count(f("m", OTHER)) == otherAsked, "not asked again (" + otherAsked + " request in all, the swap's r=gameid)");
        check("null".equals(ra.achievementsJson()) && Native.raList().length == 0 && Native.raGame().length == 0,
                "no list (the set put away)");
        stateSaved(st2.toString());
        check(!Files.exists(st2ra), "a state saved with no set: no progress beside it, the old file gone");
        stateLoaded(s3.toString());
        stateSaved(st2.toString());
        check(Files.exists(st2ra) && Arrays.equals(at10, Files.readAllBytes(st2ra)), "a state loaded with no set: its progress waits");
        live(false);
        stateSaved(st2.toString());
        check(!Files.exists(st2ra), "the game's end (xg_ra_live 0): the waiting progress dropped");
        live(true);
        ra.resumed();
        ra.pump();
        ra.disc(OTHER);
        Thread.sleep(300);
        check(count(f("m", OTHER)) == otherAsked, "not asked again after the menu or the same disc");

        // 9b. A disc RA knows but hasn't tested with the set: RA's stand-in (game 1,100,011,248, "Unsupported Game
        // Version"): no set, in RA's own terms, and nothing of the stand-in shown, counted, listed or kept
        ra.gameOver();
        cards.clear();
        events.clear();
        int warnAwards = count(r("awardachievement"), f("a", 101000001));
        ra.gameStart(STANDIN, false);
        check(until(() -> ra.game == Ra.GAME_NO_SET, 8000, 1), "the stand-in disc: no set");
        check(count(r("achievementsets"), f("m", STANDIN)) == 1, "achievementsets by its hash");
        c = lastCard();
        check(cards.size() == 1 && c != null && c[0].equals(HEAD) && c[1].equals("No achievements for this disc")
                && c[2].equals("RetroAchievements hasn't tested its set with this disc."),
                "one card: no achievements, not tested (" + show(c) + ")");
        check(ra.noSetWhy.equals(c[2]) && ra.gameErr.equals("Unsupported Game Version (MOCK SET (not RA's))"),
                "the menu's line says the same; the stand-in's title kept as the reason");
        ev = eventOf(Ra.EV_UNSUPPORTED, null, null);
        check(ev != null && ev[1].equals("1") && ev[2].equals("11248") && ev[4].equals(STANDIN),
                "EV_UNSUPPORTED (102): not tested, the real game 11248, the disc's hash (" + show(ev) + ")");
        check("null".equals(ra.achievementsJson()) && Native.raList().length == 0 && ra.gameInfo() == null
                && Native.raGame().length == 0, "no list, no counts (the stand-in put away)");
        frames(400);
        Thread.sleep(300);
        ra.pump();
        boolean standInShown = false;
        synchronized (cards) { for (String[] x : cards) standInShown |= x[1].contains("Unsupported") || x[2].contains("linked"); }
        check(!standInShown && cards.size() == 1 && count(r("awardachievement"), f("a", 101000001)) == warnAwards,
                "400 frames on: the stand-in's own entry neither shown nor unlocked");
        check(count("\"get\"", "000001") == 0 && count("\"get\"", "00000.png") == 0, "none of the stand-in's pictures asked for");
        stateSaved(st2.toString());
        check(!Files.exists(st2ra), "a state saved: no progress beside it");
        ra.resumed();
        ra.gameStart(STANDIN, false);
        ra.pump();
        Thread.sleep(300);
        check(count(r("achievementsets"), f("m", STANDIN)) == 1, "not asked again after the menu or a new session");

        // 10. Xenogears again with the set's fetch failing (offline): a card, then asked again after the menu. One badge
        // gone from the folder and the image host answering a page that isn't a PNG. From here rc_client keeps its own
        // time, as in the app, so what waits can be sent while paused (10b, 10c)
        ra.gameOver();
        cards.clear();
        clock(false);
        check(gets("/Badge/90001.png") == 1, "the set's later loads asked for no picture again");
        Files.delete(badges().resolve("b_90001.png"));
        sw("imagesbad", true);
        sw("offline_sets", true);
        ra.gameStart(HASH1, false);
        check(until(() -> ra.game == Ra.GAME_FAILED, 8000, 1), "fetch dropped: failed");
        c = lastCard();
        check(hasCard(HEAD, "Could not load the achievements") && c != null && inFont(Ra.plain(c[2])), "card: could not load (" + show(c) + ")");
        sw("offline_sets", false);
        ra.resumed();
        check(until(() -> ra.game == Ra.GAME_IN, 8000, 1), "after the menu: loaded");
        long loadedAt = System.currentTimeMillis();
        int pingsAtLoad = count(r("ping"));
        check(lastCard() != null && lastCard()[2].equals("7 of 9 achievements unlocked."), "card: 7 of 9 (the server's unlocks)");
        as = ra.achievements();
        boolean server = as != null;
        for (long id : new long[] { 900001, 900002, 900004, 900005, 900007, 900008, 900009, 900101 }) {
            Ra.Ach x = achOf(as, id);
            server &= x != null && x.bucket == Ra.B_UNLOCKED && x.time == 1767268800L;
        }
        check(server, "list after a refetch: the server's eight unlocks at its time (" + desc(achOf(as, 900001)) + ")");
        check(as != null && as.list.get(0).bucket == Ra.B_LOCKED && as.list.get(0).id == 900003, "list: the locked one first");
        String[] c10 = lastCard();
        check(c10 != null && pic("g_90000.png").equals(c10[3]), "the set's card shows the game's icon, kept the first time");
        check(until(() -> ra.imagesBusy() == 0 && gets("/Badge/90001.png") == 2, 5000, 0) && !kept("b_90001.png") && tmpFiles() == 0,
                "the missing badge asked for at the load; an answer that isn't a PNG not kept");
        check(gets("/Badge/90002.png") == 1 && gets("/Images/90000.png") == 1, "the kept ones not asked for again");
        saveList("list_refetch.json");
        sw("imagesbad", false);
        ra.achievementsJson();   // the page opened within a minute of the failure: not asked again
        Thread.sleep(300);
        check(gets("/Badge/90001.png") == 2, "not asked again within a minute of failing");
        Ra.imageRetryMs = 0;     // ... and after it
        ra.achievementsJson();
        check(until(() -> ra.imagesBusy() == 0 && kept("b_90001.png"), 5000, 0) && gets("/Badge/90001.png") == 3,
                "asked again when the page opens later: kept");
        check(ra.achievementsJson().contains("\"badge\":\"" + bdir + "/b_90001.png\""), "and on the page");
        Ra.imageRetryMs = 60000;

        // 10b. Paused, Ra.idle sends what waits. Test level 20 unlocks with the server gone (its award dropped, tried again
        // at once, dropped: rc_client waits a second); then no more frames, the server back, only Ra.idle as the pause
        // menu calls it: the award goes, Offline and Back online come from it
        cards.clear();
        events.clear();
        sw("offline", true);
        poke(LEVEL, b1(19));
        check(until(() -> hasCard("ACHIEVEMENT UNLOCKED", "Test level 20"), 5000, 1), "unlock card offline: Test level 20");
        c = cardOf("Test level 20");
        check(c != null && c[3] == null && inFont(Ra.plain(c[2])), "its card: no picture (its badge's name \"../x\" isn't one), its words in the font");
        String[] trig = eventOf(Ra.EV_TRIGGERED, "900003", null);
        check(until(() -> atLeast(2, f("a", 900003), "\"answer\": \"dropped\""), 5000, 0), "its award tried and dropped");
        sw("offline", false);
        check(idleUntil(() -> hasCard(HEAD, "Back online"), 15000), "paused, Ra.idle: card Back online");
        check(hasCard(HEAD, "Offline") && count(r("awardachievement"), f("a", 900003), f("h", 0), "\"answer\": 200") == 1,
                "card Offline before it; award 900003 through once");
        String[] back = eventOf(Ra.EV_RECONNECTED, null, null);
        check(trig != null && back != null && trig[5].equals(back[5]), "no frame run meanwhile: it was Ra.idle (frame " + (trig != null ? trig[5] : "-") + ")");
        // 10c. ... and a ping: rc_client's first, 30 seconds after the set loaded, made by Ra.idle while paused (frames
        // have run since the one before; the last frame was in 10b, a second or two after the load)
        check(idleUntil(() -> atLeast(pingsAtLoad + 1, r("ping")), 45000) && System.currentTimeMillis() - loadedAt >= 25000,
                "paused, Ra.idle: a ping, " + (System.currentTimeMillis() - loadedAt) / 1000 + " s after the set loaded");
        String lp = last(r("ping"));
        check(lp != null && lp.contains(f("g", 11248)) && lp.contains(f("h", 0)) && lp.contains(f("x", HASH1)),
                "it says game 11248, softcore, Disc 1's hash");

        // 11. The app started again: the token logs in (no password sent)
        ra.gameOver();
        int pwLogins = count(PASSWORD);
        ra = new Ra(CORE, STORE, UI, UA);
        ra.start();
        check(until(() -> ra.user == Ra.USER_IN, 5000, 0), "token login at start");
        check(count(r("login2"), f("t", "mocktoken123")) == 1 && count(PASSWORD) == pwLogins, "login2 by token, no password");

        // 12. The token refused (expired): forgotten, the player asked to log in again
        sw("badtoken", true);
        says.clear();
        ra = new Ra(CORE, STORE, UI, UA);
        ra.start();
        check(until(() -> ra.user != Ra.USER_LOGGING_IN, 5000, 0) && ra.user == Ra.USER_NONE, "expired token: logged out");
        check(prefs.get("raToken") == null, "expired token: forgotten");
        check(!says.isEmpty() && says.get(says.size() - 1).toLowerCase(java.util.Locale.ROOT).contains("log in again"),
                "menu: log in again (" + (says.isEmpty() ? "-" : says.get(says.size() - 1)) + ")");
        sw("badtoken", false);

        // 13. Log out
        ra.login("TestUser", PASSWORD.toCharArray());
        check(until(() -> ra.user == Ra.USER_IN, 5000, 0), "logged in again");
        ra.logout();
        check(ra.user == Ra.USER_NONE && prefs.get("raToken") == null && prefs.get("raUser") == null, "LOG OUT: nothing kept");
        check(says.get(says.size() - 1).equals("Logged out"), "menu: Logged out");
        check(new String(Native.raUser(), StandardCharsets.UTF_8).isEmpty(), "rc_client: no user either");

        // 14. Ra.send itself: statuses, no answer, nowhere to connect
        int[] stt = new int[1];
        byte[] b = Ra.send(url + "/nothing", "r=x", null, "SotNDual/test", stt);
        check(stt[0] == 404 && b != null && new String(b, StandardCharsets.UTF_8).contains("no such page"), "send: 404 and its body");
        sw("status503", true);
        Ra.send(url + "/dorequest.php", "r=ping", null, "SotNDual/test", stt);
        check(stt[0] == 503, "send: 503");
        sw("status503", false);
        sw("offline", true);
        b = Ra.send(url + "/dorequest.php", "r=ping", null, "SotNDual/test", stt);
        check(stt[0] == -2 && b == null, "send: dropped = -2");
        sw("offline", false);
        b = Ra.send("http://127.0.0.1:1/dorequest.php", "r=ping", null, "SotNDual/test", stt);
        check(stt[0] == -2 && b == null, "send: refused = -2");

        // 15. Over everything sent and shown
        List<String> all = requests();
        int h1c = 0, badUa = 0, pwElsewhere = 0, ctype = 0, getsElsewhere = 0, tokenInGets = 0;
        java.util.regex.Pattern uaForm = java.util.regex.Pattern.compile(
                ".*\"ua\": \"SotNDual/[0-9.]+ \\(Android [0-9.]+\\) rcheevos/12\\.3\".*");
        for (String l : all) {
            if (l.contains(f("h", 1))) h1c++;
            if ((l.contains("\"r\": \"") || l.contains("\"get\"")) && !uaForm.matcher(l).matches()
                    && !l.contains("\"ua\": \"SotNDual/test\"")) badUa++;
            if (l.contains(PASSWORD) && !l.contains(r("login2"))) pwElsewhere++;
            if (l.contains("\"r\": \"") && !l.contains("\"ctype\": \"application/x-www-form-urlencoded")) ctype++;
            if (l.contains("\"get\"") && !l.matches(".*\"get\": \"/(Badge|Images)/[0-9]+\\.png\".*")) getsElsewhere++;
            if (l.contains("\"get\"") && l.contains("mocktoken")) tokenInGets++;
        }
        check(h1c == 0, "no request asks for hardcore (h=1) (" + all.size() + " requests)");
        check(badUa == 0, "every request's User-Agent is SotNDual/<version> (Android <release>) rcheevos/12.3, the pictures' too");
        check(pwElsewhere == 0, "the password only in login2");
        check(ctype == 0, "every request form-encoded");
        check(getsElsewhere == 0 && tokenInGets == 0, "pictures: only /Badge/ and /Images/ by plain names, no token");
        int away = 0;
        synchronized (urls) { for (String u : urls) if (!u.equals(url + "/dorequest.php")) away++; }
        check(away == 0 && !urls.isEmpty(), "every request rc_client made went to the mock server (" + urls.size() + "), none to RetroAchievements.org");
        List<String> offFont = new ArrayList<String>();
        synchronized (shown) { for (String s : shown) if (!inFont(Ra.plain(s))) offFont.add(Ra.plain(s)); }
        check(offFont.isEmpty() && shown.size() > 50, "every card's and menu line's words in the font as drawn (Ra.plain), "
                + shown.size() + " lines" + (offFont.isEmpty() ? "" : ": " + offFont));
        check(!shown.contains("Set complete"), "no Set complete card all run (the core set never is)");

        System.out.println(fails == 0 ? "ALL PASS (" + checks + " checks)" : fails + " of " + checks + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
