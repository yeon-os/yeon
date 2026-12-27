"""Runs the checks, applies the chosen repairs, and undoes them."""
from .. import ui
from . import checks
from .chooser import RuleChooser, areas_in
from .log import Log
from .repairs import REPAIRS, split, title


class Engine:
    def __init__(self, system, chooser=None, log=None):
        self.system = system
        self.chooser = chooser or RuleChooser()
        self.log = log or Log()

    def fix(self, problem=None):
        if problem is None:
            problem = ui.ask("What is the problem? (Enter = check everything)")
        focus = areas_in(problem) or list(checks.AREAS)
        if problem and len(focus) == len(checks.AREAS):
            ui.say("Not sure what that is about, so everything is checked.")

        ui.heading("Checking")
        findings = []
        for area in checks.AREAS:
            for f in checks.check(self.system, area):
                (ui.good if f.ok else ui.bad)("%s: %s" % (area.capitalize(), f.text))
                findings.append(f)
        broken = [f for f in findings if not f.ok]
        self.log.add("check", problem=problem, broken=[f.text for f in broken])

        mine = [f for f in broken if f.area in focus]
        other = [f for f in broken if f.area not in focus]
        if not broken:
            ui.say()
            ui.say("No problems were found.")
            return 0
        if not mine:
            ui.say()
            ui.say("Nothing is wrong with: " + ", ".join(focus))
        solved = self._repair(problem, mine)
        for area in dict.fromkeys(f.area for f in other):
            ui.warn("There is also a problem with %s. Repair it with: yeon fix %s"
                    % (area, area))
        return 0 if solved else 1

    def _repair(self, problem, findings):
        """Try repairs until each finding is gone. True when all are solved."""
        allowed = {key for f in findings for key in f.fixes}
        chosen = self.chooser.choose(problem, findings, allowed) if allowed else []
        chosen = [key for key in dict.fromkeys(chosen) if key in allowed]
        solved = True
        for f in findings:
            ui.heading("%s: %s" % (f.area.capitalize(), f.text))
            fixed = False
            for key in (k for k in chosen if k in f.fixes):
                if not self._apply(key):
                    continue
                # Two services can fail at once: look for this same problem.
                left = [x for x in checks.check(self.system, f.area)
                        if not x.ok and (key in x.fixes or x.area != "services")]
                if not left:
                    fixed = True
                    ui.good("Solved.")
                    break
                ui.warn("Still not right: " + left[0].text)
            if not fixed:
                solved = False
                if f.advice:
                    ui.info("Suggestion: " + f.advice)
                elif not f.fixes:
                    ui.info("Yeon has no repair for this yet.")
        return solved

    def _apply(self, key):
        name, target = split(key)
        repair = REPAIRS[name]
        if repair.safe:
            ui.say("Repairing: %s" % title(key))
        else:
            ui.say("Possible repair: %s" % title(key))
            if ui.ask("Type yes to do this:").lower() != "yes":
                ui.say("Skipped.")
                self.log.add("skipped", repair=key)
                return False
        ok, undo = repair.apply(self.system, target)
        # Undo data is kept after a failure too: half a change can be reverted.
        self.log.add("repair", repair=key, ok=ok, undo=undo if repair.undo else None)
        if not ok:
            ui.bad("The repair did not work.")
        elif repair.undo:
            ui.info("Take it back with: yeon fix undo")
        return ok

    def undo(self):
        entry = self.log.last_undoable()
        if not entry:
            ui.say("There is nothing to undo.")
            return 1
        name, _ = split(entry["repair"])
        repair = REPAIRS.get(name)
        if not repair or not repair.undo:
            ui.bad("This repair cannot be undone: " + entry["repair"])
            return 1
        ui.say("Undoing: %s (%s)" % (title(entry["repair"]), entry["time"]))
        try:
            ok = repair.undo(self.system, entry["undo"])
        except (KeyError, TypeError, ValueError):
            ok = False      # the log was edited by hand
        self.log.add("undo", of=entry["id"], repair=entry["repair"], ok=ok)
        (ui.good if ok else ui.bad)("Undone." if ok else "Undo did not work.")
        return 0 if ok else 1

    def history(self, limit=20):
        entries = self.log.entries()[-limit:]
        if not entries:
            ui.say("The log is empty.")
            return 0
        for e in entries:
            if e["event"] == "check":
                text = "; ".join(e.get("broken", [])) or "no problems"
            else:
                text = e.get("repair", "")
                if "ok" in e:
                    text += " - " + ("worked" if e["ok"] else "failed")
            ui.say("%s  %-7s  %s" % (e["time"], e["event"], text))
        ui.say(ui.color("Log file: " + self.log.path, "dim"))
        return 0
