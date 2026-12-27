"""Installing, removing, searching and updating programs with apt."""
import difflib
import re
from dataclasses import dataclass, field

from . import ui

NAME = re.compile(r"^[a-z0-9][a-z0-9+.-]+$")

# Yeon does not work without these, so "yeon remove" refuses to touch them.
PROTECTED = {"apt", "bash", "dpkg", "init", "live-boot", "live-config",
             "network-manager", "python3", "sudo", "systemd", "systemd-sysv"}
PROTECTED_PREFIXES = ("linux-image", "live-boot-", "live-config-")

# Prints sizes and download addresses. Unlike --assume-no, which goes ahead
# when apt sees nothing to ask about, this never changes the system.
LOOK_ONLY = ["--print-uris", "-y", "-o", "Debug::NoLocking=1"]


@dataclass
class Plan:
    """What apt would do."""
    ok: bool = True
    error: str = ""
    install: list = field(default_factory=list)
    remove: list = field(default_factory=list)
    download: str = "0 B"
    grows: int = 0       # bytes; negative when space is freed

    def size_text(self):
        if self.grows < 0:
            return "frees %s" % ui.human(-self.grows)
        return "uses %s" % ui.human(self.grows)


def to_bytes(number, unit):
    power = {"B": 0, "kB": 1, "MB": 2, "GB": 3}[unit]
    return int(float(number.replace(",", "")) * 1000 ** power)


def plan(system, action, names=()):
    """Ask apt what an action would do, without doing it."""
    argv = ["apt-get", action]
    sim = system.run(argv + ["-s"] + list(names), timeout=60)
    if not sim.ok:
        lines = [x[3:] for x in (sim.err + sim.out).splitlines() if x.startswith("E: ")]
        return Plan(ok=False, error=" ".join(lines) or "apt could not make a plan.")
    result = Plan(install=re.findall(r"^Inst (\S+)", sim.out, re.M),
                  remove=re.findall(r"^(?:Remv|Purg) (\S+)", sim.out, re.M))
    look = system.run(argv + LOOK_ONLY + list(names), timeout=60).out
    m = re.search(r"Need to get (?:[\d.,]+ [kMG]?B/)?([\d.,]+ [kMG]?B) of", look)
    if m:
        result.download = m.group(1)
    m = re.search(r"After this operation, ([\d.,]+) ([kMG]?B) (.*)", look)
    if m:
        size = to_bytes(m.group(1), m.group(2))
        result.grows = -size if "freed" in m.group(3) else size
    return result


def candidate(system, name):
    """The version apt would install, or None."""
    m = re.search(r"^  Candidate: (.+)$", system.run(["apt-cache", "policy", name]).out, re.M)
    return m.group(1) if m and m.group(1) != "(none)" else None


def installed(system):
    """Installed packages: {name: installed size in kB}."""
    out = system.run(["dpkg-query", "-W",
                      "-f=${Package}|${db:Status-Abbrev}|${Installed-Size}\n"]).out
    found = {}
    for line in out.splitlines():
        name, status, size = (line.split("|") + ["", ""])[:3]
        if status.startswith("ii"):
            found[name] = int(size) if size.isdigit() else 0
    return found


def all_names(system):
    return system.run(["apt-cache", "pkgnames"]).out.split()


def similar(name, names, limit=5):
    """Names that look like the given one, best first."""
    name = name.lower()
    names = set(names)
    starts = sorted((n for n in names if len(name) >= 3 and n.startswith(name)), key=len)
    near = [n for n in names if abs(len(n) - len(name)) <= 3]
    typos = difflib.get_close_matches(name, near, n=limit, cutoff=0.7)
    inside = sorted((n for n in names if len(name) >= 3 and name in n), key=len)
    result = []
    for n in starts[:3] + typos + starts[3:] + inside:
        if n not in result:
            result.append(n)
    return result


def suggest(system, name):
    names = [n for n in similar(name, all_names(system))[:12] if candidate(system, n)]
    if names:
        ui.say("Did you mean:")
        for n in names[:5]:
            ui.say("  " + ui.color(n, "green"))
    ui.say("Search with: yeon search %s" % name)


def is_protected(name):
    return name in PROTECTED or name.startswith(PROTECTED_PREFIXES)


def valid(names):
    for name in names:
        if not NAME.match(name):
            ui.bad("'%s' is not a valid program name." % name)
            return False
    return True


def refresh(system):
    """apt update. Returns False when the lists could not be fetched."""
    ui.say(ui.color("Updating the program list...", "dim"))
    code = system.show(["apt-get", "update", "-q=2", "-o", "APT::Update::Error-Mode=any"],
                       root=True)
    if code:
        ui.warn("Could not update the program list. If you are offline, try: yeon fix network")
    return code == 0


def live_note(system):
    if system.is_live() and not system.is_persistent():
        ui.warn("Persistence is off: this will be gone after a restart.")


