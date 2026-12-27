import json
import os
import unittest
from unittest import mock

from fake import FakeSystem, talk
from yeonlib import bacon, cli, ui

ISO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "iso", "config")
CONFIG = os.path.join(ISO, "includes.chroot", "etc", "xdg", "fastfetch", "config.jsonc")

PICTURE = r"""
        _  /\  _
       | \/  \/ |
       |________|
      .-"      "-.
   (_/            \_)
    |   o      o   |
    |     .--.     |
 ---|    ( ## )    |---
 ---|     `\/'     |---
     \    '--'    /
      '-.______.-'
""".strip("\n").splitlines()


class Bacon(unittest.TestCase):
    def test_shows_the_picture_and_the_phrase(self):
        with talk() as out:
            self.assertEqual(cli.run(FakeSystem(), ["bacon"]), 0)
        self.assertEqual(out.getvalue().splitlines(), PICTURE + ["", "The radio its okay"])

    def test_colours(self):
        with mock.patch.object(ui, "color", lambda text, *names: "<%s:%s>" % ("+".join(names), text)):
            lines = list(bacon.lines())
        self.assertTrue(all(x.startswith("<bold+yellow:") for x in lines[:3]))
        self.assertIn("<bold+white:o      o>", lines[5])
        for line in lines[7:9]:
            self.assertTrue(line.startswith("<bold+white: ---><yellow:|"))
            self.assertTrue(line.endswith("<bold+white:--->"))


@unittest.skipUnless(os.path.isdir(ISO), "the ISO settings are not here")
class Fastfetch(unittest.TestCase):
    def setUp(self):
        with open(CONFIG, encoding="utf-8") as f:
            self.config = json.load(f)
        self.logo = self.config["logo"]

    def test_shows_also_the_details(self):
        # Without a list, fastfetch would show only the logo.
        for name in ("os", "kernel", "cpu", "memory"):
            self.assertIn(name, self.config["modules"])

    def test_leaves_out_the_iso_which_is_always_full(self):
        self.assertIn({"type": "disk", "folders": "/"}, self.config["modules"])

    def test_uses_the_same_picture(self):
        self.assertEqual(self.logo["source"], "/usr/lib/yeon/yeonlib/"
                         + os.path.basename(bacon.PICTURE))

    def test_uses_the_same_colours(self):
        self.assertEqual(set(self.logo["color"]), set(bacon.PAINTS))
        for number, names in bacon.PAINTS.items():
            codes = [ui.CODES[n] for n in names]
            # 0 first: otherwise the brown would stay bold after another colour.
            self.assertEqual(self.logo["color"][number],
                             ";".join(codes if "1" in codes else ["0"] + codes))

    def test_is_in_the_iso(self):
        with open(os.path.join(ISO, "package-lists", "yeon.list.chroot"), encoding="utf-8") as f:
            self.assertIn("fastfetch", f.read().splitlines())


if __name__ == "__main__":
    unittest.main()
