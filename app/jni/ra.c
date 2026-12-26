/* Xenogears Dual: RetroAchievements, softcore only, from 0.49
 * (Dual Playbook 13). rajni.c gives it to Java; tests/ra runs it on the PC against mock servers.
 *
 * rcheevos 12.3.0 (jni/rcheevos, MIT, RetroAchievements.org) does the work. This is Fire Emblem Dual 0.43's native/ra.c
 * (Shantae Dual 0.61's, Secret of Mana Dual 0.34's, Portrait of Ruin Dual's, itself after upstream SeedlessDS's
 * app/src/main/cpp/ra_client.c, GPL-3.0-or-later) for the PlayStation (RA console 12), the first disc Dual:
 *  - Memory is RA's PlayStation map (rcheevos' consoleinfo.c), as RetroArch gives it with this core: 0x000000-0x1FFFFF main
 *    RAM (2 MB, 80000000), 0x200000-0x2003FF the scratchpad (1F800000, 1 KB; the core's SET_MEMORY_MAPS gives its address,
 *    psxlink.c keeps it). Nothing past 0x200400.
 *  - The set is asked for by the disc's hash, rcheevos' own PlayStation hash (the boot file's name and contents) worked out
 *    in the menu page from the disc file, a .chd too (rcheevos' reader has no CHD); tests check it against rcheevos' C.
 *    Disc 1 (SLUS_006.64) and Disc 2 (SLUS_006.69) are both linked to RA's game 11248, so a swap is a media change.
 *  - xg_ra_frame runs after each retro_run of the app's frame loop (psxlink.c runFrame) on the emulation thread, so every
 *    read sees a whole frame. Memory is read only there: anywhere else (a set loading, on the network's thread) the
 *    addresses answer zeros, which is all rc_client's check at load needs.
 *  - Progress goes with save states: psxlink.c's saveState / loadState call xg_ra_state_saved / _loaded, which keep
 *    "<state>.ra" beside each state; the safety save (stateBytes) writes it as the bytes are taken. A state loaded before
 *    its set has come (CONTINUE) keeps its bytes until the set loads.
 *  - Nothing here calls Java: requests and events wait in queues the host takes them from. One lock round every rc_client
 *    call. Hardcore never: rc_client_set_hardcore_enabled(0) first (the Dual has save states and fast forward; RA's server
 *    takes an unknown client's unlocks as softcore anyway).
 *  - RA's own warning entries are kept out of the list, the counts and the events.
 */
#include <errno.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "rc_client.h"
#include "rc_consoles.h"

#include "ra.h"

#ifdef __ANDROID__
/* toolchain/android-clang has no NDK headers: liblog's call as psxlink.c declares it (4 = ANDROID_LOG_INFO) */
extern int __android_log_print(int prio, const char *tag, const char *fmt, ...);
#define RA_LOG(...) __android_log_print(4, "XenogearsDualRA", __VA_ARGS__)
#else
#define RA_LOG(...) (fprintf(stderr, "ra: " __VA_ARGS__), fputc('\n', stderr))
#endif

#define FS "\x1f"
#define RA_RAM     0x000000u   /* RA's PlayStation map (rcheevos consoleinfo.c): main RAM, 2 MB */
#define RA_SCRATCH 0x200000u   /* the scratchpad, 1 KB */
#define RA_END     0x200400u

static rc_client_t *cl;
static pthread_mutex_t lk = PTHREAD_MUTEX_INITIALIZER;   /* every rc_client call, and the memory flags */
static int in_frame;                                      /* inside xg_ra_frame: the core's memory is whole */
static int live;
static char game_hash[33];
/* A state's progress that loaded before its set had come (CONTINUE at the app's start loads its state at once; the set
 * comes over the network after, or later still if that fetch fails): kept here and put in when the set loads. A state
 * saved meanwhile gets these bytes beside it. Gone with a state loaded with the set there or without progress, a reset, or
 * the game's end (live 0). Not with an unload: the app unloads to ask again for a set that failed. Under lk. */
static uint8_t *pend;
static size_t pend_n;

