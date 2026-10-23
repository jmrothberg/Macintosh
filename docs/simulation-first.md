# Historical simulation-first plan: Simulation first: reuse the JMR GUI and simulator

> October 22 evening update: board adapters and build scripts are now implemented; experimental implementation checks followed the later `.bit` request. Physical operation and RTL application save/reopen remain unaccepted. See [current status](FPGA_READINESS.md). Fast interactive software testing is available in the browser emulator.

## Development requirement

Update, 2026-10-22: the owner prioritizes running Macintosh programs over original timing accuracy. Functional CPU/peripheral timing remains necessary, but exact original frequency/cycle matching is not an acceptance gate. PC mouse input is explicitly authorized for the initial GUI tests. Physical UART/PS2 adapters remain later hardware work.

The owner's direction is to spend **weeks developing and exercising the simulated Macintosh before FPGA synthesis or generating a `.bit` file**. That was the initial phase. The later explicit request to complete the code and prepare a `.bit` authorized experimental implementation checks. The soak requirement remains unfulfilled; hardware release and programming have not occurred.

The weeks refer to an actual period of interactive use and repeatable test runs once the Macintosh simulator works, not a claim that a few automated tests represent weeks of use. Record dates, source revisions, scenarios, failures and fixes. Passing time alone is not acceptance. This instruction does not schedule an automation or claim a simulator already exists.

Reuse the existing JMR BASIC computer's GUI and simulation infrastructure. Keep the Macintosh CPU and peripherals faithful to the original machine. A software emulator may be an independent comparison tool, but it must not silently replace the RTL CPU/peripherals in the FPGA-SIM demonstration.

## Inspected reuse sources

Local source: `/home/jonathan/JMR-BASIC-FPGA-COMPUTER`.
Selected unchanged snapshots are preserved under `reference/jmr-simulation/`, with SHA-256 hashes and the source repository revision in `reference/jmr-simulation/provenance.json`. Local working-tree files, rather than an assumed clean commit, are the snapshot authority. This is a reference subset, **not a standalone runnable copy of the BASIC GUI**; some dependencies are deliberately not copied.

- `gui_jmr.py`: reuse Tkinter window/event-loop management, raster display plumbing from `ScanoutScreen`, zoom/pan and architecture-monitor interaction from `ArchitectureView`, and the visual mechanism of `PacketAnimator`. Replace BASIC-specific models, labels and execution hooks with observed Mac hardware state. The existing scanout is 512 × 128; the Mac is 512 × 342. Do not use `PhosphorScreen`'s text/semigraphics renderer to fake a Macintosh display.
- `runtime/backend.py`: reuse the runtime abstraction/lifecycle approach. Its `type_line` and `screen_text` contract is too narrow; the Mac backend needs bitmap frames, physical key events and relative mouse events. Its storage helper can recreate/reseed images on mount errors; do not carry that behavior into valuable Mac disk images.
- `runtime/sim_backend.py`: reuse the persistent child-process architecture, command/reply transport, asynchronous polling and trace handling. Replace `functional_model.Machine`, BASIC memory-map assumptions, micro-op activity mapping and host-poke shortcuts. Never show an idle Python model's fabricated activity as RTL CPU activity.
- `sim/sim_main.cpp`: reuse simulation stepping, command serving and the SPI `SdCard` model, including delayed/missing read-token and initialization-fault injection. Replace `Vtop` hierarchy references, BASIC console commands, 64K peeks and BASIC execution controls with the Mac top's signals. Keep observation commands from advancing simulated time unintentionally.
- `sim/Makefile`: reuse the simulator/cocotb build workflow, not the BASIC source list or blanket warning suppressions. Building a simulator executable is permitted; generating an FPGA bitstream is deferred.
- `hardware_model/sd_spi.py`, `fat32.py`, `video_scanout.py`, `ps2_keyboard.py`: reference models for external devices, filesystem mechanics, raster capture and event handling. Separate reusable logic from BASIC-specific memory accesses. The host FAT volume contains MFS floppy images; FAT32 and MFS are different layers.

Do not edit or destabilize the working BASIC project to do the Macintosh port. Adapt selected code into this project's future `gui/`, `runtime/` and `sim/` directories and retain provenance. The reference subset is not on the runtime import path.

## Same circuit, two environments

The synthesizable Macintosh core must be the common source used by simulation and the eventual FPGA build. Only the environment changes:

