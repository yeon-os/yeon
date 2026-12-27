"""Printing and asking. Plain ASCII and 16 colours: this runs on a text console."""
import os
import shutil
import sys
import textwrap

CODES = {"red": "31", "green": "32", "yellow": "33", "blue": "34",
         "magenta": "35", "cyan": "36", "white": "37", "bold": "1", "dim": "2"}

LOGO = r"""
 __   __
 \ \ / /__  ___  _ __
  \ V / _ \/ _ \| '_ \
   | |  __/ (_) | | | |
   |_|\___|\___/|_| |_|
""".strip("\n")

TAGLINE = "I use Yeon btw."


def color(text, *names):
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return text
    return "\033[%sm%s\033[0m" % (";".join(CODES[n] for n in names), text)


def width():
    return max(40, min(shutil.get_terminal_size((80, 25)).columns, 100))


def say(text=""):
    print(text, flush=True)


def heading(text):
    say()
    say(color(text, "bold", "cyan"))


def good(text):
    say(color("[ OK ] ", "green") + text)


def bad(text):
    say(color("[FAIL] ", "red") + text)


def warn(text):
    say(color("[ !! ] ", "yellow") + text)


def info(text):
    say("       " + text)


def table(rows, left=None, paint="green"):
    """Print (command, description) rows, wrapping the description."""
    rows = list(rows)
    if not rows:
        return
    if left is None:
        left = min(max(len(r[0]) for r in rows), 34)
    room = max(width() - left - 5, 20)
    for name, text in rows:
        lines = textwrap.wrap(text, room, break_on_hyphens=False) or [""]
        if len(name) > left:
            say("  " + color(name, paint))
        else:
            say("  " + color(name.ljust(left), paint) + "  " + lines.pop(0))
        for line in lines:
            say(" " * (left + 4) + line)


def ask(question):
    """Read one line. End of input counts as an empty answer."""
    try:
        return input(question + " ").strip()
    except EOFError:
        say()
        return ""


def confirm(question, default=False):
    answer = ask("%s [%s]" % (question, "Y/n" if default else "y/N")).lower()
    if not answer:
        # Without a person at the keyboard, nothing is approved.
        return default and sys.stdin.isatty()
    return answer in ("y", "yes")


def human(size):
    """Bytes as text, in the same decimal units that apt uses."""
    size = float(size)
    for unit in ("B", "kB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return ("%.0f %s" if unit in ("B", "kB") else "%.1f %s") % (size, unit)
        size /= 1000


def logo():
    paints = ("cyan", "cyan", "blue", "magenta", "magenta")
    for line, paint in zip(LOGO.splitlines(), paints):
        say(color(line, "bold", paint))
