package com.jack.sotndual;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.io.RandomAccessFile;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.regex.Pattern;

/**
 * Finding the disc (0.35: Koudelka Dual 0.17's search, for a game of one disc). By itself while no disc is there, or by FIND MY DISC.
 *
 * It goes through every storage it's given, the likeliest folders first: those that say Symphony of the Night, then the PlayStation ones, then ROMs and Games and the
 * like, then the rest, pictures and music last. (Up to 0.34 it went four folders deep and by the file's own name only.) A disc image counts when its name, or its
 * folder's, says Symphony of the Night or has the disc's number; an .m3u is opened for the files it lists; and whatever it's called, an image counts when it's as
 * long as the disc. That is only a guess: the menu page reads each file's own ID before it's chosen (index.html, findLoop), and stops the search when it has the
 * disc. So files come out as they're found, a folder at a time, the best first. Plain Java: tests/disc_find runs it on made-up storages.
 */
final class DiscFinder {
    // ---------------------------------------------------------------- this game's own: the rest of the file is the same for any game of one disc
    static final int DISCS = 1;
    private static final String[] WORDS = { "symphonyofthenight", "sotn" };
    /** the disc's number: letters and digits only, as plain() leaves them */
    private static final String[] SERIALS = { "slus00067" };
    /** The disc's length in sectors (tests/disc_find/lengths.js), whole; then its first track alone, as in a set with a file for every track. And how far off a copy may
     *  be: some leave out the last seconds or add some, and a .chd rounds every track up a little */
    private static final int[] SECTORS = { 248015,   229020 };
    private static final int NEAR = 300;
    /** Another game with this one's name in its own, on the name in small letters: none is known, so this never matches */
    private static final Pattern NOT = Pattern.compile("(?!)");

    // ---------------------------------------------------------------- the same everywhere
    /** disc images, best first: an .iso of this game has no music, and the pages can't look into a .pbp. A .bin only when no .cue beside it has it */
    static final String[] EXT = { ".chd", ".cue", ".img", ".bin", ".iso", ".pbp" };
    /** a disc in one of these has to be unpacked first */
    static final String[] PACKED = { ".zip", ".7z", ".rar" };
    static final int DEPTH = 7, DIRS = 20000;
    static final long MILLIS = 60000;
    private static final long MIN_IMAGE = 1 << 20;   // anything but a .cue under 1 MB isn't a disc image
    private static final long MIN_PACKED = 50 << 20;  // and a .zip under 50 MB isn't a disc (this app's own source is one)
    /** kinds of file no folder is named like: what a ROM collection is full of. They needn't be looked at one by one */
    private static final Set<String> FILES = new HashSet<String>(Arrays.asList((".chd .cue .bin .iso .img .pbp .ecm .ccd .sub .mdf .mds .m3u .zip .7z .rar .gz .xz .zst .rvz .gcz .wbfs .wua .cso .ciso .zso .gdi .cdi .cci .cxi .cia .3ds"
            + " .nds .dsi .gba .agb .gb .gbc .sgb .nes .fds .unf .unif .sfc .smc .fig .swc .bs .st .n64 .z64 .v64 .ndd .vb .min .nsp .xci .nro .nca .wad .dol .elf .self .pkg .vpk .md .gen .smd .68k .sms .gg .sg .32x .pce .sgx .ws .wsc .ngp .ngc .npc .a26 .a52"
            + " .a78 .lnx .j64 .jag .col .int .vec .adf .ipf .hdf .lha .dsk .tap .tzx .z80 .sna .d64 .t64 .crt .prg .rom .mx1 .mx2 .cas .swf .jar .apk .apks .xapk .obb .so .dex .srm .sav .save .state .sra .eep .fla .mpk .mcr .mcd .mc .gme .psv .vmp .dsv"
            + " .png .jpg .jpeg .webp .gif .bmp .svg .ico .tga .dds .heic .raw .psd .mp4 .mkv .webm .avi .mov .3gp .m4v .ts .mp3 .ogg .oga .opus .wav .flac .m4a .aac .mid .midi .wma .txt .xml .json .cfg .conf .ini .opt .lpl .db .dat .log .csv .htm .html .js"
            + " .css .md5 .sha1 .nfo .pdf .doc .docx .epub .cbz .cbr .srt .cht .ips .bps .ups .xdelta .ppf .slang .slangp .glsl .glslp .cg .cgp .shader .frag .vert .inc .h .c .py .sh .bak .tmp .part .ttf .otf .pak .obj .fnt .info .url .lnk .exe .dll .bat .iss").split(" ")));

    private DiscFinder() {}