static void pend_clear(void) { free(pend); pend = NULL; pend_n = 0; }

/* ---- memory ---- */

/* One byte at RA's PlayStation address a; -1: no such address. The caller holds lk. rc_client checks every address when a
 * set loads, which can be before a frame (and on the network's thread): the memory is always there in the game, so outside
 * a frame the addresses answer zeros rather than "no such address" (that would disable those achievements for the
 * session). */
static int byte_at(uint32_t a)
{
    if (a >= RA_END) return -1;   /* nothing there in RA's map */
    if (!in_frame) return 0;
    if (a < RA_SCRATCH) { const uint8_t *m = xg_mem_ram(); return m ? m[a] : 0; }
    const uint8_t *s = xg_mem_scratch();
    return s ? s[a - RA_SCRATCH] : 0;
}

static uint32_t read_memory(uint32_t a, uint8_t *buf, uint32_t n, rc_client_t *c)
{
    (void)c;
    uint32_t done = 0;
    if (in_frame && a < RA_SCRATCH && n <= RA_SCRATCH - a) {   /* the usual case: a run of main RAM at once */
        const uint8_t *m = xg_mem_ram();
        if (m) { memcpy(buf, m + a, n); return n; }
    }
    for (; done < n; done++) {
        int v = byte_at(a + done);
        if (v < 0) break;
        buf[done] = (uint8_t)v;
    }
    return done;
}

/* ---- the network: a queue of requests the host answers ---- */

typedef struct req {
    struct req *next;
    unsigned id;
    int taken;
    char *url, *post, *ctype;
    rc_client_server_callback_t cb;
    void *cbdata;
} req_t;

static pthread_mutex_t qk = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t qc = PTHREAD_COND_INITIALIZER;
static req_t *reqs;
static unsigned next_id = 1;

static char *dup_or_null(const char *s) { return s ? strdup(s) : NULL; }

static void server_call(const rc_api_request_t *r, rc_client_server_callback_t cb, void *data, rc_client_t *c)
{
    (void)c;
    req_t *q = (req_t *)calloc(1, sizeof *q);
    if (!q) { rc_api_server_response_t e = {NULL, 0, RC_API_SERVER_RESPONSE_RETRYABLE_CLIENT_ERROR}; cb(&e, data); return; }
    q->url = dup_or_null(r->url ? r->url : "");
    q->post = dup_or_null(r->post_data);
    q->ctype = dup_or_null(r->content_type);
    q->cb = cb;
    q->cbdata = data;
    pthread_mutex_lock(&qk);
    q->id = next_id++;
    req_t **t = &reqs;
    while (*t) t = &(*t)->next;
    *t = q;
    pthread_cond_broadcast(&qc);
    pthread_mutex_unlock(&qk);
}

int xg_ra_next_request(xg_ra_request_t *out, int wait_ms)
{
    struct timespec until;
    clock_gettime(CLOCK_REALTIME, &until);
    until.tv_sec += wait_ms / 1000;
    until.tv_nsec += (long)(wait_ms % 1000) * 1000000L;
    if (until.tv_nsec >= 1000000000L) { until.tv_sec++; until.tv_nsec -= 1000000000L; }
    pthread_mutex_lock(&qk);
    for (;;) {
        for (req_t *q = reqs; q; q = q->next) {
            if (q->taken) continue;
            q->taken = 1;
            out->id = q->id;
            out->url = q->url;
            out->post = q->post;
            out->content_type = q->ctype;
            pthread_mutex_unlock(&qk);
            return 1;
        }
        if (wait_ms <= 0 || pthread_cond_timedwait(&qc, &qk, &until) == ETIMEDOUT) break;
    }
    pthread_mutex_unlock(&qk);
    return 0;
}

int xg_ra_pending(void)
{
    int n = 0;
    pthread_mutex_lock(&qk);
    for (req_t *q = reqs; q; q = q->next) n++;
    pthread_mutex_unlock(&qk);
    return n;
}

