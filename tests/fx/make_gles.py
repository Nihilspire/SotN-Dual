#!/usr/bin/env python3
"""Android's GLES20 / GLES30 / GLES31 classes for the desktop, on a real GLES driver (Mesa), so Renderer3D and Fx3D run here as they are and draw
real pictures (Shot.java). Writes the Java classes and the JNI bridge into a folder: make_gles.py outdir. Constants come from Mesa's own headers.

The table: class, name, result, arguments. i int, f float, z boolean, A int[] + offset, G float[] + offset, B a direct Buffer (from its position), S String."""
import re, sys, os

T = """
20 glActiveTexture v i|20 glAttachShader v ii|20 glBindAttribLocation v iiS|20 glBindBuffer v ii|20 glBindFramebuffer v ii|20 glBindRenderbuffer v ii
20 glBindTexture v ii|20 glBlendColor v ffff|20 glBlendFunc v ii|20 glBlendFuncSeparate v iiii|20 glBufferData v iiBi|20 glCheckFramebufferStatus i i|20 glClear v i|20 glClearColor v ffff
20 glColorMask v zzzz|20 glCompileShader v i|20 glCopyTexSubImage2D v iiiiiiii|20 glCreateProgram i |20 glCreateShader i i|20 glDeleteBuffers v iA
20 glDeleteFramebuffers v iA|20 glDeleteRenderbuffers v iA|20 glDeleteShader v i|20 glDeleteTextures v iA|20 glDepthFunc v i|20 glDepthMask v z
20 glDisable v i|20 glDisableVertexAttribArray v i|20 glDrawArrays v iii|20 glEnable v i|20 glEnableVertexAttribArray v i|20 glFinish v |20 glGetError i
20 glFramebufferRenderbuffer v iiii|20 glFramebufferTexture2D v iiiii|20 glGenBuffers v iA|20 glGenFramebuffers v iA|20 glGenRenderbuffers v iA
20 glGenTextures v iA|20 glGetAttribLocation i iS|20 glGetIntegerv v iA|20 glGetProgramInfoLog S i|20 glGetProgramiv v iiA|20 glGetShaderInfoLog S i
20 glGetShaderiv v iiA|20 glGetString S i|20 glGetUniformLocation i iS|20 glLinkProgram v i|20 glPixelStorei v ii|20 glPolygonOffset v ff
20 glReadPixels v iiiiiiB|20 glRenderbufferStorage v iiii|20 glShaderSource v iS|20 glTexImage2D v iiiiiiiiB|20 glTexParameteri v iii
20 glTexSubImage2D v iiiiiiiiB|20 glUniform1f v if|20 glUniform1i v ii|20 glUniform2f v iff|20 glUniform3f v ifff|20 glUniform4f v iffff
20 glUniformMatrix4fv v iizG|20 glUseProgram v i|20 glVertexAttribPointer v iiiziB|20 glVertexAttribPointer v iiizii|20 glViewport v iiii
30 glBeginQuery v ii|30 glBlitFramebuffer v iiiiiiiiii|30 glEndQuery v i|30 glGenQueries v iA|30 glGetQueryObjectuiv v iiA|30 glInvalidateFramebuffer v iiA
30 glRenderbufferStorageMultisample v iiiii|31 glGetMultisamplefv v iiG
"""
J = {'i': 'int', 'f': 'float', 'z': 'boolean', 'v': 'void', 'S': 'String'}
C = {'i': 'jint', 'f': 'jfloat', 'z': 'jboolean', 'v': 'void', 'S': 'jstring'}
out = sys.argv[1]; os.makedirs(out + '/android/opengl', exist_ok=True)
const = {}
for h, cl in (('/usr/include/GLES2/gl2.h', 20), ('/usr/include/GLES3/gl3.h', 30), ('/usr/include/GLES3/gl31.h', 31)):
    for m in re.finditer(r'#define (GL_[A-Z0-9_]+)\s+(0x[0-9A-Fa-f]+|\d+)\s', open(h).read()):
        if not any(m[1] in const.get(c, {}) for c in (20, 30, 31)) and int(m[2], 0) < 1 << 32: const.setdefault(cl, {})[m[1]] = int(m[2], 0)
