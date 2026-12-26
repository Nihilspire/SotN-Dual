/* Xenogears Dual: RetroAchievements, softcore only (ra.c), from 0.49
 * (Dual Playbook 13). rajni.c gives it to Java (Native.ra*); tests/ra runs it on the PC against mock servers.
 * Fire Emblem Dual 0.43's ra.h (Shantae's, Secret of Mana's, Portrait of Ruin's) for the PlayStation, the first disc Dual:
 * the set is asked for by the disc's hash, worked out in the menu page (menu/rahash.js, rcheevos' own PlayStation hash,
 * from a .chd too), and a disc swap is a media change. */
#ifndef XG_RA_H
#define XG_RA_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/* Our own events, past rc_client's (RC_CLIENT_EVENT_*, 1-19). */
#define XG_RA_EV_LOGIN 100   /* id: 0 or rc_client's error; title: the user's name or the error */
#define XG_RA_EV_LOAD  101   /* id: 0 or the error; points: game id; title: the game or the error;
                                description: "unlocked/total"; badge: the game's icon name */
/* The disc's hash is on RA but not linked to the set: RA answers with a stand-in game past a billion (RAWeb's
 * VirtualGameIdService; Dual Playbook 13). id: the kind (0 not working, 1 not tested, 2 needs a patch, 3 another);
 * points: the real game's ID; title: the stand-in's title; description: the hash. The host unloads it. */
#define XG_RA_EV_UNSUPPORTED 102
#define XG_RA_EV_MEDIA 103   /* the disc changed: id 0 or rc_client's error; description: the hash */
#define XG_RA_VIRTUAL_ID 1000000000u

typedef struct {
    unsigned id;
    const char *url;          /* valid until xg_ra_reply(id, ...) */
    const char *post;         /* NULL for a GET */
    const char *content_type; /* NULL: application/x-www-form-urlencoded */
} xg_ra_request_t;

/* The game's memory, from psxlink.c (testlib.c in the PC test): main RAM, 2 MB, and the scratchpad, 1 KB (the core gives its
 * address through RETRO_ENVIRONMENT_SET_MEMORY_MAPS); NULL while there is none. */
const uint8_t *xg_mem_ram(void);
const uint8_t *xg_mem_scratch(void);

int xg_ra_init(void);                       /* the client, softcore. 1 = ready */
void xg_ra_set_host(const char *host);      /* NULL or "": RetroAchievements.org (the tests' mock only) */
void xg_ra_login(const char *user, const char *secret, int is_token);
void xg_ra_logout(void);
void xg_ra_load_hash(const char *hash);     /* the disc's set, by rcheevos' PlayStation hash (32 hex digits) */
void xg_ra_change_media(const char *hash);  /* the other disc went in */
void xg_ra_unload_game(void);
void xg_ra_live(int live);                  /* 1: a game is loaded; 0 before it's unloaded */
void xg_ra_reset(void);                     /* the game reset, or a new game without a state: counts start again */
void xg_ra_idle(void);                      /* while paused: pings and retries */

/* Once after every retro_run of the app's frame loop (psxlink.c runFrame), on the emulation thread: fast-forward frames
 * too; none while paused. */
void xg_ra_frame(void);

/* Progress beside a save state, "<state>.ra" (.tmp, then renamed). saved: after the state's file is written (or, for the
 * safety save, as its bytes are taken); loaded: after a state loads (no file: every count starts again). Before the set has
 * come, a loaded state's bytes wait and go in when it loads. */
void xg_ra_state_saved(const char *state_path);
void xg_ra_state_loaded(const char *state_path);

/* The network: the host takes each request, does it, and answers it. */
int xg_ra_next_request(xg_ra_request_t *out, int wait_ms);   /* 1 = a request in out */
void xg_ra_reply(unsigned id, int http_status, const char *body, size_t len);
int xg_ra_pending(void);                    /* requests not yet answered */

/* Events for the host's messages: "type\x1fid\x1fpoints\x1ftitle\x1fdescription\x1fframe\x1fbadge". 0 = none waiting.
 * RA's own warning entries give no event. */
int xg_ra_poll_event(char *out, size_t size);

size_t xg_ra_user(char *out, size_t size);   /* "user\x1ftoken\x1fsoftcore score" or "" */
size_t xg_ra_game(char *out, size_t size);   /* "game id\x1ftitle\x1funlocked\x1ftotal\x1fhash" or "" (none for a stand-in) */
/* The ACHIEVEMENTS page: the set's whole list, as Fire Emblem Dual's fe_ra_list (ra.c says the fields). malloc'd, the
 * caller frees; NULL when no set is loaded. RA's warning entries are left out of the list and every count. */
char *xg_ra_list(size_t *len);
size_t xg_ra_user_agent_clause(char *out, size_t size);   /* "rcheevos/12.3" */
void xg_ra_frame_clock(int on);             /* tests: rc_client's clock counts frames (60 a second) */

#ifdef __cplusplus
}
#endif
#endif
