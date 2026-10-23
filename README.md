# Macintosh 128K for the JMR 100T FPGA

An original Macintosh 128K RTL integration for the **XC7A100T-1CSG324C Artix-7 plug card and JMR C3 carrier**, developed first in a PC simulator.

**Two ways to run the original Mac:** use the fast browser emulator for everyday software testing, or the slower RTL GUI to exercise the circuit intended for the FPGA. Both execute original Macintosh code; neither draws a substitute desktop.

**Status — October 22, 2026:** the browser version passes MacPaint draw, save, quit, download, cold boot and reopen in both 128K and 512K modes. MacWrite typing/save/cold-reopen also passes in 128K mode. The FPGA board integration is implemented and has passed place-and-route timing checks. Physical Macintosh operation and RTL application save/reopen are still unaccepted; this is an experimental hardware build, not a hardware release. See [readiness](docs/FPGA_READINESS.md) and [known issues](docs/ISSUES.md).

## Fast browser version

**[▶ Run Macintosh in your browser](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site)** — the original 128K Mac boots automatically; the ROM and boot disk are already selected. No download or local server needed.

![Actual original-ROM Happy Mac startup, with no browser controls](web-emulator/evidence/original-startup.png)

For local use, double-click **Start Macintosh.desktop** (Linux; allow launching if asked), or run the launcher below; opening `index.html` directly or using a generic HTTP server does not provide the local ROM/library endpoints. Keep the launcher terminal open.

```bash
cd /home/jonathan/Macintosh
./run_browser.sh
```

The launcher opens **http://127.0.0.1:8088** automatically. The original 128K Mac boots with its installed ROM and Write & Paint disk. Only the Mac screen is shown. **Disks** and **Downloads** appear when the Mac's own menu bar is visible; they disappear during startup and fullscreen games. Use the computer mouse and keyboard.

Insert a game from **Disks** while the Mac keeps running. Save and quit inside the Mac, then use **Downloads** to save working disks to your computer before closing the page. Reopen a saved image through **Disks → Load disk file…**. Source disks are never overwritten.

**Local folder guide:** `games/` holds the numbered game disks; `disks/` holds startup disks and RTL working copies; `roms/` holds the original ROM; `web-emulator/` holds browser source; `docs/` holds engineering instructions. Generated FPGA/simulator output is in `build/`. Start with [START-HERE.txt](START-HERE.txt). `run_gui.sh` and `GUI.py` launch the much slower circuit simulator, not the browser emulator.

**[Game disks and simple play guide](games/README.md):** five numbered 128K disks, all together in `games/`, including Alice, Lode Runner, Mouse Stampede, Daleks, StuntCopter, Missile and Orion, plus Amazing (launch/menu tested). Use the original-style **Disks** and **Downloads** menus on the Mac display. 128K is the default; the menus use the original Chicago12 typeface.

Add a raw 400K `.dsk` directly to `games/` and open **Disks** again: the local library discovers it automatically. The same discovery runs when packaging the hosted site. Newly added disks still need their own 128K compatibility check.

If you already had the old version open, download any saves and refresh once to receive the corrected disk library and interface. Routine disk changes do not restart the emulator.

![MacPaint drawing reopened after a fresh browser boot](web-emulator/evidence/reopened.png)

This actual test screenshot shows the drawing reopened from a downloaded disk. [Browser instructions, static hosting and source](web-emulator/README.md) explain the HTML/JavaScript/WebAssembly implementation. No RTL simulator is needed. The local server serves the emulator and fixed, validated paths for the installed ROM/software library. Git does not include the original ROM or commercial disk images. Compatible original Mac software is the target, not every later Macintosh application. Dark Castle itself remains untested.

![FPGA board integration](docs/diagrams/board-integration.svg)

The primary hardware target is the owner's repaired **A100T D3 / C3 carrier**. Use the [tested BASIC USB/JTAG procedure, updated for Macintosh](hardware/programming/README.md), [keyboard guide](docs/KEYBOARD_AND_BOARDS.md) and [joystick guide](docs/JOYSTICK.md). The existing joystick is the default hardware mouse input; no mouse purchase is needed for initial bring-up.

## Run the slow FPGA circuit simulator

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
- `disks/MacWrite-1.0-MacPaint-1.0.dsk`: unchanged original raw 409,600-byte MFS System/Finder + Write/Paint source disk. The shared default uses its separately assembled library copy.

```bash
python3 build.py --test-cache
python3 GUI.py --macpaint
```

Additional module tests: `python3 build.py --test-fat32 --test-video --test-mouse --test-audio` checks the card-file mapper, standard VGA bridge, physical PS/2 host and digital audio output. These are component tests; physical interfaces are not yet accepted. Run `python3 scripts/test_board_inputs.py` for UART keyboard, Mac protocol, joystick and programmer checks.

