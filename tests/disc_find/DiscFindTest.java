package com.jack.sotndual;

import java.io.File;
import java.io.RandomAccessFile;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.List;

/** DiscFinder on made-up storage trees (0.32): where it looks, what it takes, what it leaves. Run by tests/disc_find/run.sh. */
public class DiscFindTest {
    static int fails = 0;
    static void check(String what, Object got, Object want) {
        boolean ok = want == null ? got == null : want.equals(got);
        System.out.println((ok ? "PASS " : "FAIL ") + what + (ok ? "" : "   got " + got + ", want " + want));
        if (!ok) fails++;
    }
    static File put(File root, String rel, long size) throws Exception {
        File f = new File(root, rel); f.getParentFile().mkdirs();
        try (RandomAccessFile r = new RandomAccessFile(f, "rw")) { r.setLength(size); }
        return f;
    }
    static String name(String p) { return p == null ? null : new File(p).getParentFile().getName() + "/" + new File(p).getName(); }
    static File tree() throws Exception { return Files.createTempDirectory("discfind").toFile(); }
    static String find(File... roots) { List<File> L = Arrays.asList(roots); return DiscFinder.find(L, 4, 4000, 4000); }
    static final long BIG = 300L << 20;

    public static void main(String[] a) throws Exception {
        File sd = tree(), app = new File(sd, "SotN");
        put(sd, "Castlevania Chronicles.chd", BIG);
        put(sd, "Symphony Orchestra.iso", BIG);
        put(sd, "SotN (Japan).chd", BIG);
        put(sd, "SotN (Disc 2).chd", BIG);
        put(sd, "NotSotN.chd", BIG);
        put(sd, "Android/data/SotN.chd", BIG);
        put(sd, ".hidden/SotN.chd", BIG);
        put(sd, "SotN.m3u", 100);
        put(sd, "SotN (Track 1).bin", BIG);
        put(sd, "SotN.iso", 100);
        check("ignore decoys, hidden folders and wrong regions", find(sd), null);
        put(sd, "ROMs/psx/Castlevania - Symphony of the Night (USA).cue", 120);
        check("real cue name", name(find(sd)), "psx/Castlevania - Symphony of the Night (USA).cue");
        put(sd, "ROMs/psx/SotN.chd", BIG);
        check("prefer CHD", name(find(sd, sd)), "psx/SotN.chd");
        put(app, "SLUS_000.67.pbp", BIG);
        check("app folder first", name(find(app, sd)), "SotN/SLUS_000.67.pbp");
        File deep = tree();
        put(deep, "1/2/3/4/5/SotN.iso", BIG);
        check("depth limit", find(deep), null);
        put(deep, "1/2/3/4/Symphony_of_the_Night.iso", BIG);
        check("SD card at depth four", name(find(tree(), deep)), "4/Symphony_of_the_Night.iso");

        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
