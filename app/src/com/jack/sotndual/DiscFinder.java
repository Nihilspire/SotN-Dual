package com.jack.sotndual;

import java.io.File;
import java.util.ArrayDeque;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Search app storage first, then visible folders breadth first. Only the USA disc is supported. */
final class DiscFinder {
    static final String[] EXT = { ".chd", ".cue", ".pbp", ".iso", ".img" };
    private static final Pattern TITLE = Pattern.compile(
            "(^|[^a-z0-9])(symphony[^a-z0-9]*of[^a-z0-9]*the[^a-z0-9]*night|sotn|slus[_. -]*000[.]*67)([^a-z0-9]|$)");
    private static final Pattern OTHER = Pattern.compile("(^|[^a-z0-9])(dis[ck][ _-]*2|japan|europe|pal)([^a-z0-9]|$)");
    private static final long MIN_IMAGE = 1 << 20;   // anything but a .cue under 1 MB isn't a disc image

    private DiscFinder() {}

    /** the extension's rank (0 best), or -1 when the name isn't a Symphony of the Night disc */
    static int rank(String name) {
        String n = name.toLowerCase(Locale.US);
        if (n.startsWith(".") || !TITLE.matcher(n).find() || OTHER.matcher(n).find()) return -1;
        for (int i = 0; i < EXT.length; i++) if (n.endsWith(EXT[i])) return i;
        return -1;
    }

    static String inFolder(File dir) {
        File[] files = dir.listFiles();
        File best = null;
        int bestRank = Integer.MAX_VALUE;
        if (files == null) return null;
        for (File f : files) {
            int r = rank(f.getName());
            if (r < 0 || !f.isFile() || f.length() == 0 || (r != 1 && f.length() < MIN_IMAGE)) continue;
            if (r < bestRank || (r == bestRank && f.getName().compareToIgnoreCase(best.getName()) < 0)) {
                bestRank = r;
                best = f;
            }
        }
        return best == null ? null : best.getAbsolutePath();
    }

    static String find(List<File> roots, int maxDepth, int maxDirs, long maxMillis) {
        long until = System.currentTimeMillis() + maxMillis;
        ArrayDeque<File> q = new ArrayDeque<File>(); ArrayDeque<Integer> depth = new ArrayDeque<Integer>();
        java.util.HashSet<String> seen = new java.util.HashSet<String>();
        for (File r : roots) {
            if (r == null || !r.isDirectory()) continue;
            String key; try { key = r.getCanonicalPath(); } catch (Exception e) { key = r.getAbsolutePath(); }
            if (seen.contains(key)) continue;
            seen.add(key); q.add(r); depth.add(0);
        }
        int dirs = 0;
        while (!q.isEmpty() && dirs < maxDirs && System.currentTimeMillis() < until) {
            File d = q.poll(); int dep = depth.poll(); dirs++;
            String here = inFolder(d);
            if (here != null) return here;
            if (dep >= maxDepth) continue;
            File[] subs = d.listFiles();
            if (subs == null) continue;
            java.util.Arrays.sort(subs);
            for (File s : subs) {
                String n = s.getName();
                if (!s.isDirectory() || n.startsWith(".") || n.equals("Android") || n.equals("LOST.DIR")) continue;
                String key; try { key = s.getCanonicalPath(); } catch (Exception e) { key = s.getAbsolutePath(); }
                if (seen.contains(key)) continue;
                seen.add(key); q.add(s); depth.add(dep + 1);
            }
        }
        return null;
    }
}
