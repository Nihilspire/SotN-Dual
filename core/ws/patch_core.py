#!/usr/bin/env python3
"""Add Symphony of the Night Dual's 16:9 picture to a pcsx_rearmed source tree (c8816799).

    python3 patch_core.py /path/to/pcsx_rearmed

Parasite Eve Dual's patch_core.py (itself from FF7 Decomp's) cut down to what SotN needs: psx_gpu_wide.c into the
NEON renderer, and edits to gpulib (the wide picture shown in place of VRAM, at its width, from the wide frame the
display start is on; view changes kept in order in the threaded renderer; whole-frame VRAM copies copied in it; 2x
enhancement waiting while it's on) and psx_gpu_if.c (the wide pass). The DMA chain hooks are in core/ws/gpu_ws.c,
which replaces gpulib's GPUdmaChain; the module is core/ws/sotn_ws.c; libretro.c is left alone (app/jni/psxlink.c
calls the module). And how the disc is read (0.35), for a card pulled out of the device while the game reads from it: a
piece of a .chd that can't be read is an error (cdriso.c gave the game whatever its buffer held, as if it were the
disc's), and the drive tries again for ten seconds, as a real one does, before the game hears of it (cdrom.c). So the
place kept as the card goes out has nothing wrong in it, and goes on once the card is back.
And the built-in BIOS's Latin letters (0.38): bios_letters.h, into psxbios.c, and into misc.c for the states.
Running it again changes nothing. The build scripts run it on ~/sotn-work/third_party.
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

DECLS = '''
// SotN Dual: the 16:9 picture (core/ws/sotn_ws.c)
int sotn_ws_display_width(void);
uint16_t *gpulib_sotn_wide_vram;
void (*gpulib_sotn_wide_set)(int w, int m);
void (*gpulib_sotn_wide_view)(const int16_t *v);
int (*gpulib_sotn_wide_copy)(int sx, int sy, int dx, int dy, int w, int h);
'''

WS_ASYNC = '''
// SotN Dual: a view change of the wide pass (gpulib_sotn_ws_view), kept in order with the drawing around it
extern void (*gpulib_sotn_wide_view)(const int16_t *v);
union cmd_sotn_view
{
  uint32_t u32s[4];
  struct {
    uint32_t cmd;
    int16_t v[5];
  };
};

void gpu_async_sotn_view(struct psx_gpu *gpu, const int16_t *v)
{
  struct psx_gpu_async *agpu = gpu->async;
  union cmd_sotn_view cmd;

  if (!agpu)
    return;
  if (RDPOS(agpu->idle) && agpu->pos_added == RDPOS(agpu->pos_used)) {
    gpulib_sotn_wide_view(v);
    return;
  }
  memset(&cmd, 0, sizeof(cmd));
  cmd.cmd = HTOLE32(FAKECMD_SOTN_VIEW << 24);
  memcpy(cmd.v, v, sizeof(cmd.v));
  do_add_with_wait(agpu, cmd.u32s, sizeof(cmd) / 4);
}

static int do_sotn_view(const union cmd_sotn_view *cmd)
{
  if (gpulib_sotn_wide_view)
    gpulib_sotn_wide_view(cmd->v);
  return sizeof(*cmd) / 4;
}
'''

WS_SET = '''
// SotN Dual: the renderer's wide pass on at width w (0 = off), and the shown width worked out again
int gpulib_sotn_ws_set(int w)
{
  if (w && !gpulib_sotn_wide_set)
    return 0;
  sync_renderer(&gpu);
  if (gpulib_sotn_wide_set)
    gpulib_sotn_wide_set(w, w ? (w - 256) / 2 : 0);
  if (w && !gpulib_sotn_wide_vram)
    return 0;
  update_width(&gpu);
  if (gpu_async_enabled(&gpu))
    gpu_async_notify_screen_change(&gpu);
  else
    renderer_notify_screen_change(&gpu.screen);
  return 1;
}

void gpulib_sotn_ws_view(const int16_t *v)
{
  if (!gpulib_sotn_wide_view)
    return;
  if (gpu_async_enabled(&gpu))
    gpu_async_sotn_view(&gpu, v);
  else
    gpulib_sotn_wide_view(v);
}

int gpulib_sotn_ws_prims(const uint32_t *words, int n)
{
  uint32_t e1 = gpu.ex_regs[1];
  int dummy = 0;
  if (gpu.cmd_len > 0 || gpu.dma.h || (gpu.frameskip.active && gpu.frameskip.allow))
    return 0;
  do_cmd_buffer(&gpu, (uint32_t *)words, n, &dummy, &dummy);
  if (gpu.ex_regs[1] != e1) {
    e1 = HTOLE32(e1);
    do_cmd_buffer(&gpu, &e1, 1, &dummy, &dummy);
  }
  return 1;
}

uint32_t gpulib_sotn_ws_status(void)
{
  return gpu.status;
}
'''


# 0.21, the lighting effects: the renderer idle, so the frame's kinds (psx_gpu_wide.c) can be read. A step of its own: a tree
# patched before 0.21 already has WS_SET.
WS_SYNC = '''
void gpulib_sotn_ws_sync(void)
{
  sync_renderer(&gpu);
}
'''


def edit(path, old, new, marker, count=1):
    """Replace old (found exactly count times) by new, unless marker is already in the file."""
    text = path.read_text(encoding='utf-8')
    if marker in text:
        return 'already'
    if text.count(old) != count:
        sys.exit('%s: anchor found %d times, not %d: %r' % (path, text.count(old), count, old[:60]))
    path.write_text(text.replace(old, new), encoding='utf-8')
    return 'patched'


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    gpulib = root / 'plugins' / 'gpulib'
    neon = root / 'plugins' / 'gpu_neon'
    shutil.copyfile(HERE / 'psx_gpu_wide.c', neon / 'psx_gpu' / 'psx_gpu_wide.c')
    shutil.copyfile(HERE / 'bios_letters.h', root / 'libpcsxcore' / 'bios_letters.h')

    steps = [
        (gpulib / 'gpu.c',
         '#include "../../include/compiler_features.h"\n',
         '#include "../../include/compiler_features.h"\n' + DECLS,
         'gpulib_sotn_wide_vram;'),
        # the wide frame is shown whole
        (gpulib / 'gpu.c',
         '    hres -= 4;\n  gpu->screen.x = x;\n',
         '    hres -= 4;\n  if (sotn_ws_display_width()) {\n    x = 0;\n    sw = hres = sotn_ws_display_width();\n  }\n'
         '  gpu->screen.x = x;\n',
         'sotn_ws_display_width()) {'),
        (gpulib / 'gpu.c',
         '// vim:shiftwidth=2:expandtab\n',
         WS_SET + '\n// vim:shiftwidth=2:expandtab\n',
         'gpulib_sotn_ws_set('),
        (gpulib / 'gpu.c',
         '\n// vim:shiftwidth=2:expandtab\n',
         WS_SYNC + '\n// vim:shiftwidth=2:expandtab\n',
         'gpulib_sotn_ws_sync('),
        (gpulib / 'gpu.c',
         '  renderer_update_caches(dx, dy, w, h, 0);\n  return 4;\n',
         '  renderer_update_caches(dx, dy, w, h, 0);\n'
         '  if (gpulib_sotn_wide_vram && gpulib_sotn_wide_copy)\n'
         '    gpulib_sotn_wide_copy(sx, sy, dx, dy, w, h);\n  return 4;\n',
         'gpulib_sotn_wide_copy(sx'),
        (gpulib / 'gpu_async.h',
         'void gpu_async_set_interlace(struct psx_gpu *gpu, int enable, int is_odd);\n',
         'void gpu_async_set_interlace(struct psx_gpu *gpu, int enable, int is_odd);\n'
         'void gpu_async_sotn_view(struct psx_gpu *gpu, const int16_t *v);\n',
         'void gpu_async_sotn_view('),
        (gpulib / 'gpu_async.h',
         '#define gpu_async_set_interlace(gpu, enable, is_odd)\n',
         '#define gpu_async_set_interlace(gpu, enable, is_odd)\n#define gpu_async_sotn_view(gpu, v)\n',
         '#define gpu_async_sotn_view('),
        (gpulib / 'gpu_async.c',
         '#define FAKECMD_BREAK         0xdcu\n',
         '#define FAKECMD_BREAK         0xdcu\n#define FAKECMD_SOTN_VIEW     0xdbu // SotN Dual: the wide pass\n',
         'FAKECMD_SOTN_VIEW'),
        (gpulib / 'gpu_async.c',
         'static STRHEAD_RET_TYPE gpu_async_thread(void *unused)\n',
         WS_ASYNC.lstrip('\n') + '\nstatic STRHEAD_RET_TYPE gpu_async_thread(void *unused)\n',
         'do_sotn_view('),
        (gpulib / 'gpu_async.c',
         '        case FAKECMD_BREAK:\n',
         '        case FAKECMD_SOTN_VIEW:\n          done += do_sotn_view(list);\n          break;\n'
         '        case FAKECMD_BREAK:\n',
         'done += do_sotn_view(list);'),
        # the wide picture is shown in place of VRAM, from the wide frame the display start is on; 2x waits
        (gpulib / 'vout_pl.c',
         '#include "../../frontend/plugin_lib.h"\n',
         '#include "../../frontend/plugin_lib.h"\nextern uint16_t *gpulib_sotn_wide_vram; // SotN Dual\n',
         'extern uint16_t *gpulib_sotn_wide_vram;'),
        (gpulib / 'vout_pl.c',
         '  uint8_t *vram = (uint8_t *)gpu->vram;\n',
         '  uint8_t *vram = (uint8_t *)(gpulib_sotn_wide_vram ? gpulib_sotn_wide_vram : gpu->vram);\n',
         'gpulib_sotn_wide_vram ? '),
        (gpulib / 'vout_pl.c',
         '  offset = (src_y * 1024 + src_x) * 2;\n',
         '  if (gpulib_sotn_wide_vram && !gpu->state.enhancement_active)\n'
         '    src_x = src_x >= 256 ? 512 : 0; // frame B (VRAM x 256) is the wide frame at x 512\n'
         '  offset = (src_y * 1024 + src_x) * 2;\n',
         'src_x >= 256 ? 512 : 0;'),
        (gpulib / 'vout_pl.c',
         '    gpu->state.enhancement_active =\n      w <= 512',
         '    gpu->state.enhancement_active = !gpulib_sotn_wide_vram &&\n      w <= 512',
         '!gpulib_sotn_wide_vram &&'),
        # a .chd's piece that can't be read is an error, and isn't taken for one that's there
        (root / 'libpcsxcore' / 'cdriso.c',
         '\t\tchd_read(chd_img->chd, hunk, chd_img->buffer +\n'
         '\t\t\tchd_img->current_buffer * chd_img->header->hunkbytes);\n',
         '\t\tchd_img->current_hunk[chd_img->current_buffer] = -1; // SotN Dual: until it is read\n'
         '\t\tif (chd_read(chd_img->chd, hunk, chd_img->buffer +\n'
         '\t\t\tchd_img->current_buffer * chd_img->header->hunkbytes) != CHDERR_NONE)\n'
         '\t\t\treturn -1;\n',
         'chd_img->current_hunk[chd_img->current_buffer] = -1; // SotN Dual'),
        (root / 'libpcsxcore' / 'cdriso.c',
         '\t\tchd_read(chd_img->chd, hunk, chd_img->buffer +\n\t\t\tbuffer * chd_img->header->hunkbytes);\n',
         '\t\tchd_img->current_hunk[buffer] = -1; // SotN Dual: until it is read\n'
         '\t\tif (chd_read(chd_img->chd, hunk, chd_img->buffer +\n'
         '\t\t\tbuffer * chd_img->header->hunkbytes) != CHDERR_NONE)\n'
         '\t\t\treturn -1;\n',
         'chd_img->current_hunk[buffer] = -1; // SotN Dual'),
        # the CD drive: a sector that can't be read is tried again, every 107 ms, 94 times
        (root / 'libpcsxcore' / 'cdrom.c',
         '\tif (!read_ok) {\n\t\tCDR_LOG_I("cdrReadInterrupt() Log: err\\n");\n',
         '\tstatic int again; // SotN Dual: ten seconds of trying again before the game is told\n'
         '\tif (read_ok)\n\t\tagain = 0;\n'
         '\telse if (again < 94) {\n\t\tagain++;\n\t\tcdr.sectorsRead--;\n'
         '\t\tCDRPLAYREAD_INT(cdReadTime * 8, 0);\n\t\treturn;\n\t}\n'
         '\tif (!read_ok) {\n\t\tCDR_LOG_I("cdrReadInterrupt() Log: err\\n");\n',
         'static int again;'),
        # the built-in BIOS's letters: ours over the core's, as it starts and after a state has brought its own copy of the ROM
        (root / 'libpcsxcore' / 'psxbios.c',
         '#include "sjisfont.h"\n',
         '#include "sjisfont.h"\n#include "bios_letters.h" // SotN Dual\n'
         'void psxBiosLetters(void)\n{\n\tletters_into((unsigned char *)psxRegs.ptrs.psxR + 0x66000);\n}\n',
         '#include "bios_letters.h"'),
        (root / 'libpcsxcore' / 'psxbios.c',
         '\tuncompress((Bytef *)(romc + 0x69d68), &len, font_889f, sizeof(font_889f));\n',
         '\tuncompress((Bytef *)(romc + 0x69d68), &len, font_889f, sizeof(font_889f));\n\tpsxBiosLetters(); // SotN Dual\n',
         'psxBiosLetters(); // SotN Dual'),
        (root / 'libpcsxcore' / 'misc.c',
         '\tSaveFuncs.read(f, psxRegs.ptrs.psxR, 0x00080000);\n',
         '\tSaveFuncs.read(f, psxRegs.ptrs.psxR, 0x00080000);\n'
         '\tif (Config.HLE) {\n\t\textern void psxBiosLetters(void);\n\t\tpsxBiosLetters(); // SotN Dual: a state from before 0.38 has the old ones\n\t}\n',
         'psxBiosLetters(); // SotN Dual'),
        # psx_gpu: the wide pass (psx_gpu_wide.c)
        (neon / 'psx_gpu_if.c',
         'static psx_gpu_struct egpu __attribute__((aligned(256)));\n',
         'static psx_gpu_struct egpu __attribute__((aligned(256)));\n'
         '#include "psx_gpu/psx_gpu_wide.c" // SotN Dual: the 16:9 picture\n',
         'psx_gpu_wide.c'),
        (neon / 'psx_gpu_if.c',
         '  if (gpu.state.enhancement_active)\n    ret = gpu_parse_enhanced(',
         '  if (wide_w)\n    ret = gpu_parse_wide(&egpu, list, count * 4, ex_regs,\n'
         '            cycles_sum, cycles_last, (u32 *)last_cmd);\n'
         '  else if (gpu.state.enhancement_active)\n    ret = gpu_parse_enhanced(',
         'gpu_parse_wide('),
        (neon / 'psx_gpu_if.c',
         '  update_texture_cache_region(&egpu, x, y, x + w - 1, y + h - 1);\n',
         '  update_texture_cache_region(&egpu, x, y, x + w - 1, y + h - 1);\n  wide_sync(x, y, w, h);\n',
         'wide_sync('),
        (neon / 'psx_gpu_if.c',
         'int renderer_init(void)\n{\n',
         'int renderer_init(void)\n{\n  gpulib_sotn_wide_set = wide_set;\n'
         '  gpulib_sotn_wide_view = wide_view;\n  gpulib_sotn_wide_copy = wide_copy;\n',
         'gpulib_sotn_wide_set = wide_set;'),
    ]
    for step in steps:
        path, old, new, marker = step[:4]
        print('%-40s %s' % (path.relative_to(root), edit(path, old, new, marker, *step[4:])))


if __name__ == '__main__':
    main()
