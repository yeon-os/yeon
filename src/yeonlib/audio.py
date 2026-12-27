"""Sound: state, speech."""
import os
import re

from . import ui

# Written like this on purpose. Do not correct the grammar.
PHRASE = "The radio its okay"
# 120 words a minute, and a short pause after "The radio".
SPEECH = ["espeak-ng", "-v", "en", "-s", "120", "-m",
          PHRASE.replace("radio ", 'radio <break time="300ms"/> ')]


def cards(system):
    """Names of the sound cards the kernel sees."""
    return re.findall(r"^\s*\d+ \[.*?\]: (.+)$", system.read("/proc/asound/cards"), re.M)


def master(system):
    """(volume percent, is on) of the main volume, or None."""
    out = system.run(["amixer", "sget", "Master"], timeout=5).out
    volume = re.search(r"\[(\d+)%\]", out)
    if not volume:
        return None
    return int(volume.group(1)), "[off]" not in out


def set_master(system, volume, on):
    argv = ["amixer", "-q", "sset", "Master", "%d%%" % int(volume)]
    done = system.run(argv + ["unmute" if on else "mute"], timeout=5)
    if not done.ok:     # some cards have no mute switch
        done = system.run(argv, timeout=5)
    return done.ok


def speak(system):
    return system.run(SPEECH, timeout=15).ok


def voice_path():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "yeon", "voice")


def voice_on(system):
    """Does Yeon talk at login? Yes, unless it was turned off."""
    return system.read(voice_path()).strip() != "off"


def voice(system, choice=None):
    """Turn the talking at login on or off, or tell which it is."""
    if choice and not system.write(voice_path(), choice + "\n"):
        ui.bad("The choice could not be saved.")
        return 1
    if voice_on(system):
        ui.say("The voice is on. Yeon talks at login.")
        ui.say("Turn it off with: yeon voice off")
    else:
        ui.say("The voice is off. Yeon is quiet at login.")
        ui.say("Turn it on with: yeon voice on")
        if system.is_live() and not system.is_persistent():
            ui.say("Saving is off, so the voice comes back after a restart.")
    return 0


def radio(system):
    ui.say(ui.color('"%s"' % PHRASE, "bold", "green"))
    found = cards(system)
    spoke = bool(found) and speak(system)
    ui.heading("Sound")
    if found:
        for card in found:
            ui.good("Sound card: " + card)
    else:
        ui.bad("No sound card was found.")
    state = master(system)
    if state:
        volume, on = state
        (ui.good if on and volume else ui.warn)(
            "Volume: %d%%%s" % (volume, "" if on else " (muted)"))
    if not system.has("espeak-ng"):
        ui.bad("The speech program is missing. Try: yeon install espeak-ng")
    elif found and not spoke:
        ui.bad("Speech did not work.")
    healthy = bool(spoke and state and state[1] and state[0])
    if not healthy:
        ui.info("Try: yeon fix sound")
    return 0 if healthy else 1
