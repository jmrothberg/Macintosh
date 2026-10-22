#!/usr/bin/env bash
# User-local Ubuntu toolchain; no sudo/system package changes.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .tools/packages .tools/ghdl
cd .tools/packages
apt-get download ghdl-mcode ghdl-common libgnat-15
for pkg in ./*.deb; do dpkg-deb -x "$pkg" ../ghdl; done
