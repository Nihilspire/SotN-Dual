package com.jack.sotndual;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** DiscFinder on made-up storages: where it looks and in which order, what it takes and what it leaves, the .cue that goes with a .bin, and an .iso with a .cue beside it (0.35;
 *  Koudelka Dual 0.17's test, for one disc). The page reads each file's own ID after this, so another country's disc is handed over here and left there (menu_pick_test.py; tests/app's
 *  find groups do the two together, with the real disc). Run by tests/disc_find/run.sh. */
public class DiscFindTest {
    static int fails = 0, n = 0;
    static void check(String what, Object got, Object want) {
        boolean ok = want == null ? got == null : want.equals(got);
        n++;
        System.out.println((ok ? "PASS " : "FAIL ") + what + (ok ? "" : "\n     got  " + got + "\n     want " + want));
        if (!ok) fails++;
    }
    static File put(File root, String rel, long size) throws Exception {
        File f = new File(root, rel); f.getParentFile().mkdirs();
        try (RandomAccessFile r = new RandomAccessFile(f, "rw")) { r.setLength(size); }     // no room is taken: the files are holes
        return f;
    }
    static File text(File root, String rel, String s) throws Exception {
        File f = new File(root, rel); f.getParentFile().mkdirs(); Files.write(f.toPath(), s.getBytes(StandardCharsets.UTF_8)); return f;
    }
    /** a .cue with these files, a track in each */
    static File cue(File root, String rel, String... files) throws Exception {
        StringBuilder b = new StringBuilder(); int k = 0;
        for (String s : files) b.append("FILE \"").append(s).append("\" BINARY\r\n  TRACK ").append(String.format("%02d", ++k)).append(k == 1 ? " MODE2/2352\r\n" : " AUDIO\r\n").append("    INDEX 01 00:00:00\r\n");
        return text(root, rel, b.toString());
    }
    /** a .chd's header, as chdman writes it: version 5 has the disc's length at 32, 3 and 4 at 28 */
    static File chd(File root, String rel, int version, long sectors) throws Exception {
        File f = put(root, rel, 20 << 20);
        try (RandomAccessFile r = new RandomAccessFile(f, "rw")) {
            r.write("MComprHD".getBytes(StandardCharsets.US_ASCII)); r.writeInt(version == 5 ? 124 : version == 4 ? 108 : 120); r.writeInt(version);
            r.seek(version == 5 ? 32 : 28); r.writeLong(sectors * 2448);
        }
        return f;
    }
    static File tree() throws Exception { File f = Files.createTempDirectory("discfind").toFile(); trees.add(f); return f; }
    static final List<File> trees = new ArrayList<File>();
    static void del(File f) { File[] l = f.listFiles(); if (l != null) for (File g : l) del(g); f.delete(); }

    static DiscFinder.Search last;
    static List<List<File>> find(int depth, int dirs, File... roots) {
        last = new DiscFinder.Search();
        last.run(Arrays.asList(roots), depth, dirs, 20000);
        return last.take();
    }
    static List<List<File>> find(File... roots) { return find(DiscFinder.DEPTH, DiscFinder.DIRS, roots); }
    /** "psx: a.chd, b.chd | Games: c.bin": each lot with its folder */
    static String say(List<List<File>> ls) {
        StringBuilder b = new StringBuilder();
        for (List<File> l : ls) {
            if (b.length() > 0) b.append(" | ");
            b.append(l.get(0).getParentFile().getName()).append(":");
            for (int i = 0; i < l.size(); i++) b.append(i > 0 ? ", " : " ").append(l.get(i).getName());
        }
        return b.toString();
    }
    static String to(File f) { return DiscFinder.lister(f).getName(); }
    static final String ME = "Castlevania - Symphony of the Night (USA)";
    static final long BIG = 300L << 20;
    static final int LEN = 248015, T1 = 229020;     // the disc's sectors, and its first track's: the rest is one track of music
    static final long DATA = T1 * 2352L, MUSIC = (LEN - T1) * 2352L;

    public static void main(String[] a) throws Exception {
        try { all(); } finally { for (File f : trees) del(f); }
        System.out.println(fails == 0 ? "ALL PASS (" + n + ")" : fails + " FAILED of " + n);
        System.exit(fails == 0 ? 0 : 1);
    }

