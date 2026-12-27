import os
import subprocess
import unittest

from fake import GB, FakeSystem, talk
from yeonlib import cli, status
from yeonlib.fix import checks

CARDS = " 0 [PCH ]: HDA-Intel - HDA Intel\n"
BAT = "/sys/class/power_supply/BAT0/"
IP = '[{"ifname":"lo","addr_info":[{"local":"127.0.0.1","scope":"host"}]},' \
     '{"ifname":"eth0","addr_info":[{"local":"10.0.2.15","scope":"global"}]}]'


def meminfo(free):
    return "MemTotal:       2000000 kB\nMemAvailable:   %d kB\n" % free


def laptop(level="80", state="Discharging", free=1000000, sound="[70%] [on]", **kw):
    s = FakeSystem({"amixer": sound}, **kw)
    s.files = {"/proc/asound/cards": CARDS, "/proc/meminfo": meminfo(free),
               "/sys/class/net/wlan0/wireless": "",
               BAT + "capacity": level, BAT + "type": "Battery\n", BAT + "status": state}
    return s


def ok(system):
    with talk() as out:
        code = cli.run(system, ["ok"])
    return code, out.getvalue().splitlines()


class Okay(unittest.TestCase):
    def test_everything_works(self):
        self.assertEqual(ok(laptop()), (0, [
            "Wifi is okay.", "Disk is okay.", "Memory is okay.", "Battery is okay.",
            "Sound is okay.", "The radio its okay."]))

    def test_everything_is_broken_but_the_radio(self):
        s = laptop(level="5", free=1000, sound="[70%] [off]", online=False)
        s.free = GB // 100
        code, lines = ok(s)
        self.assertEqual(code, 1)
        for name, line in zip(("Wifi", "Disk", "Memory", "Battery", "Sound"), lines):
            self.assertEqual(line, "%s is NOT okay.  Try: yeon fix %s" % (name, name.lower()))
        self.assertEqual(lines[-1], "The radio its okay.")

    def test_missing_parts_are_left_out(self):
        s = FakeSystem()
        s.files["/proc/meminfo"] = meminfo(1000000)
        self.assertEqual(ok(s)[1], ["Disk is okay.", "Memory is okay.", "The radio its okay."])

    def test_low_battery_is_fine_while_charging_and_a_mouse_does_not_count(self):
        self.assertTrue(checks.battery(laptop(level="5", state="Charging"))[0].ok)
        s = laptop()
        s.files[BAT + "scope"] = "Device\n"
        self.assertEqual(checks.battery(s), [])


class Welcome(unittest.TestCase):
    def show(self, system):
        with talk() as out:
            status.welcome(system)
        return out.getvalue()

    def test_shows_everything(self):
        s = laptop(live=True, persistent=True)
        s.answers["ip -j -4 addr"] = IP
        s.files["/sys/class/thermal/thermal_zone0/temp"] = "47000\n"
        text = self.show(s)
        for part in ("10.0.2.15", "10.0 GB free", "47 C", "changes are kept",
                     "I use Yeon btw."):
            self.assertIn(part, text)
        self.assertIn('espeak-ng -v en -s 120 -m The radio <break time="300ms"/> its okay', s.ran)

    def test_is_quiet_when_the_voice_is_off(self):
        s = laptop()
        with talk():
            cli.run(s, ["voice", "off"])
        self.show(s)
        self.assertFalse([x for x in s.ran if x.startswith("espeak-ng")])
        with talk():
            cli.run(s, ["voice", "on"])
        self.show(s)
        self.assertTrue([x for x in s.ran if x.startswith("espeak-ng")])

    def test_nothing_to_show(self):
        text = self.show(FakeSystem(live=True))
        for part in ("not connected", "not available", "changes are lost"):
            self.assertIn(part, text)


class ThankYou(unittest.TestCase):
    def test_ty(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../src/bin/ty")
        out = subprocess.run(["sh", path], capture_output=True, text=True).stdout
        self.assertEqual(out, "You're welcome. The radio its okay.\n")


if __name__ == "__main__":
    unittest.main()
