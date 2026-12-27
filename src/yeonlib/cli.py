"""Commands and the menu."""
import signal
import sys

from . import FULL_NAME, audio, bacon, cheat, keyboard, packages, status, ui
from .fix.engine import Engine
from .system import System

HELP = [
    ("yeon", "Open the menu"),
    ("yeon help", "Show this help"),
    ("yeon update", "Update all programs"),
    ("yeon install NAME", "Install a program, shows first how much space it takes"),
    ("yeon remove NAME", "Remove a program, asks first"),
    ("yeon search WORD", "Search for programs"),
    ("yeon fix", "Find and repair problems: network, sound, disk, services"),
    ("yeon fix undo", "Take back the last repair"),
    ("yeon fix log", "Show what has been repaired"),
    ("yeon ok", "Check wifi, disk, memory, battery and sound"),
    ("yeon cheat", "Show the command cheat sheet"),
    ("yeon cheat wifi", "Show one topic of the cheat sheet"),
    ("yeon keyboard", "Show the keyboard layout and a list to choose from"),
    ("yeon keyboard us", "Change the keyboard layout, here to US English"),
    ("yeon radio", "Say 'The radio its okay' and show the state of the sound"),
    ("yeon voice off", "Stop Yeon from talking at login (on = talk again)"),
    ("yeon btw", "Show the logo"),
    ("yeon bacon", "Show Bacon, the otter with a crown"),
    ("yeon version", "Show the version and its name"),
    ("ty", "Say thank you"),
]

ALSO = [
    ("nmtui", "Connect to Wi-Fi"),
    ("nano FILE", "Edit a file"),
    ("fastfetch", "Show the details of this computer"),
    ("htop", "See what is running (q = quit)"),
    ("sudo poweroff", "Shut down (sudo reboot restarts)"),
]


def show_help():
    ui.heading("Yeon commands")
    ui.table(HELP)
    ui.heading("Other useful commands")
    ui.table(ALSO)
    ui.say()
    ui.say("Add -y to install or update to skip the question.")
    return 0


def btw():
    ui.logo()
    ui.say()
    ui.say(ui.color(ui.TAGLINE, "bold", "magenta"))
    return 0


def usage(text):
    ui.bad("Usage: " + text)
    return 2


def fix(system, args):
    engine = Engine(system)
    if args == ["undo"]:
        return engine.undo()
    if args == ["log"]:
        return engine.history()
    return engine.fix(" ".join(args) if args else None)


def run(system, args):
    if not args:
        return menu(system)
    command, rest = args[0].lower(), args[1:]
    if command in ("help", "-h", "--help"):
        return show_help()
    if command in ("version", "--version"):
        ui.say(FULL_NAME)
        return 0
    if command == "bacon":
        return bacon.show()
    if command == "btw":
        return btw()
    if command == "ok":
        return status.okay(system)
    if command == "welcome":        # the login screen
        return status.welcome(system)
    if command == "radio":
        return audio.radio(system)
    if command == "voice":
        choice = [a.lower() for a in rest]
        if choice in ([], ["on"], ["off"]):
            return audio.voice(system, *choice)
        return usage("yeon voice on, or yeon voice off")
    if command == "keyboard":
        return keyboard.keyboard(system, *rest) if len(rest) < 2 else usage("yeon keyboard NAME")
    if command == "cheat":
        return cheat.cheat(system, rest[0] if rest else None)
    if command == "fix":
        return fix(system, rest)
    if command == "search":
        return packages.search(system, rest) if rest else usage("yeon search WORD")
    if command == "remove":
        return packages.remove(system, rest) if rest else usage("yeon remove NAME")
    if command in ("install", "update"):
        yes = any(a in ("-y", "--yes") for a in rest)
        rest = [a for a in rest if a not in ("-y", "--yes")]
        if command == "update":
            return packages.update(system, yes)
        return packages.install(system, rest, yes) if rest else usage("yeon install NAME")
    ui.bad("Unknown command: " + args[0])
    ui.say("See all commands with: yeon help")
    return 2


# text, command, question for the argument (or None), may the answer be empty
MENU = [
    ("Update all programs", ["update"], None, False),
    ("Install a program", ["install"], "Program name:", False),
    ("Remove a program", ["remove"], "Program name:", False),
    ("Search for programs", ["search"], "Search word:", False),
    ("Fix a problem", ["fix"], None, False),
    ("Check that all is okay", ["ok"], None, False),
    ("Undo the last fix", ["fix", "undo"], None, False),
    ("Show the fix log", ["fix", "log"], None, False),
    ("Cheat sheet", ["cheat"], "Topic, such as wifi (Enter = all):", True),
    ("Change the keyboard layout", ["keyboard"], None, False),
    ("Radio: test the sound", ["radio"], None, False),
    ("I use Yeon btw", ["btw"], None, False),
    ("Help", ["help"], None, False),
]


def menu(system):
    while True:
        ui.say()
        ui.logo()
        ui.say()
        ui.say("  " + ui.color(FULL_NAME, "dim"))
        ui.say()
        for number, item in enumerate(MENU, 1):
            ui.say("  %s  %s" % (ui.color("%2d" % number, "green"), item[0]))
        ui.say("  %s  Exit" % ui.color(" 0", "green"))
        ui.say()
        answer = ui.ask("Choose a number:").lower()
        if answer in ("", "0", "q", "exit"):
            return 0
        if not answer.isdecimal() or not 1 <= int(answer) <= len(MENU):
            ui.bad("Choose a number from 0 to %d." % len(MENU))
            continue
        _, command, question, optional = MENU[int(answer) - 1]
        extra = ui.ask(question).split() if question else []
        if question and not extra and not optional:
            continue
        run(system, command + extra)
        ui.ask("\nPress Enter to return to the menu.")


def main(argv=None):
    if hasattr(signal, "SIGPIPE"):      # "yeon cheat | head" ends quietly
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    try:
        return run(System(), sys.argv[1:] if argv is None else argv)
    except KeyboardInterrupt:
        ui.say()
        return 130
