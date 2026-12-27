"""Draw the boot menu pictures from the ASCII logo. Needs Pillow, run on Windows."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from yeonlib.ui import LOGO  # noqa: E402

OUT = os.path.join(ROOT, "iso", "config", "bootloaders", "grub-pc", "yeon")
COLORS = ["#55ffff", "#55ffff", "#6f8fff", "#d66fff", "#ff55ff"]

img = Image.new("RGB", (800, 600), "#000000")
draw = ImageDraw.Draw(img)
mono = ImageFont.truetype("consolab.ttf", 34)
lines = LOGO.splitlines()
left = (800 - max(draw.textlength(x, mono) for x in lines)) / 2
for i, line in enumerate(lines):
    draw.text((left, 70 + i * 36), line, COLORS[i], mono)
draw.text((400, 295), "Yeon OS", "#ffffff", ImageFont.truetype("consolab.ttf", 40), "mm")
img.save(os.path.join(OUT, "background.png"))
Image.new("RGB", (8, 8), "#3a3a9a").save(os.path.join(OUT, "select_c.png"))
