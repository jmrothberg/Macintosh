# Implementation guide

The Macintosh has two execution engines: Mini vMac compiled to WebAssembly for fast browser use, and fx68k with Macintosh peripheral RTL for simulation and FPGA. Both execute original 68000 instructions from ROM and disk. The software emulator is a reference and experimentation tool; the FPGA uses the RTL circuit.

## RTL data path

`rtl/mac128_top.sv` connects 128 KiB synchronous RAM, 64 KiB ROM, fx68k, VIA/SCC/RTC, keyboard, mouse, video and IWM/floppy logic. GHDL translates the original VIA VHDL for Verilator; Vivado reads VHDL directly. RAM byte writes and registered ROM/RAM outputs infer block RAM.

The FAT32 mapper enumerates root `.DSK` files, reads their MFS volume labels and maintains two validated image-sector maps. The shared track cache tags its contents with drive and track. Original GCR read/write logic translates the guest's floppy operations; writes stage one sector and commit through SD CMD24. The FPGA keeps a small cache instead of an entire floppy in BRAM.

`rtl/board/mac_disk_menu.sv` reads catalogue labels, observes genuine menu-bar pixels, filters only menu clicks and renders the Chicago-font menu before video capture. Mouse motion still reaches the guest; the menu uses the observed guest cursor position. Selection respects mounted images, eject and storage busy state.

## Host and physical adapters

`GUI.py` starts the local RTL HTTP frontend. `scripts/serve_rtl.py` serializes commands to `sim/main.cpp`, serves genuine raster frames, queues input and preserves a writable card file. The HTML shell shares styling and interaction code with the software emulator. Python and C++ are simulation infrastructure, not synthesized hardware.

The custom board top uses a 25 MHz oscillator, CH9350L/U3 report UART and I2C joystick. The Nexys top uses its 100 MHz oscillator, PIC24 USB-to-PS/2 keyboard bridge and an external I2C joystick. Both generate 32.5 MHz core and 25 MHz VGA clocks, instantiate the same Macintosh/storage/menu circuit, and use distinct pin constraints.

## Build and provenance

`build.py` produces Verilator executables and component tests. `scripts/build_fpga.py --board jmr|nexys` stages the pinned sources, ROM and microcode; implementation checks timing/DRC and records source hashes. `--bitstream` also writes the board-specific file only after those checks. Builds never program hardware.

Pinned upstream sources remain under `source/`; local adaptations are under `rtl/`. [Code origins](CODE_ORIGINS.md) and [third-party notices](../THIRD_PARTY.md) distinguish reused work from project code. [System architecture](../system_architecture.md) explains the complete machine; [FPGA readiness](FPGA_READINESS.md) states acceptance limits.