void xg_ra_reply(unsigned id, int http_status, const char *body, size_t len)
{
    pthread_mutex_lock(&qk);
    req_t *q = NULL;
    for (req_t **p = &reqs; *p; p = &(*p)->next)
        if ((*p)->id == id) { q = *p; *p = q->next; break; }
    pthread_mutex_unlock(&qk);
    if (!q) return;
    rc_api_server_response_t resp;
    resp.body = body;
    resp.body_length = body ? len : 0;
    resp.http_status_code = http_status;
    pthread_mutex_lock(&lk);
    q->cb(&resp, q->cbdata);
    pthread_mutex_unlock(&lk);
    free(q->url);
    free(q->post);
    free(q->ctype);
    free(q);
}

/* ---- events: a ring the host polls ---- */

#define EV_N 64
#define EV_LEN 512
static char evq[EV_N][EV_LEN];
static unsigned ev_head, ev_tail;   /* under qk */

static unsigned long frames_seen;   /* frames rc_client has looked at (under lk) */

/* ---- RA's warning entry (Portrait of Ruin Dual 0.30's; Dual Playbook 13) ----
 * For a client it doesn't know, RA's server puts an entry of its own into the set: "Warning: Unknown Emulator" ("Warning:
 * Outdated Emulator (please update)" for an old one), 0 points, which unlocks itself a few seconds in. Its ID is RAWeb's
 * Achievement::CLIENT_WARNING_ID. It isn't one of the game's achievements, and the app is softcore only anyway, so it stays
 * out of the list, the counts and the cards. rc_client still keeps it (and sends its unlock), as the server expects. */
#define RA_CLIENT_WARNING_ID 101000001u

static int client_warning(const rc_client_achievement_t *a)
{
    return a && (a->id == RA_CLIENT_WARNING_ID ||
                 (a->points == 0 && a->title && !strncmp(a->title, "Warning: ", 9)));
}

/* RA's stand-in for a disc it knows but hasn't linked to the set: a game ID past a billion (RAWeb's VirtualGameIdService)
 * with one entry, the server's own "Unsupported Game Version". No set here until the host unloads it. The caller holds lk. */
static int stand_in(rc_client_t *c)
{
    const rc_client_game_t *g = c && rc_client_is_game_loaded(c) ? rc_client_get_game_info(c) : NULL;
    return g && g->id > XG_RA_VIRTUAL_ID;
}

static int set_loaded(void) { return cl && rc_client_is_game_loaded(cl) && !stand_in(cl); }

typedef struct { unsigned unlocked, total, points, points_total, unsupported; } counts_t;

static unsigned less(unsigned v, unsigned by) { return v > by ? v - by : 0; }

/* the summary's counts without the warning entry; the caller holds lk */
static void game_counts(rc_client_t *c, counts_t *n)
{
    rc_client_user_game_summary_t s;
    memset(&s, 0, sizeof s);
    rc_client_get_user_game_summary(c, &s);
    n->unlocked = s.num_unlocked_achievements;
    n->total = s.num_core_achievements;
    n->points = s.points_unlocked;
    n->points_total = s.points_core;
    n->unsupported = s.num_unsupported_achievements;
    rc_client_achievement_list_t *l = rc_client_create_achievement_list(c, RC_CLIENT_ACHIEVEMENT_CATEGORY_CORE,
                                                                       RC_CLIENT_ACHIEVEMENT_LIST_GROUPING_LOCK_STATE);
    if (!l) return;
    for (uint32_t i = 0; i < l->num_buckets; i++)
        for (uint32_t j = 0; j < l->buckets[i].num_achievements; j++) {
            const rc_client_achievement_t *a = l->buckets[i].achievements[j];
            if (!client_warning(a)) continue;
            n->total = less(n->total, 1);
            n->points_total = less(n->points_total, a->points);
            if (a->unlocked & RC_CLIENT_ACHIEVEMENT_UNLOCKED_SOFTCORE) {   /* softcore only here */
                n->unlocked = less(n->unlocked, 1);
                n->points = less(n->points, a->points);
            }
            if (a->bucket == RC_CLIENT_ACHIEVEMENT_BUCKET_UNSUPPORTED) n->unsupported = less(n->unsupported, 1);
        }
    rc_client_destroy_achievement_list(l);
}

