#!/usr/bin/env python3
"""tests/pc: Android's GLES20 class for the PC, so the app's own GameView and GameFx draw here as they are. make_gl.py OUTDIR writes
  android/opengl/GLES20.java   every call the app makes, each with two ways to go (the system property rig.gl):
                               "egl"    a real GLES driver without a window (Mesa), for pictures in the device's own pixels
                               "tape"   written down as bytes (fake/Tape.java); the window (front.html) plays them back in WebGL
  gl.c                         the way to the driver, and the drawing surface (fake/Gl.java)
  tape.js                      the player's half: what each number on the tape means
A call the app begins to use needs a row here, or it won't compile.
The table: name, result, arguments. i int, f float, z yes/no, A int[] and where in it, B a direct buffer (from its position), S words, L where a uniform is."""
import os, re, sys

T = """
glActiveTexture v i|glAttachShader v ii|glBindAttribLocation v iiS|glBindFramebuffer v ii|glBindTexture v ii|glBlendFunc v ii
glCheckFramebufferStatus i i|glClear v i|glClearColor v ffff|glCompileShader v i|glCreateProgram i |glCreateShader i i
glDeleteFramebuffers v iA|glDeleteProgram v i|glDeleteShader v i|glDeleteTextures v iA|glDisable v i|glDisableVertexAttribArray v i|glDrawArrays v iii
glEnable v i|glEnableVertexAttribArray v i|glFinish v |glFlush v |glFramebufferTexture2D v iiiii|glGenFramebuffers v iA|glGenTextures v iA
glGetAttribLocation i iS|glGetError i |glGetIntegerv v iA|glGetProgramInfoLog S i|glGetProgramiv v iiA|glGetShaderInfoLog S i|glGetShaderiv v iiA
glGetString S i|glGetUniformLocation i iS|glLinkProgram v i|glPixelStorei v ii|glReadPixels v iiiiiiB|glShaderSource v iS
glTexImage2D v iiiiiiiiB|glTexParameteri v iii|glTexSubImage2D v iiiiiiiiB|glUniform1f v Lf|glUniform1i v Li|glUniform2f v Lff|glUniform3f v Lfff
glUniform4f v Lffff|glUseProgram v i|glVertexAttribPointer v iiiziB|glViewport v iiii
"""
J = {'i': 'int', 'L': 'int', 'f': 'float', 'z': 'boolean', 'v': 'void', 'S': 'String'}
C = {'i': 'jint', 'L': 'jint', 'f': 'jfloat', 'z': 'jboolean', 'v': 'void', 'S': 'jstring'}
# what the tape answers where the driver would have said something: everything went well
SAY = {'glCheckFramebufferStatus': '0x8CD5', 'glGetError': '0', 'glCreateProgram': 'Tape.id()', 'glCreateShader': 'Tape.id()', 'glGetAttribLocation': 'Tape.id()', 'glGetUniformLocation': 'Tape.id()',
       'glGetProgramInfoLog': '""', 'glGetShaderInfoLog': '""', 'glGetString': '"tape"'}
rows = [r.split() for r in T.replace('\n', '|').split('|') if r.split()]; rows = [(r[0], r[1], r[2] if len(r) > 2 else '') for r in rows]
out = sys.argv[1]; os.makedirs(out + '/android/opengl', exist_ok=True)
const = {m[1]: int(m[2], 0) for m in re.finditer(r'#define (GL_[A-Z0-9_]+)\s+(0x[0-9A-Fa-f]+|\d+)\s', open('/usr/include/GLES2/gl2.h').read()) if int(m[2], 0) < 1 << 32}

