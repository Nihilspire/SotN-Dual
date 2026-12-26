/* crashlog.h - what went wrong last run, native side (Dual Playbook chapter 15; ported from Wario Land 2 Dual 0.18).
 *
 * A crash in native code (a bad read, an abort) writes a short text file before Android ends the app: the signal, the
 * thread, what native code was doing (W) and how many frames had run, and the call chain as library + offset from that
 * library's load address ("libsotnlink.so+0x1234", "libpcsx_rearmed.so+0x5678"), which llvm-symbolizer --obj=<that .so>
 * names. CrashReport.java reads it at the next start. The handler is async-signal-safe: no malloc, no stdio, no dladdr.
 *
 * Built into libsotnlink.so beside psxlink.c (build_jni.sh, with -fno-omit-frame-pointer). On Android this file also holds
 * the JNI entry Native.crashInstall(String path), so psxlink.c only needs the markers below. */
#ifndef CRASHLOG_H
#define CRASHLOG_H

/* Installs the handler; path is where a crash writes its report. Call it once, before the core starts. */
void crashlog_install(const char *path);

/* What native code is doing now: a string literal ("loading the disc", "running a frame (the core)"), kept by pointer,
 * never copied. Any thread; one global marker, so set it only on the emulator thread or at load and state calls. */
void crashlog_where(const char *what);
#ifndef W
#define W(s) crashlog_where(s)
#endif

/* Frames run so far, shown in the report as "frames run". Bump it once per runFrame with crashlog_frame(). */
extern volatile unsigned long crashlog_frames;
static inline void crashlog_frame(void) { crashlog_frames++; }

#endif