static void push_event(int type, unsigned id, unsigned points, const char *title, const char *desc, const char *badge)
{
    char e[EV_LEN];
    snprintf(e, sizeof e, "%d" FS "%u" FS "%u" FS "%s" FS "%s" FS "%lu" FS "%s", type, id, points, title ? title : "",
             desc ? desc : "", frames_seen, badge ? badge : "");
    pthread_mutex_lock(&qk);
    /* a measured count can move every frame: an update takes the place of the last one waiting for the same achievement,
     * so they never crowd an unlock out of the ring */
    char head[32];
    int hn = snprintf(head, sizeof head, "%d" FS "%u" FS, type, id);
    if (type == RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE && ev_tail != ev_head &&
        !strncmp(evq[(ev_tail - 1) % EV_N], head, (size_t)hn)) {
        memcpy(evq[(ev_tail - 1) % EV_N], e, EV_LEN);
    } else {
        if (ev_tail - ev_head == EV_N) ev_head++;   /* full: the oldest goes */
        memcpy(evq[ev_tail % EV_N], e, EV_LEN);
        ev_tail++;
    }
    pthread_mutex_unlock(&qk);
    if (type != RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE) {
        for (char *c = e; *c; c++) if (*c == 0x1f) *c = '|';
        RA_LOG("event %s", e);
    }
}

int xg_ra_poll_event(char *out, size_t size)
{
    int got = 0;
    pthread_mutex_lock(&qk);
    if (ev_head != ev_tail) {
        snprintf(out, size, "%s", evq[ev_head % EV_N]);
        ev_head++;
        got = 1;
    }
    pthread_mutex_unlock(&qk);
    return got;
}

static void event_handler(const rc_client_event_t *ev, rc_client_t *c)
{
    const rc_client_achievement_t *a = ev->achievement;
    if (stand_in(c)) {   /* nothing from RA's stand-in (its entry would complete its "set" a few seconds in) */
        RA_LOG("event %d for RA's stand-in game, not shown", (int)ev->type);
        return;
    }
    if (client_warning(a)) {   /* no card for RA's warning entry */
        RA_LOG("event %d for the server's warning entry %u, not shown", (int)ev->type, a->id);
        return;
    }
    switch (ev->type) {
    case RC_CLIENT_EVENT_ACHIEVEMENT_TRIGGERED:
    case RC_CLIENT_EVENT_ACHIEVEMENT_CHALLENGE_INDICATOR_SHOW:
    case RC_CLIENT_EVENT_ACHIEVEMENT_CHALLENGE_INDICATOR_HIDE:
        if (a) push_event((int)ev->type, a->id, a->points, a->title, a->description, a->badge_name);
        break;
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_SHOW:
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_UPDATE:
        if (a) push_event((int)ev->type, a->id, a->points, a->title, a->measured_progress, a->badge_name);
        break;
    case RC_CLIENT_EVENT_SUBSET_COMPLETED:
        push_event((int)ev->type, ev->subset ? ev->subset->id : 0, 0, ev->subset && ev->subset->title ? ev->subset->title : "",
                   "", ev->subset ? ev->subset->badge_name : "");
        break;
    case RC_CLIENT_EVENT_ACHIEVEMENT_PROGRESS_INDICATOR_HIDE:
    case RC_CLIENT_EVENT_GAME_COMPLETED:
    case RC_CLIENT_EVENT_DISCONNECTED:
    case RC_CLIENT_EVENT_RECONNECTED:
        push_event((int)ev->type, 0, 0, "", "", "");
        break;
    case RC_CLIENT_EVENT_SERVER_ERROR:
        push_event((int)ev->type, 0, 0, ev->server_error && ev->server_error->api ? ev->server_error->api : "",
                   ev->server_error && ev->server_error->error_message ? ev->server_error->error_message : "", "");
        break;
    default:   /* leaderboards do nothing in softcore; RESET comes only with hardcore */
        break;
    }
}

