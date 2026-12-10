# Code origins and project-specific work

This document describes engineering provenance. “New” means written for this integration; it is not a claim of patent novelty, exclusive ownership, or a blanket license over upstream material.

## Original Macintosh software: Apple and original authors

The Macintosh ROM, System software, Finder, MacPaint and MacWrite are original software executed by the simulated CPU. They were not rewritten for this project. MacPaint is Bill Atkinson's application; the project did not implement its painting tools in Python.

The installed ROM, the shared `disks/` images, working cards and downloaded archives are tracked in this private repository. The local browser serves installed assets, and the hosted build packages its ROM and disk library for automatic startup. Asset URLs/checksums and authorship are recorded separately; the emulator’s code license does not license the original software. The SD-copy script transfers installed images without creating or rewriting those applications.

## Upstream Macintosh RTL and fx68k

Pinned source: [MiSTer-devel/MacPlus_MiSTer](https://github.com/MiSTer-devel/MacPlus_MiSTer/tree/e5e54c7f77b1502019e51690ffa9c38725a9072a), with Plus Too/MiST ancestry and file-level contributor notices.

The unchanged `source/MacPlus_MiSTer-e5e54c7f77b1502019e51690ffa9c38725a9072a/` tree is the source reference. `build.py` selects the required modules; it does not compile every upstream platform file.

Reused directly from upstream:

- Address controller/decoder, video timing and shifting.
- VIA 6522 VHDL, SCC, RTC and UART helpers.
- Mouse quadrature bridge.
- Floppy GCR encoder, decoder, registered write committer and disk PWM helper.
- fx68k ALU, microaddress logic and CPU microcode memory files.

Adapted upstream files under `rtl/`:

- `fx68k.sv`: packed control structures and separation of registered nanodecoder fields from combinational output assembly for Verilator. The CPU design and microcode remain upstream work.
- `ps2_kbd.sv`: immutable table changed to a localparam for tool compatibility; the keyboard mapping/bridge is upstream work. An optional valid/ready input now protects its pending-event slot and multi-byte arrow replies.
- `dataController_top.sv`, `iwm.v`, `floppy.v`: fixed original-128K interfaces, absent-device tie-offs/removal, and track-cache ready/track plumbing. Macintosh peripheral and GCR behavior is predominantly upstream.
- `rtl/scc.v`: local derivative of the pinned SCC with external CTS handshaking and asynchronous transmit paths for both channels. `rtl/scc_tx.sv` is new holding-buffer/interrupt integration around the upstream wbuart32 serializer; it is not an application or ROM patch. See [printer behavior and validation](PRINTING.md).

`docs/rtl-provenance.json` records each local RTL file’s current hash and either its original counterpart or its project/generated-asset origin. The fx68k directory contains a GPL v3 license text; preserve its notices and examine the applicable module licenses when distributing derivatives. No single new project license is asserted over the mixed imported tree. See [THIRD_PARTY.md](../THIRD_PARTY.md).

## Existing JMR BASIC project reuse

Source: `/home/jonathan/JMR-BASIC-FPGA-COMPUTER`. The preserved reference snapshot identifies HEAD `ee20a00c08c27bb07a5841fa23b05fa06e28ab0d`, but the **working-tree file hashes** are authoritative because the snapshot could include local changes. See [the reference manifest](../reference/jmr-simulation/provenance.json).

- `rtl/sd_spi_master.sv`: copied JMR synthesizable SPI controller. The local adaptation adds synchronizer attributes and synchronous reset for memory-facing controls; the RTL manifest records both hashes. SD initialization, CMD17/CMD24 and timeout logic were not invented for this Macintosh project.
- `sim/sd_card.h`: extracted/adapted JMR external SD card simulation model; local additions include write-rejection fault injection. This is host C++, not synthesizable RTL.
- `GUI.py`: adapted Tkinter canvas/PhotoImage scanout and subprocess-worker patterns. Mac raster dimensions, input routing, controls, working-image selection and startup-application option are local integration work. It is not the unchanged JMR GUI.
- `sim/main.cpp`: adapted persistent command-server, stepping, SPI environment and frame-capture approach for the Macintosh hierarchy. Added Macintosh observation/input commands and working-image persistence. It is not a new software 68000 emulator.
- `board-reference/`: existing JMR pin/constraint/top-level/board/bring-up references. They describe existing hardware/BASIC work and do not certify Macintosh operation.

The remaining `reference/jmr-simulation/` Python hardware models and runtime files are design references, not the active Mac runtime. The BASIC functional model and its guest-memory shortcuts were not used to manufacture the demonstrated Mac desktop.

## Newly written project integration

- `rtl/mac128_top.sv`: standalone original-128K integration, RAM/ROM, peripheral connections, SD cache integration and simulation observation signals. Its instantiated CPU/peripherals are credited above.
- `rtl/board/mac_audio.sv` and `sim/test_audio.cpp`: new signed-sample pulse-density DAC and exact-density/reset tests. Analogue carrier validation is outstanding.
- `rtl/board/ps2_mouse_host.sv` and `sim/test_mouse.cpp`: new native PS/2 host and device fixture based on the protocol references in the mouse wiring guide; no Altera controller source was imported.
- `rtl/board/mac_vga.sv` and `sim/test_vga.cpp`: new monochrome framebuffer/scanout bridge and exhaustive synthetic-raster test. The 640x480 porch/sync constants follow the existing BASIC VGA implementation; source capture follows this project’s GUI raster convention.
- `rtl/fat32_image.sv`: new fixed-size FAT32 catalogue and two-drive image sector mapper, using the existing JMR SPI controller. It follows the BASIC card workflow but does not copy its sequential text-file engine. Full file-chain mapping, fragmentation and bounds/error handling are local work.
- `rtl/track_cache.sv`: one 8 KiB track cache, 400K zone geometry, refill/validity logic, 512-byte sector-write staging, SD request sequencing and final-acknowledgment/error handling. It uses the existing JMR SPI master and upstream decoded floppy requests.
- `build.py` and `scripts/bootstrap_ghdl.sh`: local simulator source/build orchestration and tool bootstrap. GHDL, Verilator, compiler, Python, Tkinter and Pillow remain third-party tools/libraries.
- `sim/test_cache.cpp`, `sim/gcr_test.sv`, `sim/test_gcr.cpp`, `sim/gcr_write_test.sv`, `sim/test_gcr_write.cpp`: integration test harnesses, payload checks and fault scenarios, using the credited RTL and SD model.
- `scripts/make_sim_card.py`: simulation-only FAT32 image assembly using the third-party `mkfs.fat` formatter; does not access physical devices.
- `sim/test_fat32.cpp`: independent fragmented-card fixtures, mapped read/write and rejection tests through SPI pins.
- `scripts/prepare_microsd.py`: local image validation/staging and checksum/manifest generation. It neither imports Mac application files nor writes physical devices.
- Project README, architecture, hardware-readiness/storage guides, manifests and acceptance records.

The distinguishing work is making the existing Mac RTL run as a standalone, small-memory, SD-backed original-128K system in the reused GUI environment, then proving boot and drawing. Active board support is now in rtl/board, constraints and scripts; reference directories remain snapshots.

## Keyboard preparation snapshot

`archive/legacy-keyboard/c3-basic-reference/` preserves the original BASIC programmer, HDL and constraints. The active `hardware/keyboard/c3_programmer.py` reuses its target-ID, image-hash and USB-connection checks. `hardware/keyboard/keybaord_w_trackball/` contains the current raw-report U3 forwarder and Artix keyboard/trackball decoder; its LPF retains the proven motherboard pin assignments. Current images are published in `fpga/`, with source manifests. See [current keyboard setup](KEYBOARD_AND_BOARDS.md).

## Tested board programming reference

`hardware/programming/reference/` preserves BASIC A100T bring-up and D4 programming instructions unchanged. `hardware/programming/provenance.json` records copied-file hashes and source HEAD; the local ignored BASIC recovery image is an exact copy, not a new Macintosh build. The updated programming README distinguishes the two FTDI paths and records the owner-confirmed repaired D3/C3 test status. No hardware was programmed during this documentation update.

## Completed board integration and fast browser path

New work: `mac_keyboard.sv`, `mac_joystick.sv`, `top_macintosh_a100t.sv`, digital input fixtures, build scripts, programmer image-selection wrapper and source-hash manifests. `jmr_joystick_engine.sv` is copied from BASIC; `jmr_i2c_master.sv` is adapted with two-stage input synchronizers. CSG324 pin assignments are reused from the tested BASIC constraints. Main RAM/ROM and track-cache structures were adjusted to infer Xilinx BRAM while preserving synchronous read latency.

The browser subtree uses **Mini vMac**, principally Paul C. Pratt's work, through yksoft1's SDL2/Emscripten fork. It is not a new CPU emulator and not a JavaScript translation of our RTL. New UI, file/download handling, build and acceptance tooling surround that core. See [browser provenance and license](../web-emulator/THIRD_PARTY.md), complete included source and GPL-2.0 license. Runtime ROM/disk delivery is described above and in the browser notices.

## Shared RTL interface and multi-disk integration

Project code includes `rtl/fat32_image.sv` catalogue/label discovery and two image mappings, `rtl/board/mac_disk_menu.sv` native overlay/input arbitration, `scripts/serve_rtl.py` local transport, and `scripts/copy_disks.py` non-overwriting SD transfer. The native menu font generator consumes the existing Apple Chicago/ROM-arrow assets; those assets retain their original attribution. `top_macintosh_nexys.sv` and `mac_ps2_keyboard.sv` adapt the tested BASIC pin/interface references to this Macintosh core. Component test fixtures and current acceptance results are described in the individual guides.
