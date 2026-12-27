import os
import tempfile
import unittest

from fake import GB, FakeSystem, Result, talk
from yeonlib.fix import checks, repairs
from yeonlib.fix.chooser import RuleChooser, areas_in
from yeonlib.fix.engine import Engine
from yeonlib.fix.log import Log

ETHER = '[{"link_type":"loopback"},{"link_type":"ether","ifname":"eth0"}]'
CARDS = " 0 [PCH            ]: HDA-Intel - HDA Intel PCH\n"
UUID = "12345678-1234-1234-1234-123456789abc"


class Sound:
    """A sound card that remembers its volume."""

    def __init__(self, volume, on):
        self.volume, self.on = volume, on

    def get(self, argv):
        return "Front Left: Playback 1 [%d%%] [%s]" % (self.volume, "on" if self.on else "off")

    def set(self, argv):
        self.volume, self.on = int(argv[4].rstrip("%")), argv[5] == "unmute"
        return Result(0)


def healthy(**kw):
    s = FakeSystem({"amixer sget": Sound(80, True).get, "ip -j link": ETHER},
                   programs={"nmcli"}, **kw)
    s.files["/proc/asound/cards"] = CARDS
    return s


class FixTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log = Log(os.path.join(folder.name, "sub", "fix.log"))

    def fix(self, system, problem, *answers, chooser=None):
        with talk(*answers) as out:
            code = Engine(system, chooser, self.log).fix(problem)
        return code, out.getvalue()

    def undo(self, system):
        with talk():
            return Engine(system, log=self.log).undo()

    def test_healthy(self):
        s = healthy()
        code, text = self.fix(s, None, "")
        self.assertEqual(code, 0)
        self.assertIn("No problems", text)
        self.assertEqual(s.changed, [])

    def muted(self, volume=20, on=False):
        s, card = healthy(), Sound(volume, on)
        s.answers.update({"amixer sget": card.get, "amixer -q sset": card.set})
        return s, card

    def test_sound_is_repaired_without_asking_and_undone(self):
        s, card = self.muted()
        code, text = self.fix(s, "no sound")
        self.assertEqual((code, card.volume, card.on), (0, 60, True))
        self.assertNotIn("Type yes", text)
        self.assertEqual(self.undo(s), 0)
        self.assertEqual((card.volume, card.on), (20, False))
        self.assertEqual(self.undo(s), 1)       # nothing left to undo

    def test_loud_but_muted_keeps_volume(self):
        s, card = self.muted(volume=90)
        self.fix(s, "sound")
        self.assertEqual(card.volume, 90)

    def test_other_areas_are_reported_not_touched(self):
        s, card = self.muted()
        code, text = self.fix(s, "internet is slow")
        self.assertFalse(card.on)
        self.assertIn("yeon fix sound", text)

    def failed_service(self):
        s = healthy()
        failed = ["ssh.service"]
        s.answers["systemctl --failed"] = lambda a: "".join(
            "%s loaded failed failed X\n" % u for u in failed)
        s.answers["systemctl restart"] = lambda a: failed.remove(a[3]) or Result(0)
        return s, failed

    def test_unsafe_repair_needs_the_word_yes(self):
        for answer in ("", "y", "no", "yes please"):
            s, failed = self.failed_service()
            code, _ = self.fix(s, "service", answer)
            self.assertEqual((code, s.changed), (1, []), answer)
        s, failed = self.failed_service()
        code, _ = self.fix(s, "service", "yes")
        self.assertEqual((code, failed), (0, []))
        self.assertEqual(s.changed, ["systemctl restart -- ssh.service"])

    def test_two_failed_services_are_independent(self):
        s, failed = self.failed_service()
        failed.append("cron.service")
        code, _ = self.fix(s, "service", "yes", "no")
        self.assertEqual((code, failed), (1, ["cron.service"]))

    def test_interrupted_installation(self):
        s = healthy()
        states = ["installed", "config-files", "unpacked"]
        s.answers["dpkg-query"] = lambda a: "\n".join(states)
        s.answers["env DEBIAN_FRONTEND"] = lambda a: states.remove("unpacked") or Result(0)
        code, _ = self.fix(s, "install failed", "yes")
        self.assertEqual(code, 0)
        self.assertIn("dpkg --force-confold --configure -a", s.changed[0])

    def test_disk_stops_when_solved(self):
        s = healthy(free=GB // 10)
        s.answers.update({
            "du -sb": "500000000\t/var/cache/apt/archives",
            "journalctl --disk-usage": "Archived and active journals take up 200.5M in the",
            "apt-get autoremove -s": "Remv junk [1]\n"})

        def clean(argv):
            s.free = 5 * GB
            return Result(0)
        s.answers["apt-get clean"] = clean
        code, _ = self.fix(s, "disk full")
        self.assertEqual((code, s.changed), (0, ["apt-get clean"]))

    def test_disk_goes_on_and_autoremove_can_be_undone(self):
        s = healthy(free=GB // 10)
        s.answers["apt-get autoremove -s"] = "Remv junk [1]\n"
        code, text = self.fix(s, "disk full", "yes")
        self.assertEqual(code, 1)
        self.assertIn("Suggestion", text)
        self.assertEqual(self.undo(s), 0)
        self.assertEqual(s.changed[-1], "apt-get install -y --mark-auto junk")

    def test_autoremove_never_offers_protected(self):
        s = healthy(free=GB // 10)
        s.answers["apt-get autoremove -s"] = "Remv linux-image-6.12 [1]\n"
        self.fix(s, "disk", "yes")
        self.assertEqual(s.changed, [])

    # Network ---------------------------------------------------------------
    def test_network_findings(self):
        def look(**answers):
            s = healthy(online=False)
            s.answers.update({"systemctl is-active": Result(0),
                              "nmcli networking": "enabled\n", "nmcli radio": "enabled\n",
                              "nmcli -t -f TYPE,STATE": "ethernet:connected\n"})
            s.answers.update({k.replace("_", " "): v for k, v in answers.items()})
            return checks.network(s)[0]
        self.assertEqual(look().fixes, ["net-restart"])
        self.assertEqual(look(**{"systemctl is-active": Result(3)}).fixes, ["net-restart"])
        self.assertEqual(look(nmcli_networking="disabled\n").fixes, ["net-on"])
        wifi = {"nmcli -t -f TYPE,STATE": "wifi:disconnected\n"}
        self.assertEqual(look(nmcli_radio="disabled\n", **wifi).fixes, ["wifi-on"])
        self.assertIn("nmtui", look(**wifi).advice)
        self.assertEqual(look(**wifi).fixes, [])
        self.assertIn("adapter", look(**{"ip -j link": "[]"}).text)
        self.assertIn("adapter", look(**{"ip -j link": Result(1, "garbage")}).text)

    def test_dns_change_and_undo(self):
        s = healthy()
        s.answers.update({
            "getent": lambda a: Result(0 if any("con mod" in x for x in s.changed) else 2),
            "nmcli -t -f UUID,TYPE": UUID + ":802-3-ethernet\n",
            "nmcli -g ipv4.dns": "10.0.0.1\n", "nmcli -g ipv4.ignore-auto-dns": "no\n"})
        code, _ = self.fix(s, "internet", "yes")
        self.assertEqual(code, 0)
        self.assertEqual(self.undo(s), 0)
        self.assertIn("nmcli con mod %s ipv4.dns 10.0.0.1 ipv4.ignore-auto-dns no" % UUID,
                      s.changed)

    # Choosing --------------------------------------------------------------
    def test_a_bad_chooser_cannot_run_anything_else(self):
        """What an AI returns is only a wish: the engine checks it."""
        class Rogue:
            def choose(self, problem, findings, allowed):
                return ["rm -rf /", "dpkg-finish", "service-restart:evil.service",
                        "service-restart:ssh.service"]
        s, failed = self.failed_service()
        code, _ = self.fix(s, "service", "no", chooser=Rogue())
        self.assertEqual(s.changed, [])
        s, failed = self.failed_service()
        self.fix(s, "service", "yes", chooser=Rogue())
        self.assertEqual(s.changed, ["systemctl restart -- ssh.service"])

    def test_words(self):
        self.assertEqual(areas_in("My Wi-Fi is broken")[0], "network")
        self.assertEqual(areas_in("I can't hear anything"), ["sound"])
        self.assertEqual(areas_in("??"), [])

    def test_list_matches_the_plan(self):
        safe = {k for k, r in repairs.REPAIRS.items() if r.safe}
        self.assertEqual(safe, {"net-restart", "net-on", "wifi-on", "sound-on", "apt-clean"})

    # Log -------------------------------------------------------------------
    def test_broken_log_lines_and_edited_undo_data(self):
        self.log.add("repair", repair="dns-set", ok=True, undo={"uuid": "x; reboot"})
        with open(self.log.path, "a") as f:
            f.write('{"id": 5, "ev\nnot json\n[]\n')
        s = healthy()
        self.assertEqual(len(self.log.entries()), 1)
        self.assertEqual(self.undo(s), 1)
        self.assertEqual(s.changed, [])


if __name__ == "__main__":
    unittest.main()
