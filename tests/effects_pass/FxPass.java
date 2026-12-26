package com.jack.sotndual;

import android.opengl.GLES20;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.zip.*;

/** The app's own GameFx for the every-room check (ep_lib.py's Fx starts one of these for each worker and talks to it through pipes).
 *  FxPass W H, then a job a line, tab-separated:   frames  settle  options[;options...]  file[+file...]
 *  options: raw (the frame as the core gave it, RGBA, A its kind) or effects|look, effects light+water+shadow+air, all or none, look 0-3.
 *  Files: .fx, .fxz (the same, zlib), .fifo (frames one after the other for as long as the job lasts). settle: how often the first one is drawn.
 *  For every frame: its 64-byte head, then each option's picture at the game's size, RGB. With a look it is drawn at W x H and averaged, in light, over
 *  what the screen shows of each game pixel (curved glass: over where the glass puts it), which is what an eye makes of the grid or the scan lines. */
public class FxPass {
    static ByteBuffer b = ByteBuffer.allocateDirect(GameFx.BYTES).order(ByteOrder.nativeOrder()), px;
    static int W, H;
    static int[][] map = new int[4][]; static int[] mapFor = new int[4];
    /** for each pixel of the W x H screen, the game pixel it shows (-1: outside the glass) */
    static int[] where(int look, int w, int h) {
        if (map[look] != null && mapFor[look] == w * 1000 + h) return map[look];
        int[] m = new int[W * H]; double k = look == 2 ? 1 : 0;
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            double cx = (x + .5) / W * 2 - 1, cy = (y + .5) / H * 2 - 1, bx = cx * (1 + k * .028 * cy * cy), by = cy * (1 + k * .045 * cx * cx);
            int gx = (int) Math.floor((bx * .5 + .5) * w), gy = (int) Math.floor((by * .5 + .5) * h);
            m[y * W + x] = Math.abs(bx) > 1 || Math.abs(by) > 1 || gx < 0 || gy < 0 || gx >= w || gy >= h ? -1 : gy * w + gx;
        }
        mapFor[look] = w * 1000 + h; return map[look] = m;
    }
    static byte[] all(InputStream in, int n) throws IOException { byte[] d = new byte[n]; for (int at = 0; at < n; ) { int k = in.read(d, at, n - at); if (k < 0) throw new EOFException(); at += k; } return d; }
    static byte[] frame(InputStream in) throws IOException {
        byte[] h = all(in, GameFx.HEAD); ByteBuffer t = ByteBuffer.wrap(h).order(ByteOrder.LITTLE_ENDIAN); int n = t.getInt(4) * t.getInt(8) * 4; byte[] p = all(in, n), d = new byte[GameFx.HEAD + n];
        System.arraycopy(h, 0, d, 0, h.length); System.arraycopy(p, 0, d, h.length, n); return d;
    }
    static int plain;
    static int plain(int w, int h) {
        if (plain == 0) { int[] t = new int[1]; GLES20.glGenTextures(1, t, 0); plain = t[0]; }
        GLES20.glActiveTexture(0x84C0); GLES20.glBindTexture(0x0DE1, plain); for (int q : new int[] { 0x2800, 0x2801 }) GLES20.glTexParameteri(0x0DE1, q, 0x2600); for (int q : new int[] { 0x2802, 0x2803 }) GLES20.glTexParameteri(0x0DE1, q, 0x812F);
        b.position(GameFx.HEAD); GLES20.glTexImage2D(0x0DE1, 0, 0x1908, w, h, 0, 0x1908, 0x1401, b); b.position(0); return plain;
    }
    static int fbo;
    static void read(int tex, int look, GameFx fx, int w, int h, byte[] o) {
        GLES20.glPixelStorei(0x0D05, 1);
        if (look == 0) {
            if (fbo == 0) { int[] f = new int[1]; GLES20.glGenFramebuffers(1, f, 0); fbo = f[0]; }
            GLES20.glBindFramebuffer(0x8D40, fbo); GLES20.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, tex, 0); px.clear(); GLES20.glReadPixels(0, 0, w, h, 0x1908, 0x1401, px); GLES20.glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, 0, 0); GLES20.glBindFramebuffer(0x8D40, 0);
            for (int i = 0; i < w * h; i++) { int v = px.getInt(i * 4); o[i * 3] = (byte) v; o[i * 3 + 1] = (byte) (v >> 8); o[i * 3 + 2] = (byte) (v >> 16); }
            return;
        }
        fx.screen = look; GLES20.glBindFramebuffer(0x8D40, 0); GLES20.glViewport(0, 0, W, H);
        if (!fx.look(tex, w, h, W, H)) throw new RuntimeException("no look: " + fx.failed);
        px.clear(); GLES20.glReadPixels(0, 0, W, H, 0x1908, 0x1401, px);
        int[] m = where(look, w, h), n = new int[w * h]; long[] s = new long[w * h * 3];
        for (int y = 0; y < H; y++) { int r = (H - 1 - y) * W; for (int x = 0; x < W; x++) { int j = m[r + x]; if (j < 0) continue; int v = px.getInt((y * W + x) * 4), p = v & 255, q = v >> 8 & 255, z = v >> 16 & 255; n[j]++; s[j * 3] += p * p; s[j * 3 + 1] += q * q; s[j * 3 + 2] += z * z; } }
        for (int j = 0; j < w * h; j++) for (int c = 0; c < 3; c++) o[j * 3 + c] = (byte) (n[j] == 0 ? 0 : Math.min(255, Math.round(Math.sqrt(s[j * 3 + c] / (double) n[j]))));
    }
    static boolean has(String l, String k) { for (String s : l.split("\\+")) if (s.equals(k) || s.equals("all")) return true; return false; }
    public static void main(String[] a) throws Exception {
        W = Integer.parseInt(a[0]); H = Integer.parseInt(a[1]); px = ByteBuffer.allocateDirect(Math.max(W * H, 512 * 240) * 4).order(ByteOrder.nativeOrder());
        DataOutputStream out = new DataOutputStream(new BufferedOutputStream(new FileOutputStream(FileDescriptor.out), 1 << 20)); BufferedReader in = new BufferedReader(new InputStreamReader(System.in));
        GLES20.glGetIntegerv(0, new int[1], 0);
        int r0 = FxRun.open(W, H, 2); if (r0 != 0) throw new RuntimeException("no GLES context, step " + r0);
        while (GLES20.glGetError() != 0) { }
        GameFx[] pool = new GameFx[24]; for (int i = 0; i < pool.length; i++) { pool[i] = new GameFx(); pool[i].contextLost(); }
        for (String l; (l = in.readLine()) != null; ) {
            String[] f = l.split("\t"), opts = f[2].split(";"), files = f[3].split("\\+"); int n = Integer.parseInt(f[0]), settle = Integer.parseInt(f[1]); InputStream fifo = null;
            for (GameFx x : pool) x.light(b, 0);                                      // as the app does between plays: no light, no room is remembered
            for (int i = 0; i < n; i++) {
                byte[] d; String p = files[Math.min(i, files.length - 1)];
                if (p.endsWith(".fifo")) { if (fifo == null) fifo = new FileInputStream(p); d = frame(fifo); }
                else { InputStream s = new BufferedInputStream(new FileInputStream(p), 1 << 16); if (p.endsWith(".fxz")) s = new InflaterInputStream(s, new Inflater(), 1 << 16); d = frame(s); s.close(); }
                b.clear(); b.put(d); b.clear(); int w = b.getInt(4), h = b.getInt(8); out.write(d, 0, 64); byte[] o = new byte[w * h * 3];
                for (int k = 0; k < opts.length; k++) {
                    if (opts[k].equals("raw")) { out.write(d, GameFx.HEAD, w * h * 4); continue; }
                    String[] t = opts[k].split("\\|"); GameFx fx = pool[k]; fx.light = has(t[0], "light"); fx.water = has(t[0], "water"); fx.shadow = has(t[0], "shadow"); fx.air = has(t[0], "air"); int tex = 0;
                    if (fx.light || fx.water || fx.shadow || fx.air) for (int z = i == 0 ? settle : 1; z > 0; z--) tex = fx.light(b, d.length);
                    if (fx.failed != null) throw new RuntimeException(fx.failed);
                    read(tex == 0 ? plain(w, h) : tex, Integer.parseInt(t[1]), fx, w, h, o); out.write(o, 0, o.length);
                }
                int e = GLES20.glGetError(); if (e != 0) throw new RuntimeException("GL error " + Integer.toHexString(e));
            }
            if (fifo != null) fifo.close();
            out.flush();
        }
    }
}