java, cc, js = [], ['#include <jni.h>', '#include <GLES2/gl2.h>', '#include <EGL/egl.h>', '#include <EGL/eglext.h>', '#include <string.h>', '#include <stdlib.h>', ''], []
for op, (name, res, args) in enumerate(rows, 1):
    jp, jc, np, cp, pre, call, post, rec = [], [], [], [], [], [], [], []
    for k, a in enumerate(args):
        n = 'a%d' % k
        if a == 'A':
            jp += ['int[] ' + n, 'int o%d' % k]; jc += [n, 'o%d' % k]; np += ['int[] ' + n, 'int o%d' % k]; cp += ['jintArray ' + n, 'jint o%d' % k]
            pre.append('jint* p%d = (*e)->GetIntArrayElements(e, %s, 0);' % (k, n)); call.append('(void*)(p%d + o%d)' % (k, k)); post.append('(*e)->ReleaseIntArrayElements(e, %s, p%d, 0);' % (n, k))
            rec.append(('Tape.made(a0, %s, o%d);' if name.startswith('glGen') else 'Tape.list(a0, %s, o%d);') % (n, k) if name.startswith(('glGen', 'glDelete')) else '%s[o%d] = %s;' % (n, k, '1' if name.endswith('iv') and name != 'glGetIntegerv' else '0'))
        elif a == 'B':
            jp.append('java.nio.Buffer ' + n); jc += [n, 'at(%s)' % n]; np += ['java.nio.Buffer ' + n, 'int o%d' % k]; cp += ['jobject ' + n, 'jint o%d' % k]
            call.append('(%s ? (char*)(*e)->GetDirectBufferAddress(e, %s) + o%d : 0)' % (n, n, k)); rec.append('Tape.data(%s, %s);' % (n, {'glTexImage2D': 'Tape.size(a3, a4, a6, a7)', 'glTexSubImage2D': 'Tape.size(a4, a5, a6, a7)'}.get(name, '-1')))
        elif a == 'S':
            jp.append('String ' + n); jc.append(n); np.append('String ' + n); cp.append('jstring ' + n); rec.append('Tape.words(%s);' % n)
            pre.append('const char* p%d = (*e)->GetStringUTFChars(e, %s, 0);' % (k, n)); post.append('(*e)->ReleaseStringUTFChars(e, %s, p%d);' % (n, k)); call.append('1, &p%d, 0' % k if name == 'glShaderSource' else 'p%d' % k)
        else: jp.append(J[a] + ' ' + n); jc.append(n); np.append(J[a] + ' ' + n); cp.append(C[a] + ' ' + n); call.append(n); rec.append({'f': 'Tape.f(%s);', 'z': 'Tape.i(%s ? 1 : 0);'}.get(a, 'Tape.i(%s);') % n)
    quiet = name.startswith('glGet') and name not in ('glGetAttribLocation', 'glGetUniformLocation') or name in ('glCheckFramebufferStatus', 'glReadPixels')      # nothing to play back
    body = ('' if quiet else 'Tape.op(%d); ' % op) + ' '.join(r for r in rec if not quiet or '] = ' in r)
    if res == 'v': body += ' return;'
    elif name in ('glCreateProgram', 'glCreateShader', 'glGetAttribLocation', 'glGetUniformLocation'): body += ' int r = Tape.id(); Tape.i(r); return r;'
    else: body += ' return %s;' % SAY[name]
    java.append('    public static %s %s(%s) { if (TAPE) { %s } %sn%s(%s); }' % (J[res], name, ', '.join(jp), body.strip(), '' if res == 'v' else 'return ', name[2:], ', '.join(jc)))
    java.append('    private static native %s n%s(%s);' % (J[res], name[2:], ', '.join(np)))
    x = '%s(%s)' % (name, ', '.join(call)); b = ' '.join(pre)
    if name.endswith('InfoLog'): b += ' char b[8192]; GLsizei n = 0; b[0] = 0; %s(a0, 8191, &n, b); return (*e)->NewStringUTF(e, b);' % name
    elif res == 'S': b += ' const char* r = (const char*)%s; return r ? (*e)->NewStringUTF(e, r) : 0;' % x
    elif res == 'v': b += ' %s; ' % x + ' '.join(post)
    else: b += ' %s r = %s; ' % (C[res], x) + ' '.join(post) + ' return r;'
    cc.append('JNIEXPORT %s JNICALL Java_android_opengl_GLES20_n%s(JNIEnv* e, jclass k_%s) { %s }' % (C[res], name[2:], ''.join(', ' + p for p in cp), b.strip()))
    if not quiet: js.append('%d:[%r,%r]' % (op, name, args + ('r' if res == 'i' else '')))
with open(out + '/android/opengl/GLES20.java', 'w') as h:
    h.write('package android.opengl;\n\nimport fake.Tape;\n\n/** The PC\'s, made by tests/pc/make_gl.py: a real driver, or a tape for the window to play. */\npublic class GLES20 {\n')
    h.write('    private static final boolean TAPE = "tape".equals(System.getProperty("rig.gl"));\n    static { if (!TAPE) System.load(System.getProperty("rig.gllib")); }\n')
    h.write('    private static int at(java.nio.Buffer b) { return b == null ? 0 : b instanceof java.nio.ByteBuffer ? b.position() : b instanceof java.nio.ShortBuffer ? b.position() * 2 : b.position() * 4; }\n')
    for k, v in const.items(): h.write('    public static final int %s = %d;\n' % (k, v if v < 1 << 31 else v - (1 << 32)))
    h.write('\n'.join(java) + '\n}\n')
