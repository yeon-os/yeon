#!/bin/sh
# Build the ISO in the YeonBuild Debian (WSL) and copy it to
# out/yeon-VERSION-amd64.iso. Run in Git Bash. Stops if C: could drop below 40 GB
# of free space, and never replaces an ISO that is already there.
set -e
cd "$(dirname "$0")/.."

VERSION=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' src/yeonlib/__init__.py)
[ -n "$VERSION" ]
ISO=out/yeon-$VERSION-amd64.iso
[ ! -e "$ISO" ] || { echo "$ISO exists already. Move or rename it first." >&2; exit 1; }

NEED_GB=55      # 40 GB must stay free, the build may take up to about 15 GB
free=$(df -BG --output=avail . | tail -1 | tr -dc 0-9)
if [ "$free" -lt "$NEED_GB" ]; then
    echo "Only $free GB free on C:, the build needs $NEED_GB GB. Stopped." >&2
    exit 1
fi

tar c iso src | wsl.exe -d YeonBuild -u root -- bash -c '
  set -e
  mkdir -p /srv/yeon && cd /srv/yeon
  rm -rf new && mkdir new && tar x -C new
  mkdir -p build && cd build
  [ ! -d .build ] || lb clean > clean.log 2>&1      # keeps the package cache
  rm -rf auto config && cp -r ../new/iso/auto ../new/iso/config . && chmod +x auto/*
  mkdir -p config/includes.chroot/usr/lib/yeon config/includes.chroot/usr/bin
  cp -r ../new/src/yeonlib config/includes.chroot/usr/lib/yeon/
  find config/includes.chroot/usr/lib/yeon -name __pycache__ -prune -exec rm -r {} +
  cp ../new/src/bin/yeon ../new/src/bin/ty config/includes.chroot/usr/bin/
  lb config > config.log 2>&1
  if ! lb build > build.log 2>&1; then
    echo "BUILD FAILED" >&2; tail -40 build.log >&2; exit 1
  fi
  ls -l yeon-amd64.hybrid.iso >&2'
mkdir -p out
# Inside quotes, because Git Bash would turn a bare /srv into a Windows path.
wsl.exe -d YeonBuild -u root -- bash -c 'cat /srv/yeon/build/yeon-amd64.hybrid.iso' > "$ISO.part"
here=$(sha256sum "$ISO.part" | cut -c1-64)
there=$(wsl.exe -d YeonBuild -u root -- bash -c 'sha256sum /srv/yeon/build/yeon-amd64.hybrid.iso' | cut -c1-64)
[ "$here" = "$there" ] || { echo "The copy is damaged." >&2; exit 1; }
mv "$ISO.part" "$ISO"
echo "Done: $ISO, $(du -m "$ISO" | cut -f1) MB, sha256 $here"
