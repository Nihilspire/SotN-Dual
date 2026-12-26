package com.jack.sotndual;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

/**
 * The 3D map's room files, copied off Disc 1 on first boot so the map no longer depends on which kind of disc file was chosen.
 * One gzipped file per game file (about 122 MB in all, 226 MB unpacked), kept apart from files/gen because Link's map builder can wipe that folder.
 * "done" only appears once every room is in, and a file only gets its name once it's whole, so a build that's cut short carries on from where it was.
 * No Android in this class: tests/disc_file/run.sh tests it on the PC. The builder itself is in the menu page (assets/menu/index.html).
 */
final class RoomFiles {
    private final File dir;
    private final File done;
    private long total = -1;   // bytes(), once counted; the menu asks on every refresh

    RoomFiles(File dir) { this.dir = dir; this.done = new File(dir, "done"); }

    private File file(int i) { return new File(dir, i + ".gz"); }

    boolean has(int i) { return file(i).isFile(); }

    void put(int i, byte[] raw) throws IOException {
        total = -1;
        dir.mkdirs();
        File f = file(i), part = new File(dir, i + ".part");
        try (OutputStream o = new GZIPOutputStream(new FileOutputStream(part))) { o.write(raw); }
        if (!part.renameTo(f)) { f.delete(); if (!part.renameTo(f)) { part.delete(); throw new IOException("Could not save room file " + i); } }
    }

    /** The unpacked file, or null if it isn't there or can't be read. */
    byte[] get(int i) {
        File f = file(i);
        if (!f.isFile()) return null;
        try (GZIPInputStream in = new GZIPInputStream(new FileInputStream(f))) {
            ByteArrayOutputStream out = new ByteArrayOutputStream(1 << 18);
            byte[] b = new byte[1 << 16];
            int n;
            while ((n = in.read(b)) > 0) out.write(b, 0, n);
            return out.toByteArray();
        } catch (IOException e) { return null; }
    }

    /** Every room is in. */
    boolean ready() { return done.isFile(); }
    void finish() throws IOException { dir.mkdirs(); try (OutputStream o = new FileOutputStream(done)) { o.write(new byte[] { '1' }); } }

    /** Space taken on the device. */
    long bytes() {
        if (total < 0) { long t = 0; File[] k = dir.listFiles(); if (k != null) for (File f : k) t += f.length(); total = t; }
        return total;
    }

    void clear() { total = -1; File[] k = dir.listFiles(); if (k != null) for (File f : k) f.delete(); dir.delete(); }
}
