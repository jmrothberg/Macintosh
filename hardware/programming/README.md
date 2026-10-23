# Program the current keyboard/trackball Macintosh

Target: repaired **JMR A100T D3 card on the C3 motherboard**. Current images are in [fpga/](../../fpga/README.md). Keyboard, trackball, boot, MacPaint and the two-drive correction have been reported working on this hardware. The latest five-page help layout still needs a visual board check.

## 1. Keyboard and trackball U3

Skip U3 programming if keyboard and trackball already work. CH9350L hosts USB devices; the programmable Lattice U3 forwards their reports. This programs U3, not the USB host or FTDI EEPROM.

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

## 4. Start Macintosh

Prepare the card with `python3 scripts/copy_disks.py`, insert it while powered off, and boot. Leave Write & Paint mounted and use the second slot for games. Save normally to microSD. See [the main README](../../README.md) and [menu instructions](../../docs/FPGA_MENUS.md).

Superseded firmware and recovery instructions are isolated in [archive/](../../archive/README.md).
