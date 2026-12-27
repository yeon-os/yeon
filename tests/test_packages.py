import unittest

from fake import FakeSystem, Result, talk
from yeonlib import packages, ui

SIM = "Inst htop (3.4.1-5 Debian:13.8/stable [amd64])\nConf htop (3.4.1-5)\n"
LOOK = ("Need to get 171 kB of archives.\n"
        "After this operation, 434 kB of additional disk space will be used.\n")


def policy(argv):
    known = {"htop", "atop", "g++", "sudo"}
    return "%s:\n  Installed: (none)\n  Candidate: %s\n" % (
        argv[2], "1.0" if argv[2] in known else "(none)")


def machine(**kw):
    return FakeSystem({
        "apt-cache policy": policy,
        "apt-cache pkgnames": "htop\natop\nbash\ng++\nsudo\n",
        "apt-get install -s": SIM,
        "apt-get install --print-uris": LOOK,
        "dpkg-query": "htop|ii |424\nsudo|ii |6000\nold|rc |10\n",
        "apt-get remove -s": "Remv htop [3.4.1-5]\n",
        "apt-get remove --print-uris":
            "After this operation, 434 kB disk space will be freed.\n",
    }, **kw)


class Install(unittest.TestCase):
    def test_tells_size_before_installing(self):
        s = machine()
        with talk("y") as out:
            self.assertEqual(packages.install(s, ["htop"]), 0)
        text = out.getvalue()
        self.assertIn("uses 434 kB", text)
        self.assertLess(text.index("434 kB"), text.index("Install?"))
        self.assertTrue(s.changed[0].startswith("apt-get update"))
        self.assertEqual(s.changed[1], "apt-get install -y htop")

    def test_no_means_no(self):
        for answers in (["n"], []):
            s = machine()
            with talk(*answers):
                self.assertEqual(packages.install(s, ["htop"]), 1)
            self.assertEqual(len(s.changed), 1)     # only the update

    def test_unknown_name_gets_suggestion(self):
        s = machine()
        with talk() as out:
            self.assertEqual(packages.install(s, ["htpo"]), 1)
        self.assertIn("Did you mean", out.getvalue())
        self.assertIn("htop", out.getvalue())
        self.assertEqual(len(s.changed), 1)

    def test_options_and_apt_modifiers_are_refused(self):
        # apt reads "htop-" as "remove htop", and "-o..." as an option.
        for name in ("-oDebug=1", "a;reboot", "$(id)", "../x", "htop=1", ""):
            s = machine()
            with talk():
                self.assertEqual(packages.install(s, [name]), 2, name)
            self.assertEqual(s.ran, [])
        s = machine()
        with talk():
            self.assertEqual(packages.install(s, ["htop-"]), 1)
        self.assertEqual(len(s.changed), 1)

    def test_not_enough_space(self):
        s = machine(free=50 * 1000 ** 2)
        with talk("y") as out:
            self.assertEqual(packages.install(s, ["htop"]), 1)
        self.assertIn("Not enough free disk space", out.getvalue())

    def test_removal_needs_answer_even_with_yes_flag(self):
        s = machine()
        s.answers["apt-get install -s"] = SIM + "Remv atop [1]\n"
        with talk():
            self.assertEqual(packages.install(s, ["htop"], yes=True), 1)
        self.assertEqual(len(s.changed), 1)

    def test_never_removes_what_yeon_needs(self):
        s = machine()
        s.answers["apt-get install -s"] = SIM + "Remv sudo [1]\n"
        with talk("y"):
            self.assertEqual(packages.install(s, ["htop"], yes=True), 1)
        self.assertEqual(len(s.changed), 1)

    def test_live_system_warns_without_persistence(self):
        for persistent, expected in ((False, True), (True, False)):
            with talk("n") as out:
                packages.install(machine(live=True, persistent=persistent), ["htop"])
            self.assertEqual("Persistence is off" in out.getvalue(), expected)


class Remove(unittest.TestCase):
    def test_asks_first(self):
        for answer, code, count in (("y", 0, 1), ("", 1, 0), ("n", 1, 0)):
            s = machine()
            with talk(answer) as out:
                self.assertEqual(packages.remove(s, ["htop"]), code)
            self.assertEqual(len(s.changed), count)
            self.assertIn("frees 434 kB", out.getvalue())

    def test_protected(self):
        s = machine()
        s.answers["apt-get remove -s"] = "Remv sudo [1]\n"
        with talk("y"):
            self.assertEqual(packages.remove(s, ["sudo"]), 1)
        self.assertEqual(s.changed, [])

    def test_not_installed(self):
        s = machine()
        with talk("y") as out:
            self.assertEqual(packages.remove(s, ["old"]), 1)    # only config files left
            self.assertEqual(packages.remove(s, ["hto"]), 1)
        self.assertIn("similar name: htop", out.getvalue())


class Search(unittest.TestCase):
    def test_best_match_first_and_special_characters(self):
        s = machine()
        s.answers["apt-cache search"] = ("aha - converts htop\nnhtop - x\nhtop - viewer\n")
        with talk() as out:
            packages.search(s, ["htop"])
            packages.search(s, ["g++"])
        text = out.getvalue()
        self.assertLess(text.index("viewer"), text.index("converts"))
        self.assertIn("[installed] viewer", text)
        self.assertIn(r"apt-cache search -- g\+\+", s.ran)


    def test_name_with_all_words_wins(self):
        self.assertLess(packages.rank(["system", "monitor"], "gnome-system-monitor"),
                        packages.rank(["system", "monitor"], "systemd-oomd"))


class Update(unittest.TestCase):
    def test_live_uses_upgrade_so_the_kernel_stays(self):
        for live, action in ((True, "upgrade"), (False, "dist-upgrade")):
            s = machine(live=live)
            s.answers["apt-get %s -s" % action] = "Inst bash [1] (2)\n"
            with talk("y"):
                self.assertEqual(packages.update(s), 0)
            self.assertEqual(s.changed[-1], "apt-get %s -y" % action)

    def test_offline(self):
        s = machine()
        s.answers["apt-get update"] = Result(100)
        with talk("y") as out:
            self.assertEqual(packages.update(s), 1)
        self.assertIn("yeon fix network", out.getvalue())


class Sizes(unittest.TestCase):
    def test_units(self):
        self.assertEqual(packages.to_bytes("4,069", "kB"), 4069000)
        self.assertEqual(ui.human(434000), "434 kB")
        self.assertEqual(ui.human(28.7e6), "28.7 MB")


if __name__ == "__main__":
    unittest.main()
