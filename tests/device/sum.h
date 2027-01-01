/* one number for a frame's picture, to compare a device's frames with the PC's: over the game's own columns, so without the borders beside a narrow room, which are
 * other ones from setting to setting. wide: how many columns are the game's own in a picture with sides (g_ws_frame_wide), or 0 */
#ifndef DEVICE_SUM_H
#define DEVICE_SUM_H
#include <stdint.h>
#include <string.h>
static uint32_t pic_sum(const uint16_t *p, int w, int h, int wide)
{
   int own = wide ? wide : w >= 320 ? w : 256, m = (w - own) / 2, x, y;
   uint64_t s, v;
   if (m < 0) { m = 0; own = w; }
   s = 1469598103934665603ull ^ (uint32_t)(own << 16 | h);          /* own, not w: beside a film the app puts borders, a bare core none */
   for (y = 0; y < h; y++)
      for (x = 0; x + 4 <= own; x += 4) { memcpy(&v, p + y * w + m + x, 8); s = (s ^ v) * 1099511628211ull; s ^= s >> 29; }
   return (uint32_t)(s ^ s >> 32);
}
#endif