java = {20: [], 30: [], 31: []}
c = ['#include <jni.h>', '#include <GLES3/gl31.h>', '#include <EGL/egl.h>', '#include <EGL/eglext.h>', '#include <string.h>', '#include <stdlib.h>', '#include <stdio.h>', '']
for line in T.replace('\n', '|').split('|'):
    f = line.split()
    if not f: continue
    cl, name, res, args = int(f[0]), f[1], f[2], f[3] if len(f) > 3 else ''
    nat = name + ('_'.join(['']) if 'B' not in args else 'Buf')
    jp, jc, np, cp, pre, call, post = [], [], [], [], [], [], []
    for k, a in enumerate(args):
        n = 'a%d' % k
        if a in 'AG':
            t, ct = ('int[]', 'jintArray') if a == 'A' else ('float[]', 'jfloatArray'); g = 'Int' if a == 'A' else 'Float'
            jp += [f'{t} {n}', f'int o{k}']; jc += [n, f'o{k}']; np += [f'{t} {n}', f'int o{k}']; cp += [f'{ct} {n}', f'jint o{k}']
            pre.append(f'j{g.lower()}* p{k} = (*e)->Get{g}ArrayElements(e, {n}, 0);'); call.append(f'(void*)(p{k} + o{k})'); post.append(f'(*e)->Release{g}ArrayElements(e, {n}, p{k}, 0);')
        elif a == 'B':
            jp.append(f'java.nio.Buffer {n}'); jc += [n, f'at({n})']; np += [f'java.nio.Buffer {n}', f'int o{k}']; cp += [f'jobject {n}', f'jint o{k}']
            call.append(f'({n} ? (char*)(*e)->GetDirectBufferAddress(e, {n}) + o{k} : 0)')
        elif a == 'S':
            jp.append(f'String {n}'); jc.append(n); np.append(f'String {n}'); cp.append(f'jstring {n}')
            pre.append(f'const char* p{k} = (*e)->GetStringUTFChars(e, {n}, 0);'); post.append(f'(*e)->ReleaseStringUTFChars(e, {n}, p{k});')
            call.append(f'1, &p{k}, 0' if name == 'glShaderSource' else f'p{k}')
        else:
            jp.append(f'{J[a]} {n}'); jc.append(n); np.append(f'{J[a]} {n}'); cp.append(f'{C[a]} {n}')
            call.append(f'(void*)(long){n}' if name == 'glVertexAttribPointer' and k == 5 else n)
    if nat == name: java[cl].append(f' public static native {J[res]} {name}({", ".join(jp)});')
    else:
        java[cl].append(f' private static native {J[res]} {nat}({", ".join(np)});')
        java[cl].append(f' public static {J[res]} {name}({", ".join(jp)}) {{ {nat}({", ".join(jc)}); }}')
    body = ' '.join(pre)
    x = f'{name}({", ".join(call)})'
    if name.endswith('InfoLog'): body += f' char b[8192]; GLsizei n = 0; b[0] = 0; {name}(a0, 8191, &n, b); return (*e)->NewStringUTF(e, b);'
    elif res == 'S': body += f' const char* r = (const char*){x}; return r ? (*e)->NewStringUTF(e, r) : 0;'
    elif res == 'v': body += f' {x}; ' + ' '.join(post)
    else: body += f' {C[res]} r = {x}; ' + ' '.join(post) + ' return r;'
    c.append(f'JNIEXPORT {C[res]} JNICALL Java_android_opengl_GLES{cl}_{nat}(JNIEnv* e, jclass k_{"".join(", " + p for p in cp)}) {{ {body.strip()} }}')
for cl in java:
    ext = {20: '', 30: ' extends GLES20', 31: ' extends GLES30'}[cl]
    with open(f'{out}/android/opengl/GLES{cl}.java', 'w') as h:
        h.write(f'package android.opengl;\n/** The desktop\'s, made by make_gles.py. */\npublic class GLES{cl}{ext} {{\n')
        if cl == 20: h.write(' static { System.load(System.getProperty("gles.lib")); }\n static int at(java.nio.Buffer b) { return b == null ? 0 : b instanceof java.nio.ByteBuffer ? b.position() : b.position() * 4; }\n')
        for k, v in const.get(cl, {}).items(): h.write(f' public static final int {k} = {v if v < 1 << 31 else v - (1 << 32)};\n')
        h.write('\n'.join(java[cl]) + '\n}\n')
c.append(r'''
/* A window's worth of picture without a window: version 2 or 3, GLSurfaceView's config (RGBA8, depth 24). Returns 0, or where it stopped. */
JNIEXPORT jint JNICALL Java_com_jack_fusiondual_Shot_open(JNIEnv* e, jclass k, jint w, jint h, jint version) {
  EGLDisplay (*plat)(EGLenum, void*, const EGLAttrib*) = (void*)eglGetProcAddress("eglGetPlatformDisplay");
  EGLDisplay d = plat(EGL_PLATFORM_SURFACELESS_MESA, 0, 0); EGLint n = 0; EGLConfig cf;
  if (!eglInitialize(d, 0, 0)) return 1;
  eglBindAPI(EGL_OPENGL_ES_API);
  EGLint at[] = { EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_DEPTH_SIZE, 24, EGL_RENDERABLE_TYPE, version >= 3 ? 0x44 : 4, EGL_NONE };
  if (!eglChooseConfig(d, at, &cf, 1, &n) || n < 1) return 2;
  EGLint sz[] = { EGL_WIDTH, w, EGL_HEIGHT, h, EGL_NONE }; EGLSurface s = eglCreatePbufferSurface(d, cf, sz); if (!s) return 3;
  EGLint cv[] = { EGL_CONTEXT_MAJOR_VERSION, version, EGL_CONTEXT_MINOR_VERSION, 0, EGL_NONE }; EGLContext c = eglCreateContext(d, cf, 0, cv); if (!c) return 4;
  return eglMakeCurrent(d, s, s, c) ? 0 : 5;
}''')
open(out + '/bridge.c', 'w').write('\n'.join(c) + '\n')