    // ---- what a name says
    private static String low(String s) { return s.toLowerCase(Locale.US); }
    /** its letters and digits only: "SLUS_000.67" and "slus-00067" are the same */
    private static String plain(String s) { return low(s).replaceAll("[^a-z0-9]", ""); }
    static String ext(String name) { int i = name.lastIndexOf('.'); return i > 0 ? low(name.substring(i)) : ""; }
    private static int in(String[] a, String s) { for (int i = 0; i < a.length; i++) if (a[i].equals(s)) return i; return -1; }

    private static boolean number(String name) { String n = plain(name); for (String s : SERIALS) if (n.contains(s)) return true; return false; }
    /** it's the name of another game that has this one's in it, and hasn't this one's number */
    static boolean other(String name) { return NOT.matcher(low(name)).find() && !number(name); }
    /** it says the game, or has its disc's number */
    static boolean says(String name) {
        if (number(name)) return true;
        String n = plain(name);
        for (String s : WORDS) if (n.contains(s)) return !other(name);
        return false;
    }

    /** 0, the disc, by the name, or -1 when the name doesn't say. The file's own ID has the last word where it can be read. */
    static int slot(String name) { return says(name) ? 0 : -1; }

    /** a file whose name says it, or whose folder's does where its own says nothing ("Symphony of the Night/EBOOT.PBP") */
    static boolean named(File f) { return !other(f.getName()) && (says(f.getName()) || f.getParentFile() != null && says(f.getParentFile().getName())); }

    /** the same as slot(name) for a file: by what the names say, and by its length where they say nothing */
    static int slot(File f) { return other(f.getName()) ? -1 : named(f) ? 0 : byLength(f); }

    /** 0 when an image is as long as the disc, else -1: 2352 bytes a sector (.bin, .img), 2048 (.iso), and a .chd's own header says how long the disc in it is. */
    static int byLength(File f) {
        String x = ext(f.getName());
        long n = f.length();
        if (n < MIN_IMAGE) return -1;
        if (x.equals(".chd")) {
            byte[] h = new byte[40];
            try (RandomAccessFile r = new RandomAccessFile(f, "r")) { r.readFully(h); } catch (Exception e) { return -1; }
            if (h[0] != 'M' || h[1] != 'C' || h[7] != 'D') return -1;
            n = 0;
            for (int i = h[15] == 5 ? 32 : 28, k = 0; k < 8; k++) n = n << 8 | h[i + k] & 255;
            return n % 2448 == 0 ? near(n / 2448) : -1;
        }
        if (!x.equals(".bin") && !x.equals(".img") && !x.equals(".iso")) return -1;
        int s = n % 2352 == 0 ? near(n / 2352) : -1;
        return s < 0 && n % 2048 == 0 ? near(n / 2048) : s;
    }
    private static int near(long sectors) { for (int s : SECTORS) if (Math.abs(sectors - s) <= NEAR) return 0; return -1; }

    /** how soon a folder is looked into: 0 it says the game, 1 PlayStation, 2 ROMs, games, downloads, 3 any other, 5 pictures, music and what emulators keep */
    static int rank(String folder, int parent) {
        if (says(folder)) return 0;
        String n = plain(folder);
        if (n.equals("ps") || n.startsWith("psx") || n.startsWith("ps1") || n.startsWith("psone") || n.contains("playstation") && !n.matches(".*playstation(2|3|4|5|portable|vita).*")) return 1;
        if (n.contains("rom") && !n.contains("cdrom") || n.contains("game") || n.startsWith("emu") || n.startsWith("retro") || n.startsWith("download") && !n.contains("media") || n.startsWith("iso") || n.startsWith("disc") || n.startsWith("disk")) return 2;
        if (n.matches("dcim|pictures|music|movies|podcasts|ringtones|alarms|notifications|audiobooks|recordings|screenshots|videos?|images?|photos?|media|downloadedmedia|downloadedimages|boxart|covers|manuals|thumbnails|textures?|shaders?|overlays?|borders|cheats|saves?|savefiles|states|savestates|bios|system|cache|logs?|backups?")) return 5;
        return parent >= 5 ? 5 : parent <= 1 ? parent + 1 : 3;
    }

    private static boolean image(File f, String x) { return in(EXT, x) >= 0 && f.isFile() && (x.equals(".cue") || f.length() >= MIN_IMAGE); }

