package com.jack.sotndual;

import android.opengl.GLES20;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;

/**
 * 0.21: the lighting effects and the screen looks, from Aria of Sorrow Dual's LookRenderer and Fusion Dual's Fx3D. Four effects, each with its own switch, all off
 * unless chosen: light (what shines lights the room), water (a surface that mirrors the room, and what is under it wavers),
 * shadow (who and what stands before the back wall casts one) and air (mist over water, dust in the light).
 *
 * Nothing is placed by hand. The core says what each pixel is (Native.copyFx: sotn_ws.c reads it off the game's own display
 * list) and which tiles are stone or water (the game's collision data); the light comes from what is bright and coloured in
 * the picture, so candles, spells, souls and fire work in every room, and follow the game's own fades.
 *
 * It is drawn at the game's own size (294 x 207 on a 16:9 screen) into a texture that GameView then shows as it would the
 * plain frame: cheap, and on the game's pixel grid. No Android code but GLES20, so tests/fx runs this very class on the PC.
 *
 * 0.23: nothing too bright, shadows that look real, no effect that overwhelms the picture or flashes much, with the LCD and CRT
 * looks on as well. Every number below was set by measuring every room,
 * boss, spell and subweapon (tests/effects_pass; its README has the limits). After any change here, run it again.
 */
final class GameFx {
    /** psxlink.c's FX_HEAD: 16 int32, the room's tiles round the camera (32 x 16 RGBA), then the picture (RGBA, A its label: KIND below). */
    static final int COLS = 32, ROWS = 16, HEAD = 64 + COLS * ROWS * 4, BYTES = HEAD + 512 * 240 * 4;
    volatile boolean light, water, shadow, air;
    /** 0 off, 1 LCD grid, 2 CRT with curved glass, 3 CRT, flat: over every picture, movies and menus too. */
    volatile int screen;
    /** Why this device can't draw them, or null. */
    volatile String failed;
    boolean any() { return failed == null && (light || water || shadow || air); }

