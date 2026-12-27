"""Cheat sheet. Based on the Raspberry Pi sheet, without Pi-only commands."""
import difflib
import textwrap

from . import ui

# topic: (title, other names, [(command, description, program, package)])
# "program" is set when it may be missing; "package" is what installs it, or
# "" when Debian does not have it.
TOPICS = {
    "start": ("Start here - the essentials", ("basics", "top"), [
        ("ls", "Show what is in the folder"),
        ("cd FOLDER", "Go to a folder (cd .. goes back)"),
        ("sudo apt update", "Refresh the list of programs"),
        ("sudo apt install NAME", "Install a program"),
        ("df -h", "Show free disk space"),
        ("lsblk", "Show disks (SSD, USB)"),
        ("hostname -I", "Show this computer's IP address"),
        ("sudo reboot", "Restart"),
        ("sudo poweroff", "Shut down safely"),
    ]),
    "files": ("Files and folders", ("file", "folders", "folder"), [
        ("pwd", "Show which folder you are in"),
        ("ls -lah", "List files with sizes, hidden ones too"),
        ("cd /path/to/folder", "Go to a folder"),
        ("cd .. / cd ~", "Up one level / to your home folder"),
        ("mkdir -p folder/sub", "Create a folder and the ones above it"),
        ("cp FILE TARGET", "Copy a file"),
        ("cp -r FOLDER TARGET", "Copy a folder and its contents"),
        ("mv OLD NEW", "Move or rename"),
        ("rm FILE", "Delete a file. CAREFUL: there is no recycle bin"),
        ("rm -r FOLDER", "Delete a folder and its contents. CAREFUL: does not ask"),
        ("cat FILE", "Print a file"),
        ("less FILE", "Browse a long file (q = quit)", "less", "less"),
        ("nano FILE", "Edit a file (Ctrl+O save, Ctrl+X exit)", "nano", "nano"),
        ('find / -name "*.zim" 2>/dev/null', "Find files by name"),
        ("du -sh *", "Show folder sizes"),
        ("tar -czf archive.tar.gz FOLDER", "Pack a folder"),
        ("tar -xzf archive.tar.gz", "Unpack an archive"),
    ]),
    "apps": ("Installing programs (apt)", ("apt", "programs", "packages", "install"), [
        ("sudo apt update", "Refresh the package list - always do this first"),
        ("sudo apt full-upgrade", "Update all programs"),
        ("sudo apt install PACKAGE", "Install a program"),
        ("sudo apt remove PACKAGE", "Remove a program"),
        ("sudo apt autoremove", "Remove packages nothing needs any more"),
        ("apt search WORD", "Search for packages"),
        ("apt show PACKAGE", "Show details of a package"),
        ("sudo dpkg -i FILE.deb", "Install a downloaded .deb without internet"),
        ("sudo apt install -f", "Repair missing dependencies"),
        ("apt-get download PACKAGE", "Save a .deb file for offline use"),
    ]),
    "system": ("System and hardware", ("hardware",), [
        ("df -h", "Disk space on all drives"),
        ("lsblk", "Disks and partitions (NVMe, USB, SD)"),
        ("free -h", "Memory use"),
        ("htop", "Processes and load, live (q = quit)", "htop", "htop"),
        ("uname -a", "Kernel version"),
        ("cat /etc/os-release", "Operating system version"),
        ("uptime", "How long the computer has been on"),
        ("kill PID / pkill NAME", "Stop a stuck program", "pkill", "procps"),
        ("sudo reboot", "Restart"),
        ("sudo poweroff", "Shut down safely"),
        ("sudo dd if=/dev/DISK of=/PATH/backup.img bs=4M status=progress",
         "Back up a whole disk to an image. CAREFUL: a wrong name destroys data, "
         "check with lsblk first"),
    ]),
    "network": ("Network and Wi-Fi", ("wifi", "wi-fi", "wlan", "net", "internet", "ssh"), [
        ("nmtui", "Connect to Wi-Fi from a menu (easiest)", "nmtui", "network-manager"),
        ("hostname -I", "This computer's IP address"),
        ("ip a", "All network interfaces"),
        ("ping -c 4 1.1.1.1", "Test the internet connection", "ping", "iputils-ping"),
        ("nmcli dev wifi list", "List Wi-Fi networks", "nmcli", "network-manager"),
        ('sudo nmcli --ask dev wifi connect "NAME"',
         "Connect to Wi-Fi, asks for the password", "nmcli", "network-manager"),
        ("nmcli con show", "Saved connections", "nmcli", "network-manager"),
        ("ssh USER@192.168.1.50", "Log in to another computer", "ssh", "openssh-client"),
        ("scp FILE USER@192.168.1.50:/home/USER/", "Copy a file to another computer",
         "scp", "openssh-client"),
        ("ss -tulpn", "Which services listen on which port"),
    ]),
    "services": ("Services and autostart", ("service", "systemd", "cron", "logs"), [
        ("systemctl status SERVICE", "Show whether a service is running"),
        ("sudo systemctl start SERVICE", "Start (also: stop, restart)"),
        ("sudo systemctl enable SERVICE", "Start automatically at boot"),
        ("sudo systemctl disable SERVICE", "Do not start at boot"),
        ("journalctl -u SERVICE -f", "Follow a service's log live"),
        ("crontab -e", "Edit your scheduled tasks", "crontab", "cron"),
        ("@reboot COMMAND", "Line in crontab: run at every boot", "crontab", "cron"),
        ("crontab -l", "Show your scheduled tasks", "crontab", "cron"),
    ]),
    "users": ("Permissions and users", ("user", "permissions", "password"), [
        ("sudo COMMAND", "Run a command as administrator"),
        ("whoami", "Show your user name"),
        ("passwd", "Change your password"),
        ("chmod +x script.sh", "Make a file executable"),
        ("./script.sh", "Run a script from this folder"),
        ("sudo chown -R USER:USER FOLDER", "Give a folder to a user"),
        ("sudo adduser NAME", "Add a new user", "adduser", "adduser"),
    ]),
    "downloads": ("Downloads and offline tools", ("download", "offline", "kiwix", "ai"), [
        ("curl -L -C - -O LINK", "Download a file, continue if interrupted",
         "curl", "curl"),
        ("wget -c LINK", "The same with wget", "wget", "wget"),
        ("kiwix-serve --port 8080 FOLDER/*.zim",
         "Offline Wikipedia for a browser at http://IP:8080", "kiwix-serve", "kiwix-tools"),
        ("pkill kiwix-serve", "Stop the Kiwix server", "kiwix-serve", "kiwix-tools"),
        ("qbittorrent-nox", "Torrents, page at http://IP:8080. If Kiwix runs too, "
         "give one of them another port, such as 8081", "qbittorrent-nox", "qbittorrent-nox"),
        ("ollama run llama3.2:1b", "Chat with an offline AI. Not in Debian, see "
         "ollama.com", "ollama", ""),
    ]),
    "keys": ("Shortcuts and terminal tips", ("shortcuts", "terminal", "tips"), [
        ("Tab", "Complete a command or file name"),
        ("Up / Down", "Browse earlier commands"),
        ("Ctrl+C", "Stop the running command"),
        ("Ctrl+R", "Search the command history"),
        ("Ctrl+L or clear", "Clear the screen"),
        ("history", "Show the command history"),
        ("COMMAND --help", "Help for a command"),
        ("man COMMAND", "Manual page of a command", "man", "man-db"),
        ("COMMAND &", "Run in the background"),
        ("COMMAND > file.txt", "Save the output to a file"),
        ("COMMAND | grep WORD", "Show only lines that contain a word"),
    ]),
    "persistence": ("Keep changes after a restart", ("persistent", "save", "usb"), [
        ("lsblk", "1. Find an EMPTY extra disk or USB stick, such as sdb"),
        ("sudo mkfs.ext4 -L persistence /dev/DISK",
         "2. Prepare it. CAREFUL: this erases the whole disk", "mkfs.ext4", "e2fsprogs"),
        ("sudo mount /dev/DISK /mnt", "3. Open it"),
        ('echo "/ union" | sudo tee /mnt/persistence.conf', "4. Tell Yeon to save everything"),
        ("sudo umount /mnt", "5. Close it"),
        ("sudo reboot", "6. Restart. The login screen now says: Saving on"),
        ("Start Yeon (safe mode)", "Boot menu choice that starts without the saved changes"),
    ]),
    "python": ("Python", ("python3", "pip", "venv"), [
        ("python3", "Open interactive Python (exit() quits)"),
        ("python3 script.py", "Run a Python file"),
        ("python3 --version", "Show the Python version"),
        ('python3 -c "print(2+2)"', "Run one line of code"),
        ("python3 -m venv venv", "Create a virtual environment (needs python3-venv)"),
        ("source venv/bin/activate", "Use the environment (deactivate leaves it)"),
        ("pip install PACKAGE", "Install a library, in a virtual environment",
         "pip", "python3-pip"),
        ("pip install --break-system-packages PACKAGE",
         "Install without an environment. CAREFUL: can break system programs",
         "pip", "python3-pip"),
        ("pip list", "Show installed libraries", "pip", "python3-pip"),
        ("pip download PACKAGE -d FOLDER", "Save a library for offline use",
         "pip", "python3-pip"),
        ("pip install --no-index --find-links FOLDER PACKAGE",
         "Install a library from saved files", "pip", "python3-pip"),
        ("python3 -m http.server 8000",
         "Share this folder with other devices at http://IP:8000"),
    ]),
}