    static void all() throws Exception {
        // ---- the usual handheld: ROMs/psx with the disc as it really comes, and decoys round it
        File sd = tree(), app = new File(sd, "SotN"); app.mkdirs();
        put(sd, "ROMs/psx/" + ME + ".chd", BIG); text(sd, "ROMs/psx/" + ME + ".cue", "FILE \"x.bin\" BINARY\n");
        put(sd, "ROMs/psx/Xenogears (USA) (Disc 2).chd", BIG); put(sd, "ROMs/psx/Castlevania Chronicles (USA).chd", BIG); put(sd, "Games/Symphony Orchestra.iso", BIG); put(sd, "Games/Night of the Symphony.chd", BIG);
        put(sd, "Android/data/org.example/files/" + ME + ".chd", BIG);         // other apps' data: never looked in
        put(sd, ".hidden/" + ME + ".chd", BIG);
        String psx = "psx: " + ME + ".chd, " + ME + ".cue";
        check("the disc from ROMs/psx, the .chd first, nothing from Android or a hidden folder, and no other game", say(find(app, sd)), psx);
        check("the PlayStation folder is remembered for the file picker", last.likely, new File(sd, "ROMs/psx"));
        check("the end is told, and it wasn't cut short", last.over + " " + last.cut, "true false");
        check("the same storage given twice is gone through once, and one that isn't there does no harm", say(find(sd, sd, new File(sd, "nope"))), psx);
        put(sd, "SotN/SotN 1.iso", BIG);
        check("the app's own folder before the rest", say(find(app, sd)), "SotN: SotN 1.iso | " + psx);

        // ---- .cue and .bin
        File s2 = tree(); text(s2, "Games/PS1/SotN (USA).cue", "x"); put(s2, "Games/PS1/SotN (USA).bin", BIG); put(s2, "Games/PS1/SotN (USA) (Track 1).bin", BIG);
        put(s2, "Games/PS1/SotN copy.bin", BIG);
        check("a .bin is left out where its .cue is beside it, and taken where there's none", say(find(s2)), "PS1: SotN (USA).cue, SotN copy.bin");

        // ---- the second track is known only by the .cue, which the emulator finds by itself only under the .bin's own name
        File m1 = tree(); String one = ME + " (Track 1).bin", two = ME + " (Track 2).bin"; put(m1, "psx/" + one, DATA); put(m1, "psx/" + two, MUSIC); cue(m1, "psx/" + ME + ".cue", one, two);
        check("a file for each track, the usual names: the .cue alone", say(find(m1)), "psx: " + ME + ".cue");
        new File(m1, "psx/" + ME + ".cue").renameTo(new File(m1, "psx/disc.cue"));
        check("its .cue has another name: that first, and not the first track", say(find(m1)), "psx: disc.cue, " + two);
        File m2 = tree(), t1 = put(m2, "psx/track01.bin", DATA); put(m2, "psx/track02.bin", MUSIC); cue(m2, "psx/game.cue", "track01.bin", "track02.bin");
        cue(m2, "psx/a.cue", "other.bin"); put(m2, "psx/other.bin", 250000 * 2352L);
        check("found by its first track's length, with names that say nothing: its .cue, not another's", say(find(m2)), "psx: game.cue");
        put(m2, "psx/whole.bin", LEN * 2352L); check("the whole image as well, which no .cue has: after the .cue", say(find(m2)), "psx: game.cue, whole.bin");
        check("a picked first track: its .cue", DiscFinder.lister(t1), new File(m2, "psx/game.cue"));
        check("another track: the same; a .cue itself, a file that isn't there: as they are", to(new File(m2, "psx/track02.bin")) + " " + to(new File(m2, "psx/game.cue")) + " "
              + to(new File(m2, "psx/gone.bin")) + " " + DiscFinder.lister(new File("nowhere.bin")), "game.cue game.cue gone.bin nowhere.bin");
        cue(m2, "psx/track01.cue", "track01.bin"); check("two .cue files have it: the one of its own name", to(t1), "track01.cue");
        File m3 = tree(), up = put(m3, "psx/TRACK01.BIN", DATA); cue(m3, "psx/Game.CUE", "Track01.bin");
        check("other capitals in the .cue than the file's", to(up), "Game.CUE");
        File m4 = tree(), alone = put(m4, "psx/SotN.bin", LEN * 2352L); text(m4, "psx/notes.cue", "nothing in it"); cue(m4, "psx/z.cue", "other.bin");
        check("a .bin no .cue has: itself", to(alone), "SotN.bin");
        cue(m4, "far.cue", "psx/SotN.bin"); check("a .cue in another folder isn't looked for", DiscFinder.lister(alone), alone);

        // ---- an .iso and a .cue side by side: the emulator takes the .cue of an .iso's name by itself, and then can't start from a .bin; and a .cue that leads to an .iso doesn't start
        File m5 = tree(), i5 = put(m5, "psx/SotN.iso", T1 * 2048L), b5 = put(m5, "psx/SotN.bin", DATA); cue(m5, "psx/SotN.cue", "SotN.bin");
        check("an .iso beside a .cue of its name that leads to a .bin: that .cue", to(i5), "SotN.cue"); check("and the search hands over only that", say(find(m5)), "psx: SotN.cue");
        b5.renameTo(new File(m5, "psx/SotN.img")); cue(m5, "psx/SotN.cue", "SotN.img"); check("the same with an .img", to(i5), "SotN.cue");
        new File(m5, "psx/SotN.img").delete(); check("the .cue leads to nothing that's there: the .iso", to(i5), "SotN.iso");
        File m6 = tree(), i6 = put(m6, "psx/SotN.iso", T1 * 2048L), c6 = cue(m6, "psx/SotN.cue", "SotN.iso");
        check("a .cue that leads to an .iso: the .iso, whichever is picked", to(i6) + " " + to(c6), "SotN.iso SotN.iso"); check("and in the search", say(find(m6)), "psx: SotN.iso");
        c6.renameTo(new File(m6, "psx/list.cue")); check("the same when that .cue has another name", to(i6) + " " + to(new File(m6, "psx/list.cue")), "SotN.iso SotN.iso");
        File m7 = tree(); i6 = put(m7, "psx/a.iso", T1 * 2048L); put(m7, "psx/b.bin", DATA); cue(m7, "psx/b.cue", "b.bin");
        check("an .iso beside another file's .cue: itself; and both are found by their lengths, the one with the music first", to(i6) + " / " + say(find(m7)), "a.iso / psx: b.cue, a.iso");
        File m8 = tree(); put(m8, "psx/a.iso", T1 * 2048L); put(m8, "psx/a.bin", DATA); cue(m8, "psx/a.cue", "a.bin");
        check("with names that say nothing, an .iso, a .bin and a .cue of one name: the .cue, once", say(find(m8)), "psx: a.cue");

        // ---- spellings; a tiny "image"; names that say nothing
        File s3 = tree();
        put(s3, "psx/symphony_of_the_night_usa.pbp", BIG); put(s3, "psx/SYMPHONY-OF-THE-NIGHT.iso", BIG); put(s3, "psx/S.O.T.N.img", BIG); put(s3, "psx/SotN.img", 4096); put(s3, "psx/Castlevania.chd", BIG);
        put(s3, "psx/SLUS_000.67.bin", BIG); put(s3, "psx/slus-00067.chd", BIG); put(s3, "psx/SLUS_006.64.bin", BIG);
        check("small letters, _ or - or a dot between, the disc's number; a tiny file, another number and a name with neither are left", say(find(s3)),
              "psx: slus-00067.chd, S.O.T.N.img, SLUS_000.67.bin, SYMPHONY-OF-THE-NIGHT.iso, symphony_of_the_night_usa.pbp");

        // ---- another country's disc and a second copy have its name: handed over, since only its own ID says what a disc is (up to 0.34 the name alone decided)
        File s4 = tree(); for (String s : new String[] { "SotN (Japan).chd", "SotN (Disc 2).chd", "Castlevania - Symphony of the Night (Europe).chd", "SotN (2).chd" }) put(s4, "ROMs/psx/" + s, BIG);
        check("other countries' and a second copy, all by the game's name", say(find(s4)), "psx: Castlevania - Symphony of the Night (Europe).chd, SotN (2).chd, SotN (Disc 2).chd, SotN (Japan).chd");

        // ---- the name alone
        String[] nm = { ME + ".chd", "sotn.bin", "SLUS_000.67", "Castlevania [SLUS-00067].bin", "Symphony of the Night.cue", "Castlevania.chd", "Castlevania Chronicles.chd", "Wild Arms.chd", "SLUS-00437.bin", "Symphony.chd" };
        StringBuilder b = new StringBuilder(); for (String s : nm) b.append(DiscFinder.slot(s) + 1).append(' ');
        check("which names say it's the disc", b.toString().trim(), "1 1 1 1 1 0 0 0 0 0");
        check("the folder says it where the file doesn't", DiscFinder.slot(new File("/x/Symphony of the Night (USA)/EBOOT.PBP")) + " " + DiscFinder.slot(new File("/x/Castlevania/EBOOT.PBP")), "0 -1");

        // ---- by its length, whatever it's called
        File s5 = tree();
        put(s5, "psx/a.bin", LEN * 2352L); put(s5, "psx/b.iso", T1 * 2048L); chd(s5, "psx/c.chd", 5, LEN + 5); chd(s5, "psx/d.chd", 4, T1 + 3);
        put(s5, "psx/e.bin", 250000 * 2352L); chd(s5, "psx/f.chd", 5, 250000); put(s5, "psx/g.bin", LEN * 2352L + 7); put(s5, "psx/h.chd", LEN * 2352L); put(s5, "psx/notes.bin", 4096); put(s5, "psx/l.bin", MUSIC);
        put(s5, "psx/i.img", (LEN - 150) * 2352L); put(s5, "psx/j.iso", LEN * 2048L); put(s5, "psx/k.bin", DATA);
        check("a disc with another name by its length: raw, .iso, what a .chd's header says (versions 5 and 4), a first track alone; other lengths are left, the music's too", say(find(s5)),
              "psx: c.chd, d.chd, i.img, a.bin, k.bin, b.iso, j.iso");
        b.setLength(0); for (String s : new String[] { "a.bin", "b.iso", "c.chd", "d.chd", "i.img", "j.iso", "k.bin", "e.bin", "f.chd", "g.bin", "h.chd", "l.bin" }) b.append(DiscFinder.byLength(new File(s5, "psx/" + s)) + 1).append(' ');
        check("and one by one", b.toString().trim(), "1 1 1 1 1 1 1 0 0 0 0 0");
        // the page takes a kind it can't look into only when a name says it's the disc, never on its length alone
        b.setLength(0); for (File f : new File[] { new File(s5, "psx/a.bin"), new File(s5, "psx/d.chd"), new File("/x/SotN.pbp"), new File("/x/SotN/EBOOT.PBP"), new File("/x/psx/EBOOT.PBP") })
            b.append(DiscFinder.slot(f)).append(DiscFinder.named(f) ? "named " : " ");
        check("the length alone makes it the disc, but not by name", b.toString().trim(), "0 0 0named 0named -1");
        put(s5, "psx/" + ME + ".chd", BIG);
        check("one that says so comes before them, as a lot of its own", say(find(s5)), "psx: " + ME + ".chd | psx: c.chd, d.chd, i.img, a.bin, k.bin, b.iso, j.iso");

        // ---- folders: one that says the game makes its files ours; one named like a file; .m3u
        File s6 = tree(); put(s6, "Symphony of the Night/disc.bin", BIG); put(s6, "Symphony of the Night/extra/track 1.img", BIG); put(s6, "PlayStation/SotN (USA)/EBOOT.PBP", BIG);
        check("files with other names in folders called Symphony of the Night, and in one below", say(find(s6)), "Symphony of the Night: disc.bin | SotN (USA): EBOOT.PBP | extra: track 1.img");
        File s7 = tree(); put(s7, "ROMs/psx/SotN (USA).m3u/SotN (USA).chd", BIG);
        check("a folder that's named like an .m3u (ES-DE)", say(find(s7)), "SotN (USA).m3u: SotN (USA).chd");
        File s8 = tree(); put(s8, "ROMs/psx/.discs/one.chd", BIG); put(s8, "ROMs/psx/tiny.chd", 10);
        text(s8, "ROMs/psx/SotN.m3u", "\uFEFF# the disc\r\n.discs\\one.chd\r\n.discs/gone.chd\r\ntiny.chd\r\n\r\n");
        check("the file an .m3u of its name lists, in a hidden folder too; what isn't there or isn't a disc is left", say(find(s8)), ".discs: one.chd");

        // ---- the order of folders: a card full of other things doesn't keep it from the PlayStation folder
        File big = tree(); int made = 0;
        for (int i = 0; i < 40; i++) for (int k = 0; k < 12; k++) { new File(big, "Artwork " + i + "/set " + k).mkdirs(); made += k == 0 ? 2 : 1; }
        for (int i = 0; i < 300; i++) put(big, "ROMs/snes/game " + i + ".sfc", 10);
        put(big, "ROMs/psx/one disc/" + ME + ".chd", BIG);
        check("a card with " + made + " other folders: found within the first ten", say(find(DiscFinder.DEPTH, 10, new File(big, "none"), big)), "one disc: " + ME + ".chd");
        check("and that search says it was cut short, after ten", last.cut + " " + last.dirs, "true 10");
        find(big); check("a whole one says it wasn't, and how many folders there were", last.cut + " " + last.dirs, "false " + (made + 5));
        b.setLength(0);
        for (String s : new String[] { "Symphony of the Night", "SLUS-00067", "psx", "PS1", "Sony - PlayStation", "PlayStation 2", "PSP", "Castlevania", "ROMs", "Games", "Emulation", "Download", "downloaded_media", "Pictures", "Movies", "Books" }) b.append(DiscFinder.rank(s, 2)).append(' ');
        check("how soon each kind of folder is looked into", b.toString().trim(), "0 0 1 1 1 3 3 3 2 2 2 2 5 5 5 3");

        // ---- how deep
        File s9 = tree(); put(s9, "1/2/3/4/5/6/7/8/SotN.chd", BIG);
        check("eight folders down is too deep", say(find(s9)), "");
        put(s9, "1/2/3/4/5/6/7/SotN (USA).chd", BIG);
        check("seven is found", say(find(s9)), "7: SotN (USA).chd");

        // ---- a card beside the device's storage; a packed disc
        File in = tree(), card = tree(); put(card, "roms/psx/" + ME + ".chd", BIG); put(in, "Download/" + ME + ".7z", BIG); put(in, "Download/Symphony of the Night Dual 0.34 source.zip", 18 << 20);
        check("the disc from the card", say(find(in, card)), "psx: " + ME + ".chd");
        check("a packed disc is noticed", last.packed, ME + ".7z");
        File z = tree(); put(z, "Download/Symphony of the Night Dual 0.34 source.zip", 18 << 20); put(z, "Download/Xenogears.zip", BIG); find(z); check("a small .zip isn't one, nor is another game's", last.packed, null);

        // ---- called off
        DiscFinder.Search st = new DiscFinder.Search(); st.stop = true; st.run(Arrays.asList(sd), 7, 100, 1000);
        check("one that's called off finds nothing and ends", st.take().size() + " " + st.over + " " + st.dirs, "0 true 0");
        DiscFinder.Search t0 = new DiscFinder.Search(); t0.run(Arrays.asList(sd), 7, 100, -1); check("one whose time is up says so", t0.over + " " + t0.cut, "true true");

        // ---- a card that goes out during a search, or comes in
        File top = tree(), c1 = new File(top, "1234-5678"), c2 = new File(top, "1234-5678b"), own = new File(top, "own");
        for (File f : new File[] { c1, c2, own }) put(f, (f == c1 ? "one" : f == c2 ? "two" : "own") + "/SotN.chd", BIG);
        DiscFinder.Search g = new DiscFinder.Search(); g.leave(c1); g.run(Arrays.asList(own, c1, c2), 7, 1000, 20000);
        check("a card that's going: nothing on it is looked at; one whose name begins alike is", say(g.take()) + " / " + g.dirs, "own: SotN.chd | two: SotN.chd / 4");
        g = new DiscFinder.Search(); g.run(Arrays.asList(own, c1), 7, 1000, 20000); g.leave(c1);
        check("found before it went, and not handed over yet: not any more", say(g.take()), "own: SotN.chd");
        g = new DiscFinder.Search(); boolean in1 = g.also(c1); g.run(Arrays.asList(own), 7, 1000, 20000);
        check("one that comes in is looked through as well", in1 + " " + say(g.take()), "true own: SotN.chd | one: SotN.chd");
        check("after the end it isn't taken in: a new search is wanted", g.over + " " + g.also(c1), "true false");
        g = new DiscFinder.Search(); g.leave(c1); g.leave(c1); g.also(c1); g.run(Arrays.asList(own), 7, 1000, 20000);
        check("gone and back: looked through", say(g.take()), "own: SotN.chd | one: SotN.chd");
        g = new DiscFinder.Search(); g.stop = true; check("nor by one that was called off", g.also(c1), false);
        // while it really runs: a big storage beside it, the card out and in again in the middle
        final File wide = tree(), w1 = c1; for (int i = 0; i < 60; i++) for (int j = 0; j < 40; j++) new File(wide, "a" + i + "/b" + j).mkdirs();
        String again = "the search was over too soon";
        for (int go = 0; go < 9 && again.startsWith("the"); go++) {
            final DiscFinder.Search r = new DiscFinder.Search(); int twice = 0;
            Thread th = new Thread(new Runnable() { public void run() { r.run(Arrays.asList(w1, wide), 7, 100000, 20000); } }); th.start();
            while (r.dirs < 100 && !r.over) Thread.yield();
            r.leave(c1); r.take(); if (!r.also(c1)) continue;
            th.join(20000); for (List<File> l : r.take()) for (File f : l) if (f.getPath().startsWith(c1.getPath() + "/")) twice++;
            again = "" + twice;
        }
        check("out and in again in the middle of a search: its disc is found a second time", again, "1");
    }
}
