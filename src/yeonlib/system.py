"""The only place that runs programs. Tests replace this class."""
import glob
import os
import shutil
import socket
import subprocess
from dataclasses import dataclass


@dataclass
class Result:
    code: int
    out: str = ""
    err: str = ""

    @property
    def ok(self):
        return self.code == 0


class System:
    def _command(self, argv, root):
        argv = list(argv)
        if root and os.geteuid() != 0:
            argv = ["sudo"] + argv
        return argv

    def run(self, argv, root=False, timeout=30):
        """Run quietly and return the output. Always in English, for parsing."""
        env = dict(os.environ, LC_ALL="C.UTF-8", LANGUAGE="C")
        try:
            p = subprocess.run(self._command(argv, root), env=env, timeout=timeout,
                               stdin=None if root else subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, errors="replace")
        except FileNotFoundError:
            return Result(127, "", "%s: not found" % argv[0])
        except subprocess.TimeoutExpired:
            return Result(124, "", "%s: timed out" % argv[0])
        return Result(p.returncode, p.stdout, p.stderr)

    def show(self, argv, root=False):
        """Run with the output going straight to the screen."""
        try:
            return subprocess.run(self._command(argv, root)).returncode
        except FileNotFoundError:
            return 127

    def start(self, argv):
        """Start in the background and do not wait. Failing is fine."""
        try:
            subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass

    def find(self, pattern):
        return sorted(glob.glob(pattern))

    def has(self, program):
        extra = os.pathsep + "/usr/sbin" + os.pathsep + "/sbin"
        return shutil.which(program, path=os.environ.get("PATH", "") + extra) is not None

    def read(self, path):
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                return f.read()
        except OSError:
            return ""

    def write(self, path, text):
        """Write a small settings file of the user. True when it worked."""
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError:
            return False
        return True

    def disk(self, path="/"):
        return shutil.disk_usage(path)

    def can_connect(self, host, port, timeout=4):
        try:
            with socket.create_connection((host, port), timeout):
                return True
        except OSError:
            return False

    # Live system -----------------------------------------------------------
    def is_live(self):
        return os.path.isdir("/run/live")

    def is_persistent(self):
        # live-boot mounts the disk labelled "persistence" here when it uses it.
        return " /run/live/persistence/" in self.read("/proc/mounts")
