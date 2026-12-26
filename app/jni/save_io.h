#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>

#define MCD_BYTES 131072
/* a freshly formatted PS1 memory card: header frame, 15 free directory entries, 20 unused broken-sector entries */
static void format_card(uint8_t *d)
{
   unsigned off = 0, i;
   memset(d, 0, MCD_BYTES);
   d[off++] = 'M'; d[off++] = 'C'; off += 0x7d; d[off++] = 0x0e;
   for (i = 0; i < 15; i++) { d[off++] = 0xa0; off += 0x07; d[off++] = 0xff; d[off++] = 0xff; off += 0x75; d[off++] = 0xa0; }
   for (i = 0; i < 20; i++) { d[off++] = 0xff; d[off++] = 0xff; d[off++] = 0xff; d[off++] = 0xff; off += 0x04; d[off++] = 0xff; d[off++] = 0xff; off += 0x76; }
}
static int card_formatted(const uint8_t *d) { return d[0] == 'M' && d[1] == 'C'; }

enum { CARD_OK, CARD_NEW, CARD_INVALID, CARD_IO_ERROR, WRONG_DISC };

/* Never modify an existing file on startup. Only a missing card gets a fresh image. */
static int read_card(const char *path, void *live)
{
   FILE *f = fopen(path, "rb");
   if (!f) {
      if (errno != ENOENT) return CARD_IO_ERROR;
      format_card(live);
      return CARD_NEW;
   }
   static uint8_t buf[MCD_BYTES];
   size_t n = fread(buf, 1, sizeof buf, f);
   int extra = fgetc(f);
   int failed = ferror(f);
   if (fclose(f) || failed) return CARD_IO_ERROR;
   if (n != sizeof buf || extra != EOF || !card_formatted(buf)) return CARD_INVALID;
   memcpy(live, buf, sizeof buf);
   return CARD_OK;
}

static int save_file(const char *path, const void *buf, size_t size)
{
   char tmp[700];
   int n = snprintf(tmp, sizeof tmp, "%s.XXXXXX", path);
   if (!*path || n < 0 || (size_t)n >= sizeof tmp) return 0;
   int fd = mkstemp(tmp);
   if (fd < 0) return 0;
   FILE *f = fdopen(fd, "wb");
   if (!f) { close(fd); remove(tmp); return 0; }
   int ok = fwrite(buf, 1, size, f) == size && !ferror(f) && !fflush(f) && !fsync(fd);
   if (fclose(f)) ok = 0;
   if (ok && !rename(tmp, path)) return 1;
   remove(tmp);
   return 0;
}

static int replace_card(const char *path, void *live, const uint8_t *card)
{
   if (!card_formatted(card) || !save_file(path, card, MCD_BYTES)) return 0;
   memcpy(live, card, MCD_BYTES);
   return 1;
}