static void log_message(const char *m, const rc_client_t *c)
{
    (void)c;
    RA_LOG("rc %s", m);
}

/* ---- login and the game ---- */

static void login_cb(int result, const char *err, rc_client_t *c, void *ud)
{
    (void)ud;
    const rc_client_user_t *u = result == RC_OK ? rc_client_get_user_info(c) : NULL;
    push_event(XG_RA_EV_LOGIN, (unsigned)(result == RC_OK ? 0 : -result), u ? u->score_softcore : 0,
               u ? u->display_name : (err ? err : "login failed"), "", "");
}

static void load_cb(int result, const char *err, rc_client_t *c, void *ud)
{
    (void)ud;
    if (result != RC_OK) {   /* a state's progress waiting stays for the next try */
        push_event(XG_RA_EV_LOAD, (unsigned)-result, 0, err ? err : "no achievements for this game", game_hash, "");
        return;
    }
    const rc_client_game_t *v = rc_client_get_game_info(c);
    if (v && v->id > XG_RA_VIRTUAL_ID) {   /* RA's stand-in (above): a state's progress waiting stays where it is */
        unsigned off = v->id - XG_RA_VIRTUAL_ID, kind = off / 100000000u;
        RA_LOG("disc %s: RA's stand-in game %u (%s), not the set", game_hash, v->id, v->title ? v->title : "");
        push_event(XG_RA_EV_UNSUPPORTED, kind > 2 ? 3 : kind, off % 100000000u, v->title ? v->title : "", game_hash, "");
        return;
    }
    if (pend) {   /* called under lk (xg_ra_reply, xg_ra_idle, xg_ra_load_hash) */
        int r = rc_client_deserialize_progress_sized(c, pend, pend_n);
        RA_LOG("progress from before the set: %zu bytes, %s (%d)", pend_n, r == RC_OK ? "put in" : "refused", r);
        pend_clear();
    }
    const rc_client_game_t *g = rc_client_get_game_info(c);
    counts_t n;
    game_counts(c, &n);
    char d[64];
    snprintf(d, sizeof d, "%u/%u", n.unlocked, n.total);
    push_event(XG_RA_EV_LOAD, 0, g ? g->id : 0, g && g->title ? g->title : "", d, g ? g->badge_name : "");
}

static void media_cb(int result, const char *err, rc_client_t *c, void *ud)
{
    (void)c; (void)ud;
    RA_LOG("disc changed to %s: %s", game_hash, result == RC_OK ? "the same set" : (err ? err : "refused"));
    push_event(XG_RA_EV_MEDIA, (unsigned)(result == RC_OK ? 0 : -result), 0, result == RC_OK ? "" : (err ? err : "refused"),
               game_hash, "");
}

void xg_ra_set_host(const char *host)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_set_host(cl, host ? host : "");   /* "" = the default; NULL would crash it */
    /* not rc_api_set_image_host: with only the image host set, rcheevos 12.3 reads its unset global web host building each
     * badge's URL (Dual Playbook 13, Traps). Ra.java builds image URLs itself from the badge names. */
    pthread_mutex_unlock(&lk);
}

void xg_ra_login(const char *user, const char *secret, int is_token)
{
    pthread_mutex_lock(&lk);
    if (cl) {
        if (is_token) rc_client_begin_login_with_token(cl, user, secret, login_cb, NULL);
        else rc_client_begin_login_with_password(cl, user, secret, login_cb, NULL);
    }
    pthread_mutex_unlock(&lk);
}

void xg_ra_logout(void)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_logout(cl);
    pthread_mutex_unlock(&lk);
}

/* 32 lower-case hex digits, or nothing is asked for */
static int hash_ok(const char *h)
{
    if (!h || strlen(h) != 32) return 0;
    for (int i = 0; i < 32; i++) if (!((h[i] >= '0' && h[i] <= '9') || (h[i] >= 'a' && h[i] <= 'f'))) return 0;
    return 1;
}

