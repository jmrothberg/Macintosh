# System architecture

## Intended machine and implementation status

This project targets the original Macintosh 128K: a Motorola 68000 CPU, 128 KiB main RAM, 64 KiB ROM, 512 × 342 one-bit display, keyboard, one-button mouse, sound and 400 KB floppy storage. The host hardware is the JMR C3 carrier with an XC7A100T-1CSG324C plug card.

The design below is the intended Artix-7 implementation. The downloaded MiSTer core already contains much of the Macintosh logic, but the board adaptation is not implemented. No claim of complete machine compatibility is made yet. Physical serial-port/AppleTalk connectivity is outside initial bring-up; the internal register/interrupt behavior needed by the ROM must still be respected. The original 128K has no ADB or SCSI: do not substitute later-model interfaces.

## Simulation-first development gate

Reuse the JMR BASIC project's GUI, runtime backend and simulator server. Selected reference sources are preserved locally and in this repository; the exact reuse plan is [docs/simulation-first.md](docs/simulation-first.md). Spend weeks exercising the simulated machine before FPGA synthesis, implementation or bitstream generation. Current work does not program the card or change carrier firmware.

The simulation must execute the original ROM and applications on the same RTL CPU and peripheral logic intended for the board. Trace-derived GUI state, actual pixel output, physical-interface models, deterministic replay and persistent disk tests are required. A familiar GUI wrapped around a different software emulator does not establish FPGA correctness.

## Hardware recreation versus software simulation

The selected fx68k HDL implements a 68000-compatible processor. Its registers, instruction decoder, ALU, bus-control logic and microcode become FPGA circuitry. The Macintosh instructions execute on that soft CPU. The original 68000 exposes a 16-bit data bus and 24-bit address space; the FPGA memory map must preserve byte lanes, big-endian ordering, bus acknowledgments and interrupt behavior.

A PC-based HDL simulator is a development tool. It is not part of the running Macintosh. Vivado translates HDL and initialized memories into a configuration bitstream; the bitstream tells the FPGA how to connect its LUTs, flip-flops, block RAM and clock resources.

![Proposed full system](docs/diagrams/system.svg)

Diagram source: [system.dot](docs/diagrams/system.dot). All adapter blocks in this diagram are planned, not validated hardware or a finished board port.

## Inside the FPGA

1. **CPU:** use the fx68k 68000-compatible core and preserve original-speed bus behavior. Upstream describes it as cycle-exact; validate the integrated memory arbitration and peripherals rather than assuming that description proves whole-system compatibility.
2. **Bus and memory controller:** reset ROM overlay, address decoding, RAM/ROM accesses, video/audio memory arbitration and interrupt routing. The ROM overlay at reset must supply the initial stack pointer and reset vector before normal RAM mapping is established.
3. **128 KiB main RAM:** block RAM, shared logically by CPU, screen and sound access. Preserve visible contention/timing where required. The original screen consumes 21,888 bytes inside main RAM, not an additional bank of Macintosh RAM.
4. **64 KiB ROM:** original `28BA61CE` image. Initial development may initialize BRAM during bitstream construction; a later SD loader can populate this memory while holding the CPU in reset. If a bitstream embeds Apple ROM bytes, that bitstream also remains a local asset.
5. **Video:** recreate Macintosh scan timing and display-memory access, then retime the result for a VGA-compatible output. Drive R/G/B equally for black and white. A separate frame buffer can decouple the original frame rate from the monitor's VGA rate; test tearing, frame repetition and dropped-frame policy. Do not change Macintosh bus timing merely to fit a VGA monitor.
6. **6522 VIA, SCC and RTC behavior:** provide timers, interrupts, keyboard exchanges, mouse inputs, sound controls and clock/parameter-memory behavior required by the selected model. Persist RTC/PRAM later if needed; initialization policy must be documented.
7. **Floppy controller and drive model:** reproduce the IWM/controller registers and a single-sided 400 KB drive, including track stepping, variable-speed/GCR behavior and eject/write-protect state. The Mac sees a floppy, never the host FAT filesystem.
8. **Audio:** reproduce sound-buffer playback and controls, then adapt to carrier `AUD_PWM`/`AUD_SD` with verified output polarity and filtering.
9. **Input:** convert carrier keyboard events into the original Mac keyboard protocol; convert PS/2 motion/button packets into the original Mac quadrature/button signals consumed by the VIA/SCC logic.

Upstream reference blocks include `rtl/addrDecoder.v`, `addrController_top.v`, `dataController_top.sv`, `videoTimer.v`, `videoShifter.v`, `via6522.vhd`, `scc.v`, `rtc.v`, `iwm.v`, `floppy.v`, `ps2_mouse.v`, `ps2_kbd.sv` and `rtl/fx68k/`. Reuse requires reviewing model selection and Intel/MiSTer dependencies.

## Memory capacity

A proposed initial allocation is:

- Main Macintosh RAM: 128 KiB.
- Macintosh ROM: 64 KiB.
- Two independent monochrome VGA capture/display buffers: 43,776 bytes total.
- Track and SD transfer buffers: provisionally 32 KiB, subject to controller design.
- CPU microcode, filesystem state, input FIFOs and other queues: additional implementation-dependent storage.