    // ------------------------------------------------------------------ the shaders
    static final String PREC = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\n";
    static final String HEADER = PREC + "varying vec2 vUv;\nuniform vec2 uT;\n";
    static final String VS = "attribute vec2 aPos;\nvarying vec2 vUv;\nvoid main(){ vUv = aPos * .5 + .5; gl_Position = vec4(aPos, 0., 1.); }\n";
    /** A pixel's label (sotn_ws.c): what it is, 0 far, 1 wall, 2 stone drawn over the player, 3 a figure, 4 a thing behind a wall (a backdrop, a tree at a window), 6 flat (HUD, borders, text); how much light the game
     *  laid over it, 0 to 1; and how much of that comes from lamps, not from mist, a waterfall or a white fade; 1 for a figure whose colours look like fire and are none (0.36: gold, orange boots). */
    private static final String KIND = "float kind(float a){ return mod(floor(a * 255. + .5), 8.); }\nfloat glow(float a){ return floor((a * 255. + .5) / 16.) / 15.; }\n"
            + "float shone(float a){ return glow(a) * (1. - mod(floor((a * 255. + .5) / 8.), 2.)); }\nfloat dull(float a){ return step(7.5, a * 255.) * step(a * 255., 15.5); }\n";
    /** What each tile is, and how far a pixel lies under the water's surface (1000: under rock, -1: not water). */
    private static final String TILES = "uniform sampler2D uG;\nuniform vec3 uGrid;\n"        // the grid's corner in the picture; 1 in the inverted castle, whose water hangs from above
            + "vec2 cell(vec2 p, out float ty){ vec2 r = p - uGrid.xy, g = floor(r / 16.); ty = r.y - g.y * 16.; if (g.x < 0. || g.y < 0. || g.x > 31. || g.y > 15.) return vec2(0.);\n"
            + " vec4 t = texture2D(uG, (g + .5) / vec2(32., 16.)); return vec2(floor(t.r * 255. / 32. + .5), floor(t.g * 255. + .5)); }\n"
            + "float under(vec2 p){ float ty; vec2 c = cell(p, ty); if (c.x < 1.5 || c.x > 4.5 || (c.x > 2.5 && c.x < 3.5 && ty < 8.) || (c.x > 3.5 && ty >= 8.)) return -1.;\n"
            + " if (c.y > 254.) return 1000.; return uGrid.z > .5 ? 8. - ty + 8. * c.y : ty - 8. + 8. * c.y; }\n";
    /** How much a colour looks like a flame (x) or like cold fire (y): both have a colour at its full, gold and pale stone don't. */
    private static final String SHINE = "float top(vec3 c){ return max(c.r, max(c.g, c.b)); }\n"
            + "vec2 shine(vec3 c){ return vec2(smoothstep(.78, .95, c.r) * smoothstep(.28, .50, c.r - c.b) * smoothstep(.18, .42, c.g), smoothstep(.78, .95, top(c)) * smoothstep(.5, .7, c.g) * smoothstep(.2, .4, top(c) - min(c.r, min(c.g, c.b))) * (1. - step(.72, c.r))); }\n";
    /** What shines, as its square root (8 bits go further): a glow by the light it adds, far more when it is warm (which glows are lamps the core says: his sword's white arc isn't, 0.23), and what has a flame's colour. */
    static final String EMIT = HEADER + KIND + SHINE + "uniform sampler2D uA;\n"
            + "void main(){ vec4 a = texture2D(uA, vUv); float k = kind(a.a); vec3 c = a.rgb; vec2 s = shine(c);\n"
            + " float e = shone(a.a) * (.05 + .60 * smoothstep(.08, .40, c.r - c.b) * smoothstep(.45, .80, c.r));\n"
            + " if (k > 5.5) e = 0.; else if (k > 2.5) e = e * .4 + max(s.x, s.y * .4) * .8 * (1. - dull(a.a)); else if (k > .5) e += max(s.x * smoothstep(.55, .80, c.r - c.b), s.y * .1) * .16; else e += smoothstep(.25, .8, dot(c, vec3(.3, .55, .15))) * .022;\n"
            + " gl_FragColor = vec4(sqrt(c * min(e, 1.)), 1.); }\n";
    /** Light comes on within a third of a second and goes slowly, moved with the room: a flame's flicker doesn't pulse the wall. What was lit stays so for two
     *  frames more (A counts them), or a glow the game draws every other frame would blink the room thirty times a second (0.23). It goes on past the picture
     *  (uL: how far, and its size): a lamp that has scrolled off is remembered there and fades, or its light would drop at once each time he jumps (0.23). */
    static final String HOLD = HEADER + "uniform sampler2D uA, uP;\nuniform vec2 uShift;\nuniform vec4 uL;\nuniform float uKeep;\n"
            + "float rim(vec2 v){ vec2 d = min(v, uL.zw - v) / 16.; return clamp(min(d.x, d.y), 0., 1.); }\n"
            + "void main(){ vec2 l = vUv * uL.zw, p = l - uL.xy, s = l + uShift; vec3 c = vec3(0.); bool seen = p.x > 0. && p.y > 0. && p.x < uT.x && p.y < uT.y; if (seen) c = texture2D(uA, p / uT).rgb;\n"
            + " if (uKeep <= 0.) { gl_FragColor = vec4(c, 1.); return; }\n"
            + " vec4 t = vec4(0.); if (s.x > 0. && s.y > 0. && s.x < uL.z && s.y < uL.w) { t = texture2D(uP, s / uL.zw); t.rgb *= min(1., rim(l) / max(rim(s), .02)); }\n"
            + " if (!seen) { gl_FragColor = vec4(t.rgb * .98 - .002, t.a); return; }\n"
            + " float n = max(c.r, max(c.g, c.b)) > max(t.r, max(t.g, t.b)) * .8 ? 1. : t.a - .34; vec3 f = n > 0. ? t.rgb : t.rgb * uKeep - .006;\n"
            + " gl_FragColor = vec4(mix(max(c, f), mix(t.rgb, c, .11), step(t.rgb, c)), max(n, 0.)); }\n";
    /** What casts a shadow. r: stone (it goes on under the HUD), g: figures, but not what shines itself; b: where none falls, on stone and round the HUD and the borders. */
    static final String MASK = HEADER + KIND + SHINE + TILES + "uniform sampler2D uA;\n"
            + "void main(){ vec4 a = texture2D(uA, vUv); float k = kind(a.a), ty; vec2 c = cell(vUv * uT, ty), s = shine(a.rgb);\n"
            + " float r = (k > .5 && k < 2.5 || k > 5.5) && c.x > .5 && c.x < 1.5 ? 1. : 0.; gl_FragColor = vec4(r, k > 2.5 && k < 3.5 ? 1. - smoothstep(.1, .5, max(s.x, s.y)) * (1. - dull(a.a)) : 0., k > 5.5 ? 1. : r, 1.); }\n";
    static final String BLUR = HEADER + "uniform sampler2D uA;\nuniform vec2 uStep;\nuniform float uGain;\n"
            + "vec3 g(float i){ vec3 c = texture2D(uA, vUv + uStep * i).rgb; return c * c; }\n"
            + "void main(){ vec3 s = g(0.) * .1995 + (g(1.) + g(-1.)) * .1760 + (g(2.) + g(-2.)) * .1210 + (g(3.) + g(-3.)) * .0648 + (g(4.) + g(-4.)) * .0270 + (g(5.) + g(-5.)) * .0114;\n"
            + " gl_FragColor = vec4(sqrt(min(s * uGain, 1.)), 1.); }\n";
    static final String FINAL = HEADER + KIND + SHINE + TILES
            + "uniform sampler2D uA, uM, uL1, uL2, uL3, uL4;\nuniform vec4 uOn;\nuniform vec3 uTint;\nuniform vec2 uCam;\nuniform vec4 uPad;\nuniform float uLevel, uTick, uFade, uGo;\n"   // uOn: light, water, shadow, air; uGo: how much of the lamps' light is left as a door darkens the picture
            + "float hash(vec2 p){ p = fract(p * vec2(.1031, .1130)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }\n"
            + "float noise(vec2 p){ vec2 i = floor(p), f = p - i; f = f * f * (3. - 2. * f); return mix(mix(hash(i), hash(i + vec2(1., 0.)), f.x), mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y); }\n"
            + "float lum(vec3 c){ return dot(c, vec3(.3, .55, .15)); }\n"
            + "vec3 glare(sampler2D s, vec2 v){ vec3 c = texture2D(s, v * uPad.xy + uPad.zw).rgb; return c * c * uGo; }\n"
            + "float near(sampler2D s, vec2 v){ return lum(texture2D(s, v * uPad.xy + uPad.zw).rgb); }\n"
            + "float slope(vec2 v, vec2 d, float k, float l){ vec4 m = texture2D(uA, v - d), n = texture2D(uA, v + d); return (abs(kind(m.a) - k) < .5 ? lum(m.rgb) : l) - (abs(kind(n.a) - k) < .5 ? lum(n.rgb) : l); }\n"
            + "float caustic(vec2 p){ float t = uTick * .02; p *= vec2(.13, .21); float d = noise(p + vec2(t, t * .6)) - noise(p * 1.35 + vec2(7. - t * .8, t * .7)); d = 1. - abs(d) * 4.; return d > 0. ? d * d * d * (.3 + .7 * noise(p * .4 + 9.)) : 0.; }\n"
            + "float mote(vec2 w, float size, float seed){ vec2 q = w + vec2(sin(uTick * .006 + seed) * 9. + uTick * .03, -uTick * (.02 + .013 * seed)), i = floor(q / size); float h = hash(i + seed * 17.), h2 = hash(i * 1.7 + 5. + seed);\n"
            + " vec2 at = floor((.5 + .36 * vec2(sin(uTick * .011 + h * 40.), cos(uTick * .008 + h2 * 40.))) * size); vec2 d = abs(floor(q - i * size) - at);\n"
            + " return h > .55 && d.x < .5 && d.y < .5 ? .5 + .5 * sin(uTick * .025 + h2 * 50.) : 0.; }\n"
            + "vec3 roll(vec3 c, vec3 raw){ float x = top(c), k = clamp(top(raw), .8, .99); if (x > k) c *= (k + (1. - k) * (1. - exp(-(x - k) * .32 / (1. - k)))) / x; return c; }\n"   // presses only what the light adds over the pixel's own brightness: white stone keeps its grain
            + "void main(){\n"
            + " vec2 p = floor(vUv * uT), one = 1. / uT, q = (p + .5) * one, w = p + uCam; vec4 a = texture2D(uA, q); float k = kind(a.a); vec3 col = a.rgb;\n"
            + " if (k > 5.5) { gl_FragColor = vec4(col, 1.); return; }\n"
            + " float d0 = under(p + .5), wet = uOn.y * step(-.5, d0), up = uGrid.z > .5 ? 1. : -1.;\n"         // up: which way the surface lies
            + " if (wet > .5) { float t = uTick * .06, o = (sin(w.y * .30 + t * 1.3) + .6 * sin(w.y * .13 - t + w.x * .05)) * min(1.1, .3 + d0 * .1);\n"
            + "  vec2 s = vec2(floor(p.x + o + .5) + .5, p.y + .5); vec4 b = texture2D(uA, s * one); if (under(s) > -.5 && kind(b.a) < 5.5) { a = b; k = kind(b.a); col = b.rgb; q = s * one; } }\n"
            + " float spr = k > 2.5 && k < 3.5 ? 1. : 0., far = k < .5 || k > 3.5 ? 1. : 0., own = clamp(glow(a.a) / max(top(col), .03), 0., 1.); vec3 raw = col;\n"     // own: how much of this pixel is a glow's light, which nothing lights or shades
            + " float m0 = texture2D(uM, q).b; m0 *= m0; float back = (1. - smoothstep(.25, .8, m0)) * (1. - spr);\n"  // the wall behind, not the stone one stands on; no hard line between them
            + " vec3 e1 = glare(uL1, q), e2 = glare(uL2, q), e3 = glare(uL3, q), e4 = glare(uL4, q), e = e2 * .55 + e3 * .85 + e4 * .9; e *= 2.3 / (1. + 6.2 * top(e));\n"   // softer the more there is of it: a blast's light on pale stone stays under the limit too
            + " vec2 o = 9. * one, g = vec2(near(uL3, q + vec2(o.x, 0.)) - near(uL3, q - vec2(o.x, 0.)), near(uL3, q + vec2(0., o.y)) - near(uL3, q - vec2(0., o.y)));\n"   // the way to the nearest light
            + " float sh = 0., bright = 1.;\n"
            + " if (uOn.z > 0. && k > .5 && k < 1.5) { vec2 u = 20. * one, v = vec2(near(uL4, q + vec2(u.x, 0.)) - near(uL4, q - vec2(u.x, 0.)), near(uL4, q + vec2(0., u.y)) - near(uL4, q - vec2(0., u.y))); float n = length(v);\n"
            + "  vec2 to = mix(vec2(-2.5, -4.5), v * (5.2 / max(n, .001)), smoothstep(.02, .08, n)), m1 = vec2(texture2D(uM, q + vec2(to.x, min(to.y, -2.5)) * one).r, texture2D(uM, q + to * one).g); m1 *= m1;\n"
            + "  sh = back * (1. - own) * max(.9 * smoothstep(.02, .8, m1.r), smoothstep(.05, .8, m1.g)); }\n"       // on the wall just behind, never on a sky, a far hall or stone in front; away from the lamp, or from above where there is none
            + " if (uOn.x > 0.) {\n"
            + "  float l = lum(raw);\n"
            + "  vec2 n = vec2(slope(q, vec2(one.x, 0.), k, l), slope(q, vec2(0., one.y), k, l)) * .65 * (1. - .6 * spr);\n"
            + "  float f = clamp(1. + dot(n, g / (length(g) + .03)) * 2.6, .4, 1.7);\n"             // stone lit from the side the light is on
            + "  vec3 amb = uTint * uLevel; amb = mix(amb * mix(1.04 - .06 * smoothstep(.55, .8, l), .95, back), mix(amb, vec3(1.), .5), spr); amb = mix(amb, vec3(.90) + .08 * uTint, far) * (1. - .36 * sh);\n"
            + "  vec3 lit = col * (amb + e * f * mix(1.5, .4, spr) * (1. - far * .85) * (1. - .85 * sh) / (1. + .9 * lum(raw)));\n"
            + "  float self = step(2.5, k) * clamp(lum(e1) * 1.2, 0., 1.) * smoothstep(.6, .9, top(raw));\n"
            + "  vec3 halo = e1 * .14 + e2 * .12 + e3 * .04; lit = mix(lit, raw, max(self, own)) + halo * (1. - spr * .55) / (1. + 6. * top(halo)); bright = uLevel; col = lit; }\n"
            + " else col *= 1. - .4 * sh;\n"
            + " if (wet > .5) { vec3 lamp = uOn.x > 0. ? e : vec3(0.); float clear = 1. - smoothstep(.45, .85, glow(a.a)), shallow = (1. - smoothstep(60., 110., d0)) * (.25 + .75 * clear);\n"   // clear: not a pool white with the light of the fall behind it
            + "  col += (col * .9 + .04) * caustic(w) * uFade * (1. - spr * .7) * vec3(.8, 1., 1.1) * (.30 + lamp) * shallow;\n"
            + "  if (d0 < 48.) { float o = sin(d0 * 1.2 - uTick * .11 + w.x * .09) * (.4 + d0 * .10); vec2 s = vec2(floor(p.x + o + .5) + .5, p.y + .5 + up * (2. * d0 + 1.)); vec4 m = texture2D(uA, s * one); float km = kind(m.a);\n"
            + "   if (km < 5.5 && s.y > 0. && s.y < uT.y && under(s) < -.5) col = mix(col, m.rgb * bright * vec3(.85, .97, 1.1) * (1. - .7 * clamp(glow(m.a) / max(top(m.rgb), .03), 0., 1.)) + lamp * .2, .42 * (1. - d0 / 48.) * (1. - spr * .5) * clear);\n"
            + "   if (d0 < 2.) col += vec3(.30, .42, .50) * (d0 < 1. ? .45 + .6 * noise(vec2(w.x * .16 + uTick * .05, uTick * .04)) : .22 * noise(vec2(w.x * .2 - uTick * .06, 3.))) * (.35 + lum(raw) + lum(lamp)) * uFade; }\n"
            + " } else if (uOn.w > 0.) {\n"                                                       // the air: mist over the water, dust in the light
            + "  vec3 lamp = uOn.x > 0. ? e : e * .6; float s1 = under(p + .5 - vec2(0., up * 16.)), s2 = under(p + .5 - vec2(0., up * 32.)), h = s1 > -.5 && s1 < 16. ? 16. - s1 : s2 > -.5 && s2 < 16. ? 32. - s2 : 99.;\n"
            + "  if (h < 32.) { float v = noise(vec2(w.x * .045 + uTick * .006, w.y * .10 - up * uTick * -.012)) * .65 + noise(vec2(w.x * .11 - uTick * .009, w.y * .19)) * .35; v = smoothstep(.30, .85, v) * (1. - h / 32.) * (1. - spr * .7);\n"
            + "   col = mix(col, uTint * .22 * (.4 * uFade + lum(raw)) + col * .8 + lamp * .4, v * .75); }\n"
            + "  float m = (mote(w, 23., 1.) + mote(w * .8 + 40., 31., 2.) * .8) * (1. - spr) * (1. - smoothstep(.3, .8, m0)); if (m > 0.) col += m * (uTint * (.02 * uFade + .22 * lum(raw)) + lamp * 1.3);\n"
            + " }\n"
            + " if (uOn.x > 0.) { vec2 c = vUv * 2. - 1.; col = roll(col, raw) * (1. - .10 * (1. - own) * smoothstep(.55, 1.9, dot(c, c))); }\n"
            + " gl_FragColor = vec4(col + (hash(p + fract(uTick * .37) * 61.) - .5) / 255. * uOn.x, 1.);\n}\n";
    /** The screen look: uA the picture; uS its size and its size on the screen; uK: 1 LCD or 2 CRT, the glass's curve, how strong. In light, not in
     *  colour values, and a pattern that averages 1 keeps the picture as bright as it was. Aria of Sorrow Dual's SCREEN, the picture read at its own size.
     *  0.23, measured on every room: LCD 1.02 times the plain picture's light, CRT .98 curved and 1.00 flat (until then 1.06, 1.02 and 1.05, bright rooms up to 1.12, white stone burnt out).
     *  0.25, by patches of one colour and line by line (tests/look_light.py): the grid's lines were uneven wherever the scale is no whole number, and at 2.67 to 1 every third was
     *  gone, so each screen pixel now takes the share of a line that lies in it (dark). A CRT's line swells where the picture is bright, and carried more light with its width (near-black
     *  came out at .88 of its own, pale grey at 1.09), so beam divides by the width. The family's text now, the same in the other Duals (Dual Playbook 05, "Even lines, even light"). */
    static final String SCREEN = PREC + "varying vec2 vUv;\nuniform sampler2D uA;\nuniform vec4 uS;\nuniform vec3 uK;\n"
            + "vec3 pix(vec2 g){ vec3 c = texture2D(uA, (floor(g) + .5) / uS.xy).rgb; return c * c; }\n"
            + "vec3 row(vec2 g){ float p = fract(g.x) - .5; vec3 w = exp(-4.3 * vec3((p + 1.) * (p + 1.), p * p, (p - 1.) * (p - 1.))); return (pix(g - vec2(1., 0.)) * w.x + pix(g) * w.y + pix(g + vec2(1., 0.)) * w.z) / (w.x + w.y + w.z); }\n"
            + "vec2 dark(vec2 e){ vec2 m = min(abs(e), vec2(.16667)); return sign(e) * (m - 3. * m * m); }\n"
            + "vec3 beam(vec3 c, float p){ float w = .30 + .22 * sqrt(dot(c, vec3(.3, .59, .11))); return c * exp(-p * p / (w * w)) * (.42 / w); }\n"
            + "void main(){ vec2 v = vec2(vUv.x, 1. - vUv.y), c = v * 2. - 1., b = c * (1. + uK.y * vec2(.028, .045) * c.yx * c.yx), g = (b * .5 + .5) * uS.xy, f = fract(g); vec3 d;\n"
            + " if (uK.x < 1.5) { d = pix(g); vec2 h = uS.xy / uS.zw, e = f - h * .5 * clamp((h - .2) * 10., 0., 1.), l; e -= step(.5, e); l = (dark(e + h * .5) - dark(e - h * .5)) / h;\n"
            + "  float k = 17.4 / (1. + 2.9 * h.x * h.x); vec3 s = abs(f.x - vec3(.1667, .5, .8333)); s = min(s, 1. - s); s = sqrt(k / 17.4) * exp(-s * s * k);\n"
            + "  d *= mix(vec3(1.), (.64 + .86 * s) * (1. - .38 * l.x) * (1. - .55 * l.y) * 1.17, uK.z);\n"
            + " } else { vec3 a = row(g); float p = f.y - .5, q = p < 0. ? -1. : 1.; vec3 t = beam(a, p) + beam(row(g + vec2(0., q)), p - q);\n"
            + "  float m = mod(floor(vUv.x * uS.z * .5), 3.); t *= (vec3(.78) + .52 * vec3(m < .5, m > .5 && m < 1.5, m > 1.5)) * 1.41; d = mix(a, t, uK.z);\n"
            + "  d *= 1. - .24 * clamp(dot(c, c) - .6, 0., 1.) * uK.y; vec2 o = abs(b); d *= step(max(o.x, o.y), 1.); }\n"
            + " gl_FragColor = vec4(sqrt(min(d, 1.)), 1.); }\n";