cc.append(r'''
/* The drawing surface, without a window: what GLSurfaceView gives an app that asks for nothing special (8 bits a colour, a 16-bit depth buffer). open() makes the context
 * current on the calling thread; size() gives it another surface; both return 0, or where they stopped. */
static EGLDisplay D; static EGLConfig F; static EGLContext X; static EGLSurface S;
JNIEXPORT jint JNICALL Java_fake_Gl_open(JNIEnv* e, jclass k) {
  EGLint n = 0;
  if (!D) {
    EGLDisplay (*plat)(EGLenum, void*, const EGLAttrib*) = (void*)eglGetProcAddress("eglGetPlatformDisplay");
    D = plat(EGL_PLATFORM_SURFACELESS_MESA, 0, 0);
    if (!eglInitialize(D, 0, 0)) { D = 0; return 1; }
  }
  eglBindAPI(EGL_OPENGL_ES_API);
  EGLint at[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_DEPTH_SIZE, 16, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_NONE };
  if (!eglChooseConfig(D, at, &F, 1, &n) || n < 1) return 2;
  EGLint cv[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
  X = eglCreateContext(D, F, 0, cv);
  return X ? 0 : 3;
}
JNIEXPORT jint JNICALL Java_fake_Gl_size(JNIEnv* e, jclass k, jint w, jint h) {
  EGLint sz[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_NONE }; EGLSurface was = S;
  S = eglCreatePbufferSurface(D, F, sz);
  if (!S) return 4;
  if (!eglMakeCurrent(D, S, S, X)) return 5;
  if (was) eglDestroySurface(D, was);
  return 0;
}
JNIEXPORT void JNICALL Java_fake_Gl_close(JNIEnv* e, jclass k) {
  eglMakeCurrent(D, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
  if (S) eglDestroySurface(D, S);
  if (X) eglDestroyContext(D, X);
  S = 0; X = 0;
}
/* the picture as it stands, RGBA from the top row down, into a direct buffer of w * h * 4 */
JNIEXPORT jint JNICALL Java_fake_Gl_read(JNIEnv* e, jclass k, jint w, jint h, jobject to) {
  char *p = (*e)->GetDirectBufferAddress(e, to), *t = malloc(w * 4); int y; GLint was = 0;
  glGetIntegerv(GL_FRAMEBUFFER_BINDING, &was); glBindFramebuffer(GL_FRAMEBUFFER, 0);
  glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, w, h, GL_RGBA, GL_UNSIGNED_BYTE, p); glBindFramebuffer(GL_FRAMEBUFFER, was);
  for (y = 0; y < h / 2; y++) { char *a = p + y * w * 4, *b = p + (h - 1 - y) * w * 4; memcpy(t, a, w * 4); memcpy(a, b, w * 4); memcpy(b, t, w * 4); }
  free(t);
  return glGetError();
}
/* the same made small on the driver (mipmaps), its brightness only. It leaves the app's textures and frames bound as they were */
static GLuint T, B; static int tw, th; static EGLContext tx;
JNIEXPORT jint JNICALL Java_fake_Gl_small(JNIEnv* e, jclass k, jint w, jint h, jobject to) {
  unsigned char *o = (*e)->GetDirectBufferAddress(e, to), b[64 * 64 * 4]; int W = w >> 6, H = h >> 6, x, y; GLint f = 0, t = 0;
  if (W < 1 || H < 1 || W > 64 || H > 64) return -1;
  glGetIntegerv(GL_FRAMEBUFFER_BINDING, &f); glGetIntegerv(GL_TEXTURE_BINDING_2D, &t);
  if (tx != X) { tx = X; tw = 0; glGenTextures(1, &T); glGenFramebuffers(1, &B); }
  glBindFramebuffer(GL_FRAMEBUFFER, 0); glBindTexture(GL_TEXTURE_2D, T);
  if (tw != w || th != h) { tw = w; th = h; glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, 0); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE); }
  glCopyTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, 0, 0, w, h); glGenerateMipmap(GL_TEXTURE_2D);
  glBindFramebuffer(GL_FRAMEBUFFER, B); glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, T, 6);
  glPixelStorei(GL_PACK_ALIGNMENT, 1); glReadPixels(0, 0, W, H, GL_RGBA, GL_UNSIGNED_BYTE, b);
  glBindFramebuffer(GL_FRAMEBUFFER, f); glBindTexture(GL_TEXTURE_2D, t);
  for (y = 0; y < H; y++) for (x = 0; x < W; x++) { unsigned char *p = b + ((H - 1 - y) * W + x) * 4; o[y * W + x] = (p[0] * 77 + p[1] * 150 + p[2] * 29) >> 8; }
  return glGetError();
}''')
open(out + '/gl.c', 'w').write('\n'.join(cc) + '\n')
open(out + '/tape.js', 'w').write('// made by tests/pc/make_gl.py\nvar OPS={' + ',\n'.join(js) + '};\n')
