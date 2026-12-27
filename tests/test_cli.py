import unittest

from fake import FakeSystem, talk
from yeonlib import FULL_NAME, cheat, cli, ui


def yeon(system, *args, answers=()):
    with talk(*answers) as out:
        code = cli.run(system, list(args))
    return code, out.getvalue()


class Commands(unittest.TestCase):
    def test_help_lists_every_command(self):
        code, text = yeon(FakeSystem(), "help")
        self.assertEqual(code, 0)
        for word in "update install remove search fix cheat keyboard radio voice btw bacon version".split():
            self.assertIn("yeon " + word, text)

    def test_btw(self):
        self.assertIn("I use Yeon btw.", yeon(FakeSystem(), "btw")[1])

    def test_version(self):
        for word in ("version", "--version"):
            self.assertEqual(yeon(FakeSystem(), word), (0, FULL_NAME + "\n"))

    def test_mistakes(self):
        self.assertEqual(yeon(FakeSystem(), "dance")[0], 2)
        for command in ("install", "remove", "search"):
            self.assertEqual(yeon(FakeSystem(), command)[0], 2)

    def test_radio_without_sound_card(self):
        code, text = yeon(FakeSystem(programs={"espeak-ng"}), "radio")
        self.assertEqual(code, 1)
        self.assertIn("The radio its okay", text)
        self.assertIn("No sound card", text)

    def test_radio_speaks(self):
        s = FakeSystem({"amixer": "[70%] [on]"}, programs={"espeak-ng"})
        s.files["/proc/asound/cards"] = " 0 [PCH ]: HDA-Intel - HDA Intel\n"
        self.assertEqual(yeon(s, "radio")[0], 0)
        self.assertIn('espeak-ng -v en -s 120 -m The radio <break time="300ms"/> its okay', s.ran)


class Voice(unittest.TestCase):
    def test_is_on_at_first(self):
        s = FakeSystem()
        code, text = yeon(s, "voice")
        self.assertEqual(code, 0)
        self.assertIn("The voice is on.", text)
        self.assertEqual(s.files, {})       # asking changes nothing

    def test_off_and_on_again(self):
        s = FakeSystem()
        self.assertIn("The voice is off.", yeon(s, "voice", "off")[1])
        self.assertIn("The voice is off.", yeon(s, "voice")[1])
        self.assertIn("The voice is on.", yeon(s, "voice", "ON")[1])
        self.assertIn("The voice is on.", yeon(s, "voice")[1])

    def test_tells_when_the_choice_is_not_kept(self):
        self.assertIn("Saving is off", yeon(FakeSystem(live=True), "voice", "off")[1])
        for s in (FakeSystem(), FakeSystem(live=True, persistent=True)):
            self.assertNotIn("Saving is off", yeon(s, "voice", "off")[1])

    def test_mistakes(self):
        for args in (["loud"], ["on", "off"]):
            s = FakeSystem()
            self.assertEqual(yeon(s, "voice", *args)[0], 2)
            self.assertEqual(s.files, {})
        s = FakeSystem()
        s.read_only = True
        code, text = yeon(s, "voice", "off")
        self.assertEqual(code, 1)
        self.assertIn("could not be saved", text)

    def test_radio_speaks_also_when_the_voice_is_off(self):
        s = FakeSystem({"amixer": "[70%] [on]"}, programs={"espeak-ng"})
        s.files["/proc/asound/cards"] = " 0 [PCH ]: HDA-Intel - HDA Intel\n"
        yeon(s, "voice", "off")
        self.assertEqual(yeon(s, "radio")[0], 0)
        self.assertIn('espeak-ng -v en -s 120 -m The radio <break time="300ms"/> its okay', s.ran)


class Menu(unittest.TestCase):
    def test_every_number_works(self):
        for number in range(1, len(cli.MENU) + 1):
            s = FakeSystem()
            s.files["/proc/asound/cards"] = ""
            code, text = yeon(s, answers=[str(number), "wifi", "", "0"])
            self.assertEqual(code, 0, number)

    def test_shows_the_version(self):
        self.assertIn(FULL_NAME, yeon(FakeSystem(), answers=["0"])[1])

    def test_wrong_choices(self):
        code, text = yeon(FakeSystem(), answers=["99", "abc", "-1", "0"])
        self.assertEqual(text.count("Choose a number from"), 3)

    def test_end_of_input_leaves(self):
        self.assertEqual(yeon(FakeSystem())[0], 0)


class Cheat(unittest.TestCase):
    def test_wifi_shows_only_its_topic(self):
        code, text = yeon(FakeSystem(), "cheat", "wifi")
        self.assertIn("nmcli dev wifi list", text)
        self.assertNotIn("mkdir", text)

    def test_all_topics(self):
        text = yeon(FakeSystem(), "cheat")[1]
        for title, _, _ in cheat.TOPICS.values():
            self.assertIn(title, text)

    def test_no_pi_or_desktop_commands(self):
        text = yeon(FakeSystem(), "cheat")[1].lower()
        for word in ("vcgencmd", "raspi", "rpi-", "/home/pi", "pi@", "thonny", "flatpak"):
            self.assertNotIn(word, text)

    def test_unknown_topic(self):
        code, text = yeon(FakeSystem(), "cheat", "pyton")
        self.assertEqual(code, 1)
        self.assertIn("yeon cheat python", text)

    def test_missing_program_is_marked(self):
        self.assertIn("yeon install kiwix-tools", yeon(FakeSystem(), "cheat", "kiwix")[1]
                      .replace("\n" + " " * 36, " "))
        self.assertNotIn("yeon install wget",
                         yeon(FakeSystem(programs={"wget"}), "cheat", "downloads")[1])


class Look(unittest.TestCase):
    def test_fits_a_text_console(self):
        for args in (["help"], ["cheat"], ["btw"], ["bacon"], ["keyboard"]):
            for line in yeon(FakeSystem(), *args)[1].splitlines():
                self.assertLessEqual(len(line), 80, line)
                self.assertTrue(line.isascii(), line)


if __name__ == "__main__":
    unittest.main()
