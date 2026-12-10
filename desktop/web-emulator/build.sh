#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Tested with Emscripten 3.1.74. Activate your emsdk first.
command -v emcc >/dev/null || { echo 'Activate Emscripten 3.1.74 (source /path/to/emsdk/emsdk_env.sh) first.' >&2; exit 1; }
model=${1:-128}
case "$model" in 128) config=cfg;; 512) config=cfg512;; *) echo "Use 128 or 512" >&2; exit 1;; esac
files=(OSGLUSD2 GLOBGLUE M68KITAB MINEM68K VIAEMDEV IWMEMDEV SCCEMDEV RTCEMDEV ROMEMDEV SCSIEMDV SONYEMDV SCRNEMDV MOUSEMDV KBRDEMDV SNDEMDEV PROGMAIN)
sources=(); for name in "${files[@]}"; do sources+=("vendor/src/$name.c"); done
emcc -O3 -DEMSCRIPTEN -I"vendor/$config" -Ivendor/src -sUSE_SDL=2 -sASYNCIFY -sALLOW_MEMORY_GROWTH=1 -sFORCE_FILESYSTEM=1 -sEXPORTED_RUNTIME_METHODS=FS,callMain,ccall -sINVOKE_RUN=0 "${sources[@]}" -o "vendor/mac$model.js"
