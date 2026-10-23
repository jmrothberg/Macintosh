# FPGA build and acceptance

Target: the owner's repaired **A100T D3, XC7A100T-1CSG324C, on C3**. BASIC established JTAG, flash, VGA and USB keyboard operation on this hardware. Macintosh physical operation has not been tested. D4 copper is not bench-qualified by those D3 results.

The later request to finish code and prepare a `.bit` advanced this project into experimental implementation checks. The earlier requested multi-week simulation soak has **not** been completed. A generated file is not a release or permission to replace working boot firmware.

## Implemented

- Board top and CSG324 pins derived from the tested BASIC setup.
- 25 MHz input, MMCM/BUFG 32.5 MHz core and 25 MHz pixel clocks; synchronized reset release and synchronous memory-facing reset.
- 128 KiB RAM, 64 KiB ROM, track cache and raster storage inferred into Xilinx block RAM; CPU microcode initialization included.
- CH9350 report UART receiver, 64-report queue, held-state comparison and acknowledged Mac key-event bridge.
- Existing NULLLAB I2C joystick reader adapted to Mac motion/button events, with stale-read recovery.
- FAT32 `BOOT.DSK` → SPI SD → track cache → original floppy/GCR interface.
- 640×480 VGA scanout, monochrome image, pulse-density audio output and status LEDs.
- Mixed-language Vivado build, source/ROM hashes, synthesis/route/timing/DRC/CDC reports, and optional local bitstream generation.

![Board integration](diagrams/board-integration.svg)

## Reproduce

```bash
python3 scripts/test_board_inputs.py
python3 build.py --test-cache --test-fat32 --test-video --test-mouse --test-audio
python3 scripts/test_boot_equivalence.py
python3 scripts/build_keyboard.py
python3 scripts/build_fpga.py --bitstream
```

Dependencies: simulator tools listed in the main README; Icarus Verilog for input fixtures; Yosys/nextpnr-machxo2/ecppack for U3; Vivado with Artix-7 support for the main FPGA. The local machine uses OSS CAD Suite and Vivado 2026.1. Tool overrides and fallbacks are in the scripts. No build command accesses USB programming devices.

`build/fpga/manifest.json` identifies source and ROM hashes and whether implementation/bitstream completed. The build fails if source changes during the run. Reports are local; the checked-in [build record](evidence/board-build.json) summarizes the final run. The measured run uses 13,896 LUTs (21.92%), 12,418 flip-flops (9.79%) and 57.5 RAMB36 equivalents (42.59%). Worst setup slack is +0.243 ns and hold slack +0.031 ns. There are no DRC errors or unconstrained internal endpoints. Eleven DSP pipelining suggestions remain; the arithmetic meets the selected clocks. CDC reports show no unsafe/unknown crossings among analyzed clocks; asynchronous input ports are reviewed separately through their synchronizers. These figures are implementation evidence, not bench measurements.

Source files are staged with a reset default-nettype directive to isolate an upstream compilation-unit directive; the pinned source is not edited.

## Evidence boundaries

Keyboard tests exercise UART framing, report timeout, rollover, modifier aggregation, queue backpressure/overflow recovery and Mac inquiry replies. Joystick tests use an open-drain I2C fixture, directions, neutral, click/drag/release, NACK and stalled clock. Programmer tests mock USB; they prove rejection logic, not electrical operation.

The memory refactor matched the previous core's startup status trace through 105 million cycles. Component tests check SD/cache/GCR writes, neighboring bytes and readback. These are useful but **do not replace a complete final-RTL MacPaint save/cold-boot/reopen test**. Browser save/reopen success belongs to the separate Mini vMac implementation. A fresh RTL session also saved `rtl`, and the resulting disk reopened with the expected drawing in the independent browser emulator; see [the exact scope](ISSUES.md#fresh-save-and-independent-reopen--october-22-late-evening). This is not yet final-RTL cold-boot/reopen.

Timing exceptions cover asynchronous external inputs only to the first synchronizer stage, external reset assertion, and asynchronous/static indicator/audio outputs. VGA and SD/I2C outputs have explicit route budgets. Physical card response margins, voltage levels, analogue audio and monitor behavior still need measurement. Single-framebuffer VGA may tear. Review all DRC warnings, not only fatal errors.

## Before hardware release

1. Resolve the recorded RTL MacPaint write fault and demonstrate saved drawing survival after cold boot; also exercise MacWrite typing/save.
2. Capture actual CH9350 packets, including unplug/replug and Caps Lock. Held keys do not time out simply because no report arrives.
3. Use dedicated media for temporary JTAG bring-up. Check clocks/reset and VGA, then keyboard and joystick, then SD reads/writes and sound. Record the actual monitor/card/keyboard/joystick models.
4. Check button-A click/hold behavior on the existing NULLLAB module and adjust its state-code interpretation only from observed traffic.
5. Exercise repeated reset, disk faults, long sessions and power interruptions. Do not describe power-loss recovery as implemented.
6. Consider persistent flash only after the above acceptance. Preserve the tested BASIC recovery image and U3 firmware.

[Programming guide](../hardware/programming/README.md) · [keyboard](KEYBOARD_AND_BOARDS.md) · [joystick](JOYSTICK.md) · [microSD](MICROSD.md)
