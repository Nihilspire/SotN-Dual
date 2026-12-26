package com.jack.sotndual;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.InputStreamReader;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * The file that really holds a disc's sectors. A .cue, .m3u or .ccd only points at it, which is fine for the emulator but not for the
 * pages' disc reader (rahash.js), so their reads come here first. No Android in this class: tests/disc_file/run.sh tests it on the PC.
 * Whatever can't be followed comes back as it was, and the reader then says what's wrong with that file.
 */
final class DiscFile {
    private static final Pattern CUE_FILE = Pattern.compile("^\\s*FILE\\s+(?:\"([^\"]+)\"|(\\S+))\\s+\\S+\\s*$", Pattern.CASE_INSENSITIVE);
    private static final int MAX_DEPTH = 3;          // an .m3u pointing at a .cue pointing at a .bin; a file pointing at itself stops here
    private static final long MAX_TEXT = 1 << 20;    // anything bigger isn't a list of file names

    private DiscFile() {}

    static File data(File f) { return data(f, 0); }

    private static File data(File f, int depth) {
        if (depth > MAX_DEPTH || !f.isFile()) return f;
        String n = f.getName().toLowerCase(Locale.US);
        File to = null;
        if (n.endsWith(".cue")) to = firstCueFile(f);
        else if (n.endsWith(".m3u") || n.endsWith(".m3u8")) to = firstListed(f);
        else if (n.endsWith(".ccd")) to = sibling(f, f.getName().substring(0, f.getName().length() - 4) + ".img");
        if (to == null) return f;
        File end = data(to, depth + 1);
        return end.isFile() ? end : f;
    }

    /** A .cue's first FILE line: for a PlayStation disc the first track is the one with the game's data. */
    private static File firstCueFile(File cue) {
        if (cue.length() > MAX_TEXT) return null;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(cue), "UTF-8"))) {
            String line;
            while ((line = r.readLine()) != null) {
                Matcher m = CUE_FILE.matcher(line.replace("﻿", ""));
                if (m.find()) return sibling(cue, m.group(1) != null ? m.group(1) : m.group(2));
            }
        } catch (Exception ignored) {}
        return null;
    }

    /** An .m3u's first line that isn't a comment. */
    private static File firstListed(File m3u) {
        if (m3u.length() > MAX_TEXT) return null;
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(m3u), "UTF-8"))) {
            String line;
            while ((line = r.readLine()) != null) {
                line = line.replace("﻿", "").trim();
                if (!line.isEmpty() && !line.startsWith("#")) return sibling(m3u, line);
            }
        } catch (Exception ignored) {}
        return null;
    }

    /** A name written in a list, relative to the list. Windows-made lists use \ and may not match the name's capitals. */
    private static File sibling(File list, String name) {
        File dir = list.getParentFile();
        String clean = name.replace('\\', '/');
        File direct = new File(dir, clean);
        if (direct.isFile()) return direct;
        File here = new File(dir, clean.substring(clean.lastIndexOf('/') + 1));
        if (here.isFile()) return here;
        String[] names = dir == null ? null : dir.list();
        if (names != null) for (String s : names) if (s.equalsIgnoreCase(here.getName())) return new File(dir, s);
        return null;
    }
}
