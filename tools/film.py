"""Start "Yeon Test", film the start and measure it. Needs Pillow.

  python tools/film.py [kuvat/start.gif]

Touches no keys. Prints when the menu, the wake-up text and the login screen
appeared, in seconds from pressing the power button.
"""
import os
import subprocess
import sys
import tempfile
import time

from PIL import Image

from vm import VBM, VM

LIMIT = 75     # seconds


def colorful(img):
    """True when the logo is visible: it is the only thing with magenta in it."""
    small = img.convert("RGB")
    return sum(n for n, (r, g, b) in small.getcolors(1 << 24)
               if r > 200 and b > 200 and g < 130) > 40


def menu_bar(img):
    """True when the boot menu is on the screen: only it has this blue."""
    return any(c == (0x3A, 0x3A, 0x9A) for _, c in img.getcolors(1 << 24))


def blank(img):
    return len(img.convert("L").point(lambda v: v > 60 and 255).getcolors()) == 1


def film():
    frames, times = [], {}
    with tempfile.TemporaryDirectory() as folder:
        start = time.time()
        subprocess.run([VBM, "startvm", VM, "--type", "headless"], check=True,
                       stdout=subprocess.DEVNULL)
        path = os.path.join(folder, "a.png")
        while time.time() - start < LIMIT:
            now = time.time() - start
            done = subprocess.run([VBM, "controlvm", VM, "screenshotpng", path],
                                  capture_output=True)
            if done.returncode == 0:
                with Image.open(path) as f:
                    img = f.convert("RGB")
                frames.append((now, img))
                logo = colorful(img)
                if logo and "menu" not in times:
                    times["menu"] = now
                elif "menu" in times and "waking" not in times and not logo and not blank(img):
                    times["waking"] = now
                elif logo and "waking" in times and not menu_bar(img):
                    times["login"] = now
                    break
            time.sleep(1)       # very frequent screenshots slow the machine down
        for _ in range(3):      # a few more, so the finished screen is in the film
            time.sleep(1)
            subprocess.run([VBM, "controlvm", VM, "screenshotpng", path], check=True,
                           capture_output=True)
            with Image.open(path) as f:
                frames.append((time.time() - start, f.convert("RGB")))
    return frames, times


def save(frames, path, size=(960, 600)):
    pictures, waits = [], []
    for i, (when, img) in enumerate(frames):
        img = img.copy()
        img.thumbnail(size)
        page = Image.new("RGB", size)
        page.paste(img, ((size[0] - img.width) // 2, (size[1] - img.height) // 2))
        wait = int((frames[i + 1][0] - when) * 1000) if i + 1 < len(frames) else 5000
        if pictures and page.tobytes() == pictures[-1].tobytes():
            waits[-1] += wait
        else:
            pictures.append(page)
            waits.append(wait)
    pictures = [p.quantize(64) for p in pictures]
    pictures[0].save(path, save_all=True, append_images=pictures[1:], duration=waits, loop=0)


if __name__ == "__main__":
    film_frames, film_times = film()
    print("  ".join("%s %.1f s" % x for x in film_times.items()) or "nothing was seen")
    dark = [t for t, img in film_frames if blank(img) and t > film_times.get("menu", 0)]
    print("black frames after the menu: %d of %d" % (len(dark), len(film_frames)))
    if len(sys.argv) > 1:
        save(film_frames, sys.argv[1])
    if "login" not in film_times:
        sys.exit("The login screen did not appear.")
