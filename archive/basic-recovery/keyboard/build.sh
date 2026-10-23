#!/usr/bin/env bash
# Build the U3 image in this folder. Do not use programming/build_usb.sh for the board.
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${OSS_CAD_BIN:=/home/jonathan/opt/oss-cad-suite/bin}"
"$OSS_CAD_BIN/iverilog" -g2012 -o keyboard-test keyboard_bridge.sv tb_keyboard_bridge.sv
"$OSS_CAD_BIN/vvp" keyboard-test | tee keyboard-simulation.log
"$OSS_CAD_BIN/yosys" -Q -T -p 'read_verilog -sv keyboard_bridge.sv; synth_lattice -family xo2 -top keyboard_bridge -json keyboard_bridge.json' > keyboard-synthesis.log
"$OSS_CAD_BIN/nextpnr-machxo2" --device LCMXO2-1200HC-4SG32I --json keyboard_bridge.json --lpf keyboard_bridge.lpf --textcfg keyboard_bridge.config --freq 25 > keyboard-place-route.log 2>&1
# --compress emits the MachXO2 opcode openFPGALoader will write.
"$OSS_CAD_BIN/ecppack" --compress keyboard_bridge.config keyboard_bridge.bit > keyboard-pack.log 2>&1
sha256sum keyboard_bridge.bit | tee SHA256SUMS
