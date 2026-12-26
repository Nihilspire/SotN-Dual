package com.jack.sotndual;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.file.Files;
import java.util.Arrays;

/**
 * The upgrade to four slots (0.48, Dual Playbook 12's "Test it"): over states/ as 0.47 leaves it (slots 1 to 8 with pictures, the
 * quick state, the resume state), SlotFiles.dropOld removes slots 5 to 8 and their pictures and touches nothing else; a second run
 * finds nothing. And the note beside a state that says which disc was booted first.  Run with run.sh.
 */
public class SlotFilesTest {
    static int fails = 0;
    static void check(String name, boolean ok) { System.out.println((ok ? "PASS " : "FAIL ") + name); if (!ok) fails++; }
    static void put(File f, String s) throws Exception { try (FileOutputStream o = new FileOutputStream(f)) { o.write(s.getBytes("UTF-8")); } }

    /** The date CONTINUE and the slots show: on the Retroid Pocket Duo a state written over an old one can keep the old one's date,
     *  while its picture and note get the right one (Dual Playbook 12). */
    static void dates(File dir) throws Exception {
        File s = SlotFiles.state(dir, 2), p = SlotFiles.picture(s), n = SlotFiles.note(s);
        long old = 1700000000000L, late = 1790000000000L;
        s.setLastModified(old); p.setLastModified(late); n.delete();
        check("a state older than its picture shows the picture's time", SlotFiles.savedAt(s) == late);
        p.delete();
        check("a state with no picture or note shows its own", SlotFiles.savedAt(s) == old);
        put(n, "{}"); n.setLastModified(late);
        check("a state older than its note shows the note's time", SlotFiles.savedAt(s) == late);
        s.setLastModified(late); n.setLastModified(old);
        check("a state newer than its note shows its own", SlotFiles.savedAt(s) == late);
        s.setLastModified(old); SlotFiles.stamp(s);
        check("stamp gives a state today's date", Math.abs(System.currentTimeMillis() - s.lastModified()) < 60000);
    }

    public static void main(String[] a) throws Exception {
        File dir = Files.createTempDirectory("slots").toFile();
        String[] keep = new String[12];
        int k = 0;
        for (int i = 1; i <= 8; i++) { put(new File(dir, "SotN.slot" + i + ".state"), "state " + i); put(new File(dir, "SotN.slot" + i + ".jpg"), "pic " + i); }
        for (String n : new String[] { "quick", "resume" }) { put(new File(dir, "SotN." + n + ".state"), n); put(new File(dir, "SotN." + n + ".jpg"), n + " pic"); }
        put(new File(dir, "SotN.resume.json"), "{\"disc\":1}");
        put(new File(dir, "SotN.slot6.state.part"), "half");
        long t = System.currentTimeMillis() - 86400000L;
        for (File f : dir.listFiles()) f.setLastModified(t);
        String[] before = dir.list(); Arrays.sort(before);

        int gone = SlotFiles.dropOld(dir);
        String[] after = dir.list(); Arrays.sort(after);
        check("slots 5 to 8 and their pictures are gone (9 files, a half-written one too): " + gone, gone == 9);
        boolean none = true;
        for (String n : after) for (int i = 5; i <= 8; i++) if (n.startsWith("SotN.slot" + i + ".")) none = false;
        check("nothing of slots 5 to 8 is left", none);
        boolean same = true;
        for (int i = 1; i <= 4; i++) {
            File s = new File(dir, "SotN.slot" + i + ".state"), p = new File(dir, "SotN.slot" + i + ".jpg");
            same &= s.isFile() && new String(Files.readAllBytes(s.toPath()), "UTF-8").equals("state " + i) && s.lastModified() == t / 1000 * 1000 | s.lastModified() == t;
            same &= p.isFile() && new String(Files.readAllBytes(p.toPath()), "UTF-8").equals("pic " + i);
        }
        check("slots 1 to 4 and their pictures are untouched", same);
        File q = new File(dir, "SotN.quick.state"), r = new File(dir, "SotN.resume.state");
        check("the quick state and the resume state (and their pictures and note) are untouched",
              q.isFile() && new String(Files.readAllBytes(q.toPath()), "UTF-8").equals("quick") && new File(dir, "SotN.quick.jpg").isFile()
              && r.isFile() && new File(dir, "SotN.resume.jpg").isFile() && new File(dir, "SotN.resume.json").isFile());
        check(before.length + " files before, " + after.length + " after: only those 9 went", after.length == before.length - 9);
        check("a second start finds nothing to do", SlotFiles.dropOld(dir) == 0);

        File s1 = SlotFiles.state(dir, 1);
        check("a slot from 0.47 (no note) boots the default disc", SlotFiles.boot(s1, 0) == 0 && SlotFiles.boot(s1, 1) == 1);
        check("the note is written beside the state, under its name", SlotFiles.writeNote(s1, 1, 0) && new File(dir, "SotN.slot1.json").isFile());
        check("and read back: booted Disc 2 first", SlotFiles.boot(s1, 0) == 1);
        SlotFiles.writeNote(s1, 0, 1);
        check("booted Disc 1 first, then swapped to Disc 2", SlotFiles.boot(s1, 1) == 0);
        check("the resume note from 0.47 ({\"disc\":1}, no boot) gives the default", SlotFiles.boot(r, 1) == 1 && SlotFiles.boot(r, 0) == 0);
        put(SlotFiles.note(s1), "{\"boot\":7}");
        check("a note with a disc that can't be gives the default", SlotFiles.boot(s1, 0) == 0);
        put(SlotFiles.note(s1), "not json");
        check("a broken note gives the default", SlotFiles.boot(s1, 1) == 1);

        dates(dir);

        for (File f : dir.listFiles()) f.delete();
        dir.delete();
        System.out.println(fails == 0 ? "ALL PASS" : fails + " FAILED");
        System.exit(fails == 0 ? 0 : 1);
    }
}
