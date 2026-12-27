"""A pretend computer for the tests. Nothing here runs a real program."""
import contextlib
import fnmatch
import io
import os
import sys
from collections import namedtuple
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from yeonlib.system import Result  # noqa: E402

Usage = namedtuple("Usage", "total used free")
GB = 1000 ** 3


class FakeSystem:
    """Answers come from "answers": {start of command: text, Result or function}."""

    def __init__(self, answers=None, programs=(), online=True, free=10 * GB, live=False,
                 persistent=False):
        self.answers = answers or {}
        self.programs = set(programs)
        self.online = online
        self.free = free
        self.live = live
        self.persistent = persistent
        self.files = {}
        self.read_only = False
        self.ran = []       # every command, quiet and visible
        self.changed = []   # commands run as root or shown to the user

    def _answer(self, argv):
        line = " ".join(argv)
        best = max((k for k in self.answers if line.startswith(k)), key=len, default=None)
        if best is None:
            return Result(0)
        answer = self.answers[best]
        if callable(answer):
            answer = answer(argv)
        return Result(0, answer) if isinstance(answer, str) else answer

    def run(self, argv, root=False, timeout=30):
        self.ran.append(" ".join(argv))
        if root:
            self.changed.append(" ".join(argv))
        return self._answer(argv)

    def show(self, argv, root=False):
        self.ran.append(" ".join(argv))
        self.changed.append(" ".join(argv))
        return self._answer(argv).code

    def has(self, program):
        return program in self.programs

    def read(self, path):
        return self.files.get(path, "")

    def write(self, path, text):
        if self.read_only:
            return False
        self.files[path] = text
        return True

    def start(self, argv):
        self.ran.append(" ".join(argv))

    def find(self, pattern):
        return sorted(p for p in self.files if fnmatch.fnmatch(p, pattern))

    def disk(self, path="/"):
        return Usage(20 * GB, 20 * GB - self.free, self.free)

    def can_connect(self, host, port, timeout=4):
        return self.online() if callable(self.online) else self.online

    def is_live(self):
        return self.live

    def is_persistent(self):
        return self.persistent


@contextlib.contextmanager
def talk(*answers):
    """Type these answers and collect what is printed. No answers left = Ctrl+D."""
    out = io.StringIO()
    left = list(answers)

    def typed(prompt=""):
        print(prompt)
        if not left:
            raise EOFError
        return left.pop(0)

    with mock.patch("builtins.input", typed), mock.patch("time.sleep"), \
            contextlib.redirect_stdout(out):
        yield out
