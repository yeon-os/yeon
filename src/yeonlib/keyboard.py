"""The keyboard layout: show it, change it."""
import re

from . import ui

SETTINGS = "/etc/default/keyboard"
# Only layouts with Latin letters: with the others you could not type commands,
# not even the one that changes the keyboard back.
LAYOUTS = [
    ("us", "English (US)"),
    ("gb", "English (UK)"),
    ("fi", "Finnish"),
    ("se", "Swedish"),
    ("no", "Norwegian"),
    ("dk", "Danish"),
    ("ee", "Estonian"),
    ("de", "German"),
    ("fr", "French"),
    ("es", "Spanish"),
    ("it", "Italian"),
    ("pt", "Portuguese"),
    ("br", "Portuguese (Brazil)"),
    ("nl", "Dutch"),
    ("pl", "Polish"),
]
NAMES = dict(LAYOUTS)
ALSO = {"uk": "gb", "sv": "se", "da": "dk", "et": "ee"}


def current(system):
    """The layout in the settings, such as "fi", or ""."""
    m = re.search(r'^XKBLAYOUT="?([a-z,]+)', system.read(SETTINGS), re.M)
    return m.group(1) if m else ""


def find(word):
    """The layout for a name such as "us" or a number on the list, or None."""
    word = ALSO.get(word.lower(), word.lower())
    if word.isdecimal() and 1 <= int(word) <= len(LAYOUTS):
        return LAYOUTS[int(word) - 1][0]
    return word if word in NAMES else None


def full_name(layout):
    return "%s, %s" % (layout, NAMES[layout]) if layout in NAMES else layout or "not known"


def _apply(system, layout):
    done = system.run(["sed", "-i", "-e", 's/^XKBLAYOUT=.*/XKBLAYOUT="%s"/' % layout,
                       "-e", 's/^XKBVARIANT=.*/XKBVARIANT=""/', SETTINGS], root=True)
    # --save: the same keyboard also at the next start, when changes are kept.
    return done.ok and current(system) == layout and \
        system.run(["setupcon", "--save", "--force"], root=True, timeout=60).ok


def change(system, word):
    layout = find(word)
    if not layout:
        ui.bad("There is no keyboard called '%s'." % word)
        ui.say("See the list with: yeon keyboard")
        return 1
    old = current(system)
    if not _apply(system, layout):
        if old in NAMES and old != layout:
            _apply(system, old)
        ui.bad("The keyboard could not be changed.")
        return 1
    ui.good("The keyboard is now: " + full_name(layout))
    if old in NAMES and old != layout:
        ui.say("Change it back with: yeon keyboard " + old)
    if system.is_live() and not system.is_persistent():
        ui.say("Saving is off, so this is forgotten at restart.")
    return 0


def keyboard(system, word=None):
    if word:
        return change(system, word)
    ui.say("The keyboard is now: " + full_name(current(system)))
    ui.say()
    for number, (layout, name) in enumerate(LAYOUTS, 1):
        ui.say("  %s  %s  %s" % (ui.color("%2d" % number, "green"), layout, name))
    ui.say()
    answer = ui.ask("Choose a number (Enter = no change):")
    return change(system, answer) if answer else 0
