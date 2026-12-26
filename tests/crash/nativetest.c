/* test/crash/nativetest.c - jni/crashlog.c on the PC (Dual Playbook chapter 15; after Wario Land 2 Dual 0.18's test).
 * Each case runs in a child that really crashes; the parent checks the report file and that the child still died of its
 * own signal (the handler hands the crash back, so Android's tombstone and "app keeps stopping" still come). */
#define _GNU_SOURCE
#include "../../app/jni/crashlog.h"
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/wait.h>
#include <unistd.h>

static int fails, checks;
static void check(int ok, const char *what) { checks++; if (!ok) { fails++; printf("FAIL %s\n", what); } else printf("ok   %s\n", what); }

#if defined(__clang__)
#define KEEP __attribute__((noinline))
#else
#define KEEP __attribute__((noinline, noclone))
#endif
/* deep3 keeps a local on the stack, so gcc 15 gives it a frame (see run.sh) */
KEEP void deep3(volatile int *p) { volatile int one = 1; *p = one; }
KEEP void deep2(volatile int *p) { deep3(p); __asm__ volatile(""); }
KEEP void deep1(volatile int *p) { deep2(p); __asm__ volatile(""); }
KEEP void do_abort(void) { abort(); }
KEEP int do_div(volatile int z) { return 7 / z; }

static char *slurp(const char *path) {
  FILE *f = fopen(path, "rb"); if (!f) return NULL;
  static char buf[1 << 16]; size_t n = fread(buf, 1, sizeof buf - 1, f); fclose(f); buf[n] = 0; return buf;
}

static const char *expect_doing = "running a frame (the core)";

static void run(const char *name, int expect_sig, void (*body)(void), const char *path) {
  unlink(path);
  pid_t p = fork();
  if (!p) {
    crashlog_install(path);
    W("running a frame (the core)");          /* the marker API psxlink.c uses */
    for (int i = 0; i < 1234; i++) crashlog_frame();
    body();
    _exit(0);
  }
  int st; waitpid(p, &st, 0);
  char what[160];
  snprintf(what, sizeof what, "%s: the child died of signal %d", name, expect_sig);
  check(WIFSIGNALED(st) && WTERMSIG(st) == expect_sig, what);
  char *r = slurp(path);
  snprintf(what, sizeof what, "%s: a report was written", name); check(r != NULL, what);
  if (!r) return;
  char want[64]; snprintf(want, sizeof want, "signal %d (", expect_sig);
  snprintf(what, sizeof what, "%s: names the signal", name); check(strstr(r, want) != NULL, what);
  char doing[96]; snprintf(doing, sizeof doing, "doing %s\n", expect_doing);
  snprintf(what, sizeof what, "%s: says what native code was doing", name); check(strstr(r, doing) != NULL, what);
  snprintf(what, sizeof what, "%s: frames run", name); check(strstr(r, "frames run 1234\n") != NULL, what);
  snprintf(what, sizeof what, "%s: the pid and the time", name);
  char pidl[32]; snprintf(pidl, sizeof pidl, "pid %d\n", (int)p);
  check(strstr(r, pidl) && strstr(r, "\ntime 1") , what);
  snprintf(what, sizeof what, "%s: has a backtrace that ends", name); check(strstr(r, "backtrace:\n  #00 ") && strstr(r, "\nend\n"), what);
  snprintf(what, sizeof what, "%s: names this program in the frames", name); check(strstr(r, "nativetest+0x") != NULL, what);
  printf("----- %s -----\n%s", name, r);
}

static void segv(void) { deep1((volatile int *)16); }
static void abrt(void) { do_abort(); }
static void fpe(void) { do_div(0); }
static void trap(void) { __builtin_trap(); }
/* a frame chain into nowhere must end the walk, not fault in the handler (plain assembly: gcc won't let C code clobber rbp) */
#if defined(__x86_64__)
__asm__(".text\n.globl badfp_asm\n.type badfp_asm, @function\nbadfp_asm:\n  mov $0x10000000, %rbp\n  movl $1, 0x10\n  ret\n");
void badfp_asm(void);
static void badfp(void) { badfp_asm(); }
#else
static void badfp(void) { raise(SIGSEGV); }
#endif
/* a crash on another thread, named as Android names the thread that runs the game (GLThread) */
static void *gl_thread(void *a) { (void)a; prctl(PR_SET_NAME, "GLThread 4242", 0, 0, 0); deep1((volatile int *)32); return NULL; }
static void thread(void) { pthread_t t; pthread_create(&t, NULL, gl_thread, NULL); pthread_join(t, NULL); }
/* a crash in code made at run time (like the core's dynarec), which no library holds */
static void jit(void) {
#if defined(__x86_64__)
  unsigned char *c = mmap(NULL, 4096, PROT_READ | PROT_WRITE | PROT_EXEC, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (c == MAP_FAILED) _exit(3);
  static const unsigned char code[] = { 0xc7, 0x04, 0x25, 0x10, 0, 0, 0, 1, 0, 0, 0, 0xc3 };   /* movl $1, 0x10; ret */
  memcpy(c, code, sizeof code);
  ((void (*)(void))c)();
#else
  raise(SIGSEGV);
#endif
}

int main(int argc, char **argv) {
  const char *path = argc > 1 ? argv[1] : "/tmp/crashlog-test.txt";
  run("SIGSEGV in deep3", SIGSEGV, segv, path);
  char *r = slurp(path);
  /* the chain: deep3 <- deep2 <- deep1, by symbol through addr2line in run.sh; here at least 4 frames */
  int frames = 0; for (char *q = r; q && (q = strstr(q, "\n  #")); q++) frames++;
  check(frames >= 4, "SIGSEGV: at least 4 frames");
  check(r && strstr(r, "fault address 0x10\n") != NULL, "SIGSEGV: the fault address");
  check(r && strstr(r, "code 1\n") != NULL && !strstr(r, "(sent, not a fault)"), "SIGSEGV: a fault, not sent");
  run("abort()", SIGABRT, abrt, path);
  r = slurp(path);
  check(r && strstr(r, "(sent, not a fault)") != NULL, "abort: marked as sent");
  check(r && strstr(r, "libc.so.6+0x") != NULL, "abort: libc's frames named from its load address");
  run("divide by zero", SIGFPE, fpe, path);
#if defined(__x86_64__)
  run("trap instruction", SIGILL, trap, path);
#else
  run("trap instruction", SIGTRAP, trap, path);
#endif
  run("bad frame pointer", SIGSEGV, badfp, path);
  r = slurp(path);
  check(r && (strstr(r, "unreadable address") || strstr(r, "\nend\n")), "bad frame pointer: the walk stops cleanly");
  run("crash on the GL thread", SIGSEGV, thread, path);
  r = slurp(path);
  check(r && strstr(r, "\nthread GLThread 4242 (tid ") != NULL, "GL thread: the thread named");
  check(r && strstr(r, "fault address 0x20\n") != NULL, "GL thread: its fault address");
  run("crash in generated code", SIGSEGV, jit, path);
#if defined(__x86_64__)
  r = slurp(path);
  check(r && strstr(r, "  #00 ") && strstr(strstr(r, "  #00 "), "(anonymous)+0x0\n") != NULL, "generated code: named from /proc/self/maps");
#endif
  printf("%d checks, %d failed\n", checks, fails);
  return fails != 0;
}
