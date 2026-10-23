# How the Macintosh RTL simulation was built

> October 22 evening update: board adapters and build scripts are now implemented; experimental implementation checks followed the later `.bit` request. Physical operation and RTL application save/reopen remain unaccepted. See [current status](FPGA_READINESS.md). Fast interactive software testing is available in the browser emulator.

Status recorded October 22, 2026. This describes the working PC integration, not a completed board port. See [code origins](CODE_ORIGINS.md) for attribution and [FPGA readiness](FPGA_READINESS.md) for the remaining work.

## Starting point

The hardware target is the JMR C3 carrier and XC7A100T-1CSG324C plug card. The existing JMR BASIC project supplied useful GUI, simulator-server, SD SPI and board references. Its Z80/BASIC machine model was not used to execute Macintosh software.

The Macintosh design starts from `MiSTer-devel/MacPlus_MiSTer` at commit `e5e54c7f77b1502019e51690ffa9c38725a9072a`, including fx68k and the VIA/SCC/IWM/video/keyboard/mouse logic. The original source snapshot is preserved. Local forks are under `rtl/` so their changes can be compared and hashed independently.

The project and private repository were separated from `flight-planning` into `/home/jonathan/Macintosh`. No drone runtime or working BASIC board implementation was modified for this integration.

## Implementation steps

1. Collected an original 64 KiB ROM and raw 400 KiB MFS disk images. Checked ROM identity, container checksums during DC42 conversion, disk size and software directory contents. Kept these assets outside Git.
2. Built `rtl/mac128_top.sv` around the upstream address/data controllers and fx68k. Selected the original 128K configuration, supplied 128 KiB RAM and 64 KiB ROM, and removed dependencies on MiSTer HPS/SDRAM services from this execution path. Absent ADB, SCSI/CD and HD20 interfaces are not substitutes for original Mac hardware.
3. Adapted fx68k control-structure declarations and registered nanodecoder outputs for Verilator compatibility; retained the instructions and microcode. Changed the immutable keyboard table declaration for the same reason. Converted the original VIA VHDL using GHDL's Verilog frontend instead of replacing the VIA with a stub.
4. Added an 8 KiB track cache and connected the existing JMR SD SPI controller. A whole 400 KiB disk plus 128 KiB RAM and 64 KiB ROM would exceed the conventional 540 KiB BRAM budget before other memories. The host SD model holds the whole image as the external card; the RTL does not.
5. Threaded track/ready signals through the floppy path. During a miss, the encoder is reset and bytes are suppressed until the selected track is available. The CPU keeps running. This prioritizes software compatibility over original rotational timing.
6. Adapted the JMR persistent C++ server/Tkinter raster pattern. The server advances actual RTL clocks; the GUI receives real video pixels and sends decoded PS/2 mouse/keyboard events. It does not patch guest RAM or bypass boot routines.
7. Passed cache and GCR read tests, then booted the original ROM through Happy Mac, the welcome screen and Finder. GUI mouse events opened the disk and launched MacPaint.
8. Found that a read-only disk was insufficient even to start drawing: MacPaint reported that it could not obtain working space. Added a 512-byte write buffer, SD CMD24 writeback, cache invalidation/refill, and host persistence to a separate working copy. The final sector-word acknowledgment waits for the SD transaction to succeed.
9. Tested sector writes and failure behavior, then cold-booted a separate working disk with its standard startup-application field set to MacPaint. The program created and initialized `Paint1` and `Paint2`, entered its event loop and drew a brush stroke from GUI mouse events.

## Runtime paths

```mermaid
flowchart LR
    GUI[GUI.py: display and host input] -->|decoded PS/2 events| RTL[Macintosh RTL peripherals]
    CPU[fx68k: original 68000 instructions] <--> RTL
    CPU <--> MEM[128 KiB RAM + 64 KiB ROM]
    RTL -->|video pixels and blanking| SERVER[Verilator C++ server]
    SERVER -->|512 x 342 raster| GUI
    RTL <--> IWM[IWM and GCR floppy logic]
    IWM <--> CACHE[8 KiB track cache + 512-byte write buffer]
    CACHE <--> MAP[Optional FAT32 BOOT.DSK sector map]
    MAP <--> SPI[JMR SD SPI controller]
    SPI <-->|SPI pins| CARD[C++ external SD card model]
    CARD <--> IMAGE[Raw MFS image or FAT32 card-image file]
```

On hardware, the C++ SD model/file is replaced by the physical microSD card and the GUI inputs by physical adapters. The FPGA will still require the SD controller, cache, GCR logic and original Macintosh peripherals. Python and the C++ server are not synthesized.

The screen is 512 × 342 monochrome pixels held in Macintosh RAM. The server captures real output pixels, removes upstream VGA vertical doubling and applies the observed horizontal alignment. Tkinter scales the raster for display.

