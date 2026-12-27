#!/bin/sh
# Create the VirtualBox machine "Yeon Test". It starts out/yeon.iso, and has an
# empty 4 GB virtual disk for trying persistence. Run in Git Bash. What already
# exists is kept. One processor on purpose: with two, starting sometimes stalls.
set -e
cd "$(dirname "$0")/.."
VBM="/c/Program Files/Oracle/VirtualBox/VBoxManage.exe"
VM="Yeon Test"
if ! "$VBM" showvminfo "$VM" >/dev/null 2>&1; then
    "$VBM" createvm --name "$VM" --ostype Debian_64 --register
    "$VBM" modifyvm "$VM" --memory 2048 --cpus 1 --vram 16 \
        --graphicscontroller vmsvga --nic1 nat --rtcuseutc on \
        --audio-driver default --audio-enabled on --audio-out on \
        --audio-in off --audio-controller hda --boot1 dvd --boot2 none \
        --boot3 none --boot4 none --clipboard-mode disabled
    "$VBM" storagectl "$VM" --name SATA --add sata --portcount 2
fi
[ ! -f out/yeon.iso ] || "$VBM" storageattach "$VM" --storagectl SATA --port 0 \
    --device 0 --type dvddrive --medium "$(cygpath -w "$PWD/out/yeon.iso")"
mkdir -p out
DISK="$(cygpath -w "$PWD/out/persistence.vdi")"
if [ ! -f out/persistence.vdi ]; then
    "$VBM" createmedium disk --filename "$DISK" --size 4096 --variant Standard
fi
"$VBM" storageattach "$VM" --storagectl SATA --port 1 --device 0 --type hdd --medium "$DISK"
