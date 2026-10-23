# Macintosh 128K for the JMR 100T FPGA

An original Macintosh 128K RTL integration for the **XC7A100T-1CSG324C Artix-7 plug card and JMR C3 carrier**, developed first in a PC simulator.

**Status — October 22, 2026: working RTL simulation; not ready to generate or load a board `.bit` file.** The original ROM boots Finder, launches MacPaint 1.0, and draws from GUI mouse input. Continued interaction has exposed a MacPaint disk-write error; application use is experimental. Board integration, reliable write/save/reload acceptance and the required multi-week simulation period remain unfinished. No Macintosh synthesis, timing closure or physical board test has been completed. See [known issues](docs/ISSUES.md).

![MacPaint drawing from GUI mouse input](docs/evidence/macpaint-drawing-2026-10-22.png)

This image is captured from the simulated video output. The fx68k processor executes the original 68000 ROM and application instructions; Python displays the raster and supplies input events. It does not draw a replacement Macintosh desktop.

Tested BASIC hardware setup: [USB keyboard programming and A100T JTAG/boot-flash instructions](hardware/programming/README.md). The owner’s repaired D3/C3 hardware is proven with BASIC; Macintosh board acceptance remains pending.

Keyboard/board preparation: [reuse of the BASIC programmer, full key reports and development-board requirements](docs/KEYBOARD_AND_BOARDS.md). The main-FPGA keyboard receiver and event queue remain to be integrated.

## Run on this computer

```bash
cd /home/jonathan/Macintosh
./run_gui.sh               # Boot Finder (same as python3 GUI.py)
# Or, instead:
./run_gui.sh --macpaint    # Boot directly into MacPaint
```

Both launch methods use a writable copy under `disks/working/`; the toolbar must say **writable working disk**. If an already-open window says **read-only disk**, close it and relaunch after updating; Cold reset does not change that server mode.

Run one GUI for a given working disk at a time. Click the display once to activate Mac mouse control; that first click does not click inside the Mac. The host pointer is hidden while active. Move within the display, then use the left button to select tools or draw. Escape or leaving the display releases control. Alt maps to Command and Super/Windows to Option. Escape is reserved for releasing host input. Run/Pause and Cold reset are in the toolbar. Cold reset discards unsaved guest RAM; save valuable work before resetting. Full keyboard acceptance is still pending.

Cold MacPaint startup took roughly twenty minutes in this RTL build. Input also responds slowly; allow the displayed cursor to catch up. This wall-clock speed is a simulator limitation, not a measured FPGA speed.

The GUI copies the selected original into `disks/working/` on first use and reuses that writable copy afterward. `--macpaint` uses a separate copy and sets the standard disk boot-block startup application to MacPaint. System and Finder remain on the disk. The original downloaded image and ROM are unchanged.

To select another prepared disk:

```bash
python3 GUI.py --disk disks/MyBootDisk.dsk
```

It must be a **raw 409,600-byte, 400 KiB MFS disk**, with compatible System/Finder and applications for a 128K Mac. The GUI does not unpack archives, import loose applications, or convert HFS/DC42 images. Selecting a different path with the same basename reuses the same working filename; use distinct disk basenames. There is currently one internal drive and no live disk selector.

## Build the PC simulator from a clone

```bash
git clone git@github.com:jmrothberg/Macintosh.git
cd Macintosh
```

Access to the private repository is required. Install/provide Python 3 with Tkinter and Pillow, Verilator, a C++17-capable compiler, make, and GHDL with Verilog output support. The tested environment used Verilator 5.032 on Linux. The Ubuntu-specific `scripts/bootstrap_ghdl.sh` can provision the local GHDL fallback; inspect its platform assumptions before using it elsewhere.

Supply your separately obtained compatible assets at these paths:

- `roms/Macintosh-128K-28BA61CE.rom`: original 65,536-byte ROM, checksum identifier `28BA61CE`.
- `disks/MacWrite-1.0-MacPaint-1.0.dsk`: raw 409,600-byte MFS System/Finder + Write/Paint disk for the default launch.

```bash
python3 build.py --test-cache
python3 GUI.py --macpaint
```

Additional module tests: `python3 build.py --test-fat32 --test-video --test-mouse --test-audio` checks the card-file mapper, standard VGA bridge, physical PS/2 host and digital audio output. These are component tests; the board top and physical interfaces are not yet accepted.

