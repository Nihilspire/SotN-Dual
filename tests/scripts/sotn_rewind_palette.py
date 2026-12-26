#!/usr/bin/env python3
"""Run with an optional host driver directory. Uses the WSL 2666 fixture and temporary card copies."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageChops, ImageStat

work = Path.home() / "sotn-work"
host = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else work / "b/work/host"


def check(width, tmp):
    card = tmp / "test.srm"
    shutil.copyfile(work / "saves/2666.srm", card)
    with subprocess.Popen(["./drive"], cwd=host, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as proc:
        def command(line):
            print(line, file=proc.stdin, flush=True)
            result = proc.stdout.readline()
            if not result:
                raise RuntimeError("driver stopped during " + line)
            return result.strip()

        def background():
            # This wall stays motionless above the player for the entire walk.
            path = tmp / "frame.ppm"
            command("shot " + str(path))
            with Image.open(path) as frame:
                x, y = frame.width // 2, frame.height // 2
                assert frame.width == (width or 256), frame.size
                return frame.crop((x - 80, y - 55, x + 80, y))

        try:
            command(f"init {work}/sys {tmp}")
            command("var pcsx_rearmed_memcard1 libretro")
            command("var pcsx_rearmed_frameskip_type disabled")
            assert command(f"load {work}/disc/sotn.cue {card} 0") == "1 SLUS00067"
            command("framed 1")
            command(f"wide {width} 1")
            assert command(f"loadstate {work}/states/2666_f4288.state") == "1"
            command("rewind 1 2 64")
            for line in ("run 10", "btn 80", "run 120", "btn 0", "run 4"):
                command(line)
            start = command("read 800973f0 4")
            command("btn 40")
            command("run 120")
            command("btn 0")
            assert start != command("read 800973f0 4")
            ref = background()
            assert max(ImageStat.Stat(ref).mean) > 10
            count, kb = map(int, command("rwinfo").split()[:2])
            assert count == 127
            command("rwhold 1")
            errors = []
            for step in range(68):
                if step == 62:
                    assert start == command("read 800973f0 4")
                    command("rwhold 0")
                command("run 1")
                diff = ImageChops.difference(background(), ref)
                if max(ImageStat.Stat(diff).mean) > 5:
                    errors.append(step + 1)
            print(f"width {width or 256}, {count} states, {kb} KiB, bad frames {errors}")
            return not errors
        finally:
            if proc.poll() is None:
                command("quit")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        results = [check(w, Path(folder)) for w in (0, 294, 342)]
    sys.exit(0 if all(results) else 1)
