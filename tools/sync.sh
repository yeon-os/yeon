#!/bin/sh
# Copy the sources to the YeonBuild Debian (WSL), put "yeon" on its PATH and run
# the unit tests. Run in Git Bash. C: is not mounted in YeonBuild on purpose.
set -e
cd "$(dirname "$0")/.."
tar c src tests iso | wsl.exe -d YeonBuild -- bash -c '
  set -e
  rm -rf ~/yeon-src && mkdir ~/yeon-src && cd ~/yeon-src && tar x
  chmod +x src/bin/* tests/run.sh
  sudo ln -sf ~/yeon-src/src/bin/* /usr/local/bin/
  tests/run.sh'
