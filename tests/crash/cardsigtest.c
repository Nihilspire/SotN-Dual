/* tests/crash/cardsigtest.c - jni/cardsig.c on the PC (0.35): SIGINT, which Android sends to whoever has a file open on a card that's going out, is caught and handed to the
 * thread that waits for it, as often as it comes; the process lives. cardNot hands it back. Each case is a child that's really sent the signal. */
#include "../../app/jni/cardsig.c"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/wait.h>
#include <time.h>

static int fails, checks;
static void check(int ok, const char *what) { checks++; if (!ok) fails++; printf("%s %s\n", ok ? "ok  " : "FAIL", what); }
#define ASKED Java_com_jack_sotndual_Native_cardAsked(NULL, NULL)
static void ms(int n) { struct timespec t = { n / 1000, n % 1000 * 1000000L }; while (nanosleep(&t, &t)) ; }
static volatile int came;
static void *watch(void *p) { (void)p; while (ASKED) came++; came = -1; return NULL; }
/* CardWatch's thread; back once the handler is in place */
static void start(void)
{
   pthread_t t; struct sigaction a;
   pthread_create(&t, NULL, watch, NULL);
   for (int i = 0; i < 1000; i++) { sigaction(SIGINT, NULL, &a); if (a.sa_handler == asked) return; ms(2); }
   _exit(90);
}
static int waits(int n) { for (int i = 0; i < 1000 && came < n; i++) ms(2); return came >= n; }

static int thrice(void) { start(); for (int i = 1; i <= 3; i++) { kill(getpid(), SIGINT); if (!waits(i)) return i; ms(20); } return came == 3 ? 0 : 9; }
static int storm(void) { int n; start(); for (int i = 0; i < 100000; i++) kill(getpid(), SIGINT); if (!waits(1)) return 1; do { n = came; ms(100); } while (n != came); kill(getpid(), SIGINT); return waits(n + 1) ? 0 : 2; }
/* with the pipe closed to it, the handler's own write fails, and must not show */
static int errkept(void) { int w; start(); w = ends[1]; ends[1] = -1; errno = 77; raise(SIGINT); ends[1] = w; return errno == 77 ? 0 : 1; }
static int io[2]; static volatile int got = -9, why;
static void *reader(void *p) { char c; (void)p; errno = 0; got = (int)read(io[0], &c, 1); why = errno; return NULL; }
static int goeson(void)
{
   pthread_t t; start(); if (pipe(io)) return 1; pthread_create(&t, NULL, reader, NULL); ms(50);
   for (int i = 0; i < 5; i++) { pthread_kill(t, SIGINT); ms(10); }
   if (got != -9) return 2;
   if (write(io[1], "x", 1) != 1) return 3;
   pthread_join(t, NULL); return got == 1 && !why ? 0 : 4;
}
static int closed(void) { start(); return (fcntl(ends[0], F_GETFD) & fcntl(ends[1], F_GETFD) & FD_CLOEXEC) ? 0 : 1; }
static int before(void) { kill(getpid(), SIGINT); ms(200); return 1; }
static int back(void) { start(); kill(getpid(), SIGINT); if (!waits(1)) return 1; Java_com_jack_sotndual_Native_cardNot(NULL, NULL); ms(500); return 2; }
static int term(void) { start(); kill(getpid(), SIGTERM); ms(500); return 1; }

static void run(const char *what, int (*f)(void), int sig)
{
   int st, ok; pid_t p; char b[200]; fflush(stdout); p = fork();
   if (!p) { alarm(20); signal(SIGINT, SIG_DFL); _exit(f()); }
   waitpid(p, &st, 0);
   ok = sig ? WIFSIGNALED(st) && WTERMSIG(st) == sig : WIFEXITED(st) && !WEXITSTATUS(st);
   if (ok) snprintf(b, sizeof b, "%s", what); else snprintf(b, sizeof b, "%s: %s %d", what, WIFSIGNALED(st) ? "ended by signal" : "came back with", WIFSIGNALED(st) ? WTERMSIG(st) : WEXITSTATUS(st));
   check(ok, b);
}
int main(void)
{
   run("three requests, one after another: each is heard, and the process lives", thrice, 0);
   run("a hundred thousand at once: the process lives, and hears the next", storm, 0);
   run("what the thread it comes to was doing keeps its errno", errkept, 0);
   run("a read that waits goes on waiting", goeson, 0);
   run("the pipe isn't handed to other programs", closed, 0);
   run("before the first call it ends the process, as it always did", before, SIGINT);
   run("cardNot: it wasn't about a card, and ends the process", back, SIGINT);
   run("SIGTERM, Android's second word, still does", term, SIGTERM);
   printf("%d checks, %d failed\n", checks, fails);
   return fails != 0;
}