def install(system, names, yes=False):
    names = [n.lower() for n in names]
    if not valid(names):
        return 2
    refresh(system)
    missing = [n for n in names if not candidate(system, n)]
    if missing:
        for n in missing:
            ui.bad("No program called '%s' was found." % n)
            suggest(system, n)
        return 1

    p = plan(system, "install", names)
    if not p.ok:
        ui.bad("This cannot be installed: " + p.error)
        return 1
    if not p.install and not p.remove:
        ui.good("Already installed and up to date: " + ", ".join(names))
        return 0

    free = system.disk().free
    ui.heading("Install " + ", ".join(names))
    ui.table([("Download", p.download), ("Disk space", p.size_text()),
              ("Free now", ui.human(free)),
              ("Packages", "%d: %s" % (len(p.install), ", ".join(p.install)))], paint="bold")
    # Leave a little room so that the system stays usable.
    if p.grows > free - 100 * 1000 ** 2:
        ui.bad("Not enough free disk space. Try: yeon fix disk")
        return 1
    if p.remove:
        ui.warn("This would also REMOVE: " + ", ".join(p.remove))
        if any(is_protected(n) for n in p.remove):
            ui.bad("Yeon needs some of those, so nothing was installed.")
            return 1
    live_note(system)
    # Removing something always needs an answer, even with -y.
    if (p.remove or not yes) and not ui.confirm("Install?", default=not p.remove):
        ui.say("Nothing was installed.")
        return 1
    code = system.show(["apt-get", "install", "-y"] + names, root=True)
    if code:
        ui.bad("The installation failed. Try: yeon fix")
        return 1
    ui.good("Installed: " + ", ".join(names))
    return 0


def remove(system, names):
    names = [n.lower() for n in names]
    if not valid(names):
        return 2
    have = installed(system)
    missing = [n for n in names if n not in have]
    if missing:
        for n in missing:
            ui.bad("'%s' is not installed." % n)
            near = similar(n, have)[:5]
            if near:
                ui.say("Installed programs with a similar name: " + ", ".join(near))
        return 1

    p = plan(system, "remove", names)
    if not p.ok:
        ui.bad("This cannot be removed: " + p.error)
        return 1
    needed = [n for n in p.remove if is_protected(n)]
    if needed:
        ui.bad("Yeon needs this to work: %s. Nothing was removed." % ", ".join(needed))
        return 1
    ui.heading("Remove " + ", ".join(names))
    ui.table([("Disk space", p.size_text()),
              ("Packages", "%d: %s" % (len(p.remove), ", ".join(p.remove)))], paint="bold")
    if not ui.confirm("Remove?"):
        ui.say("Nothing was removed.")
        return 1
    if system.show(["apt-get", "remove", "-y"] + names, root=True):
        ui.bad("Removing failed. Try: yeon fix")
        return 1
    ui.good("Removed: " + ", ".join(names))
    return 0


def rank(words, name):
    """Smaller is better: exact name, name starts, name contains, description."""
    if name == words[0]:
        return 0
    if not all(w in name for w in words):
        return 3
    return 1 if name.startswith(words[0]) else 2


def search(system, words, limit=20):
    words = [w.lower() for w in words]
    if not all_names(system):
        refresh(system)
    pattern = [re.sub(r"([.*+?()\[\]{}|^$\\])", r"\\\1", w) for w in words]
    out = system.run(["apt-cache", "search", "--"] + pattern, timeout=60).out
    found = [line.split(" - ", 1) for line in out.splitlines() if " - " in line]
    if not found:
        ui.bad("Nothing found for '%s'." % " ".join(words))
        if len(words) == 1:
            suggest(system, words[0])
        return 1
    found.sort(key=lambda r: (rank(words, r[0]), len(r[0]), r[0]))
    have = installed(system)
    ui.heading("Programs matching '%s'" % " ".join(words))
    ui.table((name, ("[installed] " if name in have else "") + text)
             for name, text in found[:limit])
    ui.say()
    if len(found) > limit:
        ui.say("Showing %d of %d. Add another word to narrow the search."
               % (limit, len(found)))
    ui.say("Install with: yeon install NAME")
    return 0


def update(system, yes=False):
    if not refresh(system):
        return 1
    # On a live system the kernel comes from the ISO. "upgrade" never adds new
    # packages, so it does not pull in a kernel that would not be used.
    action = "upgrade" if system.is_live() else "dist-upgrade"
    p = plan(system, action)
    if not p.ok:
        ui.bad(p.error)
        return 1
    if system.is_live():
        ui.info("The kernel is part of the Yeon ISO. A new kernel needs a new ISO.")
    if not p.install and not p.remove:
        ui.good("Everything is up to date.")
        return 0
    ui.heading("%d updates" % len(p.install))
    ui.table([("Download", p.download), ("Disk space", p.size_text()),
              ("Packages", ", ".join(p.install))], paint="bold")
    if p.remove:
        ui.warn("This would also REMOVE: " + ", ".join(p.remove))
        if any(is_protected(n) for n in p.remove):
            ui.bad("Yeon needs some of those, so nothing was updated.")
            return 1
    if p.grows > system.disk().free - 100 * 1000 ** 2:
        ui.bad("Not enough free disk space. Try: yeon fix disk")
        return 1
    live_note(system)
    if (p.remove or not yes) and not ui.confirm("Update now?", default=not p.remove):
        ui.say("Nothing was updated.")
        return 1
    if system.show(["apt-get", action, "-y"], root=True):
        ui.bad("The update failed. Try: yeon fix")
        return 1
    ui.good("Yeon is up to date.")
    return 0