    // ------------------------------------------------------------------ GL
    private static final class Target { int tex, fb, w, h; }
    private final Target emit = new Target(), mask0 = new Target(), mask1 = new Target(), mask2 = new Target(), out = new Target();
    private final Target[] hold = { new Target(), new Target() }, across = new Target[4], down = new Target[4];
    { for (int i = 0; i < 4; i++) { across[i] = new Target(); down[i] = new Target(); } }
    private int pEmit, pHold, pMask, pBlur, pFinal, pScreen, pic, grid, holdAt, w, h;
    /** The light's own size: EDGE more than the picture on every side, and a multiple of 16: halved four times it stays exact, or alternate rows would weigh more and a thin bright line blink as the room scrolls (0.23). */
    private static final int EDGE = 32;
    private int lw, lh;
    private int uET, uHT, uHShift, uHKeep, uHL, uMT, uMGrid, uBT, uBStep, uBGain, uFT, uFGrid, uFOn, uFTint, uFCam, uFPad, uFLevel, uFTick, uFFade, uFGo, uSS, uSK;
    private boolean made, have;
    /** The picture that was lit last: its brightness at every fifth pixel (seen[at]; the other is the next one's). kept: it may stay up while the game loads (light()). */
    private final byte[][] seen = { new byte[103 * 48], new byte[103 * 48] };
    private int at;
    private boolean kept;
    /** Two pictures are the same when they differ by less than one part in this many of their brightness. */
    private static final int STILL = 5;
    private final int[] one = new int[1];
    private final FloatBuffer quad = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
    { quad.put(new float[] { -1, -1, 1, -1, -1, 1, 1, 1 }); quad.position(0); }
    private static final float[] GAIN = { 5f, 1.7f, 2.0f, 2.2f };

