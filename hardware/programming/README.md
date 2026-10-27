# Program the current keyboard/trackball Macintosh

Target: repaired **JMR A100T D3 card on the C3 motherboard**. Current images are in [fpga/](../../fpga/README.md). Keyboard, trackball, boot, MacPaint, the two-drive correction, the five-page help menu and `- Boot` disk selection have been confirmed on this hardware (2026-10-23).

## 1. Keyboard and trackball U3

Skip U3 programming if keyboard and trackball already work. CH9350L hosts USB devices; the programmable Lattice U3 forwards their reports. This programs U3, not the USB host or FTDI EEPROM.

![Program U3 from the motherboard micro-USB](../../docs/program-usb-controller.png)

The wiring in the picture is current. The commands in its black box are old. Use the commands below.

1. Power off, disconnect cables and remove the FPGA card.
2. Connect motherboard USB-C power, turn SW2 on, and connect a normal micro-USB data cable to **CONSOLE + PROGRAM**.
3. Disconnect the external FT2232 JTAG adapter and other FT2232 devices. The checked programmer requires exactly one matching USB device.
4. From the Macintosh project root:

   ```bash
   python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --check
   python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --detect-only
   python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --flash
   ```

The programmer selects `fpga/keyboard-trackball.bit`, verifies the image and source hashes, and checks the Lattice target ID `012ba043`. It uses onboard FTDI channel A (`0`), status pin 4 and 1 MHz. `--check` opens no device; `--detect-only` writes nothing.

Power off before reinstalling the FPGA card. Set **JP1 pins 1–2** for keyboard/trackball input; pins 2–3 select the PC console.

## 2. Power and JTAG wiring

![JTAG wires from the FT2232 adapter to card J3](../../docs/program-fpga-jtag.png)

The wire colors in the picture are current. The bitstream name in its black box is old. Load `fpga/Macintosh.bit`.

With power disconnected, seat the repaired D3 in the C3 M.2 socket. Connect **card J2 pin 1 to motherboard J11 pin 1 (3.3 V)** and **card J2 pin 2 to J11 pin 2 (ground)**. J2 is 3.3 V only. The socket carries the clock/video/input signals but does not power this card.

Connect the external FT2232 adapter’s channel B to card J3:

- J3 pin 1, 3.3 V: leave the adapter’s 3.3 V wire disconnected.
- J3 pin 2, GND → adapter GND.
- J3 pin 3, TCK → BD0.
- J3 pin 4, TMS → BD3.
- J3 pin 5, TDI → BD1.
- J3 pin 6, TDO → BD2.

Disconnect the motherboard micro-USB data cable and other FT2232 adapters while using external JTAG. Keep separate USB-C power connected. No EEPROM setup is required.

## 3. Load the current Artix image

From the Macintosh project root:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
```

Detection must identify the Artix-7 100T, ID `03631093` (leading zero may be omitted). Then load temporarily:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 fpga/Macintosh.bit
```

This is lost on power-off. Once tested, program boot flash with:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f fpga/Macintosh.bit
```

Wait for successful completion before disconnecting power. Power off before moving wires or the card. Never load the Lattice U3 image into Artix or use these custom-board images on Nexys.

## 4. Check keyboard feedback

This checks the console cable. It does not program a chip. The bytes on this port are the keyboard-cable check. The board’s screen is the VGA monitor. To see that same screen on this computer, run `./run_gui.sh` and leave the terminal open. The browser at `http://127.0.0.1:8089/rtl.html` stays connected and shows the screen the circuit is drawing. That page is a second run of the circuit here. The VGA jack remains the board’s own screen.

Unplug the external JTAG adapter so only the motherboard micro-USB is connected to **CONSOLE + PROGRAM**. Power off and move JP1 to pins **2–3**. Pins 1–2 are the keyboard, and the PC receives nothing in that position.

```bash
python3 -m serial.tools.list_ports -v
```

Open the port whose location ends in `.1`. On this machine that is often `/dev/ttyUSB1`:

```bash
python3 -c 'import serial; s=serial.Serial("/dev/ttyUSB1", 115200, timeout=1); print(s.read(64))'
```

Use the port name from the list if it is not `/dev/ttyUSB1`. Channel B of that micro-USB is 115200 8N1. Channel A is the U3 programming side. Power off and put JP1 back on pins 1–2 before using the keyboard.

## 5. Start Macintosh

Prepare the card with `python3 scripts/copy_disks.py`, insert it while powered off, and boot. Leave Write & Paint mounted and use the second slot for games. Save normally to microSD. See [the main README](../../README.md) and [menu instructions](../../docs/FPGA_MENUS.md).

The current images are in [fpga/](../../fpga/README.md). The last board-confirmed Macintosh image from before the Screen menu is [archive/previous-working/Macintosh.bit](../../archive/previous-working/Macintosh.bit).
