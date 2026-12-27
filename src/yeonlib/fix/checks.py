"""Checks. They only read. Each problem names the repairs that may help."""
import json
import re
from dataclasses import dataclass, field

from .. import audio, packages, ui

AREAS = ("network", "sound", "disk", "memory", "battery", "services")
UNIT = re.compile(r"^[A-Za-z0-9@_.:\\-]+\.[a-z]+$")
HALF_DONE = {"half-installed", "unpacked", "half-configured",
             "triggers-awaited", "triggers-pending"}


@dataclass
class Finding:
    area: str
    ok: bool
    text: str
    fixes: list = field(default_factory=list)   # repair keys, mildest first
    advice: str = ""                            # what the user can do instead


def internet(system):
    return system.can_connect("1.1.1.1", 443) or system.can_connect("9.9.9.9", 443)


def dns_works(system):
    return system.run(["getent", "ahosts", "deb.debian.org"], timeout=8).ok


def network(system):
    if internet(system):
        if dns_works(system):
            return [Finding("network", True, "The internet connection works.")]
        fixes = ["dns-set"] if system.has("nmcli") else []
        return [Finding("network", False,
                        "Connected, but names such as debian.org are not found (DNS).", fixes)]

    try:
        links = json.loads(system.run(["ip", "-j", "link"]).out or "[]")
    except ValueError:
        links = []
    links = [x for x in links if x.get("link_type") == "ether"]
    if not links:
        return [Finding("network", False, "No network adapter was found.",
                        advice="Check that the adapter is plugged in, or switched on in "
                               "the VirtualBox settings of this machine.")]
    if not system.has("nmcli"):
        return [Finding("network", False, "No internet connection.",
                        advice="NetworkManager is not installed, so Yeon cannot repair this.")]
    if not system.run(["systemctl", "is-active", "--quiet", "NetworkManager"]).ok:
        return [Finding("network", False, "The network service is not running.",
                        ["net-restart"])]
    if system.run(["nmcli", "networking"]).out.strip() == "disabled":
        return [Finding("network", False, "Networking is switched off.", ["net-on"])]

    devices = [x.split(":") for x in
               system.run(["nmcli", "-t", "-f", "TYPE,STATE", "device"]).out.splitlines()]
    states = [d[1] for d in devices if len(d) > 1 and d[0] in ("ethernet", "wifi")]
    has_wifi = any(d[0] == "wifi" for d in devices)
    if has_wifi and system.run(["nmcli", "radio", "wifi"]).out.strip() == "disabled":
        return [Finding("network", False, "Wi-Fi is switched off.", ["wifi-on"])]
    if any(s.startswith("connect") for s in states):
        return [Finding("network", False, "The network is connected, but not the internet.",
                        ["net-restart"],
                        "If this does not help, restart your router.")]
    return [Finding("network", False, "Not connected to any network.",
                    advice="Plug in a cable, or choose a Wi-Fi network with: nmtui"
                    if has_wifi else "Check the network cable.")]


def sound(system):
    if not audio.cards(system):
        return [Finding("sound", False, "No sound card was found.",
                        advice="In VirtualBox: Settings, Audio, enable audio output.")]
    state = audio.master(system)
    if state is None:
        return [Finding("sound", False, "The volume cannot be read.",
                        advice="Check that alsa-utils is installed, or open: alsamixer")]
    volume, on = state
    if not on or volume < 30:
        return [Finding("sound", False,
                        "The sound is muted." if not on else "The volume is only %d%%." % volume,
                        ["sound-on"])]
    return [Finding("sound", True, "Sound is on, volume %d%%." % volume)]


def cache_size(system):
    out = system.run(["du", "-sb", "--exclude=partial", "/var/cache/apt/archives"]).out
    return int(out.split()[0]) if out.split() else 0


def journal_size(system):
    m = re.search(r"take up ([\d.]+)([KMGT]?)", system.run(["journalctl", "--disk-usage"]).out)
    if not m:
        return 0
    return int(float(m.group(1)) * 1024 ** " KMGT".index(m.group(2) or " "))


def disk(system):
    use = system.disk()
    # A small persistence disk may never have 1 GB free, so the limit follows
    # the size of the disk.
    if use.free >= min(1000 ** 3, use.total * 0.1):
        return [Finding("disk", True, "%s free of %s."
                        % (ui.human(use.free), ui.human(use.total)))]
    fixes = []
    if cache_size(system) > 1000 ** 2:
        fixes.append("apt-clean")
    if journal_size(system) > 60 * 1000 ** 2:
        fixes.append("logs-shrink")
    extra = packages.plan(system, "autoremove").remove
    if extra and not any(packages.is_protected(n) for n in extra):
        fixes.append("autoremove")
    return [Finding("disk", False, "The disk is nearly full: only %s free of %s."
                    % (ui.human(use.free), ui.human(use.total)), fixes,
                    "Find large folders with: sudo du -xh / | sort -h | tail")]


def memory(system):
    values = dict(re.findall(r"^(\w+):\s+(\d+) kB", system.read("/proc/meminfo"), re.M))
    if "MemTotal" not in values or "MemAvailable" not in values:
        return []
    total, free = int(values["MemTotal"]) * 1024, int(values["MemAvailable"]) * 1024
    text = "%s free of %s." % (ui.human(free), ui.human(total))
    if free >= total * 0.1:
        return [Finding("memory", True, text)]
    advice = "See what uses the memory with: htop"
    if system.is_live() and not system.is_persistent():
        advice += ". Without persistence, installed programs and files use memory too."
    return [Finding("memory", False, "Nearly full: only " + text, advice=advice)]


def battery(system):
    """The computer's own battery. Empty when there is none, as in a desktop."""
    found = []
    for path in system.find("/sys/class/power_supply/*/capacity"):
        base = path[:-len("capacity")]
        level = system.read(path).strip()
        if system.read(base + "type").strip() != "Battery" or not level.isdigit() \
                or system.read(base + "scope").strip() == "Device":     # a mouse, say
            continue
        status = system.read(base + "status").strip()
        ok = int(level) >= 15 or status in ("Charging", "Full")
        found.append(Finding("battery", ok, "%s%%, %s." % (level, status.lower() or "unknown"),
                             advice="Plug in the charger."))
    return found


def services(system):
    found = []
    # Not "dpkg --audit": it needs root, and says nothing useful without it.
    states = system.run(["dpkg-query", "-W", "-f=${db:Status-Status}\n"]).out.split()
    if HALF_DONE & set(states):
        found.append(Finding("services", False, "A program installation was interrupted.",
                             ["dpkg-finish"], "If it still fails: sudo apt install -f"))
    failed = system.run(["systemctl", "--failed", "--plain", "--no-legend"])
    if not failed.ok:
        found.append(Finding("services", False, "The state of the services cannot be read."))
    for line in failed.out.splitlines():
        unit = line.split()[0] if line.split() else ""
        if UNIT.match(unit):
            found.append(Finding("services", False, "The service %s has failed." % unit,
                                 ["service-restart:" + unit],
                                 "See why with: journalctl -u %s -e" % unit))
    return found or [Finding("services", True, "All services are fine.")]


CHECKS = {"network": network, "sound": sound, "disk": disk,
          "memory": memory, "battery": battery, "services": services}


def check(system, area):
    return CHECKS[area](system)
