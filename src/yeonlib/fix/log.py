"""Log of repairs, one JSON object per line."""
import json
import os
import time


def default_path():
    base = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    return os.path.join(base, "yeon", "fix.log")


class Log:
    def __init__(self, path=None):
        self.path = path or default_path()

    def entries(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                lines = f.read().splitlines()
        except OSError:
            return []
        found = []
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue        # a half-written line must not break the rest
            if isinstance(entry, dict) and "id" in entry:
                found.append(entry)
        return found

    def add(self, event, **data):
        entry = {"id": max([e["id"] for e in self.entries()] or [0]) + 1,
                 "time": time.strftime("%Y-%m-%d %H:%M:%S"), "event": event}
        entry.update(data)
        os.makedirs(os.path.dirname(self.path), mode=0o700, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        return entry

    def last_undoable(self):
        entries = self.entries()
        undone = {e.get("of") for e in entries if e["event"] == "undo" and e.get("ok")}
        for e in reversed(entries):
            if e["event"] == "repair" and e.get("undo") is not None and e["id"] not in undone:
                return e
        return None