    /** What the emulator is given for an image that was picked or found: mostly the file itself.
     *  A .bin that a .cue beside it has, as its first track or any other, goes by that .cue, whatever either is called: the disc's second track is known only there.
     *  With an .iso the two side by side matter (tried on the core for 0.35). One beside a .cue of its name that leads to a .bin doesn't start: the emulator takes that .cue by
     *  itself, and then reads the .bin as if it were the .iso. So there it's the .cue. And a .cue that leads to an .iso doesn't start, but the .iso does. So there it's the .iso. */
    static File lister(File f) {
        File dir = f.getParentFile();
        String n = f.getName(), x = ext(n);
        if (dir == null) return f;
        if (x.equals(".cue")) { File d = DiscFile.data(f); return ext(d.getName()).equals(".iso") ? d : f; }
        if (!x.equals(".bin") && !x.equals(".iso")) return f;
        File own = new File(dir, n.substring(0, n.length() - 4) + ".cue");
        if (x.equals(".iso")) { String to = ext(DiscFile.data(own).getName()); return to.equals(".bin") || to.equals(".img") ? own : f; }
        if (DiscFile.lists(own, f)) return own;                                                      // the usual one first: a folder can hold a thousand
        String[] names = dir.list();
        if (names == null) return f;
        Arrays.sort(names);
        for (String s : names) if (ext(s).equals(".cue") && DiscFile.lists(new File(dir, s), f)) return new File(dir, s);
        return f;
    }