`build.py` creates a **Verilator executable**, not an FPGA bitstream. GHDL translates the original VIA VHDL into Verilog as a simulation frontend; its `--synth` option does not invoke Vivado, target the Artix-7, or produce a `.bit`. Logs remain under `build/`.

ROMs, commercial disks, downloaded archives, local tools, generated binaries and card images are excluded from Git. A clone does not contain runnable Apple software. See [THIRD_PARTY.md](THIRD_PARTY.md) for source and asset notices.

## What is verified

- Original ROM startup, Happy Mac, welcome screen and Finder desktop.
- Finder disk opening and MacPaint launch through GUI mouse events.
- Writable MacPaint initialization and a visible brush stroke through the simulated input hardware.
- SD SPI track-cache reads across all five floppy density zones; 73,216 payload bytes checked before write tests.
- GCR encode/decode payload checks, sector writeback, neighboring-byte preservation, reset/readback, and selected SD failure cases.

Application **save → cold boot → reopen**, MacWrite editing, full keyboard/audio acceptance, disk eject/remount, power-loss recovery and physical ports are not yet verified. Dark Castle requires more RAM and is not part of the 128K acceptance target. Evidence and exact limitations: [simulator status](docs/simulator.md), [test record](docs/evidence/simulation-2026-10-22.json).

## Put software on microSD

The simplest transfer is now **one `BOOT.DSK` file copied to the root of a normal MBR/FAT32 microSD card**, as a normal file copy. Programs, resource forks, System and Finder live inside that image. Double-clicking the Mac's disk in Finder displays the icons inside it; loose PC files are not automatically imported.

```bash
python3 scripts/prepare_microsd.py \
  --image disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output software/microsd-fat32
```

Copy the generated `BOOT.DSK` to the card root and safely eject it. **This prepares software; no Macintosh board bitstream is ready yet.** The full core now boots Finder from BOOT.DSK on a FAT32 card-image model ([screenshot](docs/evidence/fat32-finder-2026-10-22.png), [test record](docs/evidence/port-components-2026-10-22.json)). The new FAT32 mapper has RTL/SPI tests covering fragmented files, writes, remounts and malformed-card rejection. Build its separate simulator with `python3 build.py --fat32 --test-fat32`; the normal GUI continues to use its raw working image.

See [microSD instructions](docs/MICROSD.md) for the supported layout, simulation commands and image-authoring limits. No physical card is written by the staging tool. Legacy raw-sector staging is explicit with `--raw`.

## Why there is no `.bit` build yet

The standalone core is integrated for simulation. A board top level, 25 MHz carrier clock adaptation, reset/clock-domain handling, verified BRAM inference, VGA/audio mapping, physical keyboard/mouse adapters and reviewed XDC constraints are still needed. FPGA fit is plausible but unmeasured. MiSTer `.rbf` releases and the BASIC project's `.bit` files are not Macintosh Artix-7 builds.

The agreed process requires weeks of simulation use before synthesis. Read the [FPGA readiness checklist](docs/FPGA_READINESS.md) before changing that phase. There is intentionally no advertised `make bitstream` command.

## Documentation and code ownership

- [How the system was built](docs/IMPLEMENTATION.md): implementation steps, runtime data paths and high-risk tests.
- [Code origins and project-specific work](docs/CODE_ORIGINS.md): upstream Macintosh/CPU code, JMR reuse and newly written integration.
- [Software and microSD](docs/MICROSD.md): installation workflow and current restrictions.
- [FPGA readiness](docs/FPGA_READINESS.md): blockers, acceptance gates and eventual build sequence.
- [System architecture](system_architecture.md): memory budget, peripherals and board design.
- [Simulation-first plan](docs/simulation-first.md): required pre-synthesis work.
- [Mouse wiring](docs/mouse-wiring.md): proposed physical adapter; no adapter is needed for PC testing.
- [Third-party notices](THIRD_PARTY.md): preserved licenses and local software assets.

`rtl/` contains local integration and adapted modules; `sim/` contains the C++ server, SD model and testbenches. `source/` holds pinned upstream source. `reference/jmr-simulation/` and `board-reference/` preserve existing JMR references, not completed Macintosh board support. `software/` documents preparation folders; generated packages remain local.

The 68000 core, original Macintosh hardware logic, ROM, System/Finder and MacPaint were written by their original authors. This project's contribution is the standalone 128K integration, SD track cache/writeback, simulator/GUI adaptation and verification—not a newly authored CPU or operating system.
