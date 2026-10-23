# JMR’s Macintosh

**[Run Macintosh in your browser](https://jmr-macintosh-128k.berry-panda-0208.chatgpt.site/)**

An original Macintosh 128K, running original 68000 software. The fast HTML/JavaScript/WebAssembly emulator lets us try applications and interface ideas quickly. The separate RTL simulator exercises the circuit intended for the FPGA.

![Original Macintosh startup](web-emulator/evidence/original-startup.png)

## Run locally

```bash
cd /home/jonathan/Macintosh
./run_browser.sh
```

Or double-click **Start Macintosh.desktop**. Keep its terminal open. The launcher opens `http://127.0.0.1:8088/`, selects the installed ROM and Write & Paint disk, and boots automatically. Both genuine startup graphics—Happy Mac and Welcome to Macintosh—remain visible for four seconds each. Use this launcher rather than opening HTML files directly.

Use your computer mouse and keyboard. **Disks** inserts software without restarting; eject a game disk in Finder before replacing it. Save and quit inside the Mac, then use **Downloads** to preserve working disk images before closing the browser. Reopen them with **Disks → Load disk file…**. Browser changes do not overwrite the source images.

The browser, the RTL simulator and the microSD copy all read the same files in `disks/`: Write & Paint plus Alice, Lode Runner, Mouse Stampede, Daleks, StuntCopter, Missile, Orion and Amazing. The [play guide](docs/play-guide.md) states each game's test coverage. Add a compatible raw 400K `.dsk` directly to `disks/`; opening Disks refreshes the local catalogue. Hosted changes appear after publication.

## FPGA development

Targets are **Digilent Nexys A7-100T** and the **JMR repaired A100T D3 plug card / C3 carrier**. They need different bitstreams despite using the same Artix-7 part. The joystick provides the initial hardware mouse input.

**Current status:** both board-specific bitstreams are built and pass routed timing/DRC. RTL MacPaint saved a drawing and the final core reopened it after a cold start with an exact pixel match; the saved disk also opens in the fast browser. The native Disks menu also passes actual Finder game insertion, eject and reinsertion on a disposable repaired card. Physical-board acceptance remains pending. [Application evidence](docs/RTL_MACPAINT_ACCEPTANCE.md) · [Build evidence and limits](docs/FPGA_READINESS.md).

The local package is `build/bitstreams/`:

- `Macintosh-Nexys-A7-100T.bit` — Digilent Nexys A7-100T.
- `Macintosh-JMR-A100T-D3.bit` — repaired JMR D3 plug card on C3 carrier.

The folder includes `SHA256SUMS`, source manifests and routed reports. These images are different: select the file for your board. No hardware has been programmed. Generated images contain the installed ROM and are stored in this private repository.

### Program the custom board

Do the little USB controller first, with the FPGA card removed. Then connect the JTAG adapter and load the Artix image. Keyboard and joystick is the default. Keyboard and trackball uses the same cables and a different Artix image. The Nexys board uses its own USB port instead of this wiring. The longer procedure is in [hardware/programming/README.md](hardware/programming/README.md).

![Program U3 from the motherboard micro-USB](docs/program-usb-controller.png)

Power the C3 from USB-C and turn SW2 on. Plug a normal micro-USB data cable into **CONSOLE + PROGRAM**. That one port programs U3. No separate USB-to-TTL adapter is used. Leave the external JTAG adapter unplugged for this step.

Keyboard and joystick, the default:

```bash
cd /home/jonathan/Macintosh
python3 hardware/keyboard/program_keyboard.py --firmware mac-reports --detect-only
python3 hardware/keyboard/program_keyboard.py --firmware mac-reports --flash
```

Keyboard and trackball:

```bash
cd /home/jonathan/Macintosh
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --detect-only
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --flash
```

The first command only checks the chip. `--flash` writes U3. Both U3 images forward the same keyboard and mouse reports. With `mac-reports` already on the chip, the trackball still needs the Artix file below. Power off before seating the FPGA card, and put JP1 on pins 1–2 for the keyboard.

![JTAG wires from the FT2232 adapter to card J3](docs/program-fpga-jtag.png)

Use channel B of the USB FT2232 adapter. Connect BD0 to TCK, BD3 to TMS, BD1 to TDI, and BD2 to TDO. Leave the adapter’s 3.3 V wire off. Card J2 pin 1 goes to motherboard J11 pin 1 (3.3 V), and J2 pin 2 goes to J11 pin 2 (ground). Unplug the motherboard micro-USB while this adapter is plugged in.

```bash
cd /home/jonathan/Macintosh
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
```

`--detect` must show the Artix-7 100T before the load. Keyboard and joystick, the default:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f build/bitstreams/Macintosh-JMR-A100T-D3.bit
```

Keyboard and trackball:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f hardware/keyboard/keybaord_w_trackball/build/Macintosh-JMR-A100T-D3-Trackball.bit
```

`-f` writes the boot flash. That write takes about two minutes. Leave the power on until it finishes. There is a space after `--ftdi-channel 1`.

### Console check

The TX connection is this check, not programming. It uses the same **CONSOLE + PROGRAM** micro-USB. Channel B is the 115200 8N1 serial port. Channel A is the programming side. Unplug the external JTAG adapter so only this cable is connected.

Power off and fit JP1 on pins **2–3** to send the card’s serial line to the PC. Pins 1–2 connect the keyboard, and the PC then receives nothing.

```bash
python3 -m serial.tools.list_ports -v
```

Open the port whose location ends in `.1`. On this machine that is often `/dev/ttyUSB1`:

```bash
python3 -c 'import serial; s=serial.Serial("/dev/ttyUSB1", 115200, timeout=1); print(s.read(64))'
```

Replace the port name if the list shows a different `.1` device. The Macintosh picture is the VGA monitor. This serial check only confirms the console cable. Power off and put JP1 back on pins 1–2 before using the keyboard.

The [completion contract](docs/FPGA_COMPLETION.md) describes the shared browser/RTL experience, actual microSD file discovery, persistent Macintosh saves and the acceptance requirements for both boards. FPGA Downloads is unnecessary because saves already live on SD.

To run the slower circuit simulator:

```bash
./run_gui.sh                 # Finder; same entry point as python3 GUI.py
./run_gui.sh --macpaint      # Start MacPaint
```

This runs Verilator, not the browser emulator. Boot takes tens of minutes, depending on the computer and disk state. Click the display to capture your mouse; Escape or leaving the display releases it. Alt maps to Command, Super/Windows to Option. The simulator card is `disks/write-paint-missile.card.img`, next to the disks. Do not run two sessions against the same file. The default GUI opens the shared browser shell at port 8089 and displays the real RTL raster. Its Disks menu is synthesized RTL, also used on both boards. `--tk` retains the single-image diagnostic window. MacPaint persistence and native Finder disk exchange are verified; see [disk-exchange evidence](docs/RTL_DISK_EXCHANGE_ACCEPTANCE.md) for the repaired-card test scope.

## Copy disks to microSD

With the FPGA stopped, insert the microSD and run:

```bash
python3 scripts/copy_disks.py
```

An empty card is formatted as MBR FAT32, which is the layout the board reads. A card that already has files is left alone. With one FAT32 card mounted, that card is used. When several are mounted, the script asks which one. It copies `disks/` and keeps existing filenames, including saves. Safely eject afterward. The FAT32 controller discovers root-level 400K `.DSK` files and reads their Macintosh volume labels for the native Disks menu. See [microSD details](docs/MICROSD.md).

## Source and builds

The browser uses Mini vMac compiled to WebAssembly, with project-specific JavaScript menus, input handling and library delivery. The RTL uses fx68k and adapted Macintosh peripheral logic, with project-specific SD mapping/cache/writeback, board interfaces and simulation tools. Both execute original software; neither replaces Finder with a drawn imitation.

A clone of this private repository includes the original ROM, installed and working disks, packaged board bitstreams and downloaded source archives. See [browser setup](web-emulator/README.md), [code origins](docs/CODE_ORIGINS.md) and [third-party notices](THIRD_PARTY.md). Vivado and Verilator build intermediates stay out of Git and are recreated by the build scripts.

For RTL builds, install Python 3, Tkinter/Pillow, Verilator, a C++17 compiler, make and GHDL. Vivado is required for FPGA implementation.

```bash
python3 -m unittest discover -s tests -q
python3 build.py --test-cache --test-fat32 --test-video --test-mouse --test-audio
python3 scripts/test_board_inputs.py
python3 scripts/test_iwm.py
python3 scripts/test_media_guard.py
python3 scripts/test_multidisk_cache.py
```

`build.py` produces the simulator, not a bitstream. Board build instructions and release limits are in [FPGA readiness](docs/FPGA_READINESS.md). No build script flashes hardware.

## Folder guide

- `disks/`: the disks used by the browser, simulator and microSD copy, with the simulator card image beside them. The play guide is [docs/play-guide.md](docs/play-guide.md).
- `roms/`: original ROM.
- `web-emulator/`: fast browser interface, WASM, source, tests and visual evidence.
- `rtl/`, `sim/`, `GUI.py`: synthesizable hardware, Verilator backend and circuit GUI.
- `constraints/`, `hardware/`: board pin assignments, USB keyboard setup and programming instructions.
- `scripts/`, `software/`, `tests/`: build/media tools and tests.
- `docs/`: current engineering guides and test evidence.
- `source/`, `reference/`, `board-reference/`: pinned upstream and reused JMR sources.
- `downloads/`: original downloaded archives, tracked in this private repository.
- `build/bitstreams/`: packaged board images. Other `build/` output, `.tools/` and `hosting/` stay local and are not launch locations.

Start with [system architecture](system_architecture.md), [FPGA completion contract](docs/FPGA_COMPLETION.md), [keyboard/boards](docs/KEYBOARD_AND_BOARDS.md), [joystick](docs/JOYSTICK.md), and the [USB and JTAG procedure](hardware/programming/README.md).

The [keyboard and trackball package](hardware/keyboard/keybaord_w_trackball/README.md) has the build for the trackball images used above. Physical USB enumeration remains to be tested.
