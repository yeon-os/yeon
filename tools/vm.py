"""Drive the "Yeon Test" machine from Windows, for testing.

  python tools/vm.py type "ls -lah"      type a line and press Enter
  python tools/vm.py key enter           press one key
  python tools/vm.py shot out/a.png      take a screenshot

Keys are sent as they sit on a Finnish keyboard, so this also tests the layout.
"""
import subprocess
import sys

VBM = r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe"
VM = "Yeon Test"
SHIFT, ALTGR = [0x2A], [0xE0, 0x38]

PLAIN = {" ": 0x39, "\n": 0x1C, "\t": 0x0F, "+": 0x0C, "'": 0x2B, ",": 0x33, ".": 0x34,
         "-": 0x35, "<": 0x56, "\xe5": 0x1A, "\xf6": 0x27, "\xe4": 0x28}
for first, row in ((0x02, "1234567890"), (0x10, "qwertyuiop"), (0x1E, "asdfghjkl"),
                   (0x2C, "zxcvbnm")):
    PLAIN.update({c: first + i for i, c in enumerate(row)})
SHIFTED = {"!": 0x02, '"': 0x03, "#": 0x04, "%": 0x06, "&": 0x07, "/": 0x08, "(": 0x09,
           ")": 0x0A, "=": 0x0B, "?": 0x0C, "*": 0x2B, ";": 0x33, ":": 0x34, "_": 0x35,
           ">": 0x56}
ALT = {"@": 0x03, "$": 0x05, "{": 0x08, "[": 0x09, "]": 0x0A, "}": 0x0B, "\\": 0x0C,
       "|": 0x56}
KEYS = {"enter": [0x1C], "esc": [0x01], "up": [0xE0, 0x48], "down": [0xE0, 0x50],
        "tab": [0x0F]}


def press(codes):
    return codes + codes[:-1] + [codes[-1] | 0x80]


def codes_for(char):
    if char in PLAIN:
        return press([PLAIN[char]])
    if char in SHIFTED or char.isupper():
        code = SHIFTED.get(char) or PLAIN[char.lower()]
        return SHIFT + press([code]) + [0xAA]
    return ALTGR + press([ALT[char]]) + [0xE0, 0xB8]


def send(codes):
    for i in range(0, len(codes), 40):
        subprocess.run([VBM, "controlvm", VM, "keyboardputscancode"]
                       + ["%02x" % c for c in codes[i:i + 40]], check=True)


def main(action, value):
    if action == "type":
        send([code for char in value + "\n" for code in codes_for(char)])
    elif action == "key":
        send(press(KEYS[value]))
    elif action == "shot":
        subprocess.run([VBM, "controlvm", VM, "screenshotpng", value], check=True)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
