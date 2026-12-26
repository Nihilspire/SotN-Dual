package com.jack.sotndual;

import android.opengl.GLES20;
import java.awt.image.BufferedImage;
import java.io.File;
import java.nio.*;
import java.nio.file.*;

/** The app's own GameFx on the PC's GLES driver (build.sh, run.sh): real pictures of any frame tests/scripts/sotn_fx_dump.py keeps.
 *  FxRun W H job ...   job: a.fx[+b.fx...]|out.png or -|effects|look|more      effects: light+water+shadow+air, all or none; look 0-3
 *  Every file of a job is a frame, in order, in one renderer; more, with commas: settle=30 (the first one drawn that often), keep (go on in the
 *  last job's renderer), native (the picture at the game's size, not W x H), all (a PNG for every frame: out_0000.png), lost (a new GL context's worth
 *  thrown away first). One line a job: name, mean brightness of the plain picture and of this one, the largest change of a 6 x 4 block's mean from a
 *  frame to the next in both, how often a block went up and straight down again (or the other way) by more than 5 levels in both (flicker),
 *  GL errors. more: flash (every second frame a fifth darker: the flicker count must see it). */
public class FxRun {
    static native int open(int w, int h, int version);
    static boolean has(String l, String k) { for (String s : l.split("[+,]")) if (s.equals(k)) return true; return false; }
    static float num(String l, String k, float d) { for (String s : l.split(",")) if (s.startsWith(k + "=")) return Float.parseFloat(s.substring(k.length() + 1)); return d; }
    static void wipe() {
        int[] id = new int[400]; for (int i = 0; i < id.length; i++) id[i] = i + 1;
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0);
        GLES20.glDeleteFramebuffers(id.length, id, 0); GLES20.glDeleteTextures(id.length, id, 0);
        while (GLES20.glGetError() != 0) { }
    }
    static float[] blocks(int[] px, int w, int h) {
        float[] s = new float[25]; int[] n = new int[24];
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { int p = px[y * w + x], b = y * 4 / h * 6 + x * 6 / w; float l = .3f * (p >> 16 & 255) + .59f * (p >> 8 & 255) + .11f * (p & 255); s[b] += l; n[b]++; s[24] += l / (w * h); }
        for (int i = 0; i < 24; i++) s[i] /= n[i];
        return s;
    }
    static float step(float[] a, float[] b) { float m = 0; if (a != null) for (int i = 0; i < 24; i++) m = Math.max(m, Math.abs(a[i] - b[i])); return m; }
    public static void main(String[] a) throws Exception {
        if (a[2].startsWith("@")) { java.util.List<String> l = new java.util.ArrayList<String>(java.util.Arrays.asList(a).subList(0, 2)); l.addAll(Files.readAllLines(Paths.get(a[2].substring(1)))); a = l.toArray(new String[0]); }
        int W = Integer.parseInt(a[0]), H = Integer.parseInt(a[1]), bad = 0;
        GLES20.glGetIntegerv(0, new int[1], 0);
        int r0 = open(W, H, 2); if (r0 != 0) { System.out.println("no GLES context, step " + r0); System.exit(2); }
        while (GLES20.glGetError() != 0) { }
        ByteBuffer b = ByteBuffer.allocateDirect(GameFx.BYTES).order(ByteOrder.nativeOrder()), px = ByteBuffer.allocateDirect(Math.max(W * H, 512 * 240) * 4).order(ByteOrder.nativeOrder());
        GameFx fx = null;
        for (int j = 2; j < a.length; j++) {
            String[] f = (a[j] + "| ").split("\\|"); String more = f.length > 4 ? f[4].trim() : "", files[] = f[0].split("\\+");
            if (fx == null || !has(more, "keep")) { wipe(); fx = new GameFx(); fx.contextLost(); }
            if (has(more, "lost")) { wipe(); fx.contextLost(); }
            boolean all = f[2].equals("all"); fx.light = all || has(f[2], "light"); fx.water = all || has(f[2], "water"); fx.shadow = all || has(f[2], "shadow"); fx.air = all || has(f[2], "air");
            fx.screen = Integer.parseInt(f[3].trim()); boolean nat = has(more, "native"); int err = 0;
            float[] lp = null, lq = null, dp = new float[24], dq = new float[24]; int rp = 0, rq = 0; float s0 = 0, s1 = 0; double m0 = 0, m1 = 0;
            for (int i = 0; i < files.length; i++) {
                byte[] d = Files.readAllBytes(Paths.get(files[i])); b.clear(); b.put(d); b.clear();
                int w = b.getInt(4), h = b.getInt(8), tex = 0;
                for (int k = i == 0 ? (int) num(more, "settle", 1) : 1; k > 0; k--) tex = fx.light(b, d.length);
                if (tex == 0) { int[] t = new int[1]; GLES20.glGenTextures(1, t, 0); tex = t[0]; GLES20.glBindTexture(0x0DE1, tex); for (int q : new int[] { 0x2800, 0x2801 }) GLES20.glTexParameteri(0x0DE1, q, 0x2600); for (int q : new int[] { 0x2802, 0x2803 }) GLES20.glTexParameteri(0x0DE1, q, 0x812F);
                    b.position(GameFx.HEAD); GLES20.glTexImage2D(0x0DE1, 0, 0x1908, w, h, 0, 0x1908, 0x1401, b); b.position(0); }
                int ow = nat ? w : W, oh = nat ? h : H; GLES20.glViewport(0, 0, ow, oh);
                int[] fb = new int[1];
                if (nat) { GLES20.glGenFramebuffers(1, fb, 0); GLES20.glBindFramebuffer(0x8D40, fb[0]); GLES20.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, tex, 0); }
                else if (!fx.look(tex, w, h, W, H)) Plain.draw(tex);
                GLES20.glPixelStorei(0x0D05, 1); GLES20.glReadPixels(0, 0, ow, oh, 0x1908, 0x1401, px);
                if (nat) { GLES20.glBindFramebuffer(0x8D40, 0); GLES20.glDeleteFramebuffers(1, fb, 0); }
                int e = GLES20.glGetError(); if (e != 0) err = e;
                int[] was = new int[w * h], now = new int[ow * oh];
                for (int q = 0; q < w * h; q++) { int v = b.getInt(GameFx.HEAD + q * 4); was[q] = (v & 255) << 16 | v & 0xFF00 | v >> 16 & 255; }
                for (int y = 0; y < oh; y++) for (int x = 0; x < ow; x++) { int v = px.getInt(((nat ? y : oh - 1 - y) * ow + x) * 4); now[y * ow + x] = (v & 255) << 16 | v & 0xFF00 | v >> 16 & 255; }
                float[] p = blocks(was, w, h), n = blocks(now, ow, oh); if (has(more, "flash") && i % 2 == 1) for (int z = 0; z < 25; z++) n[z] *= .8f;
                if (lp != null) for (int z = 0; z < 24; z++) { float u = p[z] - lp[z], v = n[z] - lq[z]; if (u * dp[z] < 0 && Math.min(Math.abs(u), Math.abs(dp[z])) > 5) rp++; if (v * dq[z] < 0 && Math.min(Math.abs(v), Math.abs(dq[z])) > 5) rq++; dp[z] = u; dq[z] = v; } s0 = Math.max(s0, step(lp, p)); s1 = Math.max(s1, step(lq, n)); lp = p; lq = n; m0 += p[24] / files.length; m1 += n[24] / files.length;
                if (!f[1].equals("-") && (has(more, "all") || i == files.length - 1)) { BufferedImage im = new BufferedImage(ow, oh, 1); im.setRGB(0, 0, ow, oh, now, 0, ow); javax.imageio.ImageIO.write(im, "png", new File(has(more, "all") ? f[1].replace(".png", String.format("_%04d.png", i)) : f[1])); }
            }
            if (err != 0 || fx.failed != null) bad++;
            System.out.println(String.format("%-16s %s look %s mean %.1f %.1f ratio %.2f step %.1f %.1f flicker %d %d err %x%s", Paths.get(files[0]).getFileName(), f[2], f[3], m0, m1, m1 / Math.max(m0, .1), s0, s1, rp, rq, err, fx.failed == null ? "" : " FAILED " + fx.failed));
        }
        System.exit(bad > 0 ? 1 : 0);
    }
    /** GameView's own quad, nearest. */
    static final class Plain {
        static int prog;
        static int sh(int t, String s) { int k = GLES20.glCreateShader(t); GLES20.glShaderSource(k, s); GLES20.glCompileShader(k); return k; }
        static void draw(int tex) {
            if (prog == 0) { prog = GLES20.glCreateProgram(); GLES20.glAttachShader(prog, sh(0x8B31, "attribute vec2 p; varying vec2 v; void main(){ v=vec2(p.x*.5+.5,.5-p.y*.5); gl_Position=vec4(p,0.,1.); }"));
                GLES20.glAttachShader(prog, sh(0x8B30, "precision mediump float; varying vec2 v; uniform sampler2D s; void main(){ gl_FragColor=texture2D(s,v); }")); GLES20.glBindAttribLocation(prog, 0, "p"); GLES20.glLinkProgram(prog); }
            GLES20.glUseProgram(prog); GLES20.glActiveTexture(0x84C0); GLES20.glBindTexture(0x0DE1, tex);
            GLES20.glTexParameteri(0x0DE1, 0x2800, 0x2600); GLES20.glTexParameteri(0x0DE1, 0x2801, 0x2600);
            FloatBuffer q = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer(); q.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }); q.position(0);
            GLES20.glVertexAttribPointer(0, 2, 0x1406, false, 0, q); GLES20.glEnableVertexAttribArray(0); GLES20.glDrawArrays(5, 0, 4);
            GLES20.glTexParameteri(0x0DE1, 0x2800, 0x2601); GLES20.glTexParameteri(0x0DE1, 0x2801, 0x2601);
        }
    }
}