    // ------------------------------------------------------------------ the room's mood
    private int room = -1, inRoom, camX, camY, wasX, wasY, gx, gy, inv, tick;
    private float mean, level = .8f;
    /** The picture's light before a door began to darken it, 0 in the next room. The lamps' goes down with it: until 0.35 it stayed for up to 14 frames in the black (0.36). */
    private float before;
    private final float[] tint = { 1, 1, 1 };
    /** How each area feels: the shade's colour, about 1 in all; by stage (sotn-decomp include/game.h), the inverted castle's a little colder. */
    private static final float[][] MOODS = {
        { 1.04f, 1.00f, .92f },   // 00 Marble Gallery
        { .92f, .96f, 1.16f },    // 01 Outer Wall: night air
        { 1.14f, 1.00f, .82f },   // 02 Long Library: lamp-lit
        { 1.02f, 1.02f, .90f },   // 03 Catacombs
        { 1.00f, .94f, 1.08f },   // 04 Olrox's Quarters
        { .96f, 1.04f, 1.00f },   // 05 Abandoned Mine
        { .98f, .94f, 1.14f },    // 06 Royal Chapel
        { .94f, .94f, 1.18f },    // 07 Castle Entrance
        { .92f, .90f, 1.22f },    // 08 Castle Center
        { .84f, 1.02f, 1.18f },   // 09 Underground Caverns: water
        { 1.14f, .94f, .86f },    // 0A Colosseum: torches
        { .94f, .90f, 1.20f },    // 0B Castle Keep
        { 1.02f, .94f, 1.08f },   // 0C Alchemy Laboratory
        { 1.06f, .98f, .94f },    // 0D Clock Tower: brass
        { .90f, .98f, 1.14f },    // 0E warp rooms
    };
    /** How much of an area's colour is used (0.23: all of it turned white stone blue or brown). */
    private static final float MOOD = .25f;
    private void mood(int stage, int place, float m) {
        int r = stage << 16 | place; boolean first = room < 0;
        if (r != room) { room = r; mean = 0; inRoom = 0; }
        // the brightest the wall has been since coming in, or a fade to black would be lit up again; after the way in it rises slowly, or a flash would leave the room darker till one leaves
        if (m > mean) mean += (m - mean) * (inRoom < 40 ? 1 : .02f);
        inRoom++;
        float want = Math.max(.92f, Math.min(1f, .46f / Math.max(mean, .05f)));
        level += (want - level) * (first ? 1 : .06f);
        int s = stage & 0x1F; if ((stage & 0x40) != 0) s = 7;
        float[] to = MOODS[s < MOODS.length ? s : 8];
        for (int i = 0; i < 3; i++) { float t = to[i] * ((stage & 0x20) != 0 ? i == 2 ? 1.05f : .98f : 1); tint[i] += (1 + (t - 1) * MOOD - tint[i]) * (first ? 1 : .06f); }
    }