def find_topic(word):
    word = word.lower()
    for key, (_, aliases, _) in TOPICS.items():
        if word == key or word in aliases:
            return key
    return None


def close_topic(word):
    names = {n: key for key, (_, aliases, _) in TOPICS.items() for n in (key,) + aliases}
    near = difflib.get_close_matches(word.lower(), names, n=1, cutoff=0.6)
    return names[near[0]] if near else None


def rows(system, commands):
    for command, text, *needs in commands:
        if needs and not system.has(needs[0]) and needs[1]:
            text += " [first: yeon install %s]" % needs[1]
        yield command, text


def show(system, key):
    title, _, commands = TOPICS[key]
    ui.heading("%s (%s)" % (title, key))
    ui.table(rows(system, commands), left=32)


def topic_list():
    ui.table([(key, value[0]) for key, value in TOPICS.items()])


def cheat(system, word=None):
    if not word:
        for key in TOPICS:
            show(system, key)
        ui.say()
        ui.say("One topic only: yeon cheat wifi. Topics:")
        for line in textwrap.wrap(", ".join(TOPICS), 76):
            ui.say("  " + line)
        ui.say("Browse page by page: yeon cheat | less")
        return 0
    key = find_topic(word)
    if key:
        show(system, key)
        return 0
    ui.bad("There is no topic called '%s'." % word)
    near = close_topic(word)
    if near:
        ui.say("Did you mean: yeon cheat %s" % near)
    ui.say("Topics:")
    topic_list()
    return 1
