"""Bacon, the otter with a crown.

The picture is in bacon.txt. fastfetch uses the same file as its logo, so the
colours are marked its way: $1 crown, $2 otter, $3 eyes and whiskers. The colours
for fastfetch are in /etc/xdg/fastfetch/config.jsonc.
"""
import os
import re

from . import audio, ui

PICTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bacon.txt")
# Plain yellow is brown on the text console.
PAINTS = {"1": ("bold", "yellow"), "2": ("yellow",), "3": ("bold", "white")}


def lines():
    with open(PICTURE, encoding="ascii") as f:
        for line in f.read().splitlines():
            # "$2 ab$3c" -> "", "2", " ab", "3", "c"
            parts = re.split(r"\$(\d)", line)
            yield "".join(ui.color(text, *PAINTS[number])
                          for number, text in zip(parts[1::2], parts[2::2]) if text)


def show():
    for line in lines():
        ui.say(line)
    ui.say()
    ui.say(ui.color(audio.PHRASE, "bold", "green"))
    return 0
