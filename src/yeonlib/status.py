"""The login screen and "yeon ok"."""
import json
import shutil
import sys
import time

from . import audio, ui
from .fix import checks


def ip_address(system):
    """The first real IPv4 address, or None."""
    try:
        links = json.loads(system.run(["ip", "-j", "-4", "addr"], timeout=5).out or "[]")
    except ValueError:
        return None
    for link in links:
        if link.get("ifname") == "lo":
            continue
        for addr in link.get("addr_info", []):
            if addr.get("scope") == "global":
                return addr.get("local")
    return None


def temperature(system):
    """Processor temperature in Celsius, or None when there is no sensor."""
    zones = {}
    for path in system.find("/sys/class/thermal/thermal_zone*/temp"):
        value = system.read(path).strip()
        if value.lstrip("-").isdigit():
            zones[system.read(path[:-4] + "type").strip()] = int(value) / 1000
    best = zones.get("x86_pkg_temp", max(zones.values(), default=None))
    # Virtual machines may report a fixed nonsense value.
    return best if best is not None and 1 < best < 150 else None


def bottom_line(text):
    """Dim text on the last row of the screen, without moving the cursor."""
    if sys.stdout.isatty():
        row = shutil.get_terminal_size((80, 25)).lines
        sys.stdout.write("\0337\033[%d;1H%s\0338" % (row, ui.color(text, "dim")))
        sys.stdout.flush()
    else:
        ui.say(text)


def welcome(system, wait=3.0):
    if sys.stdout.isatty():
        sys.stdout.write("\033[H\033[2J")
    if audio.cards(system) and audio.voice_on(system):
        system.start(audio.SPEECH)
    ui.logo()
    ui.say()
    ip = ip_address(system)
    while ip is None and wait > 0:      # the network may still be starting
        time.sleep(0.5)
        wait -= 0.5
        ip = ip_address(system)
    use = system.disk()
    heat = temperature(system)
    rows = [("IP address", ip or "not connected (yeon fix network)"),
            ("Disk space", "%s free of %s" % (ui.human(use.free), ui.human(use.total))),
            ("Temperature", "%.0f C" % heat if heat is not None else "not available")]
    if system.is_live():
        rows.append(("Saving", "on, changes are kept" if system.is_persistent()
                     else "off, changes are lost at shutdown"))
    ui.table(rows, paint="cyan")
    ui.say()
    ui.say("Type %s for the menu or %s for the commands."
           % (ui.color("yeon", "green"), ui.color("yeon help", "green")))
    ui.say()
    bottom_line(ui.TAGLINE)
    return 0


def okay(system):
    """One line for each part that this computer has. The radio is always okay."""
    parts = []
    if system.find("/sys/class/net/*/wireless"):
        parts.append(("Wifi", "network"))
    parts += [("Disk", "disk"), ("Memory", "memory"), ("Battery", "battery")]
    if audio.cards(system):
        parts.append(("Sound", "sound"))
    code = 0
    for name, area in parts:
        findings = checks.check(system, area)
        if not findings:
            continue        # this computer has no such part
        if all(f.ok for f in findings):
            ui.say(ui.color("%s is okay." % name, "green"))
        else:
            code = 1
            ui.say(ui.color("%s is NOT okay." % name, "bold", "red")
                   + "  Try: yeon fix %s" % name.lower())
    ui.say(ui.color(audio.PHRASE + ".", "bold", "green"))
    return code
