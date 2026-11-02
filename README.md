# JMR’s Macintosh

**Play:** [open it in the browser](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/). On this computer, from this folder:

```bash
./run_browser.sh
```

**Watch the circuit on this computer.** This is the slow one. Leave the terminal open. The browser stays connected and shows the screen the circuit is drawing.

```bash
./run_gui.sh
```

The page is [http://127.0.0.1:8089/rtl.html](http://127.0.0.1:8089/rtl.html).

**On the board.** The picture comes out of the VGA jack. Program the motherboard first, then flash the FPGA. The steps are under [Initial setup](#initial-setup).

The current 128K image is `fpga/Macintosh.bit`. The working 512K image is `fpga/Macintosh-512k-3.bit`. The last 128K image confirmed on the board, from before the Screen menu, is `archive/previous-working/Macintosh.bit`.

## Initial setup

A new motherboard has an unprogrammed keyboard chip. Do that from the motherboard micro-USB, then flash the FPGA from the JTAG adapter. The two images go into different chips.

### 1. Keyboard and trackball on the motherboard

Skip this if the keyboard and trackball already work. Otherwise power off and remove the FPGA card. Plug USB-C power into the motherboard and a data cable into **CONSOLE + PROGRAM**. Unplug the external JTAG adapter. The picture shows which cables to use. The commands in the black box of the picture are old. Use the commands under the picture.

![Program U3 from the motherboard micro-USB](docs/program-usb-controller.png)

```bash
cd /home/jonathan/Macintosh
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --check
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --detect-only
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --flash
```

`--check` verifies files without accessing USB. `--detect-only` checks that the motherboard USB sees the Lattice chip and writes nothing. `--flash` writes `fpga/keyboard-trackball.bit` and must not be unplugged while it runs. After it finishes, put the FPGA card back and leave JP1 on pins **1–2**.

### 2. Flash the FPGA with JTAG

Leave the FPGA card in the motherboard. USB-C power stays on. Unplug the motherboard micro-USB while the external JTAG adapter is connected. JP1 stays on pins **1–2** for the keyboard and trackball. The picture shows the JTAG wire colors. The bitstream name in the black box of the picture is old. Use `fpga/Macintosh.bit` for 128K, or `fpga/Macintosh-512k-3.bit` for the working 512K machine.

![JTAG wires from the FT2232 adapter to card J3](docs/program-fpga-jtag.png)

The [programming guide](hardware/programming/README.md) has the same pictures, the J2 power wires, and the keyboard console check.

```bash
cd /home/jonathan/Macintosh
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 fpga/Macintosh-512k-3.bit
```

The second command is a temporary load. After testing, store the same image in boot flash:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f fpga/Macintosh-512k-3.bit
```

Do not interrupt a flash write. For the 128K machine, use `fpga/Macintosh.bit` in those two commands. No project build or test command programs hardware automatically.

## Rebuild the printed boards

Copy this whole directory to the other computer. The board files are already in it. Open [board-reference/pcb/README.md](board-reference/pcb/README.md). KiCad's standard libraries must be installed before the projects will open. The custom footprints are inside each board folder.

**C3 motherboard**, the one in use now:

- KiCad project: [board-reference/pcb/asic_carrier_m2_c3/jmr_carrier_c3.kicad_pro](board-reference/pcb/asic_carrier_m2_c3/jmr_carrier_c3.kicad_pro)
- Factory Gerbers: [board-reference/pcb/asic_carrier_m2_c3/manufacturing/JMR_C3_GERBERS.zip](board-reference/pcb/asic_carrier_m2_c3/manufacturing/JMR_C3_GERBERS.zip)
- Parts and placement: [BOM.csv](board-reference/pcb/asic_carrier_m2_c3/manufacturing/assembly/BOM.csv) and [CPL.csv](board-reference/pcb/asic_carrier_m2_c3/manufacturing/assembly/CPL.csv)

**First FPGA card: A100T D4 M.2**, the reorder with the core-power wires corrected. Do not reorder the older D3 card. D3 left the regulator U2 pins 4 and 5 swapped. D4 connects pin 4 to 3.3 V and pin 5 to the feedback divider. J2 on this card is 3.3 V only.

- KiCad project: [board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pro](board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pro)
- Factory Gerbers: [board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/review/JMR_A100T_D4_3V3_U2VIN_gerbers.zip](board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/review/JMR_A100T_D4_3V3_U2VIN_gerbers.zip)
- Parts and placement: [jlc-bom.csv](board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/review/jlc-bom.csv) and [jlc-cpl.csv](board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/review/jlc-cpl.csv)

**Second FPGA card: M2_A200T_64MB D2-A1**, with an **Artix-7 A200T and 64 MB of external HyperRAM** (512 Mbit = 64 MiB). This is a separate, larger card for the same working C3 motherboard, retaining the corrected D4 mating pinout and external 3.3 V power connection. The motherboard and working A100T card remain separate designs.

- **Start here:** [A200T card README](hardware/a200t_m2_hyperram_d2a1/README.md), including renders, KiCad source package, manufacturing files, power details and bring-up limits.
- **Current assembly release:** D2-A1, ordered at JLCPCB for **five fully assembled cards** (paid and awaiting review when checked October 28, 2026), with the impedance workbook and standard manual production-file/placement confirmation. Hardware bring-up remains pending; this is not yet a tested replacement for the working A100T card.

These files make the printed boards. [fpga/Macintosh.bit](fpga/Macintosh.bit) and the programming commands in [Initial setup](#initial-setup) target the **A100T**. The A200T requires its own bitstream and HyperRAM controller integration; its 64 MB is not automatically available to the existing Macintosh image.

## Current FPGA setup

Everything to program the current hardware is in **[fpga/](fpga/README.md)**:

- **[Macintosh.bit](fpga/Macintosh.bit)** — the working 128K Artix computer, including trackball input, two disk slots and five-page instructions/credits. A copy is saved at [archive/previous-working/Macintosh-128k.bit](archive/previous-working/Macintosh-128k.bit).
- **[Macintosh-512k-3.bit](fpga/Macintosh-512k-3.bit)** — the working 512K machine. Disks is the last menu on any menu bar, so Save Games can be chosen inside a game. Screen appears only in Finder. A two-disk boot clears both drives and mounts the next card file. **Disks → Restart with Write & Paint** leaves a game. [Macintosh-512k-2.bit](fpga/Macintosh-512k-2.bit) is the same without Restart.
- **[Macintosh-512k.bit](fpga/Macintosh-512k.bit)** — an earlier 512K machine that boots, but does not run two-disk games: it never inserts the second disk. Screen and Disks also cover an application's last menu. The same file is saved as [archive/previous-working/Macintosh-512k-no-two-disk.bit](archive/previous-working/Macintosh-512k-no-two-disk.bit). The memory layout below applies to both 512K images.
- **[keyboard-trackball.bit](fpga/keyboard-trackball.bit)** — the motherboard’s Lattice U3 USB-report forwarder. If your keyboard and trackball already work, leave U3 alone.

The owner has confirmed boot, MacPaint, keyboard/trackball, the five-page help menu, `- Boot` game disks and disk-list paging on the custom FPGA (2026-10-23). These images are for the custom board, not Nexys. `fpga/Macintosh.bit` is the working 128K file. `fpga/Macintosh-512k-3.bit` is the working 512K file. `fpga/Macintosh-512k.bit` is the earlier 512K file and does not run two-disk games.

### 512K architecture

The chip is an **XC7A100T-1CSG324**. It has **135 block-RAM tiles**. A 512K Macintosh memory, stored 16 bits wide, is **128 of those tiles**. The 64K ROM would be 16 more, and 128 + 16 does not fit. The picture also has to stay in block RAM: the Mac clock writes it and the VGA clock reads it, and lookup-table memory cannot have two clocks.

This image keeps block RAM for those two memories only. The 512K RAM is 128 separate tiles. Each tile stands alone, because pairing them into a cascade made the address pins disagree and the chip would not place. The screen buffer is the other 6 tiles. One half-tile is still used by a small block RAM. That is 134.5 of 135.

The memories that use one clock move into the lookup tables. That is the 64K ROM, the Disks menu plane, the 8 KB floppy-track cache, and the FAT card map. The 128K file is a different build and still keeps those in block RAM. Registers stay near 16,400. The extra memory is lookup-table RAM in the slices.

```mermaid
flowchart TB
  subgraph needed ["RAM plus ROM plus the screen would need 150 tiles"]
    direction LR
    needRam["Macintosh RAM\n128 tiles"]
    needRom["ROM\n16 tiles"]
    needScreen["VGA screen\n6 tiles"]
    needRam --- needRom --- needScreen
  end
  limit["The chip has 135 tiles. That limit cuts through the ROM."]
  needed --> limit
  subgraph built ["What was built"]
    direction LR
    subgraph bram ["Block RAM, 134.5 of 135"]
      ram["Macintosh RAM\n128 separate tiles\n512K"]
      screen["VGA screen\n6 tiles, two clocks"]
      half["Small block RAM\n0.5 tile"]
    end
    subgraph lut ["Lookup-table RAM, 10,342 of 19,000"]
      rom["Macintosh ROM\n64K"]
      menu["Disks menu plane\n512 by 342 bits"]
      cache["Track cache\n8K by 8"]
      fat["FAT card map\n1,824 by 32"]
    end
  end
  limit --> built
```

| Memory | Clock | Where it sits | Size in the 512K image | Block RAM |
| --- | --- | --- | --- | --- |
| Macintosh RAM | Mac | Block RAM | 512K, 256K×16 | 128 tiles |
| VGA screen buffer | Mac write, VGA read | Block RAM | 512×342 pixels | 6 tiles |
| Small block RAM | Mac | Block RAM | one RAMB18 | 0.5 tile |
| Macintosh ROM | Mac | Lookup tables | 64K, 32K×16 | 0 |
| Disks menu plane | Mac | Lookup tables | 512×342 bits | 0 |
| Floppy track cache | Mac | Lookup tables | 8K×8 | 0 |
| FAT card map | Mac | Lookup tables | 1,824×32 | 0 |

Counts are from the routed 512K design, 30 October 2026. Setup slack was 0.750 ns and hold slack was 0.022 ns.

| Resource | On the chip | 128K image | 512K image |
| --- | --- | --- | --- |
| Block RAM tiles | 135 | 64.5 (47.8%) | 134.5 (99.6%) |
| Lookup-table RAM | 19,000 LUTs | 2,058 (10.8%) | 10,342 (54.4%) |
| All lookup tables | 63,400 | 23,411 (36.9%) | 45,149 (71.2%) |
| Slices | 15,850 | 8,645 (54.5%) | 14,624 (92.3%) |
| Registers | 126,800 | 16,334 (12.9%) | 16,437 (13.0%) |
| DSP blocks | 240 | 7 (2.9%) | 7 (2.9%) |
| Bonded pins | 210 | 37 (17.6%) | 37 (17.6%) |
| Clock buffers | 32 | 3 (9.4%) | 3 (9.4%) |
| Clock managers | 6 | 1 (16.7%) | 1 (16.7%) |

Programming commands are in [Initial setup](#initial-setup): the motherboard keyboard first, then the FPGA over JTAG.

## Prepare and use the microSD

With the FPGA powered off, connect the card to the computer and run:

```bash
python3 scripts/copy_disks.py
```

Follow its prompts, safely eject the card, insert it into the board, then boot. See [microSD instructions](docs/MICROSD.md) for card layout and saved files.

Ordinary games go in the second slot: keep **Write & Paint** mounted, choose the game from **Disks**, and eject only that game in Finder before choosing another. `scripts/copy_disks.py` writes the game’s name into the floppy, and the menu adds **- Boot** when that game has to start the Mac. Choosing it restarts onto that disk. The browser menu uses those same words. `BOOT.DSK` on the card stays Write & Paint. On the working 512K image, **Disks → Restart with Write & Paint** leaves a booted game; on the 128K image, power off and on. On the working 512K image, **Disks** stays in the last menu position while a game shows its menu bar, so **Save Games** can be chosen from inside a two-disk game. The Disks list shows twelve names per page; **Next** and **Previous** change pages and highlight when the cursor is over them.

Games that refuse to save onto their own disk need **Save Games** in the second drive *before* the `- Boot` pick. Run `python3 scripts/copy_disks.py` once so that blank disk is on the card. Drive 2 stays mounted across the restart. Short hexadecimal `.DSK` filenames on the card are intentional; the menu displays the Macintosh volume names.

Save normally inside Macintosh applications. Changes are written into disk images on the microSD, so the FPGA needs no Downloads menu. Power off before physically removing the card. **Disks → Instructions / credits** opens the five-page help window.

## See the screen

The Macintosh picture is one 512×342 screen. These are the places it shows up.

**On this computer, fast.** `./run_browser.sh` opens it in the browser. Double-click **Start Macintosh.desktop** for the same page. Use the launcher. Opening the HTML file by itself skips the ROM and the startup disk. This page is Mini vMac, and it starts as a 512K Macintosh.

**On this computer, from the circuit.** `./run_gui.sh` opens `http://127.0.0.1:8089/rtl.html`. Leave the terminal open. That is the connection: the browser keeps asking the circuit for the next frame and draws it in the page, so this computer shows the screen the circuit is drawing, including the Disks menu. The mouse and keyboard in that page go into the circuit. The first boot is slow because every clock of the circuit is simulated. `--tk` draws that same screen in a plain desktop window. The page is the one to use.

**On the board’s monitor.** With `fpga/Macintosh.bit` loaded and the microSD in the card, the VGA jack is that screen. The motherboard micro-USB carries the keyboard-cable check, with JP1 on pins 2–3. It does not carry the picture. The [programming guide](hardware/programming/README.md) has that check.

The FPGA stays 128K. The two pages and the board use the same 64 KiB ROM.

In Finder, **Disks** and **Downloads** are at the top of the screen. They are hidden once a game is running. A disk name is the game’s name. **BOOT** on the file means that game has to start the Macintosh. Both menus show that as **Name - Boot**. A second disk of the same game ends in **2** and is inserted in the other drive. **Downloads** saves the disks from this browser tab; use **Disks → Load disk file…** to reopen one. Save or download before closing or refreshing. Browser disk changes stay separate from the FPGA microSD. The fast page is for playing and for trying the menus. The circuit page is the one that matches the board.

## Rebuild the chip image

Loading the board uses the file already at `fpga/Macintosh.bit`. The commands below make a replacement for that file. They stay on this computer. They do not talk to the JTAG adapter.

**Check the menu.** This runs the Disks and help screens in simulation and stops if those screens fail. It creates no bitstream.

```bash
python3 tests/test_native_menu.py
```

**Make the new chip file.** Vivado turns the circuit into one new `.bit` file. It puts that file in a new time-stamped folder under `hardware/keyboard/keybaord_w_trackball/build/fpga/runs/bitstream/` and prints the folder path. It does not change `fpga/Macintosh.bit`. A failed compile stays in that folder.

```bash
python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream
```

**Copy that new file over `fpga/Macintosh.bit`.** The load command reads `fpga/Macintosh.bit`. The file Vivado just made is sitting in the time-stamped folder, so the board still loads the old one until this copy happens. This command checks the new file, moves the old `fpga/` folder into `archive/`, and copies the new file to `fpga/Macintosh.bit`. `RUN_DIRECTORY` is the folder path the command above printed. Paste that path in place of the words `RUN_DIRECTORY`.

```bash
python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY
```

Make the file first. Copy it only after that command prints a folder and finishes without an error. Copying an older folder would put that older file back into `fpga/Macintosh.bit`.

The small U3 keyboard image is a different chip. Rebuild it, before the Artix file, with `bash hardware/keyboard/keybaord_w_trackball/build.sh`. Vivado makes the Artix file. The OSS CAD suite makes the U3 file. The copy command puts both into `fpga/`.

## Where things belong

- **`fpga/`** — the chip files you can load now, including the 128K image and the 512K image.
- **`web-emulator/`** — the fast play page, and `rtl.html`, the page that shows the circuit’s screen.
- **`rtl/`** and **`sim/`** — the circuit, and the PC program that sends that screen to the browser while `./run_gui.sh` stays open.
- **`scripts/`** and **`tests/`** — the copy-to-SD tool and the checks. Each folder has a README that says what the files are.
- **`disks/`** — the floppy images shared by the FPGA and the browser. A file is the game’s name, plus `BOOT` when that game must start the Mac, or `2` for the second disk of a set. **`DISK_512K/`** — the 512K games. `scripts/copy_disks.py` copies both folders onto the card. **`roms/`** — the Macintosh ROM. **`downloads/`** — the original archives those were built from.
- **`docs/`** — the longer guides. **`hardware/`** — keyboard, trackball, programming steps, and the second FPGA card: [A200T + 64 MB HyperRAM, D2-A1](hardware/a200t_m2_hyperram_d2a1/README.md). D2-A1 is the current manufacturing release; first-board testing remains pending.
- **`constraints/`** — which pin is which wire.
- **`build/`** — leftover output from compiles and tests. Ignore it.
- **`board-reference/pcb/`** — the C3 motherboard and the D4 M.2 card, with the files a factory needs. See [board-reference/pcb/README.md](board-reference/pcb/README.md).
- **`source/`**, **`reference/`** — other people's code we kept. **`archive/previous-working/`** — the last board image from before the Screen menu.

[Architecture](system_architecture.md) · [FPGA menus and screenshots](docs/FPGA_MENUS.md) · [Code origins](docs/CODE_ORIGINS.md) · [Third-party notices](THIRD_PARTY.md)