void xg_ra_load_hash(const char *hash)
{
    if (!hash_ok(hash)) { push_event(XG_RA_EV_LOAD, 1, 0, "the disc hasn't been read yet", "", ""); return; }
    pthread_mutex_lock(&lk);
    memcpy(game_hash, hash, 33);
    RA_LOG("disc hash %s", game_hash);
    if (cl) rc_client_begin_load_game(cl, game_hash, load_cb, NULL);
    pthread_mutex_unlock(&lk);
}

void xg_ra_change_media(const char *hash)
{
    if (!hash_ok(hash)) return;
    pthread_mutex_lock(&lk);
    if (cl && set_loaded() && strcmp(game_hash, hash) != 0) {
        memcpy(game_hash, hash, 33);
        rc_client_begin_change_media(cl, game_hash, media_cb, NULL);
    }
    pthread_mutex_unlock(&lk);
}

void xg_ra_unload_game(void)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_unload_game(cl);
    pthread_mutex_unlock(&lk);
}

void xg_ra_live(int on)
{
    pthread_mutex_lock(&lk);
    live = on;
    if (!on) pend_clear();
    pthread_mutex_unlock(&lk);
}

void xg_ra_reset(void)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_reset(cl);
    pend_clear();
    pthread_mutex_unlock(&lk);
}

void xg_ra_idle(void)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_idle(cl);
    pthread_mutex_unlock(&lk);
}

size_t xg_ra_user(char *out, size_t size)
{
    out[0] = 0;
    pthread_mutex_lock(&lk);
    const rc_client_user_t *u = cl ? rc_client_get_user_info(cl) : NULL;
    if (u) snprintf(out, size, "%s" FS "%s" FS "%u", u->username ? u->username : "", u->token ? u->token : "",
                    u->score_softcore);
    pthread_mutex_unlock(&lk);
    return strlen(out);
}

size_t xg_ra_game(char *out, size_t size)
{
    out[0] = 0;
    pthread_mutex_lock(&lk);
    const rc_client_game_t *g = set_loaded() ? rc_client_get_game_info(cl) : NULL;
    if (g) {
        counts_t n;
        game_counts(cl, &n);
        snprintf(out, size, "%u" FS "%s" FS "%u" FS "%u" FS "%s", g->id, g->title ? g->title : "",
                 n.unlocked, n.total, g->hash ? g->hash : "");
    }
    pthread_mutex_unlock(&lk);
    return strlen(out);
}

/* ---- the ACHIEVEMENTS page's list (Portrait of Ruin Dual 0.29's) ----
 * Records split by \x1e, fields by \x1f (control characters in RA's text become spaces):
 *   the set:  "title\x1funlocked\x1ftotal\x1fpoints unlocked\x1fpoints in all\x1funsupported\x1ficon"
 *   then one per achievement, in the list's order:
 *             "bucket\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fprogress\x1fpercent\x1funlock time\x1ftype\x1frarity\x1fbadge" */

typedef struct { char *p; size_t n, cap; int bad; } sbuf_t;

static void sb_put(sbuf_t *b, const char *s, size_t n)
{
    if (b->bad) return;
    if (b->n + n + 1 > b->cap) {
        size_t cap = b->cap ? b->cap : 4096;
        while (b->n + n + 1 > cap) cap *= 2;
        char *p = (char *)realloc(b->p, cap);
        if (!p) { b->bad = 1; return; }
        b->p = p;
        b->cap = cap;
    }
    memcpy(b->p + b->n, s, n);
    b->n += n;
    b->p[b->n] = 0;
}

static void sb_text(sbuf_t *b, const char *s)
{
    if (!s) return;
    for (; *s; s++) {
        char c = (unsigned char)*s < 0x20 ? ' ' : *s;
        sb_put(b, &c, 1);
    }
}

static void sb_num(sbuf_t *b, const char *fmt, double v)
{
    char t[48];
    int n = snprintf(t, sizeof t, fmt, v);
    if (n > 0) sb_put(b, t, (size_t)n < sizeof t ? (size_t)n : sizeof t - 1);
}

