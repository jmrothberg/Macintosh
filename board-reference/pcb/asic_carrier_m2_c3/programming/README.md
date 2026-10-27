# C3 keyboard programming using a USB cable

![C3 board showing the programming port](../review/final-views/asicboardconsoleprogram.png)

Use **CONSOLE + PROGRAM** at the upper right for the PC data cable, and **USB-C 5 V POWER** at the upper left for board power. The lower-left KEYBOARD JTAG header is not needed for this USB-cable procedure.

The assembler fits the parts and leaves U3 unprogrammed. The owner programs it using the steps below. The new onboard FT2232HL replaces an external JTAG adapter. This feature applies to **C3 only**; the earlier C2 CH340 console cannot perform JTAG.

1. Leave the ASIC card out. Connect USB-C power and turn SW2 on.
2. Connect the existing micro-USB CONSOLE + PROGRAM port to the PC using a data cable.
3. Run `/usr/bin/python3 program_keyboard.py` from this folder. Press **Program keyboard bridge**.
4. Wait for the success message; do not unplug either cable during the write. Turn the board off and disconnect its cables before inserting the ASIC card. Reconnect power, select JP1 pins 1–2 for keyboard input, and test keyboard input on the running computer. U3 retains the configuration in its internal flash.

The application requires Python 3 with Tk and `openFPGALoader`. On Debian/Ubuntu these packages are `python3-tk` and `openfpgaloader`. If USB access is denied, install the distribution's openFPGALoader udev rules and reconnect the cable. Do not run unrelated serial software on FTDI channel A. Channel B is the ASIC console at 115200 baud, 8N1.

Disconnect other FT2232 devices during this operation. Without an EEPROM the bridge has the default 0403:6010 USB identity and no unique serial number. The utility requires one such device, selects its bus/address explicitly, checks for a single LCMXO2-1200HC ID (012ba043), and checks the reviewed image's SHA-256 before writing. A changed USB connection or failed detection stops the write. The ASIC is on neither this JTAG chain nor this programming path.

Advanced command-line use: `python3 program_keyboard.py --detect-only` performs detection; `--cli` performs the checked flash operation. Both use channel A, 1 MHz JTAG and `--status-pin 4` to enable the TDO return buffer. Do not omit that option in a manual command.

The image written into U3 is [`usb_keyboard/keyboard_bridge.bit`](usb_keyboard/keyboard_bridge.bit). Read [`usb_keyboard/README.md`](usb_keyboard/README.md) for the key map, Caps Lock, key repeat, and how Backspace and Esc appear on the monitor. The target keyboard remains PERIBOARD-409. The older `keyboard.bit` is a superseded PS/2 configuration and must not be used. `keyboard_usb.bit` is an earlier larger build that produced no characters on this board; do not write it back over U3.

The application tests validate failure handling using mocked hardware responses; no C3 device has yet been programmed. The protocol simulation validates digital report translation, not USB electrical signaling, oscillator startup or assembled-board operation.

## Copy-and-paste commands on this Linux PC

Install the programmer and GUI dependency once, if missing:

```bash
sudo apt install openfpgaloader python3-tk
```

Then open the supplied application:

```bash
cd /home/jonathan/JMR-BASIC-FPGA-COMPUTER/pcb/asic_carrier_m2_c3/programming
/usr/bin/python3 program_keyboard.py
```

For a terminal-only workflow, with the same cables and power connected:

```bash
/usr/bin/python3 program_keyboard.py --detect-only
/usr/bin/python3 program_keyboard.py --cli
```

The detection command does not write flash. The CLI command first checks the image and target, then writes flash. Use the supplied wrapper rather than guessing an openFPGALoader command: it enables the board's TDO buffer with `--status-pin 4`.

## What gets flashed

U3 is the Lattice keyboard translator. CH9350L handles USB keyboard hosting; U4 FT2232HL connects the PC to U3's JTAG pins on channel A and the ASIC UART on channel B. This procedure does not program the ASIC or update the FTDI bridge. The USB-C port is power only; use the micro-USB port for data. No configuration write happens merely by plugging in a cable.

If no device is found, confirm SW2 is ON, both cables are connected, and the micro-USB cable supports data. If more than one FT2232 device is found, unplug the others. If the target ID or checksum fails, stop and retain the log; do not bypass the checks or substitute the old PS/2 bitstream. For access-denied errors, use the installed programmer's udev rules and reconnect. A successful flash is not yet proof of keyboard compatibility; the running ASIC is needed to observe normal BASIC keyboard input.

[Board image, connectors, LEDs and jumper settings](../docs/OWNER_GUIDE.md)
