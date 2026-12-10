#!/usr/bin/env bash
# Build/test only. Does not access a programmer or change a board.
set -euo pipefail
cd -- "$(dirname -- "$0")"
: "${OSS_CAD_BIN:=/home/jonathan/opt/oss-cad-suite/bin}"
mkdir -p build
# Icarus requires this upstream declaration before its wire expression.
python3 - <<'STAGE'
from pathlib import Path
s=Path('../../../source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/rtl/ps2_mouse.v').read_text()
s=s.replace('wire strobe = (old_stb != ps2_mouse[24]);\nreg  old_stb = 0;', 'reg  old_stb = 0;\nwire strobe = (old_stb != ps2_mouse[24]);')
Path('build/ps2_mouse.v').write_text(s)
STAGE
"$OSS_CAD_BIN/iverilog" -g2012 -s tb_mac_keyboard_trackball -o build/test_mac keyboard_reports.sv mac_keyboard_trackball.sv tb_mac_keyboard_trackball.sv build/ps2_mouse.v
"$OSS_CAD_BIN/vvp" build/test_mac | tee build/mac-simulation.log
"$OSS_CAD_BIN/iverilog" -g2012 -s tb_keyboard_reports -o build/test_u3 keyboard_reports.sv tb_keyboard_reports.sv
"$OSS_CAD_BIN/vvp" build/test_u3 | tee build/u3-simulation.log
"$OSS_CAD_BIN/yosys" -Q -T -p 'read_verilog -sv keyboard_reports.sv; synth_lattice -family xo2 -top keyboard_reports -json build/keyboard_reports.json' > build/u3-synthesis.log
"$OSS_CAD_BIN/nextpnr-machxo2" --device LCMXO2-1200HC-4SG32I --json build/keyboard_reports.json --lpf keyboard_reports.lpf --textcfg build/keyboard_reports.config --freq 25 > build/u3-place-route.log 2>&1
"$OSS_CAD_BIN/ecppack" --compress build/keyboard_reports.config build/keybaord_w_trackball.bit > build/u3-pack.log 2>&1
sha256sum build/keybaord_w_trackball.bit | tee build/SHA256SUMS

verilator --cc --exe --build -j 4 --top-module mac_keyboard_trackball --Mdir "$PWD/build/keyboard-regression" -Wno-fatal -GCLK_HZ=4000000 "$PWD/mac_keyboard_trackball.sv" "$PWD/test_keyboard.cpp" > build/keyboard-regression-build.log 2>&1
build/keyboard-regression/Vmac_keyboard_trackball | tee build/keyboard-regression.log
python3 build_manifest.py
