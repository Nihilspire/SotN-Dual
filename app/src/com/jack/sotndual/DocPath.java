package com.jack.sotndual;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Where a file picked in Android's own file picker is on the storage (0.35, Koudelka Dual 0.17's). The picker hands over a content address; the emulator, the .cue files and
 * the pages' disc reader need a path. So this works out what paths an address can stand for: from Android's document ID ("1A2B-3C4D:ROMs/psx/..." is on the
 * SD card of that ID), or from where the opened file says it is (the link /proc/self/fd/N). They are guesses: FilePick takes one only when the app can open
 * it and it is as long as the document. And the other way, a path as a document ID, for opening the picker there. Plain Java: tests/doc_path runs it on the PC.
 */
final class DocPath {
    /** Android's own provider for the device's storage, cards and drives, and the one for Downloads */
    static final String STORAGE = "com.android.externalstorage.documents", DOWNLOADS = "com.android.providers.downloads.documents";
    private static final Pattern MNT = Pattern.compile("^/mnt/(?:(?:user|pass_through|installer|androidwritable)/\\d+|runtime/[^/]+)/(.+)$"),
            RAW = Pattern.compile("^/mnt/media_rw/([^/]+/.+)$"), DATA = Pattern.compile("^(?:/data|/mnt/expand/[^/]+)/media/(\\d+)/(.+)$"), OLD = Pattern.compile("^(?:/mnt)?/sdcard/(.+)$");

    /** the device's own storage as apps see it (/storage/emulated/0), and the folder where cards are beside it (/storage) */
    final File primary, top;

    DocPath(File primary) {
        this.primary = primary;
        File up = primary.getParentFile();
        top = up != null && up.getName().equals("emulated") && up.getParentFile() != null ? up.getParentFile() : new File("/storage");
    }

    /** The paths a picked address can stand for, the likeliest first; none when it says nothing of a place. */
    List<File> of(String uri) {
        List<File> l = new ArrayList<File>();
        if (uri == null) return l;
        if (uri.startsWith("file://")) { add(l, placed(decode(uri.substring(7)))); return l; }
        String[] p = parts(uri);
        if (p == null) return l;
        String id = p[1];
        int c = id.indexOf(':');
        if (p[0].equals(STORAGE) && c > 0) {
            String vol = id.substring(0, c), rel = id.substring(c + 1);
            if (rel.isEmpty()) return l;
            if (vol.equals("primary")) add(l, new File(primary, rel));
            else if (vol.equals("home")) add(l, new File(primary, "Documents/" + rel));      // the picker's "Documents"
            else { add(l, new File(top, vol + "/" + rel)); add(l, new File("/mnt/media_rw/" + vol + "/" + rel)); }
            return l;
        }
        if (id.startsWith("raw:/")) add(l, placed(id.substring(4)));                          // Downloads, for a file it only has by its path
        else if (id.startsWith("/")) add(l, placed(id));
        else {                                                                              // a file manager's own provider often has the whole path in its address
            String whole = decode(p[2]);
            int s = whole.indexOf("/storage/");
            if (s >= 0) add(l, placed(whole.substring(s)));
        }
        return l;
    }

    /** A path as an address that of() reads back. */
    static String file(String path) { return "file://" + path.replace("%", "%25"); }

    /** The path for where an opened file says it is (the link of /proc/self/fd/N), or null when that's no file with a place (a pipe, a deleted one). */
    File placed(String link) {
        if (link == null || !link.startsWith("/") || link.endsWith(" (deleted)")) return null;
        String self = "/storage/self/primary/";
        if (link.startsWith(self)) return new File(primary, link.substring(self.length()));
        if (link.startsWith("/storage/")) return new File(top, link.substring(9));
        Matcher m = MNT.matcher(link);                                                      // the same storage as another part of Android has it mounted
        if (m.find()) return m.group(1).startsWith("primary/") ? new File(primary, m.group(1).substring(8)) : new File(top, m.group(1));
        m = RAW.matcher(link);
        if (m.find()) return new File(top, m.group(1));
        m = DATA.matcher(link);
        if (m.find()) return m.group(1).equals(primary.getName()) ? new File(primary, m.group(2)) : new File(top, "emulated/" + m.group(1) + "/" + m.group(2));
        m = OLD.matcher(link);
        if (m.find()) return new File(primary, m.group(1));
        return new File(link);
    }

    /** A file or folder as Android's document ID ("primary:ROMs/psx", "1A2B-3C4D:"), or null when it isn't on the device's storage or a card. */
    String id(File f) {
        if (f == null) return null;
        String p = f.getAbsolutePath(), own = primary.getAbsolutePath(), t = top.getAbsolutePath() + "/";
        if (p.equals(own)) return "primary:";
        if (p.startsWith(own + "/")) return "primary:" + p.substring(own.length() + 1);
        if (!p.startsWith(t)) return null;
        String r = p.substring(t.length()), vol = r.contains("/") ? r.substring(0, r.indexOf('/')) : r;
        if (vol.isEmpty() || vol.equals("emulated") || vol.equals("self")) return null;
        return vol + ":" + (r.length() > vol.length() ? r.substring(vol.length() + 1) : "");
    }

    /** On a card or drive, not on the device's own storage. */
    boolean onCard(File f) { String i = id(f); return i != null && !i.startsWith("primary:"); }

    /** A folder as the player knows it: "ROMs/psx", "SD card, ROMs/psx", "SD card", and "" for the top of the device's own storage. */
    String say(File dir) {
        String i = id(dir);
        if (i == null) return "";
        String rel = i.substring(i.indexOf(':') + 1);
        return i.startsWith("primary:") ? rel : "SD card" + (rel.isEmpty() ? "" : ", " + rel);
    }

    /** An address's authority, its document ID ("" when it has none) and its whole path as written; null when it isn't a content address. */
    static String[] parts(String uri) {
        if (uri == null || !uri.startsWith("content://")) return null;
        String r = uri.substring(10);
        int q = r.indexOf('?');
        if (q >= 0) r = r.substring(0, q);
        q = r.indexOf('#');
        if (q >= 0) r = r.substring(0, q);
        int s = r.indexOf('/');
        String auth = s < 0 ? r : r.substring(0, s), path = s < 0 ? "" : r.substring(s), id = "";
        auth = auth.substring(auth.indexOf('@') + 1);                                        // "10@..." is another user of the device
        String[] seg = path.split("/");
        for (int i = 1; i + 1 < seg.length; i += 2) if (seg[i].equals("document")) id = decode(seg[i + 1]);
        return new String[] { auth, id, path };
    }

    /** %41 and the like as what they stand for (UTF-8); a + stays a + . */
    static String decode(String s) {
        if (s.indexOf('%') < 0) return s;
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        try {
            for (int i = 0; i < s.length(); i++) {
                char c = s.charAt(i);
                int hi = c == '%' && i + 2 < s.length() ? Character.digit(s.charAt(i + 1), 16) : -1, lo = hi < 0 ? -1 : Character.digit(s.charAt(i + 2), 16);
                if (lo >= 0) { o.write(hi * 16 + lo); i += 2; }
                else {
                    int n = Character.isHighSurrogate(c) && i + 1 < s.length() ? 2 : 1;
                    o.write(s.substring(i, i + n).getBytes("UTF-8"));
                    i += n - 1;
                }
            }
            return o.toString("UTF-8");
        } catch (java.io.IOException e) { return s; }
    }

    private static void add(List<File> l, File f) { if (f != null && !l.contains(f)) l.add(f); }
}
