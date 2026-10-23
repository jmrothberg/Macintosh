# JMR’s Macintosh

**[Run Macintosh in your browser](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/)**

Original Macintosh 128K software, running either in the fast browser emulator or on the custom **A100T D3 / C3 FPGA with a keyboard and trackball**.

## Current FPGA setup

Everything to program the current hardware is in **[fpga/](fpga/README.md)**:

- **[Macintosh.bit](fpga/Macintosh.bit)** — the Artix FPGA computer, including trackball input, two disk slots and five-page instructions/credits.
- **[keyboard-trackball.bit](fpga/keyboard-trackball.bit)** — the motherboard’s Lattice U3 USB-report forwarder. If your keyboard and trackball already work, leave U3 alone.

The owner has confirmed boot, MacPaint, keyboard/trackball and the corrected disk operation on the custom FPGA. The current image adds the help-menu refinement, which passes simulation and routed timing checks; that menu layout still needs a visual check on the board. These images are for the custom board, not Nexys.

### Load the Macintosh

Use the existing external FT2232 JTAG adapter, channel B. Disconnect the motherboard’s micro-USB data cable while that adapter is connected; keep USB-C power connected. JP1 must be on pins **1–2** for keyboard/trackball input. See the [power, wiring and programming guide](hardware/programming/README.md) for the complete setup.

```bash
cd /home/jonathan/Macintosh
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 fpga/Macintosh.bit
```

The second command is a temporary load. After testing, store the same image in boot flash:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f fpga/Macintosh.bit
```

Do not interrupt a flash write. No project build or test command programs hardware automatically.

### Set up U3 only if needed

Skip this if the keyboard and trackball already work. Otherwise power off and remove the FPGA card, then follow the [U3 procedure](hardware/programming/README.md#1-keyboard-and-trackball-u3).

```bash
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --check
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --detect-only
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --flash
```

`--check` verifies files without accessing USB. The other two commands require the U3 wiring described in the guide. The U3 and Artix images target different chips; never interchange them.

## Prepare and use the microSD

With the FPGA powered off, connect the card to the computer and run:

```bash
python3 scripts/copy_disks.py
```

Follow its prompts, safely eject the card, insert it into the board, then boot. See [microSD instructions](docs/MICROSD.md) for card layout and saved files.

Keep **Write & Paint** mounted in the first slot. Choose a game from **Disks** for the second slot. Quit its application and eject only that game disk in Finder before choosing another. Short hexadecimal `.DSK` filenames on the card are intentional; the menu displays the Macintosh volume names.

Save normally inside Macintosh applications. Changes are written into disk images on the microSD, so the FPGA needs no Downloads menu. Power off before physically removing the card. **Disks → Instructions / credits** opens the five-page help window.

## Run locally

```bash
./run_browser.sh             # Fast HTML/JavaScript/WebAssembly emulator
./run_gui.sh                 # Slower Verilator circuit simulator
```

Or double-click **Start Macintosh.desktop** for the browser. Use the launcher rather than opening HTML files directly. The ROM and Write & Paint startup disk are selected automatically.

In the browser, **Downloads** saves working disk images to your computer; use **Disks → Load disk file…** to reopen them. Save/download before closing or refreshing. Browser disk changes stay separate from the FPGA microSD.

The RTL simulator runs the hardware circuit and is much slower. Its native Disks/help overlay is shared with the FPGA. The browser emulator is useful for quick software and interface experiments, but is not a circuit validation.

## Build the current hardware

```bash
python3 tests/test_native_menu.py
python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream
python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY
```

Use the successful run directory printed by the build. Packaging validates source/image hashes, moves the previous `fpga/` release into `archive/`, and publishes the current images in `fpga/`. To rebuild U3 first, run `bash hardware/keyboard/keybaord_w_trackball/build.sh`. Vivado builds Artix; the OSS CAD suite builds U3. Neither flow accesses a programmer.

## Where things belong

- **`fpga/`** — current programming images, checksums and reports.
- **`archive/`** — superseded releases and recovery material, retained until the new release is confirmed. Not the normal setup path.
- **`hardware/`** — current trackball sources and programming tools.
- **`rtl/`, `sim/`** — shared circuit and simulator sources.
- **`web-emulator/`** — fast browser emulator and interface.
- **`disks/`, `roms/`, `software/`** — Macintosh media and library tools.
- **`docs/`** — operating guides and validation evidence.
- **`build/`** — generated simulator/test output; not a release-selection folder.
- **`source/`, `reference/`, `board-reference/`** — dependencies and technical reference sources.

[Architecture](system_architecture.md) · [FPGA menus and screenshots](docs/FPGA_MENUS.md) · [Code origins](docs/CODE_ORIGINS.md) · [Third-party notices](THIRD_PARTY.md)
