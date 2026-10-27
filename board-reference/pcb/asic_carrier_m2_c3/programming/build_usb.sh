#!/usr/bin/env bash
# Older large U3 build. The image on the board is usb_keyboard/keyboard_bridge.bit.
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${OSS_CAD_BIN:=/home/jonathan/opt/oss-cad-suite/bin}"
"$OSS_CAD_BIN/iverilog" -g2012 -o usb-test keyboard_usb.sv tb_keyboard_usb.sv
"$OSS_CAD_BIN/vvp" usb-test | tee usb-simulation.log
"$OSS_CAD_BIN/yosys" -Q -T -p 'read_verilog -sv keyboard_usb.sv; synth_lattice -family xo2 -top keyboard_bridge -cmp2softlogic -json keyboard_usb.json' > usb-synthesis.log
"$OSS_CAD_BIN/nextpnr-machxo2" --device LCMXO2-1200HC-4SG32I --json keyboard_usb.json --lpf keyboard_usb.lpf --textcfg keyboard_usb.config --freq 25 --report usb-timing.json > usb-place-route.log 2>&1
# openFPGALoader 0.13.1 rejects uncompressed MachXO2 opcode 0x82, then still erases flash.
# --compress emits opcode 0xB8, which that loader will write.
"$OSS_CAD_BIN/ecppack" --compress keyboard_usb.config keyboard_usb.bit > usb-pack.log 2>&1
"$OSS_CAD_BIN/ecpunpack" keyboard_usb.bit keyboard_usb-unpacked.config > usb-unpack.log 2>&1
"$OSS_CAD_BIN/ecppack" --compress keyboard_usb-unpacked.config keyboard_usb-repacked.bit
cmp keyboard_usb.bit keyboard_usb-repacked.bit
sha256sum keyboard_usb.bit > SHA256SUMS_USB