static void sb_uint(sbuf_t *b, unsigned long long v)
{
    char t[24];
    int n = snprintf(t, sizeof t, "%llu", v);
    if (n > 0) sb_put(b, t, (size_t)n);
}

char *xg_ra_list(size_t *len)
{
    sbuf_t b;
    memset(&b, 0, sizeof b);
    *len = 0;
    pthread_mutex_lock(&lk);
    const rc_client_game_t *g = set_loaded() ? rc_client_get_game_info(cl) : NULL;
    if (g) {
        counts_t n;
        game_counts(cl, &n);
        sb_text(&b, g->title);
        unsigned v[5] = { n.unlocked, n.total, n.points, n.points_total, n.unsupported };
        for (int i = 0; i < 5; i++) { sb_put(&b, FS, 1); sb_uint(&b, v[i]); }
        sb_put(&b, FS, 1);
        sb_text(&b, g->badge_name);   /* the game's icon */
        rc_client_achievement_list_t *l = rc_client_create_achievement_list(cl, RC_CLIENT_ACHIEVEMENT_CATEGORY_CORE,
                                                                           RC_CLIENT_ACHIEVEMENT_LIST_GROUPING_PROGRESS);
        if (l) {
            for (uint32_t i = 0; i < l->num_buckets; i++) {
                const rc_client_achievement_bucket_t *k = &l->buckets[i];
                for (uint32_t j = 0; j < k->num_achievements; j++) {
                    const rc_client_achievement_t *a = k->achievements[j];
                    if (client_warning(a)) continue;
                    sb_put(&b, "\x1e", 1);
                    sb_uint(&b, k->bucket_type); sb_put(&b, FS, 1);
                    sb_uint(&b, a->id); sb_put(&b, FS, 1);
                    sb_uint(&b, a->points); sb_put(&b, FS, 1);
                    sb_text(&b, a->title); sb_put(&b, FS, 1);
                    sb_text(&b, a->description); sb_put(&b, FS, 1);
                    sb_text(&b, a->measured_progress); sb_put(&b, FS, 1);
                    sb_num(&b, "%.1f", a->measured_percent); sb_put(&b, FS, 1);
                    sb_uint(&b, a->unlock_time > 0 ? (unsigned long long)a->unlock_time : 0); sb_put(&b, FS, 1);
                    sb_uint(&b, a->type); sb_put(&b, FS, 1);
                    sb_num(&b, "%.2f", a->rarity); sb_put(&b, FS, 1);
                    sb_text(&b, a->badge_name);   /* its badge */
                }
            }
            rc_client_destroy_achievement_list(l);
        }
    }
    pthread_mutex_unlock(&lk);
    if (b.bad || !b.p) { free(b.p); return NULL; }
    *len = b.n;
    return b.p;
}

static rc_clock_t frame_clock(const rc_client_t *c)
{
    (void)c;
    return (rc_clock_t)(1000000 + frames_seen * 1000 / 60);   /* rc_client's retry and ping timing, in frames */
}

void xg_ra_frame_clock(int on)
{
    pthread_mutex_lock(&lk);
    if (cl) rc_client_set_get_time_millisecs_function(cl, on ? frame_clock : NULL);
    pthread_mutex_unlock(&lk);
}

size_t xg_ra_user_agent_clause(char *out, size_t size)
{
    out[0] = 0;
    pthread_mutex_lock(&lk);
    if (cl) rc_client_get_user_agent_clause(cl, out, size);
    pthread_mutex_unlock(&lk);
    return strlen(out);
}

/* ---- the frame and the states (emulation thread) ---- */

void xg_ra_frame(void)
{
    pthread_mutex_lock(&lk);
    if (live && cl) {
        in_frame = 1;
        frames_seen++;
        rc_client_do_frame(cl);
        in_frame = 0;
    }
    pthread_mutex_unlock(&lk);
}

