# System architecture

## Intended machine and implementation status

This project targets the original Macintosh 128K: a Motorola 68000 CPU, 128 KiB main RAM, 64 KiB ROM, 512 × 342 one-bit display, keyboard, one-button mouse, sound and 400 KB floppy storage. The host hardware is the JMR C3 carrier with an XC7A100T-1CSG324C plug card.

The design below is the intended Artix-7 implementation. The downloaded MiSTer core already contains much of the Macintosh logic, and a standalone PC RTL simulation integration now exists. The physical board adaptation is unfinished; see [simulator status](docs/simulator.md). No claim of complete machine compatibility is made yet. Physical serial-port/AppleTalk connectivity is outside initial bring-up; the internal register/interrupt behavior needed by the ROM must still be respected. The original 128K has no ADB or SCSI: do not substitute later-model interfaces.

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

Current logical storage, before CPU microcode and tool-dependent implementation overhead:

- Main Macintosh RAM: 128 KiB.
- Macintosh ROM: 64 KiB.
- One monochrome VGA capture/display buffer: 21,888 bytes. A single buffer permits tearing.
- Track buffer: 8 KiB; sector-write staging: 512 bytes.
- FAT32 sector map, file/root-chain validation arrays and metadata buffer: 7,424 bytes.
- CPU microcode, filesystem state, input FIFOs and other queues: additional implementation-dependent storage.

The specified allocations total about 229 KiB, within roughly 540 KiB of conventional byte storage available in the 100T's block RAM. That is a feasibility budget, not a synthesis report. BRAM shape/port constraints, CPU microcode and generated IP must be included in the final utilization report.

Do not cache a whole 400 KB floppy alongside 128 KiB RAM and 64 KiB ROM in BRAM: that alone would exceed this conventional BRAM budget. Stream/cache tracks or sectors from SD instead. SD is storage and does not replace the main RAM.

## SD and original software

Current operational instructions: [software and microSD](docs/MICROSD.md). The default GUI path is raw LBA 0; the new FAT32_CARD=1 path locates BOOT.DSK in the FAT32 card root and maps its 800 sectors. See [FPGA readiness](docs/FPGA_READINESS.md) before attempting a board build.

The physical SD card connects over `SD_SCK`, `SD_MOSI`, `SD_MISO` and `SD_CS_N`. The standalone SPI master and FAT32 mapper initialize the card, locate BOOT.DSK and supply sectors to the cache/floppy model. Unlike the upstream MiSTer platform, this path does not require Linux/HPS services.

The current simulator uses a raw 400 KB MFS image at SD LBA 0, an 8 KiB track cache and a 512-byte sector write buffer. Validated GCR sectors are written through SD CMD24; the GUI maintains a separate writable working image. A separate FAT32 backend now mounts the fixed root filename BOOT.DSK, including fragmented files. Multiple-image selection, a second drive, card removal and interrupted-write recovery remain future work. The desktop and applications reside inside the Macintosh disk images, not as loose FAT files.

The prepared disks are:

- `disks/System-1984-01.dsk` — System/Finder.
- `disks/MacWrite-1.0-MacPaint-1.0.dsk` — MacPaint, MacWrite and supporting files.

Dark Castle is retained locally for a future 512K configuration. It cannot be made to run on the 128K target merely by changing the ROM. Later game versions may need a Plus or more RAM.

## Clock, reset and startup

The carrier supplies 25 MHz on M.2 contact 49, FPGA ball T5. A new clock/enable plan must preserve the functional CPU/peripheral relationships while generating monitor-compatible VGA output. Exact original clock rates are not required by the owner. MMCM ratios and clock enables need explicit error/jitter and timing review; the current BASIC design's 30 MHz CPU clock is not the Macintosh CPU clock.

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

For the mouse, [Mouse Wiring](docs/mouse-wiring.md) specifies a native PS/2 mouse and two translated open-drain signals on J8. The upstream `ps2_mouse.v` accepts **already decoded 25-bit packet events**. It is not a physical PS/2 clock/data receiver: the new `rtl/board/ps2_mouse_host.sv` implements reset/ACK/enable-reporting, packet framing and fault recovery. Its physical-line fixture passes; connection to the Mac core and checked board pins is still pending.

## Implementation and verification milestones

1. Adapt the existing Tkinter GUI and persistent simulation backend/server. Establish simulated Artix top-level ports, clock/reset, memory timing and raster capture. Keep J8 outputs released until its mode is implemented; do not build a hardware test-pattern bitstream in this phase.
2. Integrate fx68k, RAM, ROM overlay and interrupt/peripheral decoding. Simulate reset vectors, byte lanes, RAM tests, interrupt handling and video/audio arbitration.
3. Replace MiSTer memory/host dependencies with BRAM and a deterministic SD/floppy service. Test read-only ROM-to-desktop boot with the original System disk.
4. Implement and test physical PS/2 host plus Mac mouse mapping. Implement full keyboard events; test modifiers, held keys and release behavior.
5. Run MacPaint and MacWrite, verify image/document save and reload after writeback support is validated. Test disk eject/reinsert and failure cases.
6. Complete and document weeks of simulated use plus deterministic regression coverage. Only then produce an exact-part Vivado timing/utilization report and bitstream; later record hardware tests before persistent flash programming. No current milestone is claimed complete beyond collecting sources/assets, checking connector nets/images and documenting the simulation/reuse plan.

