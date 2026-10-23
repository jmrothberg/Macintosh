# FPGA build and acceptance

Targets: **Nexys A7-100T** and the owner's **repaired A100T D3 card on C3 carrier**. Both use `xc7a100tcsg324-1`, but clocks, pins and keyboard adapters differ. Never interchange their bitstreams. BASIC tested the custom hardware foundation. The owner has confirmed Macintosh operation on the custom trackball build, including the corrected two-drive path; Nexys bench acceptance remains pending.

## Current two-drive correction

The original packaged images predate the [two-drive controller corrections](TWO_DRIVE_FIX.md). Do not treat their earlier component/GUI acceptance as physical two-slot acceptance. The owner has confirmed keyboard, trackball, boot and MacPaint on the custom trackball variant; external-drive mounting and recovery exposed additional defects now covered by focused regressions. The keyboard/USB firmware remains unchanged. See the [trackball package](../hardware/keyboard/keybaord_w_trackball/README.md) for its separately named corrected Artix build, reported working on the custom FPGA by the owner on 2026-10-23.

## Implemented circuit

Both board wrappers instantiate the same 128K Macintosh CPU/peripherals, original 64K ROM, two-drive FAT32 image mapper, track cache, SD SPI writes and native Disks menu. The menu is inside the real RTL raster, so Verilator and VGA see the same pixels. SD images are ordinary root-level files; Macintosh Save writes into them directly.

The custom target uses the carrier's 25 MHz oscillator, CH9350L/U3 report UART, I2C joystick, VGA and audio. Nexys uses its 100 MHz oscillator, PIC24 USB-to-PS/2 keyboard interface, on-board SD/VGA/audio and external I2C joystick. Both generate a 32.5 MHz core clock and a 25 MHz VGA pixel clock. The 68000 enable is one cycle in four, so the CPU runs at 8.125 MHz. VGA is 640×480 in an 800×525 frame, 59.52 Hz. [Nexys wiring](NEXYS_A7.md) · [Custom programming](../hardware/programming/README.md).

## Local bitstream package

`build/bitstreams/` contains `Macintosh-Nexys-A7-100T.bit` and `Macintosh-JMR-A100T-D3.bit`, with `SHA256SUMS`, source manifests and routed reports. Hash verification passes for both files. No hardware has been programmed. These are experimental board images pending physical acceptance.

## Reproduce

```bash
python3 -m unittest discover -s tests -q
python3 build.py --fat32 --test-cache --test-fat32 --test-video --test-mouse --test-audio
python3 scripts/test_multidisk_cache.py
python3 scripts/test_media_guard.py
python3 tests/test_native_menu.py
python3 scripts/test_board_inputs.py
python3 scripts/test_iwm.py
python3 scripts/build_keyboard.py
python3 scripts/build_fpga.py --board jmr --implement
python3 scripts/build_fpga.py --board nexys --implement
```

Use `--bitstream` instead of `--implement` after full-system simulation acceptance to also write the board-specific `.bit`. No build command accesses programming devices. Dependencies are Python/Pillow, Verilator/C++/make, GHDL, Icarus Verilog for board fixtures, the MachXO2 toolchain for U3, and Vivado with Artix-7 support.

Each invocation creates a timestamped directory under `build/fpga/runs/` or `build/fpga-nexys/runs/`, preserving earlier outputs. A successful manifest records board, source/ROM hashes, requested stage and bitstream hash where applicable. Source changes during a build invalidate it. Routed timing, DRC, CDC and clock reports accompany the output. Generated bits contain the original ROM and stay local, outside Git.

## Acceptance boundaries

Component tests cover SD/cache/GCR writes, FAT32 fragmentation and invalid media, two-drive mapping and IWM command isolation, rejected SD writes and pre-commit reset recovery, native-menu interaction and host/physical input adapters. These tests do not replace full final-RTL MacPaint draw/save/quit/cold-boot/reopen and game eject/reinsert. Browser acceptance tests use a separate implementation.

Both routed board checks pass for the sources recorded in [two-board implementation evidence](evidence/two-board-implementation.json). Custom-board setup/hold slack is +0.296/+0.037 ns; Nexys is +0.696/+0.044 ns. Routed use of the Artix-7 100T (`xc7a100tcsg324-1`) for that image:

| Resource | Available | JMR A100T | Nexys A7 |
| --- | ---: | ---: | ---: |
| Slice LUTs | 63,400 | 21,046 (33.20%) | 19,288 (30.42%) |
| LUT as logic | 63,400 | 18,990 (29.95%) | 17,294 (27.28%) |
| LUT as distributed RAM | 19,000 | 2,056 (10.82%) | 1,994 (10.49%) |
| Flip-flops | 126,800 | 16,200 (12.78%) | 15,410 (12.15%) |
| Slices | 15,850 | 8,090 (51.04%) | 7,552 (47.65%) |
| Block RAM tiles | 135 | 64.5 (47.78%) | 64.5 (47.78%) |
| DSP slices | 240 | 5 (2.08%) | 5 (2.08%) |
| Bonded I/O pins | 210 | 39 (18.57%) | 30 (14.29%) |
| Global clock buffers | 32 | 3 (9.38%) | 3 (9.38%) |
| MMCM | 6 | 1 (16.67%) | 1 (16.67%) |
| F7 muxes | 31,700 | 1,976 (6.23%) | 1,860 (5.87%) |
| F8 muxes | 15,850 | 628 (3.96%) | 602 (3.80%) |

Flip-flops account for every register. Latches are zero. Block RAM is 64 RAMB36 tiles plus one RAMB18. Full tables: [JMR](evidence/jmr-utilization-route.rpt), [Nexys](evidence/nexys-utilization-route.rpt). There are no DRC errors or unconstrained internal endpoints; eleven DSP pipeline advisories remain. Both board-specific bitstreams have been generated from this source, including save-priority disk exchange, drive isolation and native About artwork. MacPaint final-core cold reopen passes with an exact drawing pixel match; [application evidence](RTL_MACPAINT_ACCEPTANCE.md) records source hashes and screenshots. Actual native-menu game insertion, Finder eject and reinsertion pass on a disposable repaired card; [disk-exchange evidence](RTL_DISK_EXCHANGE_ACCEPTANCE.md) records the exact scope. Those original board-image results do not establish acceptance of the later trackball build; its separate hardware result is recorded above. Do not use these results for changed source. See [completion contract](FPGA_COMPLETION.md) for required acceptance and [open items](ISSUES.md).

## Physical bring-up

Use temporary JTAG and dedicated test media first. Preserve the working BASIC FPGA image and its U3 keyboard firmware. Verify target identity and board-specific bitstream before loading. Check clock/reset, VGA, keyboard releases/modifiers, joystick movement/click/drag, SD catalogue, application loading, save and power-cycle/reopen, then audio.

Physical SD response margins, voltage levels, CH9350 disconnect behavior, monitor compatibility and analog audio require measurements. Single-buffer VGA may tear. Power-loss recovery is not implemented. Persistent flash programming is a separate action after physical acceptance.