The startup application is selected by the standard disk boot-block `bbHelloName` field. `--macpaint` changes that field only when creating its dedicated working image. It does not patch the ROM, instruction stream or RAM. See [Apple's boot-block documentation](https://dev.os9.ca/techpubs/mac/Files/Files-101.html).

## Verification and its limits

`python3 build.py --test-cache` builds the simulator and runs:

- Track reads across all five density zones, including tracks 0/79 and zone boundaries; 73,216 bytes checked in the read phase.
- Five sector writes with comparison of the complete image, including neighboring sectors, followed by reset/readback.
- Rejection of malformed write addresses and injected bad R7/OCR, missing read token and rejected SD write response.
- All 12 track-zero sectors through the real GCR encoder and decoder, with 6,144 matching bytes and no checksum rejects.
- GCR encoder → decoder → registered write committer → SD CMD24, restoring deliberately changed model bytes and checking the complete image.

The GUI drawing checkpoint recorded 1,437,101,024 simulated system cycles and 16 SD writes. The actual raster is in [the drawing evidence](evidence/macpaint-drawing-2026-10-22.png); machine-readable observations are in [the test record](evidence/simulation-2026-10-22.json).

These checks establish a useful functional integration. They do not prove every 68000 instruction, every application, filesystem crash recovery, physical SD behavior, FPGA fit or timing closure. MacPaint save/reopen and MacWrite editing are still outstanding. Decoded PS/2 GUI events do not test electrical PS/2 framing or the carrier keyboard UART.

## Reproducible checkpoints

- `815f231`: standalone RTL GUI and SD-backed floppy read integration.
- `638af14`: Finder desktop evidence and adapted-source formatting.
- `517f4e1`: writable working disks and SD writeback regressions.
- `53df1b7`: successful writable MacPaint startup and GUI drawing evidence.

ROM and disk hashes are in the evidence record; local RTL hashes are in [rtl-provenance.json](rtl-provenance.json). Preserve these distinctions when comparing future changes. A screenshot of a running program is evidence of that scenario, not a hardware release certificate.

## FAT32 file copying and cache update (October 22 follow-up)

`fat32_image.sv` sits between the track cache and the unchanged BASIC SD SPI master. On init it reads the MBR/BPB/root/FAT through real CMD17 transactions, validates BOOT.DSK's complete cluster chain and builds an 800-entry sector map. Guest reads/writes translate through that map; writes never allocate host clusters or update FAT metadata. `FAT32_CARD=1` enables this path. The separate core-fat32 Verilator build avoids changing an active raw GUI backend.

The track cache now patches its resident bytes after successful SD commit instead of invalidating and reloading the whole track. Last-word acknowledgment follows the patch. This avoids a GCR read-stream restart on each written sector. Sector-level tests must not be mistaken for proof that the previously observed MacPaint save failure is resolved; application save/reopen remains an explicit gate.

## Standard VGA bridge

`rtl/board/mac_vga.sv` captures the same Mac raster coordinates as `sim/main.cpp` into a 512x342 one-bit dual-clock framebuffer. A separate pixel clock scans a centered image inside 640x480, using BASIC's 800x525 total raster and negative sync pulses. Frame availability crosses through a two-flop synchronizer; the bitmap crosses through the memory ports. Same-address read/write can show an old or new pixel, so a single buffer can tear; no tear-free claim is made. Output remains black until capture completes.

`python3 build.py --test-video` checks all 420,000 raster positions, the full source pattern, sync, blanking and reset. This synthetic module test does not yet prove the actual core-to-board path, target BRAM inference, or monitor operation.

## Physical PS/2 host

`rtl/board/ps2_mouse_host.sv` generates the host-side FF reset and F4 reporting commands with odd parity, verifies the mouse's ACK/BAT/ID replies, and assembles standard three-byte movement packets. It exposes low-enable outputs so the eventual top can use open-drain I/O. Clock/data inputs are synchronized; the clock transition detector requires three equal sampled levels. Parity, incomplete-frame, incomplete-packet and initialization timeouts reset the link and release a held Mac button.

The `--test-mouse` fixture checks wire-level exchanges using scaled delays. This does not prove the joystick-port adapter's voltage behavior or input operation inside a complete board top. Protocol references and hookup limits are in [mouse wiring](mouse-wiring.md).

## Audio output

`rtl/board/mac_audio.sv` biases the core's signed 11-bit audio and uses a first-order accumulator to produce a one-bit pulse-density stream. `python3 build.py --test-audio` verifies seven levels, signed polarity, exact high-pulse counts over 2,048 clocks and reset/amp-disable behavior. Connection to the carrier and analogue/acoustic validation remain outstanding.

## Full FAT32 boot evidence

The original ROM/System booted through the new FAT32 sector mapper to Finder, with the Write/Paint disk and Trash icons visible. See [the screenshot](evidence/fat32-finder-2026-10-22.png) and [component test record](evidence/port-components-2026-10-22.json). This run was read-only and does not establish application save reliability. The user's earlier live GUI was not restarted.
