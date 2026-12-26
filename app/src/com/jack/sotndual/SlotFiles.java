package com.jack.sotndual;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Save-state files in states/ (no Android in here, so tests/slot_files runs it on the PC).
 * SotN.slotN.state for SLOT 1-4, each with its picture (.jpg) and, from 0.48, a note (.json) beside it under the same name.
 * SotN.quick.state (the quick save and load hotkeys) and SotN.resume.state (CONTINUE) aren't slots.
 */
final class SlotFiles {
    /** Four slots everywhere: the pause menu, the launcher and Link's page (Dual Playbook 12). */
    static final int SLOTS = 4;
    /** Until 0.47 the pause menu had 8. */
    static final int OLD_SLOTS = 8;

    private SlotFiles() {}

    static File state(File dir, int n) { return new File(dir, "SotN.slot" + n + ".state"); }
    static File picture(File state) { return new File(state.getPath().replaceAll("\\.state$", "") + ".jpg"); }
    static File note(File state) { return new File(state.getPath().replaceAll("\\.state$", "") + ".json"); }

    /**
     * When a state was saved, for CONTINUE and the slots: the newest date of the state, its picture and its note, 0 if none is there.
     * On the Retroid Pocket Duo's shared storage a state written over an old one can keep the old one's date, while its picture and
     * note get the right one (Dual Playbook 12).
     */
    static long savedAt(File state) {
        return Math.max(state.lastModified(), Math.max(picture(state).lastModified(), note(state).lastModified()));
    }
    /** Dates a state after each write, for the same reason: one saved without a picture or note has nothing else to go by. */
    static void stamp(File state) { state.setLastModified(System.currentTimeMillis()); }

    /**
     * 0.48: slots 5 to 8 of older versions are deleted with their pictures (Dual Playbook 12). Slots 1-4,
     * the quick state and the resume state stay as they are. Safe to run on every start: once they're gone there's nothing to do.
     * Returns how many files went.
     */
    static int dropOld(File dir) {
        int gone = 0;
        for (int i = SLOTS + 1; i <= OLD_SLOTS; i++) {
            File s = state(dir, i);
            for (File f : new File[] { s, picture(s), note(s), new File(s.getPath() + ".part") })
                if (f.isFile() && f.delete()) gone++;
        }
        return gone;
    }

    private static final Pattern BOOT = Pattern.compile("\"boot\"\\s*:\\s*(\\d+)");

    /**
     * The disc booted first (0 = Disc 1, 1 = Disc 2) when this state was saved, or `dflt` if its note doesn't say (a state from 0.47 or
     * before). It matters because a state remembers its disc by place in the list (the core's disk index), not by name: loading it after
     * booting the other disc first puts the wrong disc in.
     */
    static int boot(File state, int dflt) {
        File n = note(state);
        if (!n.isFile()) return dflt;
        try (InputStream in = new FileInputStream(n)) {
            byte[] b = new byte[(int) Math.min(n.length(), 4096)];
            int len = in.read(b);
            Matcher m = BOOT.matcher(new String(b, 0, Math.max(len, 0), "UTF-8"));
            if (m.find()) { int v = Integer.parseInt(m.group(1)); if (v == 0 || v == 1) return v; }
        } catch (Exception ignored) {}
        return dflt;
    }

    /** Writes the state's note: {"boot": the disc booted first, "disc": the disc in the drive}. */
    static boolean writeNote(File state, int boot, int disc) {
        try (OutputStream o = new FileOutputStream(note(state))) {
            o.write(("{\"boot\":" + boot + ",\"disc\":" + disc + "}").getBytes("UTF-8"));
            return true;
        } catch (Exception e) { return false; }
    }
}
