package com.jack.sotndual;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;

/** Use the same filesystem for staging and replacement. Never delete the previous save to retry. */
final class SaveFiles {
    private SaveFiles() {}

    static void replace(File target, byte[] bytes) throws IOException {
        File temp = File.createTempFile("sotn-", ".part", target.getParentFile());
        try {
            try (FileOutputStream out = new FileOutputStream(temp)) {
                out.write(bytes);
                out.getFD().sync();
            }
            if (!temp.renameTo(target)) throw new IOException("Could not replace " + target.getName());
        } finally {
            temp.delete();
        }
    }

    static void backup(File dir, byte[] bytes) throws IOException {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("Cannot make backup folder");
        File backup = File.createTempFile("SotN-" + System.currentTimeMillis() + "-", ".srm", dir);
        try { replace(backup, bytes); }
        catch (IOException ex) { backup.delete(); throw ex; }
    }

    /** A synchronous leave save invalidates any older queued snapshot under the same lock. */
    static final class Resume {
        private long generation;
        synchronized long capture() { return ++generation; }
        synchronized boolean current(long token) { return generation == token; }
    }
}
