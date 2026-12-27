"""The complete list of repairs. Nothing outside this list is ever run.

A repair is addressed by its key: "sound-on", or "service-restart:ssh.service"
when it needs a target. apply() returns (worked, undo data or None).
"""
import re
import time
from dataclasses import dataclass
from typing import Callable, Optional

from .. import audio, packages
from .checks import UNIT, internet

DNS = "1.1.1.1 9.9.9.9"
UUID = re.compile(r"^[0-9a-f-]{36}$")


@dataclass
class Repair:
    title: str
    safe: bool                          # True: may run without asking
    apply: Callable
    undo: Optional[Callable] = None


def _wait_for_internet(system, seconds=15):
    for _ in range(seconds // 3):
        if internet(system):
            return
        time.sleep(3)


# Network -------------------------------------------------------------------
def net_restart(system, target):
    ok = system.run(["systemctl", "restart", "NetworkManager"], root=True, timeout=60).ok
    if ok:
        _wait_for_internet(system)
    return ok, None


def net_on(system, target):
    ok = system.run(["nmcli", "networking", "on"], root=True).ok
    if ok:
        _wait_for_internet(system)
    return ok, {}


def net_on_undo(system, data):
    return system.run(["nmcli", "networking", "off"], root=True).ok


def wifi_on(system, target):
    ok = system.run(["nmcli", "radio", "wifi", "on"], root=True).ok
    if ok:
        _wait_for_internet(system)
    return ok, {}


def wifi_on_undo(system, data):
    return system.run(["nmcli", "radio", "wifi", "off"], root=True).ok


def _dns_apply(system, uuid, servers, ignore_auto):
    return system.run(["nmcli", "con", "mod", uuid, "ipv4.dns", servers,
                       "ipv4.ignore-auto-dns", ignore_auto], root=True).ok and \
        system.run(["nmcli", "con", "up", uuid], root=True, timeout=60).ok


def dns_set(system, target):
    out = system.run(["nmcli", "-t", "-f", "UUID,TYPE", "con", "show", "--active"]).out
    uuids = [x.split(":")[0] for x in out.splitlines()
             if x.endswith(("ethernet", "wireless"))]
    if not uuids:
        return False, None
    uuid = uuids[0]
    old = {"uuid": uuid}
    for key, setting in (("dns", "ipv4.dns"), ("ignore", "ipv4.ignore-auto-dns")):
        old[key] = system.run(["nmcli", "-g", setting, "con", "show", uuid]).out.strip()
    return _dns_apply(system, uuid, DNS, "yes"), old


def dns_undo(system, data):
    if not UUID.match(data["uuid"]) or not re.match(r"^[0-9., ]*$", data["dns"]):
        return False
    return _dns_apply(system, data["uuid"], data["dns"],
                      "yes" if data["ignore"] == "yes" else "no")


# Sound ---------------------------------------------------------------------
def sound_on(system, target):
    state = audio.master(system)
    if state is None:
        return False, None
    volume, on = state
    return audio.set_master(system, max(volume, 60), True), {"volume": volume, "on": on}


def sound_undo(system, data):
    return audio.set_master(system, int(data["volume"]), bool(data["on"]))


# Disk ----------------------------------------------------------------------
def apt_clean(system, target):
    return system.run(["apt-get", "clean"], root=True).ok, None


def logs_shrink(system, target):
    return system.run(["journalctl", "--vacuum-size=50M"], root=True, timeout=60).ok, None


def autoremove(system, target):
    names = packages.plan(system, "autoremove").remove
    if not names or any(packages.is_protected(n) for n in names):
        return False, None
    return system.show(["apt-get", "autoremove", "-y"], root=True) == 0, {"packages": names}


def autoremove_undo(system, data):
    names = data["packages"]
    if not names or not all(packages.NAME.match(n) for n in names):
        return False
    return system.show(["apt-get", "install", "-y", "--mark-auto"] + names, root=True) == 0


# Services ------------------------------------------------------------------
def service_restart(system, target):
    if not UNIT.match(target):
        return False, None
    return system.run(["systemctl", "restart", "--", target], root=True, timeout=60).ok, None


def dpkg_finish(system, target):
    return system.show(["env", "DEBIAN_FRONTEND=noninteractive", "dpkg", "--force-confold",
                        "--configure", "-a"], root=True) == 0, None


REPAIRS = {
    "net-restart": Repair("Restart the network service", True, net_restart),
    "net-on": Repair("Switch networking on", True, net_on, net_on_undo),
    "wifi-on": Repair("Switch Wi-Fi on", True, wifi_on, wifi_on_undo),
    "dns-set": Repair("Use the public name servers " + DNS, False, dns_set, dns_undo),
    "sound-on": Repair("Unmute the sound and raise the volume", True, sound_on, sound_undo),
    "apt-clean": Repair("Delete downloaded package files", True, apt_clean),
    "logs-shrink": Repair("Delete old system logs, keep the newest 50 MB (no undo)",
                          False, logs_shrink),
    "autoremove": Repair("Remove packages that nothing needs", False,
                         autoremove, autoremove_undo),
    "service-restart": Repair("Restart the service", False, service_restart),
    "dpkg-finish": Repair("Finish the interrupted installation (no undo)", False, dpkg_finish),
}


def split(key):
    name, _, target = key.partition(":")
    return name, target


def title(key):
    name, target = split(key)
    return REPAIRS[name].title + (" " + target if target else "")
