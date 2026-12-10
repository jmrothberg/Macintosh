#!/usr/bin/env bash
# Starts the local server that supplies the installed default ROM and disks.
set -euo pipefail
cd -- "$(dirname -- "$0")"
exec python3 web-emulator/serve.py --open "$@"
