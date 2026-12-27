<p align="center">
  <img src="kuvat/yeon-bacon-logo.png" width="200" alt="Bacon, the otter with a crown">
</p>

# Yeon OS

Linux, but easy. Something broken? Type `yeon fix`. It finds the
problem and tells you what to do.

A small Debian-based Linux that lives in the terminal and helps you fix it.
It starts from an ISO file, needs no installation and has no desktop.

![Yeon starting in VirtualBox](kuvat/kaynnistys-yeon.gif)

- Based on Debian 13 (trixie), with the official Debian package sources
- `yeon`: a menu for everything
- `yeon install NAME`: tells how much space a program takes, then installs it
- `yeon fix`: finds and repairs problems with the network, sound, disk and
  services, keeps a log and can undo many of the repairs
- `yeon ok`: a quick check of the computer
- `yeon cheat`: a cheat sheet of useful commands
- `yeon keyboard us`: changes the keyboard layout, `yeon keyboard` shows a list
- `yeon voice off`: stops Yeon from talking at login, `yeon voice on` brings it back
- `yeon bacon`: shows Bacon, the otter with a crown
- `yeon version`: shows the version and its name
- Optional persistence: keeps your programs and files after a restart

Yeon has been tested in VirtualBox, not yet on a real computer. Wi-Fi firmware
for Intel, Realtek, Atheros, Broadcom and MediaTek adapters is included, but has
not been tried with a real adapter. The firmware is not free software.

Releases are named after road signs in Finland.

## Download

**[Yeon OS 0.1 (Saari)](https://github.com/yeon-os/yeon/releases/tag/v0.1)** is an
early version for 64-bit PCs (Intel or AMD). Download `yeon-0.1-amd64.iso` and
`SHA256SUMS` from that page.

### Check the download in Windows

Open PowerShell in the folder with both files and run:

    (Get-FileHash yeon-0.1-amd64.iso).Hash.ToLower()
    Get-Content SHA256SUMS

The first line must be the same as the code before `yeon-0.1-amd64.iso` in the list.
If it is not, delete the ISO and download it again.

### Try it in VirtualBox

1. Create a new virtual machine: type Linux, version Debian (64-bit). Do not use
   the unattended installation.
2. Give it 2048 MB of memory and **one processor**. With more, Yeon sometimes stops
   while starting (see [Known issues](#known-issues)).
3. It needs no hard disk. Put `yeon-0.1-amd64.iso` in its optical drive and start it.

### Put it on a USB stick

This has not been tried on a real computer yet.

> **Warning:** this erases everything on the USB stick. Copy your files somewhere
> else first, unplug other USB drives, and check twice that you chose the right one.

1. Open [Rufus](https://rufus.ie), choose the USB stick and `yeon-0.1-amd64.iso`,
   and press Start. If Rufus asks, choose **DD Image mode**.
2. Restart the computer, open its boot menu (often F12, F11, F9 or Esc) and choose
   the USB stick.

Yeon runs from the stick and installs nothing on the computer.

### First start

Yeon logs in by itself, so you need no user name or password.

The keyboard layout is Finnish. Type `yeon keyboard us` to change it to US English,
or `yeon keyboard` to choose from a list.

Without persistence, your files and installed programs are gone after a restart. See
[persistence](PERSISTENCE.md) (in Finnish).

## Building

The ISO is built with live-build in a Debian 13 WSL distribution called
`YeonBuild`, from Git Bash on Windows:

    sh tools/sync.sh        # copy the code to Debian and run the tests
    sh tools/build-iso.sh   # build out/yeon-VERSION-amd64.iso
    sh tools/make-vm.sh     # create a VirtualBox test machine

More documentation, in Finnish: [persistence](PERSISTENCE.md).

## Known issues

- In VirtualBox, Yeon can sometimes stop at a black screen while starting. If that
  happens, turn the virtual machine off and give it one processor in its settings.
  With one processor, 140 out of 140 test boots worked. This avoids the problem,
  but we don't think it fixes the cause.

## The story

### It started with a lie

It was the day after Christmas 2026. I was at my grandma's house
with nothing to do.

"Guess what," I told an AI. "I made my own kernel."

Then I corrected myself: "I mean, my own OS."

It got very excited, so I had to confess. I hadn't made anything.
It was only a plan, and a word I had made up: Yeon.

### Then it got real

I wanted something like Debian, but easier. Debian was the Linux I
knew best, so that became the base. Claude Code did the building on
my laptop, and my phone's hotspot was the internet connection.

I went to eat. The laptop kept working.

### Command not found

The first boot took about 40 seconds. Then I saw this:

    yeon@yeon:~$

I typed the only command that made sense:

    yeon@yeon:~$ yeon
    command not found

My operating system didn't know its own name.

### Learning to fix itself

A few hours later, it did. It also had its own boot menu, and
`yeon fix` could repair the network and the sound, then undo the
change if you didn't like it.

It wasn't perfect. In one round of tests, 3 out of 8 boots left us
staring at a black screen. We spent hours hunting the bug and blamed
our own test tool for taking too many screenshots. Then we took fewer
of them, and Yeon still froze in 1 of 18 boots. On a second computer
it froze twice in 90 boots. It looks like VirtualBox's clock stops,
but we haven't proven it yet.

### Why the radio?

There is an old Christmas song called "Rusty Chevrolet" by
Da Yoopers. It's about a car where everything is broken except
the radio.

Then I played a driving game and kept crashing the same car. Trees,
tornadoes, even underwater. Everything broke, and I kept saying the
same thing:

The radio its okay.

That is the spirit of Yeon. Things will break. Something still works,
and the rest can be fixed.

### What's next

An easier way to join Wi-Fi and a desktop version. Maybe even my own
kernel some day. For real this time.

It started as a joke and ended as an ISO file.

I use Yeon btw.

## License

Copyright (C) 2026 The Yeon authors

Yeon's own code is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later
version (GPL-3.0-or-later). It comes with no warranty. See [LICENSE](LICENSE).

The Debian packages in the ISO are not covered by this. Each has its own
license, found in `/usr/share/doc/PACKAGE/copyright` in the running system.

The source code of those packages is in `yeon-0.1-amd64-sources.tar`, on the same
page as the ISO.

The Wi-Fi firmware (`firmware-iwlwifi`, `firmware-realtek`, `firmware-atheros`,
`firmware-brcm80211` and `firmware-mediatek`) is not free software. Its makers
allow sharing it unchanged and together with its licenses, and some of them only
allow using it with their own chips.