The first four allocations total about 267 KiB, within roughly 540 KiB of conventional byte storage available in the 100T's block RAM. That is a feasibility budget, not a synthesis report. BRAM shape/port constraints, CPU microcode and generated IP must be included in the final utilization report.

Do not cache a whole 400 KB floppy alongside 128 KiB RAM and 64 KiB ROM in BRAM: that alone would exceed this conventional BRAM budget. Stream/cache tracks or sectors from SD instead. SD is storage and does not replace the main RAM.

## SD and original software

The physical SD card connects over `SD_SCK`, `SD_MOSI`, `SD_MISO` and `SD_CS_N`. A new standalone FPGA service must initialize the card, locate disk-image files, read blocks and supply the floppy model. MiSTer's Linux/HPS currently supplies host services; the JMR card does not have that HPS.

A proposed first version selects a fixed named 400 KB MFS image and supports read-only boot. A later selector can mount an internal and external disk and implement safe writeback, eject, card removal and interrupted-write behavior. The desktop and applications reside inside the Macintosh disk images, not as loose FAT files.

The prepared disks are:

- `disks/System-1984-01.dsk` — System/Finder.
- `disks/MacWrite-1.0-MacPaint-1.0.dsk` — MacPaint, MacWrite and supporting files.

Dark Castle is retained locally for a future 512K configuration. It cannot be made to run on the 128K target merely by changing the ROM. Later game versions may need a Plus or more RAM.

## Clock, reset and startup

The carrier supplies 25 MHz on M.2 contact 49, FPGA ball T5. A new clock/enable plan must reproduce nominal 7.8336 MHz CPU behavior and Macintosh video timing while generating a monitor-compatible VGA clock. MMCM ratios and clock enables need explicit error/jitter and timing review; the current BASIC design's 30 MHz CPU clock is not the Macintosh CPU clock.

![Configuration and boot sequence](docs/diagrams/configuration.svg)

1. Complete the multi-week GUI/RTL simulation phase and acceptance evidence first. After that gate, synthesize/place/route in Vivado for **XC7A100T-1CSG324C**, and check all clocks, I/O standards, timing and utilization.
2. Temporarily load the matching `.bit` through JTAG. This configures the circuit, not the Macintosh operating system. Keep the working BASIC bitstream available for recovery.
3. Wait for power/reset and clock lock. Initialize ROM and SD services, then release the 68000 reset.
4. The CPU fetches its vectors through the reset overlay, executes the ROM, initializes hardware and looks for a boot disk.
5. The floppy model supplies sectors from the selected SD-backed image. System/Finder loads into RAM and displays the desktop.
6. Opening MacPaint or MacWrite loads that program into the same RAM. The CPU executes its machine code and calls the ROM Toolbox/OS routines as the original machine did.
7. Only after hardware validation, optionally store a verified configuration in the card's W25Q128 flash for power-on startup. Flash programming is a separate operation from saving documents to SD.

## Keyboard and mouse adaptation

The carrier U3 keyboard bridge currently sends ASCII-like characters at 115200 baud, 8N1. Its documentation confirms character repeat and Shift translation, but that transport loses physical key releases and modifier state. Synthesizing a short press for each character may support a limited demonstration; it is not a complete Macintosh keyboard.

The intended solution is a separately versioned carrier bridge mode that forwards physical key-down, key-up and modifiers over UART. The FPGA translates these into Mac key codes and inquiry responses. Preserve the existing BASIC keyboard firmware and recovery process before changing U3. The firmware work has not been done.

For the mouse, [Mouse Wiring](docs/mouse-wiring.md) specifies a native PS/2 mouse and two translated open-drain signals on J8. The upstream `ps2_mouse.v` accepts **already decoded 25-bit packet events**. It is not a physical PS/2 clock/data receiver: the new Artix port must implement reset/ACK/enable-reporting and packet framing before feeding it.

## Implementation and verification milestones

1. Adapt the existing Tkinter GUI and persistent simulation backend/server. Establish simulated Artix top-level ports, clock/reset, memory timing and raster capture. Keep J8 outputs released until its mode is implemented; do not build a hardware test-pattern bitstream in this phase.
2. Integrate fx68k, RAM, ROM overlay and interrupt/peripheral decoding. Simulate reset vectors, byte lanes, RAM tests, interrupt handling and video/audio arbitration.
3. Replace MiSTer memory/host dependencies with BRAM and a deterministic SD/floppy service. Test read-only ROM-to-desktop boot with the original System disk.
4. Implement and test physical PS/2 host plus Mac mouse mapping. Implement full keyboard events; test modifiers, held keys and release behavior.
5. Run MacPaint and MacWrite, verify image/document save and reload after writeback support is validated. Test disk eject/reinsert and failure cases.
6. Complete and document weeks of simulated use plus deterministic regression coverage. Only then produce an exact-part Vivado timing/utilization report and bitstream; later record hardware tests before persistent flash programming. No current milestone is claimed complete beyond collecting sources/assets, checking connector nets/images and documenting the simulation/reuse plan.

Source basis: [MiSTer MacPlus](https://github.com/MiSTer-devel/MacPlus_MiSTer), pinned commit `e5e54c7f77b1502019e51690ffa9c38725a9072a`; board references and evidence in this repository. Upstream source licensing and local asset exclusions are documented in [THIRD_PARTY.md](THIRD_PARTY.md).
