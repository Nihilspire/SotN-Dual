#include <assert.h>
#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>

static int fail_flush, fail_close, fail_sync, fail_rename;
static int flush_test(FILE *f) { return fail_flush ? EOF : fflush(f); }
static int close_test(FILE *f) { int status = fclose(f); return fail_close ? EOF : status; }
static int sync_test(int fd) { return fail_sync ? -1 : fsync(fd); }
static int rename_test(const char *a, const char *b) { return fail_rename ? -1 : rename(a,b); }
#define fflush flush_test
#define fclose close_test
#define fsync sync_test
#define rename rename_test
#include "../../app/jni/save_io.h"

int main(void) {
    static uint8_t live[MCD_BYTES], old[MCD_BYTES], next[MCD_BYTES], disk[MCD_BYTES];
    const char *p = "card.srm";
    assert(read_card(p, live) == CARD_NEW);
    assert(card_formatted(live));
    memcpy(old, live, sizeof old);
    memcpy(next, live, sizeof next);
    next[8192] = 42;
    assert(save_file(p, old, sizeof old));
    int *faults[] = {&fail_flush, &fail_close, &fail_sync, &fail_rename};
    for (int i = 0; i < 4; ++i) {
        *faults[i] = 1;
        assert(!replace_card(p, live, next));
        *faults[i] = 0;
        assert(read_card(p, disk) == CARD_OK);
        assert(!memcmp(old, disk, sizeof old) && !memcmp(old, live, sizeof old));
    }
    assert(replace_card(p, live, next));
    assert(read_card(p, disk) == CARD_OK);
    assert(!memcmp(next, live, sizeof next) && !memcmp(next, disk, sizeof next));
    assert(save_file(p, old, 17));
    assert(read_card(p, live) == CARD_INVALID);
    assert(!memcmp(live, next, sizeof next));
    FILE *f = fopen(p, "rb");
    assert(f && !fseek(f, 0, SEEK_END) && ftell(f) == 17);
    fclose(f);
    old[0] = 0;
    assert(!replace_card(p, live, old));
    assert(save_file(p, old, sizeof old));
    assert(read_card(p, live) == CARD_INVALID);
    assert(read_card(".", live) == CARD_IO_ERROR);
    assert(!memcmp(live, next, sizeof next));
    puts("PASS native card reads, failed flush/close/sync/rename, replacement and recovery");
}
