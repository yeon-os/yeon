import re
import unittest

from fake import FakeSystem, talk
from yeonlib import cli, keyboard
from yeonlib.system import Result


def computer(layout="fi", setupcon=0, **kw):
    """A computer whose sed really changes the settings file."""
    def sed(argv):
        for rule in (argv[3], argv[5]):
            _, old, new, _ = rule.split("/")
            s.files[argv[-1]] = re.sub(old, new, s.files[argv[-1]], flags=re.M)
        return Result(0)
    s = FakeSystem({"sed -i": sed, "setupcon": Result(setupcon)}, **kw)
    s.files[keyboard.SETTINGS] = '# fi\nXKBMODEL="pc105"\nXKBLAYOUT="%s"\nXKBVARIANT="nodeadkeys"\n' \
        % layout
    return s


def yeon(system, *args, answers=()):
    with talk(*answers) as out:
        code = cli.run(system, ["keyboard"] + list(args))
    return code, out.getvalue()


class Keyboard(unittest.TestCase):
    def test_change_and_back(self):
        s = computer()
        code, text = yeon(s, "us")
        self.assertEqual(code, 0)
        self.assertIn("The keyboard is now: us, English (US)", text)
        self.assertIn("yeon keyboard fi", text)
        self.assertEqual(s.files[keyboard.SETTINGS],
                         '# fi\nXKBMODEL="pc105"\nXKBLAYOUT="us"\nXKBVARIANT=""\n')
        self.assertEqual(s.changed[-1], "setupcon --save --force")
        self.assertEqual(yeon(s, "FI")[0], 0)
        self.assertEqual(keyboard.current(s), "fi")

    def test_shows_the_current_one_and_a_numbered_list(self):
        s = computer()
        code, text = yeon(s)
        self.assertEqual(code, 0)
        self.assertIn("The keyboard is now: fi, Finnish", text)
        for number, (layout, name) in enumerate(keyboard.LAYOUTS, 1):
            self.assertIn("%2d  %s  %s" % (number, layout, name), text)
        self.assertEqual(s.changed, [])         # asking changes nothing

    def test_choosing_a_number(self):
        for args, answers in (([], ["1"]), (["1"], [])):
            s = computer()
            self.assertEqual(yeon(s, *args, answers=answers)[0], 0)
            self.assertEqual(keyboard.current(s), "us")

    def test_other_names(self):
        s = computer()
        yeon(s, "uk")
        self.assertEqual(keyboard.current(s), "gb")

    def test_unknown_names_change_nothing(self):
        for word in ("xx", "0", "99", "-1", "ru", 'us"/;reboot', "\u00b2"):
            s = computer()
            code, text = yeon(s, word)
            self.assertEqual(code, 1)
            self.assertIn("There is no keyboard called '%s'." % word, text)
            self.assertIn("See the list with: yeon keyboard", text)
            self.assertEqual(s.changed, [])
        self.assertEqual(yeon(computer(), "us", "fi")[0], 2)

    def test_a_failure_puts_the_old_one_back(self):
        s = computer(setupcon=1)
        code, text = yeon(s, "us")
        self.assertEqual(code, 1)
        self.assertIn("could not be changed", text)
        self.assertEqual(keyboard.current(s), "fi")

    def test_settings_file_missing(self):
        s = FakeSystem()
        self.assertIn("not known", yeon(s)[1])
        self.assertEqual(yeon(s, "us")[0], 1)

    def test_tells_when_the_choice_is_not_kept(self):
        self.assertIn("Saving is off", yeon(computer(live=True), "us")[1])
        for s in (computer(), computer(live=True, persistent=True)):
            self.assertNotIn("Saving is off", yeon(s, "us")[1])

    def test_is_in_the_menu(self):
        number = [m[1] for m in cli.MENU].index(["keyboard"]) + 1
        s = computer()
        with talk(str(number), "1", "", "0"):
            cli.run(s, [])
        self.assertEqual(keyboard.current(s), "us")


if __name__ == "__main__":
    unittest.main()