- Simulation supplies a clock, reset, external SD card model, keyboard serial events and PS/2 electrical line behavior, and captures video/audio outputs.
- Hardware supplies those signals from the carrier, physical SD card, keyboard bridge and mouse adapter.
- Debug peeks, waveform tracing and deterministic event playback are simulator instrumentation; they must not replace ROM routines, patch RAM to skip boot tests or bypass real input/disk paths for acceptance runs.
- Early subsystem tests may inject decoded events or blocks for isolation, clearly labeled. Final acceptance must also exercise UART/PS/2/SPI boundaries and the same adapters intended for the board.
- Model Xilinx clock/memory primitives behaviorally with equivalent latency, read-during-write and reset behavior. Do not shrink RAM or use a faster fake memory solely to make simulation pass.

The upstream tree contains VHDL (`via6522.vhd`) as well as Verilog/SystemVerilog. Verilator does not directly consume VHDL. Resolve the mixed-language simulation path explicitly: a validated frontend conversion or mixed-language behavioral simulator may sit behind the reused GUI/server interface. Do not drop the VIA or substitute an unverified stub to obtain a green build. Behavioral simulation is allowed; target-FPGA synthesis is not part of this phase.

## Macintosh GUI contract

The screen window displays captured **512 × 342 monochrome pixels**, with integer scaling. The architecture/debug window displays real PC, SR, D0–D7, A0–A7, instruction/bus traces, RAM/ROM accesses, video timing, disk activity, VIA/SCC interrupts and input state. Blank/unavailable observations must be labeled, not invented.

Provide Run, Pause, Reset, step-by-cycle, and instruction stepping with documented interrupt boundaries. Capture key-down/key-up/modifiers; use mouse relative movement and button down/up, with focus-loss handling so keys/buttons cannot remain stuck. Route emulated keyboard and mouse input through the planned protocols.

Expose disk mount/eject/write-protect and separate persistent working copies from original downloaded images. Failed image mounts should report an error, never overwrite or automatically reseed the original. Record events against simulated cycle numbers for deterministic headless replay.

Runtime identity must say whether this is RTL simulation, a reference model, or recorded playback. Do not expose a working-looking BOARD/FLASH button during the simulation-only phase.

## Acceptance before synthesis

1. **CPU and reset:** verify 68000 reset vectors, ROM overlay, endian/byte lanes, bus acknowledgments, RAM behavior, interrupt entry/return and exception paths. Execute the original ROM without host patches that bypass boot logic.
2. **Desktop boot:** boot original System/Finder through the real controller and SD-backed floppy path. Save ROM/disk hashes, trace evidence, frame captures and source revision. Repeat cold and warm resets deterministically.
3. **Display/audio:** capture real RTL video output, check dimensions, sync/blanking and VGA adaptation; verify sound-buffer timing and output samples. GUI paint speed must not drive simulation time.
4. **Keyboard:** text, held keys, releases, modifiers and shortcuts through the proposed serial/event bridge. Record the needed carrier firmware changes, without flashing U3 during this phase.
5. **Mouse:** PS/2 reset/ACK/reporting, framing/parity/timeouts, motion signs, button states and Mac quadrature. Exercise clicking, double-clicking and dragging in MacPaint. Digital simulation cannot qualify 5 V/3.3 V electrical levels or cable rise time; those remain later bench checks.
6. **Applications:** launch the downloaded MacPaint and MacWrite versions. Draw/edit, save to a working disk, eject/remount, cold boot and reopen the saved content. The desktop and applications must execute on the RTL 68000.
7. **Storage faults:** missing SD, write protection, delayed/missing tokens, malformed/out-of-range accesses and resets during I/O. Preserve untouched originals and check working-image integrity. Test the actual track/sector-cache limits.
8. **Multi-week use:** maintain a dated session log and repeatable regression records across interactive use, long runs and fixes. Report actual simulated cycles, frames and wall-clock duration honestly. Do not describe a short run as an accelerated multi-week soak without measured evidence and a justified model.
9. **Readiness:** document residual findings, test coverage and remaining hardware-only checks. Only after this simulation phase and acceptance evidence are complete should work advance to Vivado synthesis, timing closure, a `.bit`, and later bench testing.

Dark Castle stays downloaded for a later 512K configuration; it is not a pass/fail requirement for the original 128K machine.

## Current status

The Tkinter GUI and persistent Verilator server now run the integrated Mac RTL. Original ROM startup screens have been captured from raster output through an SD-SPI-backed track cache. Finder boot, writable MacPaint initialization and a GUI mouse brush stroke are verified. Save/cold-boot/reopen and MacWrite editing acceptance remain outstanding. No weeks of simulation, FPGA synthesis or programming are claimed. See [current simulator status](simulator.md).