Source basis: [MiSTer MacPlus](https://github.com/MiSTer-devel/MacPlus_MiSTer), pinned commit `e5e54c7f77b1502019e51690ffa9c38725a9072a`; board references and evidence in this repository. Upstream source licensing and local asset exclusions are documented in [THIRD_PARTY.md](THIRD_PARTY.md).

## Pre-implementation review — 2026-10-22

**Assessment:** the original 128K target appears feasible on the 100T with SD-backed storage. No demonstrated fundamental hardware blocker has been found. This is a source/design review, not proof of fit, timing closure or a successful boot. This review preceded implementation; the owner subsequently authorized RTL simulation and prioritized functional Mac software compatibility over matching original timing. See [current simulator status](docs/simulator.md).

### Highest-priority gap: standalone floppy storage

The pinned upstream `rtl/floppy_loader.v` loads the entire mounted image into external SDRAM before asserting completion. Its read side expects random access to that resident image. The planned track/sector cache is therefore a new memory/storage adapter, not an existing upstream feature that can simply be enabled.

Main RAM (128 KiB), ROM (64 KiB) and one raw floppy (400 KiB) total 592 KiB before video buffers and CPU memories. The 100T has 135 RAMB36 blocks: about 540 KiB with conventional byte-wide data mappings. Parity-bit packing or distributed RAM changes the accounting but is not our baseline and would consume scarce resources. The approximately 229 KiB logical RAM/ROM/video/cache/FAT budget avoids keeping a whole disk resident.

The cache must handle track changes, SD latency, valid-data boundaries and continuous GCR delivery without pausing the Macintosh CPU to hide missed deadlines. Capacity and refill timing must be established from the actual controller accesses. SD SPI initialization, image lookup on the host FAT volume, mount/eject/write-protect and later persistent writeback all need implementation or adaptation. Reusing a Python SD model does not supply the synthesizable SD host controller.

### Why boot still reads a disk

The 64 KiB ROM supplies startup code and substantial Toolbox/OS routines. The System file supplies additional system resources/code, and Finder is the desktop/file-launching application. Disk software is loaded into volatile Mac RAM at startup; Finder can be loaded again when returning from an application. Putting bytes in FPGA memory would not, by itself, make the unchanged ROM boot them: a compatible virtual disk or a different boot mechanism is still needed.

The preferred user experience is automatic selection of a bootable image on SD at power-on. No physical floppy or repeated manual image selection is necessary. The prepared Write/Paint image contains System, Finder, MacPaint and MacWrite according to directory inspection; it is the first single-disk candidate, pending actual boot testing. Keep the separate System image as a diagnostic baseline. Flash-backed or compressed/sparse ROM disks are possible later designs, not prerequisites for this project.

### Remaining dependencies

- CPU/peripherals: fx68k and a 128K model selection exist upstream. Adapt Intel memory/platform blocks, reset overlay, byte lanes, bus timing and interrupt routing; preserve VIA, SCC, RTC and IWM behavior needed by original software.
- Video/clock: derive functional core clocks from the carrier clock and provide independent VGA scanout. Screen DMA arbitration must remain correct. Exact clocks, memory ports and final FPGA utilization are unproven.
- Mouse: obtain/confirm a native PS/2 mouse, bidirectional level shifting, regulated 5 V power and the documented harness. Implement the physical PS/2 host; the upstream packet decoder is not that host. Electrical bench validation remains outstanding.
- Keyboard: the existing character UART discards key releases and modifier state. Full Macintosh input needs a physical-event bridge mode and translation; firmware is not yet changed.
- Simulation: the preserved Tkinter GUI/server are reuse references, not a working Mac simulator. Resolve the VHDL VIA simulation path alongside Verilog/SystemVerilog before integration.
- Software: ROM and original MFS images are collected, structurally checked and now boot-tested through Finder and MacPaint launch. January 1984 software has historical bugs; retain it as the original baseline and prepare the already-downloaded later 128K-compatible releases as a comparison before diagnosing every failure as RTL. Dark Castle is excluded from 128K acceptance.
- Persistence: MacPaint needs writable scratch space even before drawing. Sector writeback and reset/readback tests pass; application-level drawing and save/reload must also pass using an untouched original plus working copy. A second virtual floppy may improve document workflow later.

### Proposed order after review

1. Specify the standalone memory/floppy contract, cache budget and worst-case refill behavior; select the mixed-language simulation toolchain.
2. Reuse the JMR GUI/server and integrate the unchanged ROM, 128K CPU/memory/peripheral model, real pixel capture and SD-backed read-only disk path.
3. Demonstrate cold boot to Finder, launch MacPaint, draw and quit back to Finder. Use simulated input first for isolation, then the intended PS/2/UART paths for acceptance.
4. Complete keyboard, mouse, audio and safe disk writeback; save a drawing, cold boot and reopen it.
5. Exercise and log weeks of simulation before synthesis or any bitstream. Hardware-only timing/electrical checks follow that gate.

Reference: [AMD memory resources, UG473](https://docs.amd.com/api/khub/documents/9gZGbqBxtlKXxBfkBt~lAg/content). Original disk provenance and version guidance: [Early Macintosh disk images](https://earlymacintosh.org/disk_images.html).
