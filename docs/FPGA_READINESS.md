# FPGA readiness: not ready for a Macintosh `.bit` yet

Assessment date: October 22, 2026. Target: XC7A100T-1CSG324C Artix-7 plug card on the JMR C3 carrier. The owner confirms the working BASIC setup; the source bring-up record identifies the repaired D3 on C3. Its JTAG, flash, VGA and USB keyboard operation are proven with BASIC. See [the setup guide](../hardware/programming/README.md). Macintosh hardware operation remains untested.

## What the simulation proves

The standalone 128K integration executes the original ROM, boots Finder, launches MacPaint, initializes writable work files and draws through GUI mouse input. The SD cache/GCR/writeback tests exercise meaningful parts of the eventual storage circuit. The model uses 128 KiB RAM, 64 KiB ROM, an 8 KiB track cache and a 512-byte sector staging buffer, plus CPU/peripheral memories.

This is substantial functional evidence, but it is not an Artix utilization or timing report. The approximate conventional BRAM capacity is 540 KiB; memory shapes, ports, CPU microcode, video adaptation and tool inference still matter. No measured LUT/FF/BRAM utilization, place-and-route result or timing margin is available.

## Engineering work before a usable bitstream

- **Board top and clocks:** wrap the core for the actual carrier's 25 MHz input; generate the chosen core/video clocks, synchronize resets, handle PLL lock and cross-clock signals. The simulator supplies clocks directly and currently follows an upstream display/core ratio rather than an exact original Mac frequency.
- **Xilinx memory implementation:** confirm RAM/ROM, byte enables, read latency, read-during-write behavior, track buffers and microcode infer usable resources. Supply reproducible ROM/microcode initialization paths. No MiSTer/Intel platform primitive may be accidentally relied upon.
- **Constraints:** create and review the Macintosh XDC for the actual CSG324 card revision, clock, SD, VGA, keyboard, mouse and audio pins. Set correct I/O standards, timing constraints and intentional exceptions. Existing BASIC constraints are references, not a checked Macintosh pinout.
- **Video/audio:** `rtl/board/mac_vga.sv` now captures the core raster and generates standard 640x480 VGA, with a full-raster synthetic input test. It uses one 512x342 monochrome buffer (21.375 KiB); tearing is possible. It is not yet connected to a board clock/top or tested on a monitor. Connect the monochrome raster to the carrier's VGA output with supported monitor timing; map/validate audio output and any required buffering. `rtl/board/mac_audio.sv` converts signed audio to a one-bit pulse-density output; polarity/density/reset tests pass. GUI pixel capture is not a physical VGA test; analogue filtering and sound playback are not yet accepted.
- **Keyboard:** the BASIC programmer/reference and new U3 full-report forwarding source are prepared; see [keyboard/board guide](KEYBOARD_AND_BOARDS.md). Still implement the carrier UART-to-Mac key bridge with press/release/modifier semantics and validate the required carrier firmware. A text-character stream alone does not provide all required key states.
- **Mouse:** `rtl/board/ps2_mouse_host.sv` now implements reset/ACK/reporting, framing/parity, timeout recovery and packet routing, with simulated device tests. Integrate it into the board top and validate it with the Mac core and real mouse. Qualify the joystick-port adapter, power and voltage translation. Current GUI input starts after PS/2 decoding and does not prove that interface.
- **SD/storage:** connect physical SPI and validate startup clocks, card types, read/write latency and timeout behavior. The new FAT32 BOOT.DSK mapper supports ordinary file copying and has pin-level SPI simulation tests. Select FAT32_CARD=1 for that path; the default raw backend remains a regression reference. Full hardware operation is still untested. Validate eject/remount, write protection and interrupted I/O.
- **Build/release:** add a reproducible Vivado project/Tcl build for the exact device, mixed-language sources and initialization assets. Resolve warnings that affect correctness, run synthesis/implementation, inspect resource usage and verify timing/DRC. None of these target-board steps has been done.

## Simulation acceptance still required

Continued MacPaint interaction produced a disk-write error after the initial successful drawing test. Resolve and regression-test this failure; see [known issues](ISSUES.md).

- Save a MacPaint drawing, close/eject cleanly, cold boot and reopen the identical drawing.
- Launch MacWrite and verify text entry, editing, saving and reopening.
- Test keyboard modifiers/releases, double-clicking/dragging, reset/eject/reinsert, storage faults and image integrity.
- Validate the physical-input adapter RTL and video/audio boundaries in simulation.
- Exercise the system over the requested **multi-week period**, with dated scenarios and failure/fix records. The current single-day evidence does not satisfy this requirement.

The owner previously requested weeks of simulation before synthesis or `.bit` generation. This readiness/documentation update does not change that development phase and does not run Vivado or program the board.

## Eventual build and bring-up sequence

1. Complete the missing board modules and simulation acceptance above.
2. Establish a versioned source/asset manifest and reviewed constraints for the exact board revision.
3. Run Vivado synthesis and inspect actual utilization and memory inference.
4. Run place-and-route, timing analysis and implementation DRC; resolve failures before creating a release bitstream. Exact original Mac timing is not required, but the chosen FPGA clocks must meet electrical timing.
5. Generate a local `.bit` with explicit ROM provenance. If it embeds ROM bytes, keep it out of the public/source repository.
6. Perform a supervised temporary JTAG bring-up, checking clocks/reset, VGA, physical input and SD reads before writes. Use dedicated test media and measure hardware behavior.
7. Record hardware results before considering persistent flash programming or a hardware release.

There is currently no valid Macintosh `make bitstream` command, `.bit` release or programming recipe in this repository. Upstream Cyclone V `.rbf` files cannot configure this Artix-7. Existing JMR BASIC bitstreams run BASIC, not Macintosh.

Board-reference bring-up notes describe existing hardware and must not be mistaken for Macintosh test evidence. See [the architecture](../system_architecture.md), [simulation status](simulator.md), [mouse wiring](mouse-wiring.md) and [microSD workflow](MICROSD.md).
