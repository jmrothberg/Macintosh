# Macintosh RTL simulator

> October 22 evening update: board adapters and build scripts are now implemented; experimental implementation checks followed the later `.bit` request. Physical operation and RTL application save/reopen remain unaccepted. See [current status](FPGA_READINESS.md). Fast interactive software testing is available in the browser emulator.

The initial integration is an original 128K configuration with fx68k, original 64K ROM, 128 KiB RAM, VIA, SCC, RTC, IWM, original keyboard protocol and mouse quadrature. It reuses the JMR Tkinter canvas/PhotoImage display pattern, persistent subprocess command protocol and pin-level SD card model. It does not import the BASIC functional model or patch Mac RAM to fabricate a desktop.

## What runs

`GUI.py` starts `build/core/Vmac128_top`, polls raster frames without advancing time on observation commands, and routes host input to the RTL. The CPU executes the original ROM and disk machine code. Screens are captured from video pixels/blanking, with upstream VGA vertical doubling removed.

The original RAM and ROM are inferred word memories with byte writes. `track_cache.sv` holds one track in an 8 KiB buffer and uses the reused synthesizable `sd_spi_master.sv`. Its external environment is the JMR bit-level SPI card model. The image begins at SD LBA 0; this first version uses raw media, not host FAT filename lookup. The Mac still sees a 400K MFS floppy and knows nothing of SD.

While a new track is fetched, the encoder restarts and no disk bytes are published. The CPU keeps running and may retry reads. This prioritizes compatibility over reproducing rotational phase, as requested. Checksum-validated GCR writes drain into a 512-byte staging buffer, then issue SD CMD24. The final word is acknowledged only after the SD transaction succeeds. The committed sector patches the loaded track without resetting the GCR read stream. Errors keep the cache unavailable until reset. The host SD model persists completed writes to the working image by atomic file replacement. The separate FAT32_CARD backend locates BOOT.DSK; the default GUI remains the raw-image path.

The original MiSTer display/clock ratio is retained for functional bring-up; this is not a timing-accurate original Mac. Board clocks/constraints, physical-input RTL and experimental build scripts now exist; physical operation and GUI audio playback remain unaccepted. Audio RTL still runs. The GUI uses decoded PS/2 packets as explicitly requested for computer-mouse testing.

## Adaptations and provenance

Original inputs remain in `source/` and `reference/jmr-simulation/`. Local adapted RTL lives in `rtl/`, with hashes in `rtl-provenance.json`.

- `mac128_top.sv`: standalone top, local RAM/ROM, constant original-128K configuration, track cache and simulation observations.
- `dataController_top.sv`, `iwm.v`, `floppy.v`: thread cache ready/track through the drive; remove absent SCSI/CD, ADB and HD20 hardware in this fixed configuration.
- `fx68k.sv`: simulator portability only: packed control structs and separate registered nanodecoder fields from combinational output assembly. No instruction/microcode changes.
- `ps2_kbd.sv`: immutable key table declared as a localparam for Verilator compatibility.
- `sd_spi_master.sv`: copied from JMR BASIC; preserved SPI initialization/timeout logic.
- VIA: GHDL frontend converts original VHDL to build-local Verilog; no stub replaces the chip.

`build.py` retains full compiler diagnostics in `build/core-build.log`. Warnings are recorded rather than fatal because the upstream core has pre-existing width/unused-port warnings; application success does not establish a warning-free hardware release.

## Evidence so far

The cache test checked 73,216 payload bytes across track changes and all five density zones, using 143 real simulated SPI sector reads and 14 completed track fills before write tests. Four sector writes then checked every byte and all neighboring sectors, followed by reset/readback. Malformed writes and rejected SD data responses failed closed. Bad R7, bad OCR and a missing read token each kept the cache unavailable. A second test passed all 12 track-zero sectors through SD SPI, the cache, the actual floppy/GCR encoder and the GCR decoder: all payload bytes matched and no checksum rejects occurred.

Cold-ROM execution has reached Happy Mac, Welcome to Macintosh and the Finder desktop with the Write/Paint disk and Trash on the actual raster display. Mouse-driven Finder disk opening and File > Open launched MacPaint 1.0, whose application window and tool palette appeared. On the writable working copy, MacPaint completed both temporary files, entered its event loop and rendered a brush stroke from GUI mouse events. The run had 16 SD writes at the drawing checkpoint (1,437,101,024 simulated system cycles). Save/reload acceptance remains unverified. The multi-week simulation requirement remains outstanding.

## Controls and limits

Run/Pause and Cold reset control the simulator. Click the display once to activate Mac mouse input without forwarding that first click. Move within the display, then use the left button for Mac input. Escape or leaving the display releases control and any held buttons/keys. The host cursor is hidden while active; no pointer warping is required. Simulation runs slower than real time, so allow the displayed Mac cursor to catch up. The worker refreshes the raster between at most 250,000 simulated cycles, including while processing input. Adjacent motion is combined without crossing button or keyboard edges. The keyboard mapping covers letters, digits, common punctuation and basic control keys. Alt maps to Mac Command; the Windows/Super key maps to Option. Full keyboard acceptance remains work in progress.

The GUI automatically creates and reuses a writable image under `disks/working/`; downloaded originals are preserved. `--macpaint` selects a separate working copy with the standard boot-block `bbHelloName` field set to MacPaint; System and Finder remain on disk. This is ordinary startup-application configuration, not a ROM/RAM patch. See [Apple boot-block documentation](https://dev.os9.ca/techpubs/mac/Files/Files-101.html).

The first MacPaint launch on the read-only image displayed “MacPaint can’t find work space on the default drive.” Writable scratch-space and mouse drawing now pass. Save/reload remains unverified; reaching the application window alone did not establish these outcomes.

![Actual MacPaint raster after the GUI mouse brush test](evidence/macpaint-drawing-2026-10-22.png)

## Later interactive findings

Continuous input previously starved frame publication because the worker drained the entire command queue first. The GUI now processes bounded slices and publishes frames during input. A synthetic continuous-motion check observed 15 status/frame-loop updates over 20 movement events. Unit tests cover button-before-drag ordering, motion conservation and activation/release. Desktop XTest pointer injection was ignored in this environment, so physical-user confirmation remains necessary.

Further interaction also produced a MacPaint “having trouble writing” alert at 20 simulated SD writes. Initial startup and a brush stroke passed, but ongoing disk-writing reliability has not. See [known issues](ISSUES.md).
