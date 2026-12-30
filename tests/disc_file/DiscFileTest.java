package com.jack.sotndual;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/** Plain-Java test of DiscFile (no device): tests/disc_file/run.sh compiles and runs it. */
public class DiscFileTest {
    static int fails = 0;
    static File dir;
    static File put(String name, String text) throws Exception {
        File f = new File(dir, name); f.getParentFile().mkdirs();
        Files.write(f.toPath(), text.getBytes(StandardCharsets.UTF_8));
        return f;
    }
    static void check(String name, File in, File want) {
        File got = DiscFile.data(in);
        boolean ok = got.getName().equals(want.getName()) && got.isFile();
        if (!ok) fails++;
        System.out.println((ok ? "PASS " : "FAIL ") + name + (ok ? "" : "  got " + got + " want " + want));
    }
    static void is(String name, boolean ok) {
        if (!ok) fails++;
        System.out.println((ok ? "PASS " : "FAIL ") + name);
    }
    /** RoomFiles, the copies the 3D map reads */
    static void rooms() throws Exception {
        File d = new File(dir, "room3d");
        RoomFiles r = new RoomFiles(d);
        byte[] big = new byte[555000];
        new java.util.Random(7).nextBytes(big);
        byte[] flat = new byte[300000];
        is("nothing there at first", !r.has(606) && r.get(606) == null && !r.ready() && r.bytes() == 0);
        r.put(606, big);
        r.put(607, flat);
        is("a file comes back the same", java.util.Arrays.equals(r.get(606), big) && java.util.Arrays.equals(r.get(607), flat));
        is("it knows what it has", r.has(606) && r.has(607) && !r.has(608));
        is("repeating data takes less room", new File(d, "607.gz").length() < 5000);
        is("no half-written files are left", !new File(d, "606.part").exists());
        is("not ready until told", !r.ready());
        r.finish();
        is("ready once finished", r.ready());
        is("a new look at the folder sees the same", new RoomFiles(d).ready() && new RoomFiles(d).has(606));
        r.put(606, flat);
        is("writing again replaces the file", java.util.Arrays.equals(r.get(606), flat));
        Files.write(new File(d, "700.gz").toPath(), new byte[] { 1, 2, 3 });
        is("a damaged file reads as missing", r.get(700) == null);
        long before = r.bytes();
        is("it counts what's on the device", before > 0);
        r.put(611, big);
        is("the count goes up with a new file", r.bytes() > before + 500000);
        r.clear();
        is("the count goes back to nothing", r.bytes() == 0);
        is("clear leaves nothing", !d.exists() && !r.ready() && !r.has(607));
        r.put(610, flat);
        is("it can start again after a clear", java.util.Arrays.equals(r.get(610), flat));
        r.clear();
    }
    public static void main(String[] a) throws Exception {
        dir = Files.createTempDirectory("discfile").toFile();
        File bin = put("Xenogears (USA) (Disc 1).bin", "sectors");
        File chd = put("Xenogears.chd", "sectors");
        File pbp = put("Xenogears.pbp", "sectors");
        check("a .bin is itself", bin, bin);
        check("a .chd is itself", chd, chd);
        check("a .pbp can't be followed, so it's itself", pbp, pbp);
        check("a .cue with a quoted name", put("a.cue", "FILE \"Xenogears (USA) (Disc 1).bin\" BINARY\r\n  TRACK 01 MODE2/2352\r\n    INDEX 01 00:00:00\r\n"), bin);
        put("plain.bin", "sectors");
        check("a .cue with no quotes", put("b.cue", "file plain.bin binary\n  TRACK 01 MODE2/2352\n"), new File(dir, "plain.bin"));
        check("the first FILE of several", put("c.cue", "FILE \"plain.bin\" BINARY\n  TRACK 01 MODE2/2352\nFILE \"track2.bin\" BINARY\n  TRACK 02 AUDIO\n"), new File(dir, "plain.bin"));
        check("a byte-order mark in front", put("bom.cue", "\uFEFFFILE \"plain.bin\" BINARY\n"), new File(dir, "plain.bin"));
        check("other capitals than the file's", put("d.cue", "FILE \"PLAIN.BIN\" BINARY\n"), new File(dir, "plain.bin"));
        check("a Windows path in the .cue", put("e.cue", "FILE \"C:\\Games\\PSX\\plain.bin\" BINARY\n"), new File(dir, "plain.bin"));
        File sub = put("disc/inner.bin", "sectors");
        check("a sub-folder in the .cue", put("f.cue", "FILE \"disc/inner.bin\" BINARY\n"), sub);
        File missing = put("g.cue", "FILE \"gone.bin\" BINARY\n");
        check("a .cue whose .bin is gone stays the .cue, so the reader can say so", missing, missing);
        File empty = put("h.cue", "REM nothing here\n");
        check("a .cue with no FILE stays the .cue", empty, empty);
        check("an .m3u to a .cue to a .bin", put("i.m3u", "# Xenogears\n\na.cue\nh.cue\n"), bin);
        check("an .m3u straight to a .chd", put("j.m3u", "Xenogears.chd\n"), chd);
        File gone = put("k.m3u", "not there.cue\n");
        check("an .m3u to nothing stays the .m3u", gone, gone);
        File self = put("l.m3u", "l.m3u\n");
        check("an .m3u pointing at itself stops", self, self);
        put("Clone.img", "sectors");
        check("a .ccd to its .img", put("Clone.ccd", "[CloneCD]\nVersion=3\n"), new File(dir, "Clone.img"));
        File lone = put("Lone.ccd", "[CloneCD]\n");
        check("a .ccd with no .img stays the .ccd", lone, lone);
        // a whole path in a list: a disc on a card, its list on the device (0.35)
        File far = put("card/psx/SotN (USA).chd", "sectors"), list = put("m.m3u", far.getPath() + "\r\n"), cue = put("card/psx/one.cue", "FILE \"SotN (USA).chd\" BINARY\n");
        check("an .m3u with a whole path", list, far);
        check("one to a .cue somewhere else, and on from there", put("n.m3u", cue.getPath() + "\n"), far);
        check("a .cue with a whole path", put("o.cue", "FILE \"" + far.getPath() + "\" BINARY\n"), far);
        far.renameTo(new File(dir, "card/psx/away"));
        check("the disc of that list gone: the list, which is still there", list, list);
        // which tracks a .cue has (0.35)
        File two = put("set/Two.cue", "FILE \"a 1.bin\" BINARY\n  TRACK 01 MODE2/2352\nFILE \"A 2.BIN\" BINARY\n  TRACK 02 AUDIO\n"), t1 = put("set/a 1.bin", "sectors"), t2 = put("set/a 2.bin", "music"), t3 = put("set/a 3.bin", "music");
        is("a .cue has its first track and its second, whatever the capitals, and no other file", DiscFile.lists(two, t1) && DiscFile.lists(two, t2) && !DiscFile.lists(two, t3));
        is("a .cue that isn't there has none", !DiscFile.lists(new File(dir, "set/none.cue"), t1));
        File no = new File(dir, "nothing.cue");
        File got = DiscFile.data(no);
        boolean ok = got.equals(no); if (!ok) fails++;
        System.out.println((ok ? "PASS " : "FAIL ") + "a file that isn't there comes back as it was");
        rooms();
        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