    /** The disc images an .m3u lists (some keep the discs themselves in a hidden folder). */
    static List<File> listed(File m3u) {
        List<File> l = new ArrayList<File>();
        if (m3u.length() > 65536) return l;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(m3u), "UTF-8"))) {
            String s;
            while ((s = r.readLine()) != null && l.size() < 16) {
                s = s.replace("\uFEFF", "").trim().replace('\\', '/');
                if (s.isEmpty() || s.startsWith("#")) continue;
                File f = s.startsWith("/") ? new File(s) : new File(m3u.getParentFile(), s);
                if (!other(f.getName()) && image(f, ext(f.getName())) && !l.contains(f)) l.add(f);
            }
        } catch (Exception ignored) {}
        return l;
    }

    /** One folder's files as they should be tried: the best kind first, and of a kind the ones that say the game; a .bin that a .cue beside it has is left out. */
    static List<File> order(List<File> in) {
        List<File> l = new ArrayList<File>();
        final Map<File, Integer> at = new HashMap<File, Integer>();
        for (File f : in) {
            boolean had = false;
            if (ext(f.getName()).equals(".bin")) for (File c : in)
                if (ext(c.getName()).equals(".cue") && low(f.getName()).startsWith(low(c.getName().substring(0, c.getName().length() - 4)))) had = true;
            if (!had) { l.add(f); at.put(f, in(EXT, ext(f.getName())) * 8 + (slot(f) & 7)); }  // one that says nothing (-1) last of its kind
        }
        Collections.sort(l, new Comparator<File>() { public int compare(File a, File b) {
            int x = at.get(a) - at.get(b);
            return x != 0 ? x : a.getPath().compareToIgnoreCase(b.getPath());
        } });
        return l;
    }

    /** One search: run() goes through the storages on a thread of its own, take() hands out what's been found so far, stop ends it. */
    static final class Search {
        volatile boolean stop, over, cut;   // it was called off, it has ended, it ended because its time was up
        volatile int dirs;                  // folders looked through
        volatile String packed;             // the game's disc in a .zip, .7z or .rar
        volatile File likely;               // the first PlayStation folder: a good place to open the file picker
        boolean asked;                      // FIND MY DISC, not the start
        int number;                         // which search of this run of the app's it is
        volatile boolean told;              // the page has heard the end of it
        private final ArrayList<List<File>> out = new ArrayList<List<File>>();
        private final PriorityQueue<Dir> q = new PriorityQueue<Dir>();
        private final HashSet<String> seen = new HashSet<String>();
        private final ArrayList<File> more = new ArrayList<File>();                            // storages that came in while it runs (also)
        private final CopyOnWriteArrayList<String> off = new CopyOnWriteArrayList<String>();   // and those that are going (leave)
        private int n, deep;
        private long until;

        private static final class Dir implements Comparable<Dir> {
            final File f; final int rank, depth, n; final boolean maybe, ours;
            Dir(File f, int rank, int depth, int n, boolean maybe, boolean ours) { this.f = f; this.rank = rank; this.depth = depth; this.n = n; this.maybe = maybe; this.ours = ours; }
            public int compareTo(Dir o) { return rank != o.rank ? rank - o.rank : depth != o.depth ? depth - o.depth : n - o.n; }
        }

        void run(List<File> roots, int maxDepth, int maxDirs, long maxMillis) {
            until = System.nanoTime() + maxMillis * 1000000L;
            deep = maxDepth;
            for (File r : roots) if (r != null) q.add(new Dir(r, 2, 0, n++, true, says(r.getName())));
            Dir d;
            while ((d = next(maxDirs, maxMillis)) != null) {
                try { look(d); } catch (RuntimeException ignored) {}                       // a card pulled out in the middle
            }
            q.clear(); seen.clear();
        }

        /** The next folder. None left, called off or out of time: it's over, and also() knows. */
        private synchronized Dir next(int maxDirs, long maxMillis) {
            for (File r : more) {
                String key;
                try { key = r.getCanonicalPath(); } catch (Exception e) { key = r.getAbsolutePath(); }
                for (Iterator<String> i = seen.iterator(); i.hasNext(); ) { String s = i.next(); if (s.equals(key) || s.startsWith(key + "/")) i.remove(); }   // it was in before, went out and came back
                q.add(new Dir(r, 2, 0, n++, true, says(r.getName())));
                until = System.nanoTime() + maxMillis * 1000000L;
            }
            more.clear();
            Dir d = stop ? null : q.poll();
            if (d != null && (dirs >= maxDirs || System.nanoTime() > until)) { cut = true; d = null; }
            if (d == null) over = true;
            return d;
        }

        /** A card that's going out: from now on nothing on it is looked at or handed out, since a file open there would have Android end the app. */
        synchronized void leave(File top) { off.add(top.getPath() + "/"); }
        /** A card that has come in: it's looked through as well. False when the search has ended. */
        synchronized boolean also(File top) {
            if (over || stop) return false;
            while (off.remove(top.getPath() + "/")) {}
            more.add(top);
            return true;
        }
        private boolean left(File f) { for (String o : off) if ((f.getPath() + "/").startsWith(o)) return true; return false; }

        private void look(Dir d) {
            if (left(d.f) || d.maybe && !d.f.isDirectory()) return;
            String key;
            try { key = d.f.getCanonicalPath(); } catch (Exception e) { key = d.f.getAbsolutePath(); }
            if (!seen.add(key)) return;
            String[] names = d.f.list();
            dirs++;
            if (names == null) return;
            if (likely == null && d.rank == 1 && names.length > 0) likely = d.f;
            Arrays.sort(names);
            List<File> hits = new ArrayList<File>(), rest = new ArrayList<File>();
            for (String s : names) {
                if (stop || left(d.f)) return;
                if (s.startsWith(".") || s.equals("Android") || s.equals("LOST.DIR") || s.equals("System Volume Information") || s.equals("$RECYCLE.BIN")) continue;
                String x = ext(s);
                boolean k = says(s), ours = (k || d.ours) && !other(s);                      // another game (NOT) isn't ours in a folder of this one's name either
                File f = new File(d.f, s);
                if (ours) {
                    if (image(f, x)) { File c = x.equals(".bin") && byLength(f) < 0 ? f : lister(f); if (!hits.contains(c)) hits.add(c); continue; }
                    if (x.equals(".m3u") && f.isFile()) { for (File m : listed(f)) if (!hits.contains(m)) hits.add(m); continue; }
                    if (packed == null && in(PACKED, x) >= 0 && f.isFile() && f.length() >= MIN_PACKED) packed = s;
                } else if (in(EXT, x) >= 0 && !other(s)) rest.add(f);
                if (d.depth >= deep) continue;
                // a folder can be named like a file ("SotN.m3u" with the disc in it), so a name that says the game is always looked at; one with an ending nobody
                // knows comes last of all, and one that a ROM has isn't looked at: a big collection has tens of thousands
                if (k) { if (f.isDirectory()) q.add(new Dir(f, 0, d.depth + 1, n++, false, true)); }
                else if (FILES.contains(x)) continue;
                else if (x.isEmpty() || !x.matches(".*[a-z].*") || x.indexOf(' ') >= 0 || x.length() > 6) { if (f.isDirectory()) q.add(new Dir(f, rank(s, d.rank), d.depth + 1, n++, false, ours)); }
                else q.add(new Dir(f, 6, d.depth + 1, n++, true, ours));
            }
            hand(hits);
            hits = new ArrayList<File>();                                                   // then the images with other names, by their length
            for (File f : rest) { if (stop || left(f)) return; if (byLength(f) < 0) continue; File c = lister(f); if (!hits.contains(c)) hits.add(c); }
            hand(hits);
        }
        private void hand(List<File> l) { if (!l.isEmpty()) { l = order(l); synchronized (this) { out.add(l); } } }

        /** What's been found since the last time, a list for each folder. Ask over first: what was found before the end is then in here. */
        synchronized List<List<File>> take() {
            List<List<File>> l = new ArrayList<List<File>>();
            for (List<File> g : out) if (!left(g.get(0))) l.add(g);
            out.clear();
            return l;
        }
    }
}
