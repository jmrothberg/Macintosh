#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${OSS_CAD_BIN:=/home/jonathan/opt/oss-cad-suite/bin}"
"$OSS_CAD_BIN/yosys" -Q -T -p 'read_verilog keyboard_bridge.sv; synth_lattice -family xo2 -top keyboard_bridge -json keyboard.json' > synthesis.log
"$OSS_CAD_BIN/nextpnr-machxo2" --device LCMXO2-1200HC-4SG32C --json keyboard.json --lpf keyboard_bridge.lpf --textcfg keyboard.config --freq 25 --report timing.json > place-route.log 2>&1
"$OSS_CAD_BIN/ecppack" keyboard.config keyboard.bit > pack.log 2>&1
"$OSS_CAD_BIN/ecpunpack" keyboard.bit keyboard-unpacked.config > unpack.log 2>&1
"$OSS_CAD_BIN/ecppack" keyboard-unpacked.config keyboard-repacked.bit
cmp keyboard.bit keyboard-repacked.bit
"$OSS_CAD_BIN/iverilog" -g2012 -o keyboard-test tb_keyboard_bridge.sv keyboard_bridge.sv
"$OSS_CAD_BIN/vvp" keyboard-test | tee simulation.log
sha256sum keyboard.bit > SHA256SUMS
