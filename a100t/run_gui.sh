#!/usr/bin/env bash
# Same writable-working-disk launch as python3 GUI.py; forward all options.
set -euo pipefail
cd -- "$(dirname -- "$0")"
exec python3 GUI.py "$@"
