package com.jack.sotndual;

import java.io.File;
import java.util.Arrays;

/** DocPath: the paths a picked file's address can stand for, where an opened file says it is, and a folder as the picker's own ID. Run by tests/doc_path/run.sh.
 *  Koudelka Dual 0.17's test. The addresses are as Android's own providers write them (ExternalStorageProvider, DownloadStorageProvider, MediaDocumentsProvider) and some file managers. */
public class DocPathTest {
    static int fails = 0, n = 0;
    static void check(String what, Object got, Object want) {
        boolean ok = want == null ? got == null : want.equals(got);
        n++;
        System.out.println((ok ? "PASS " : "FAIL ") + what + (ok ? "" : "\n     got  " + got + "\n     want " + want));
        if (!ok) fails++;
    }
    static final DocPath P = new DocPath(new File("/storage/emulated/0"));
    static String of(String u) { return P.of(u).toString().replace(", ", " or "); }
    static String placed(String l) { File f = P.placed(l); return f == null ? null : f.getPath(); }

    public static void main(String[] a) {
        String E = "content://com.android.externalstorage.documents/document/", D = "content://com.android.providers.downloads.documents/document/";
        // ---- Android's storage
        check("on the device's storage", of(E + "primary%3AROMs%2Fpsx%2FCastlevania%20-%20Symphony%20of%20the%20Night%20(USA).chd"), "[/storage/emulated/0/ROMs/psx/Castlevania - Symphony of the Night (USA).chd]");
        check("on an SD card", of(E + "1A2B-3C4D%3AROMs%2Fpsx%2FCastlevania%20-%20Symphony%20of%20the%20Night%20(USA).chd"),
              "[/storage/1A2B-3C4D/ROMs/psx/Castlevania - Symphony of the Night (USA).chd or /mnt/media_rw/1A2B-3C4D/ROMs/psx/Castlevania - Symphony of the Night (USA).chd]");
        check("at the top of a card", of(E + "1A2B-3C4D%3Adisc1.bin"), "[/storage/1A2B-3C4D/disc1.bin or /mnt/media_rw/1A2B-3C4D/disc1.bin]");
        check("a card that's NTFS or exFAT with a long ID", of(E + "5E1C2D3F4A5B6C7D%3Ad.chd"), "[/storage/5E1C2D3F4A5B6C7D/d.chd or /mnt/media_rw/5E1C2D3F4A5B6C7D/d.chd]");
        check("in the picker's Documents", of(E + "home%3Apsx%2Fd.chd"), "[/storage/emulated/0/Documents/psx/d.chd]");
        check("a whole folder picked has no file", of(E + "1A2B-3C4D%3A"), "[]");
        check("a document in a picked tree", of("content://com.android.externalstorage.documents/tree/1A2B-3C4D%3AROMs/document/1A2B-3C4D%3AROMs%2Fd.chd"), "[/storage/1A2B-3C4D/ROMs/d.chd or /mnt/media_rw/1A2B-3C4D/ROMs/d.chd]");
        check("another user of the device", of("content://10@com.android.externalstorage.documents/document/primary%3Ad.chd"), "[/storage/emulated/0/d.chd]");
        check("letters that aren't English, a % and a +", of(E + "primary%3ASpiele%2F%C3%84%20100%25%20a+b%2F%E3%82%AF.chd"), "[/storage/emulated/0/Spiele/\u00C4 100% a+b/\u30AF.chd]");
        check("a colon in the name", of(E + "primary%3Aa%3Ab.chd"), "[/storage/emulated/0/a:b.chd]");
        // ---- Downloads, media, file managers, clouds
        check("Downloads, by its path", of(D + "raw%3A%2Fstorage%2Femulated%2F0%2FDownload%2Fd.chd"), "[/storage/emulated/0/Download/d.chd]");
        check("Downloads, by a number: no place in it (the open file says)", of(D + "msf%3A73883"), "[]");
        check("Downloads, an older number", of(D + "1234"), "[]");
        check("the media list", of("content://com.android.providers.media.documents/document/document%3A5512"), "[]");
        check("a file manager with the path in its address", of("content://com.example.files.provider/root/storage/1A2B-3C4D/ROMs/d%201.chd"), "[/storage/1A2B-3C4D/ROMs/d 1.chd]");
        check("a cloud", of("content://com.google.android.apps.docs.storage/document/acc%3D1%3Bdoc%3Dencoded%3DaBc"), "[]");
        check("a file address", of("file:///storage/1A2B-3C4D/d%201.chd"), "[/storage/1A2B-3C4D/d 1.chd]");
        for (String s : new String[] { "/storage/1A2B-3C4D/ROMs/d 1.chd", "/storage/emulated/0/Spiele/\u00C4 100% a+b/%41 \u30AF#?.chd" }) check("a path kept as an address reads back: " + s, of(DocPath.file(s)), "[" + s + "]");
        check("no address, or another kind", of(null) + of("") + of("https://example.org/storage/x.chd") + of("content://") + of("content://x"), "[][][][][]");
        // ---- where an opened file says it is
        String[][] l = {
            { "/storage/emulated/0/ROMs/d.chd", "/storage/emulated/0/ROMs/d.chd" }, { "/storage/1A2B-3C4D/d.chd", "/storage/1A2B-3C4D/d.chd" }, { "/storage/self/primary/d.chd", "/storage/emulated/0/d.chd" },
            { "/mnt/media_rw/1A2B-3C4D/ROMs/d.chd", "/storage/1A2B-3C4D/ROMs/d.chd" }, { "/data/media/0/ROMs/d.chd", "/storage/emulated/0/ROMs/d.chd" }, { "/data/media/10/d.chd", "/storage/emulated/10/d.chd" },
            { "/mnt/user/0/1A2B-3C4D/d.chd", "/storage/1A2B-3C4D/d.chd" }, { "/mnt/user/0/emulated/0/d.chd", "/storage/emulated/0/d.chd" }, { "/mnt/user/0/primary/d.chd", "/storage/emulated/0/d.chd" },
            { "/mnt/pass_through/0/1A2B-3C4D/d.chd", "/storage/1A2B-3C4D/d.chd" }, { "/mnt/runtime/full/emulated/0/d.chd", "/storage/emulated/0/d.chd" }, { "/mnt/runtime/write/1A2B-3C4D/d.chd", "/storage/1A2B-3C4D/d.chd" },
            { "/mnt/expand/0b1c2d3e-aaaa-bbbb-cccc-0123456789ab/media/0/d.chd", "/storage/emulated/0/d.chd" }, { "/mnt/installer/0/1A2B-3C4D/d.chd", "/storage/1A2B-3C4D/d.chd" }, { "/sdcard/d.chd", "/storage/emulated/0/d.chd" },
            { "/data/data/com.example/cache/d.chd", "/data/data/com.example/cache/d.chd" }, { "pipe:[1234]", null }, { "socket:[9]", null }, { "/storage/emulated/0/d.chd (deleted)", null }, { "", null }, { null, null } };
        for (String[] x : l) check("an open file at " + x[0], placed(x[0]), x[1]);
        // ---- the other way: a folder for the picker to open at, and as the player knows it
        String[][] ids = { { "/storage/emulated/0", "primary:", "" }, { "/storage/emulated/0/ROMs/psx", "primary:ROMs/psx", "ROMs/psx" }, { "/storage/1A2B-3C4D", "1A2B-3C4D:", "SD card" },
            { "/storage/1A2B-3C4D/ROMs/psx", "1A2B-3C4D:ROMs/psx", "SD card, ROMs/psx" }, { "/storage/emulated", null, "" }, { "/storage/self/primary/x", null, "" }, { "/data/x", null, "" }, { "/storage/emulated/01", null, "" } };
        for (String[] x : ids) { check("the picker's ID of " + x[0], P.id(new File(x[0])), x[1]); check("said of " + x[0], P.say(new File(x[0])), x[2]); }
        check("which of them is on a card", Arrays.asList(P.onCard(new File("/storage/1A2B-3C4D/a")), P.onCard(new File("/storage/emulated/0/a")), P.onCard(new File("/data/a"))), Arrays.asList(true, false, false));
        check("no folder", P.id(null) + "|" + P.say(null), "null|");
        // ---- a device that has its storage somewhere else
        DocPath q = new DocPath(new File("/sdcard")); check("a device's storage at /sdcard: cards still in /storage", q.of(E + "1A2B-3C4D%3Ad.chd").get(0).getPath() + " " + q.of(E + "primary%3Ad.chd"), "/storage/1A2B-3C4D/d.chd [/sdcard/d.chd]");
        DocPath t = new DocPath(new File("/tmp/h/storage/emulated/0")); check("the PC rig's", t.of(E + "1234-5678%3Ad.chd").get(0) + " " + t.id(new File("/tmp/h/storage/1234-5678/a")), "/tmp/h/storage/1234-5678/d.chd 1234-5678:a");
        System.out.println(fails == 0 ? "ALL PASS (" + n + ")" : fails + " FAILED of " + n);
        System.exit(fails == 0 ? 0 : 1);
    }
}