/* Writes n bytes to f through f.tmp, so a cut-off write never leaves half a file. */
static int write_whole(const char *f, const uint8_t *buf, size_t n)
{
    char tmp[1210];
    int ok = 0;
    snprintf(tmp, sizeof tmp, "%s.tmp", f);
    FILE *o = fopen(tmp, "wb");
    if (o) {
        ok = fwrite(buf, 1, n, o) == n;
        ok = (fclose(o) == 0) && ok;
        ok = ok && rename(tmp, f) == 0;
        if (!ok) remove(tmp);
    }
    return ok;
}

/* Reads all of f; NULL when there is none (or it is empty, unreadable or far too big to be progress). */
static uint8_t *read_whole(const char *f, long *n)
{
    FILE *i = fopen(f, "rb");
    uint8_t *buf = NULL;
    *n = 0;
    if (!i) return NULL;
    if (fseek(i, 0, SEEK_END) == 0) *n = ftell(i);
    if (*n > 0 && *n < (8L << 20) && fseek(i, 0, SEEK_SET) == 0 && (buf = (uint8_t *)malloc((size_t)*n)) != NULL &&
        fread(buf, 1, (size_t)*n, i) != (size_t)*n) { free(buf); buf = NULL; }
    fclose(i);
    if (!buf) *n = 0;
    return buf;
}

void xg_ra_state_saved(const char *state)
{
    char f[1100];
    snprintf(f, sizeof f, "%s.ra", state);
    pthread_mutex_lock(&lk);
    if (!set_loaded()) {
        /* No set (RetroAchievements off, CONTINUE at start, or the fetch still going or failed). A loaded state's progress
         * waiting in pend goes beside this one too, since the game hasn't counted anything without a set; else none, and an
         * old file goes. */
        if (pend) {
            int ok = write_whole(f, pend, pend_n);
            if (!ok) remove(f);
            RA_LOG("progress %s: %zu bytes from before the set, %s", f, pend_n, ok ? "written" : "NOT written");
        } else {
            remove(f);
        }
    } else {
        size_t n = rc_client_progress_size(cl);
        uint8_t *buf = n ? (uint8_t *)malloc(n) : NULL;
        int ok = buf && rc_client_serialize_progress_sized(cl, buf, n) == RC_OK && write_whole(f, buf, n);
        if (!ok) remove(f);
        RA_LOG("progress %s: %zu bytes, %s", f, n, ok ? "written" : "NOT written");
        free(buf);
    }
    pthread_mutex_unlock(&lk);
}

void xg_ra_state_loaded(const char *state)
{
    char f[1100];
    long n = 0;
    snprintf(f, sizeof f, "%s.ra", state);
    uint8_t *buf = read_whole(f, &n);
    pthread_mutex_lock(&lk);
    pend_clear();   /* this state's progress wins over one still waiting from before the set */
    if (set_loaded()) {
        /* no file: rc_client starts every achievement's progress again, as for a state from before RA */
        int r = rc_client_deserialize_progress_sized(cl, buf, buf ? (size_t)n : 0);
        RA_LOG("progress %s: %s (%d)", f, buf ? "restored" : "none, started again", r);
        free(buf);
    } else if (buf) {
        pend = buf;
        pend_n = (size_t)n;
        RA_LOG("progress %s: kept until the set loads (%ld bytes)", f, n);
    }
    pthread_mutex_unlock(&lk);
}

int xg_ra_init(void)
{
    pthread_mutex_lock(&lk);
    if (!cl) {
        cl = rc_client_create(read_memory, server_call);
        if (cl) {
            rc_client_set_hardcore_enabled(cl, 0);
            rc_client_set_encore_mode_enabled(cl, 0);
            rc_client_set_unofficial_enabled(cl, 0);
            rc_client_set_spectator_mode_enabled(cl, 0);
            rc_client_set_event_handler(cl, event_handler);
            const char *v = getenv("XG_RA_VERBOSE");   /* tests only */
            rc_client_enable_logging(cl, v && *v ? RC_CLIENT_LOG_LEVEL_VERBOSE : RC_CLIENT_LOG_LEVEL_WARN, log_message);
        }
    }
    int ok = cl != NULL;
    pthread_mutex_unlock(&lk);
    return ok;
}
