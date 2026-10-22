# Macintosh

An original **1984 Macintosh 128K implemented in an Artix-7 FPGA**, using the JMR C3 motherboard for VGA, SD storage, keyboard input and audio.

**Status: source and software collected; architecture documented; Artix-7 port not yet implemented or tested.** This repository does not contain a working Macintosh bitstream for the card.

## Simulation comes first

**Reuse the JMR BASIC GUI and simulator, and exercise the Macintosh for weeks before synthesis or a `.bit` build.** The current phase is simulation only: no FPGA synthesis, implementation, JTAG or flash programming. The [simulation-first plan](docs/simulation-first.md) identifies the reusable code and acceptance gates.

Selected original GUI, backend, RTL-server and hardware-model files are preserved in `reference/jmr-simulation/` with hashes. They are reference inputs for adaptation, not a runnable Mac simulator. We must boot the actual ROM in RTL, use MacPaint/MacWrite, validate keyboard/mouse and save/reload disks through the intended hardware interfaces. Record a multi-week period of real simulation use before advancing to hardware builds.

## Does it run the original code?

Yes, that is the design goal. The FPGA implements a Motorola 68000-compatible processor, memory and Macintosh peripheral logic as digital circuits. The CPU fetches and executes the original 68000 instructions in the ROM, System software, MacPaint, MacWrite and compatible games. Applications do not need to be rewritten or recompiled.

We simulate the HDL on a PC to test it, then Vivado synthesizes and places those circuits in the FPGA. At runtime there is no PC software emulator executing the Macintosh instructions. Compatibility still depends on implementing the rest of the machine correctly; a CPU core alone does not guarantee every program will run.

![Macintosh system architecture](docs/diagrams/system.svg)

Read [System Architecture](system_architecture.md) for the boot process, memory budget, FPGA configuration and implementation milestones. Read [Mouse Wiring](docs/mouse-wiring.md) **before connecting a mouse**.

## Hardware target

- FPGA: **XC7A100T-1CSG324C**, JMR A100T M.2 plug card, on C3 carrier.
- Original machine: 68000 at approximately 7.8336 MHz, **128 KiB RAM**, **64 KiB ROM**, 512 × 342 monochrome display and single-sided 400 KB floppy images.
- Carrier: 25 MHz clock, 12-bit VGA RGB and sync outputs, SD over SPI, keyboard UART, audio and J8 joystick connector.
- Mouse proposal: a native **PS/2 mouse**, a bidirectional 3.3 V/5 V level-shifter module and regulated 5 V mouse power. J8 clock/data lines are repurposed as PS/2 in the future Macintosh bitstream.
- Card power and programming must follow the exact board revision. See the copied [A100T bring-up notes](board-reference/docs/A100T_M2_BRINGUP.md). No FPGA programming or carrier firmware changes have been made by this project.

## Files on this computer

The project lives at `/home/jonathan/Macintosh`; it was moved out of `flight-planning`. The earlier 512K research is preserved locally in `previous-512k-research/`.

- `source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/`: pinned upstream FPGA source, including the fx68k CPU and its microcode memory files. Source provenance and license notes are in [THIRD_PARTY.md](THIRD_PARTY.md).
- `board-reference/`: existing card XDC, top-level RTL, connector pin map and keyboard notes. These are reference copies, not the new Macintosh implementation.
- `roms/Macintosh-128K-28BA61CE.rom`: original 64 KiB ROM; internal checksum verified.
- `disks/System-1984-01.dsk`: original System/Finder disk, raw 409,600-byte MFS image.
- `disks/MacWrite-1.0-MacPaint-1.0.dsk`: original Write/Paint disk, including both applications and their resource forks.
- `downloads/`: original source/software archives and later 1984 System 1.1, MacWrite 2.2 and MacPaint 1.4 StuffIt packages.
- `disks/dark-castle-requires-more-ram/`: Dark Castle archive and manuals. **Dark Castle needs at least a 512K Mac; it cannot run on the 128K target.** Its nested floppy images still need extraction.
- `download-manifest.json`, `image-checks.json`: source URLs, hashes and completed checks.

The ROM, disks, downloaded archives, prior 512K materials and upstream release binaries remain on this computer but are **excluded from Git**. A GitHub clone includes source and documentation, not these local binary assets. Their presence online does not establish a redistribution license.

## What has been checked

The original ROM is 65,536 bytes and its internal checksum is `28BA61CE`. The two prepared floppy images are each 409,600 bytes, have MFS filesystem signatures, and passed the source Disk Copy 4.2 data and tag checksum checks before conversion. Directory inspection confirmed MacPaint and MacWrite on the Write/Paint disk. Dark Castle's ZIP matches the archive's published SHA-1.

J8's pin/net assignment was compared between the carrier schematic netlist and PCB pad nets. This checks the intended electrical connections; it is not a footprint release audit or a powered hardware test. Evidence is in [mouse-port.json](docs/evidence/mouse-port.json).

None of these checks establishes that the Macintosh boots on this FPGA. No timing closure, hardware game test or mouse-adapter test has been completed.

## Building and configuring the FPGA

Vivado is installed locally at `/tools/Xilinx/2026.1/Vivado/bin/vivado`. The upstream project is for **MiSTer/Cyclone V**, not Artix-7. Its `.qsf` and `.rbf` files are not a Vivado project or usable bitstreams for this card.

The next work is to adapt the existing GUI and RTL-simulator infrastructure, integrate the Mac core and intended board adapters in simulation, and satisfy the multi-week simulation gates. Only afterward create a reproducible Vivado synthesis/bitstream build, check timing, and progress to temporary JTAG and hardware testing.

There is deliberately no advertised `make bitstream` command yet: the board port does not exist. See the milestones in [system_architecture.md](system_architecture.md).

## Repository

Private repository: [jmrothberg/Macintosh](https://github.com/jmrothberg/Macintosh).

Upstream source retains its own licenses and copyright notices. See [THIRD_PARTY.md](THIRD_PARTY.md). Do not publish ROMs, commercial applications, disks or upstream packaged release binaries as part of this repository.