`build.py` creates a **Verilator executable**, not an FPGA bitstream. GHDL translates the original VIA VHDL into Verilog as a simulation frontend; its `--synth` option does not invoke Vivado, target the Artix-7, or produce a `.bit`. Logs remain under `build/`.

ROMs, commercial disks, downloaded archives, local tools, generated binaries and card images are excluded from Git. A clone does not contain runnable Apple software. See [THIRD_PARTY.md](THIRD_PARTY.md) for source and asset notices.

## What is verified in RTL

- Original ROM startup, Happy Mac, welcome screen and Finder desktop.
- Finder disk opening and MacPaint launch through GUI mouse events.
- Writable MacPaint initialization and a visible brush stroke through the simulated input hardware.
- A fresh RTL session saved a drawing; the saved disk reopened correctly in the independent browser emulator. [Evidence and scope](docs/ISSUES.md#fresh-save-and-independent-reopen--october-22-late-evening).
- SD SPI track-cache reads across all five floppy density zones; 73,216 payload bytes checked before write tests.
- GCR encode/decode payload checks, sector writeback, neighboring-byte preservation, reset/readback, and selected SD failure cases.

In RTL, application **save → cold boot → reopen**, MacWrite editing, full keyboard/audio acceptance, disk eject/remount, power-loss recovery and physical ports are not yet verified. Dark Castle requires more RAM and is not part of the 128K acceptance target. Evidence and exact limitations: [simulator status](docs/simulator.md), [test record](docs/evidence/simulation-2026-10-22.json).

## Put software on microSD

The simplest transfer is now **one `BOOT.DSK` file copied to the root of a normal MBR/FAT32 microSD card**, as a normal file copy. Programs, resource forks, System and Finder live inside that image. Double-clicking the Mac's disk in Finder displays the icons inside it; loose PC files are not automatically imported.

```bash
python3 scripts/prepare_microsd.py \
  --image disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output software/microsd-fat32
```

Copy the generated `BOOT.DSK` to the card root and safely eject it. **This prepares software for the experimental board build; physical Macintosh operation is not yet accepted.** The full core now boots Finder from BOOT.DSK on a FAT32 card-image model ([screenshot](docs/evidence/fat32-finder-2026-10-22.png), [test record](docs/evidence/port-components-2026-10-22.json)). The new FAT32 mapper has RTL/SPI tests covering fragmented files, writes, remounts and malformed-card rejection. Build its separate simulator with `python3 build.py --fat32 --test-fat32`; the normal GUI continues to use its raw working image.

See [microSD instructions](docs/MICROSD.md) for the supported layout, simulation commands and image-authoring limits. No physical card is written by the staging tool. Legacy raw-sector staging is explicit with `--raw`.

## Build the experimental FPGA image

```bash
python3 scripts/test_board_inputs.py
python3 build.py --test-cache --test-fat32 --test-video --test-mouse --test-audio
python3 scripts/build_keyboard.py
python3 scripts/build_fpga.py --bitstream
```

Vivado targets **xc7a100tcsg324-1**. The build produces `build/fpga/macintosh_a100t_experimental.bit`, reports and a source/ROM hash manifest. It checks routed setup/hold timing and DRC errors; it never programs hardware. The embedded original ROM makes the bitstream a local asset excluded from Git. See [build evidence and remaining acceptance](docs/FPGA_READINESS.md) before loading it.

The C3 programmer backend is reused, but the Mac needs full keyboard reports rather than BASIC ASCII. Build and select the Mac U3 image explicitly, and restore the preserved BASIC image when returning to BASIC. No hardware has been flashed by this work.

## Documentation and code ownership

- [How the system was built](docs/IMPLEMENTATION.md): implementation steps, runtime data paths and high-risk tests.
- [Code origins and project-specific work](docs/CODE_ORIGINS.md): upstream Macintosh/CPU code, JMR reuse and newly written integration.
- [Software and microSD](docs/MICROSD.md): installation workflow and current restrictions.
- [FPGA readiness](docs/FPGA_READINESS.md): blockers, acceptance gates and eventual build sequence.
- [System architecture](system_architecture.md): memory budget, peripherals and board design.
- [Simulation-first plan](docs/simulation-first.md): required pre-synthesis work.
- [Mouse wiring](docs/mouse-wiring.md): proposed physical adapter; no adapter is needed for PC testing.
- [Third-party notices](THIRD_PARTY.md): preserved licenses and local software assets.

`rtl/` contains local integration and adapted modules; `sim/` contains the C++ server, SD model and testbenches. `source/` holds pinned upstream source. `reference/jmr-simulation/` and `board-reference/` preserve existing JMR references. Active board support is in `rtl/board/` and `constraints/`. `software/` documents preparation folders; generated packages remain local.

The 68000 core, original Macintosh hardware logic, ROM, System/Finder and MacPaint were written by their original authors. This project's contribution is the standalone 128K integration, SD track cache/writeback, simulator/GUI adaptation and verification—not a newly authored CPU or operating system.