    /** A new GL context: everything is made again when it is next needed. */
    void contextLost() {
        made = have = kept = false; w = h = 0; pScreen = 0; room = -1; holdAt = 0;
        for (Target t : new Target[] { emit, mask0, mask1, mask2, out, hold[0], hold[1] }) t.tex = t.fb = 0;
        for (int i = 0; i < 4; i++) across[i].tex = across[i].fb = down[i].tex = down[i].fb = 0;
        pic = grid = 0;
    }
    private void fail(String why) { if (failed == null) failed = why; }
    private int shader(int type, String src) {
        int s = GLES20.glCreateShader(type);
        GLES20.glShaderSource(s, src); GLES20.glCompileShader(s);
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, one, 0);
        if (one[0] == 0) { fail("shader: " + GLES20.glGetShaderInfoLog(s)); return 0; }
        return s;
    }
    private int program(String fs) {
        int v = shader(GLES20.GL_VERTEX_SHADER, VS), f = shader(GLES20.GL_FRAGMENT_SHADER, fs);
        if (v == 0 || f == 0) return 0;
        int p = GLES20.glCreateProgram();
        GLES20.glAttachShader(p, v); GLES20.glAttachShader(p, f); GLES20.glBindAttribLocation(p, 0, "aPos"); GLES20.glLinkProgram(p);
        GLES20.glDeleteShader(v); GLES20.glDeleteShader(f);
        GLES20.glGetProgramiv(p, GLES20.GL_LINK_STATUS, one, 0);
        if (one[0] == 0) { fail("link: " + GLES20.glGetProgramInfoLog(p)); return 0; }
        return p;
    }
    private static int at(int p, String n) { return GLES20.glGetUniformLocation(p, n); }
    private void units(int p, String... names) { GLES20.glUseProgram(p); for (int i = 0; i < names.length; i++) GLES20.glUniform1i(at(p, names[i]), i); }
    private boolean make() {
        if (made) return true;
        pEmit = program(EMIT); pHold = program(HOLD); pMask = program(MASK); pBlur = program(BLUR); pFinal = program(FINAL);
        if (failed != null) return false;
        units(pEmit, "uA"); uET = at(pEmit, "uT");
        units(pHold, "uA", "uP"); uHT = at(pHold, "uT"); uHShift = at(pHold, "uShift"); uHKeep = at(pHold, "uKeep"); uHL = at(pHold, "uL");
        units(pMask, "uA", "uG"); uMT = at(pMask, "uT"); uMGrid = at(pMask, "uGrid");
        units(pBlur, "uA"); uBT = at(pBlur, "uT"); uBStep = at(pBlur, "uStep"); uBGain = at(pBlur, "uGain");
        units(pFinal, "uA", "uG", "uM", "uL1", "uL2", "uL3", "uL4");
        uFT = at(pFinal, "uT"); uFGrid = at(pFinal, "uGrid"); uFOn = at(pFinal, "uOn"); uFTint = at(pFinal, "uTint"); uFCam = at(pFinal, "uCam"); uFPad = at(pFinal, "uPad"); uFLevel = at(pFinal, "uLevel"); uFTick = at(pFinal, "uTick"); uFFade = at(pFinal, "uFade"); uFGo = at(pFinal, "uGo");
        return made = true;
    }
    private int texture(int tw, int th, int filter) {
        GLES20.glGenTextures(1, one, 0); int t = one[0];
        bind(0, t); filter(filter);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexImage2D(GLES20.GL_TEXTURE_2D, 0, GLES20.GL_RGBA, tw, th, 0, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, null);
        return t;
    }
    private static void filter(int f) {
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, f);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, f);
    }
    private void drop(Target t) {
        if (t.tex != 0) { one[0] = t.tex; GLES20.glDeleteTextures(1, one, 0); }
        if (t.fb != 0) { one[0] = t.fb; GLES20.glDeleteFramebuffers(1, one, 0); }
        t.tex = t.fb = 0;
    }
    private void make(Target t, int tw, int th) {
        drop(t); t.w = tw; t.h = th; t.tex = texture(tw, th, GLES20.GL_LINEAR);
        GLES20.glGenFramebuffers(1, one, 0); t.fb = one[0];
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb);
        GLES20.glFramebufferTexture2D(GLES20.GL_FRAMEBUFFER, GLES20.GL_COLOR_ATTACHMENT0, GLES20.GL_TEXTURE_2D, t.tex, 0);
        if (GLES20.glCheckFramebufferStatus(GLES20.GL_FRAMEBUFFER) != GLES20.GL_FRAMEBUFFER_COMPLETE) fail("framebuffer");
    }
    private void size(int tw, int th) {
        if (tw == w && th == h) return;
        w = tw; h = th; room = -1; kept = false;
        if (pic != 0) { one[0] = pic; GLES20.glDeleteTextures(1, one, 0); }
        pic = texture(w, h, GLES20.GL_NEAREST);
        if (grid == 0) grid = texture(COLS, ROWS, GLES20.GL_NEAREST);
        lw = w + 2 * EDGE + 15 & ~15; lh = h + 2 * EDGE + 15 & ~15;
        for (Target t : new Target[] { emit, mask0, mask1, mask2, out }) make(t, w, h);
        for (Target t : hold) make(t, lw, lh);
        for (int i = 0; i < 4; i++) { make(across[i], lw >> i + 1, lh >> i + 1); make(down[i], lw >> i + 1, lh >> i + 1); }
    }
    private static void into(Target t) { GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, t.fb); GLES20.glViewport(0, 0, t.w, t.h); }
    private static void bind(int unit, int tex) { GLES20.glActiveTexture(GLES20.GL_TEXTURE0 + unit); GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, tex); }
    private void draw() {
        quad.position(0); GLES20.glVertexAttribPointer(0, 2, GLES20.GL_FLOAT, false, 0, quad); GLES20.glEnableVertexAttribArray(0);
        GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
    }
    private void blur(Target from, Target a, Target b, float gain) {
        into(a); bind(0, from.tex); GLES20.glUniform2f(uBStep, 1f / a.w, 0); GLES20.glUniform1f(uBGain, 1); draw();
        into(b); bind(0, a.tex); GLES20.glUniform2f(uBStep, 0, 1f / b.h); GLES20.glUniform1f(uBGain, gain); draw();
    }

    /** What Native.copyFx gave (n bytes): lit, as a texture the size of the game's picture; 0 when it can't be. */
    int light(ByteBuffer b, int n) {
        if (n < HEAD || !any() || !make()) { have = kept = false; room = -1; return 0; }
        int tw = b.getInt(4), th = b.getInt(8);
        if (tw <= 0 || tw > 512 || th <= 0 || th > 240 || n < HEAD + tw * th * 4) return 0;
        size(tw, th);
        if (failed != null) return 0;
        gx = b.getInt(12); gy = b.getInt(16); camX = b.getInt(20); camY = b.getInt(24); inv = b.getInt(36);
        int was = room; long sum = 0, all = 0; int c = 0, ca = 0, j = 0, off = 0, on = 0; byte[] old = seen[at], now = seen[1 - at];
        for (int y = 2; y < h; y += 5) for (int x = 2; x < w; x += 5, j++) {
            int v = b.getInt(HEAD + (y * w + x) * 4), k = v >>> 24 & 7, lum = (v & 255) * 77 + (v >> 8 & 255) * 141 + (v >> 16 & 255) * 38, o = old[j] & 255;
            if (k == 1 || k == 2) { sum += lum; c++; }
            if (k < 6) { all += lum; ca++; }
            now[j] = (byte) (lum >> 8);
            if (Math.abs(2 * x - w) < 250) { off += Math.abs((lum >> 8) - o); on += o; }
        }
        // While the game loads the next area or a boss's arena, it shows its last picture for about two seconds as one flat image (until 0.24 only its own 256 columns of it):
        // the picture that was lit stays up instead, or every lamp's light would go out at once (0.23).
        if (ca == 0 && kept && off * STILL < on) return out.tex;
        if (kept = ca > 0) at = 1 - at;
        mood(b.getInt(28), b.getInt(32), c == 0 ? 0 : sum / 65280f / c);
        float lit = ca == 0 ? 0 : all / 65280f / ca; boolean door = b.getInt(52) != 0;
        if (!door) before = lit; else if (was != room) before = 0;
        b.position(64); bind(1, grid); GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, COLS, ROWS, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, b);
        b.position(HEAD); bind(0, pic); GLES20.glTexSubImage2D(GLES20.GL_TEXTURE_2D, 0, 0, 0, w, h, GLES20.GL_RGBA, GLES20.GL_UNSIGNED_BYTE, b);
        b.position(0);
        tick = was != room && tick > 20000 || tick > 2000000 ? 0 : tick + 1;       // the water's, mist's and dust's patterns jump where it starts again: only in another room (0.23; every 28 minutes until then)
        GLES20.glDisable(GLES20.GL_BLEND);
        boolean lamps = light || air || shadow;
        if (lamps) {
            GLES20.glUseProgram(pEmit); GLES20.glUniform2f(uET, w, h); into(emit); bind(0, pic); draw();
            boolean same = have && was == room && Math.abs(camX - wasX) <= 24 && Math.abs(camY - wasY) <= 24; int to = 1 - holdAt;
            GLES20.glUseProgram(pHold); GLES20.glUniform2f(uHT, w, h); GLES20.glUniform2f(uHShift, same ? camX - wasX : 0, same ? camY - wasY : 0); GLES20.glUniform1f(uHKeep, same ? .95f : 0); GLES20.glUniform4f(uHL, EDGE, EDGE, lw, lh);
            into(hold[to]); bind(0, emit.tex); bind(1, hold[holdAt].tex); draw(); holdAt = to;
        }
        wasX = camX; wasY = camY; have = lamps;
        GLES20.glUseProgram(pMask); GLES20.glUniform2f(uMT, w, h); GLES20.glUniform3f(uMGrid, gx, gy, inv); into(mask0); bind(0, pic); bind(1, grid); draw();
        GLES20.glUseProgram(pBlur); GLES20.glUniform2f(uBT, w, h);
        blur(mask0, mask1, mask2, 1);
        if (lamps) for (int i = 0; i < 4; i++) blur(i == 0 ? hold[holdAt] : down[i - 1], across[i], down[i], GAIN[i]);
        GLES20.glUseProgram(pFinal); GLES20.glUniform2f(uFT, w, h); GLES20.glUniform3f(uFGrid, gx, gy, inv);
        GLES20.glUniform4f(uFOn, light ? 1 : 0, water ? 1 : 0, shadow ? 1 : 0, air ? 1 : 0); GLES20.glUniform3f(uFTint, tint[0], tint[1], tint[2]);
        GLES20.glUniform2f(uFCam, camX, camY); GLES20.glUniform4f(uFPad, w / (float) lw, h / (float) lh, EDGE / (float) lw, EDGE / (float) lh); GLES20.glUniform1f(uFLevel, level); GLES20.glUniform1f(uFTick, tick);
        GLES20.glUniform1f(uFFade, Math.min(1, lit / .045f));   // near black the game is fading: what adds light of its own goes too
        GLES20.glUniform1f(uFGo, before > 0 ? Math.min(1, lit / before) : 1);
        into(out); bind(0, pic); bind(1, grid); bind(2, mask2.tex); for (int i = 0; i < 4; i++) bind(3 + i, down[i].tex);
        draw();
        GLES20.glBindFramebuffer(GLES20.GL_FRAMEBUFFER, 0); GLES20.glActiveTexture(GLES20.GL_TEXTURE0);
        return out.tex;
    }

    /** Picture tex (pw x ph) through the screen look over the viewport, dw x dh; false when there is none, and GameView draws it. */
    boolean look(int tex, int pw, int ph, int dw, int dh) {
        int s = screen;
        if (s == 0 || failed != null || pw <= 0 || ph <= 0) return false;
        if (pScreen == 0) {
            pScreen = program(SCREEN); if (pScreen == 0) return false;
            units(pScreen, "uA"); uSS = at(pScreen, "uS"); uSK = at(pScreen, "uK");
        }
        GLES20.glUseProgram(pScreen); GLES20.glUniform4f(uSS, pw, ph, dw, dh);
        GLES20.glUniform3f(uSK, Math.min(s, 2), s == 2 ? 1 : 0, Math.max(0, Math.min(1, (Math.min(dw / (float) pw, dh / (float) ph) - 1.5f) / 1.5f)));
        bind(0, tex); draw();
        return true;
    }
}
