"""Choosing repairs.

A chooser gets the user's own words, the findings, and the keys that are
allowed right now. It returns some of those keys, in the order to try them.
It never returns a command, and the engine drops any key that was not allowed.

To add an AI later: write a class with the same choose() method, let the model
pick from "allowed", and pass it to Engine(chooser=...). The engine still asks
for "yes" before every repair that is not marked safe.
"""
import re

WORDS = {
    "network": "network internet net wifi wi-fi wlan connection connect online offline "
               "dns web ip router download verkko netti yhteys",
    "sound": "sound audio volume speaker speakers mute muted silent hear radio speech "
             "voice noise aani ääni kuulu",
    "disk": "disk space full storage drive room levy tila täynnä",
    "memory": "memory ram slow muisti hidas",
    "battery": "battery charger charging akku",
    "services": "service services boot start crash crashed failed install installing "
                "installation dpkg apt package broken palvelu",
}


def areas_in(problem):
    """Areas the user's words point to. Empty when nothing matches."""
    words = set(re.findall(r"[\w-]+", problem.lower()))
    return [area for area, known in WORDS.items() if words & set(known.split())]


class RuleChooser:
    """Works without AI: mildest repair first, as the checks list them."""

    def choose(self, problem, findings, allowed):
        return [key for f in findings for key in f.fixes if key in allowed]
