#!/usr/bin/env bash
# Build/test only. Does not access a programmer or change a board.
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${OSS_CAD_BIN:=/home/jonathan/opt/oss-cad-suite/bin}"
mkdir -p build
"$OSS_CAD_BIN/iverilog" -g2012 -s tb_mac_keyboard_trackball -o build/test_mac mac_keyboard_trackball.sv tb_mac_keyboard_trackball.sv
"$OSS_CAD_BIN/vvp" build/test_mac | tee build/mac-simulation.log
"$OSS_CAD_BIN/iverilog" -g2012 -s tb_keyboard_reports -o build/test_u3 keyboard_reports.sv tb_keyboard_reports.sv
"$OSS_CAD_BIN/vvp" build/test_u3 | tee build/u3-simulation.log
"$OSS_CAD_BIN/yosys" -Q -T -p 'read_verilog -sv keyboard_reports.sv; synth_lattice -family xo2 -top keyboard_reports -json build/keyboard_reports.json' > build/u3-synthesis.log
"$OSS_CAD_BIN/nextpnr-machxo2" --device LCMXO2-1200HC-4SG32I --json build/keyboard_reports.json --lpf keyboard_reports.lpf --textcfg build/keyboard_reports.config --freq 25 > build/u3-place-route.log 2>&1
"$OSS_CAD_BIN/ecppack" --compress build/keyboard_reports.config build/keyboard_reports.bit > build/u3-pack.log 2>&1
sha256sum build/keyboard_reports.bit | tee build/SHA256SUMS
