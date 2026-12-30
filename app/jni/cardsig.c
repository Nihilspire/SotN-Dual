/* cardsig.c - Android asks for the files on a card to be closed (0.35, Koudelka Dual 0.19's; CardWatch.java does the rest).
 *
 * Before Android takes an SD card or a USB drive away, ejected or pulled out, its volume daemon looks for processes with a file open
 * there and sends each of them SIGINT. Five seconds later it looks again, and only then ends whoever still has one (vold's
 * KillProcessesUsingPath, the same from Android 6 to 16). So the signal is a request with five seconds to it. Left alone, though, SIGINT
 * ends a process on the spot, as it did this app up to 0.34, and the next start took that for a crash.
 *
 * So it's caught here and handed on through a pipe to a Java thread that waits for it: the app closes its files and stays. SIGTERM and
 * SIGKILL, which come after the second look, are left as they are.
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <errno.h>
#include <fcntl.h>
#include <jni.h>
#include <signal.h>
#include <string.h>
#include <unistd.h>

static int ends[2] = { -1, -1 };        /* the pipe: the handler writes, the thread below reads */

/* only what a signal handler may do; a full pipe has said it already */
static void asked(int sig)
{
   int was = errno;
   ssize_t n = write(ends[1], "", 1);
   (void)n; (void)sig;
   errno = was;
}

/* Waits for the next request. The first call puts the handler in place. False when it can't be done: then SIGINT does what it always did.
 * One thread only (CardWatch's own), for as long as the process runs. */
JNIEXPORT jboolean JNICALL Java_com_jack_sotndual_Native_cardAsked(JNIEnv *env, jclass c)
{
   char b[16]; ssize_t n;
   (void)env; (void)c;
   if (ends[0] < 0) {
      struct sigaction a;
      if (pipe2(ends, O_CLOEXEC)) { ends[0] = ends[1] = -1; return JNI_FALSE; }
      fcntl(ends[1], F_SETFL, O_NONBLOCK);
      memset(&a, 0, sizeof(a));
      a.sa_handler = asked;
      a.sa_flags = SA_RESTART | SA_ONSTACK;
      if (sigaction(SIGINT, &a, NULL)) { close(ends[0]); close(ends[1]); ends[0] = ends[1] = -1; return JNI_FALSE; }
   }
   do n = read(ends[0], b, sizeof(b)); while (n < 0 && errno == EINTR);
   return n > 0 ? JNI_TRUE : JNI_FALSE;
}

/* It wasn't for a card: on an older Android the device's own storage goes the same way when it's switched off. Then the signal does what it
 * always does, and nothing has to wait for this app. */
JNIEXPORT void JNICALL Java_com_jack_sotndual_Native_cardNot(JNIEnv *env, jclass c)
{
   (void)env; (void)c;
   signal(SIGINT, SIG_DFL);
   kill(getpid(), SIGINT);
}
