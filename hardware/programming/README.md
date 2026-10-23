# Set up the tested JMR board and program it

Updated October 22, 2026. Target: **the owner's working, repaired A100T D3 3V3 card (XC7A100T-1CSG324C) on the C3 carrier**. The BASIC bring-up record reports successful JTAG detection, FPGA loading, W25Q128 boot-flash programming, VGA BASIC and carrier USB keyboard input on October 21. The owner confirms this setup works. This is tested BASIC hardware, not an unknown development board.

The corrected D4 design retains the FPGA pin map but its manufactured hardware has not yet been bench-tested. Older D1 5 V instructions do not apply. Retain the existing repair on the working D3; an unrepaired D3 has a regulator pin error described in the archived bring-up record.

## 1. USB keyboard setup: existing carrier program

The three chips have different jobs: CH9350L hosts the USB keyboard; U3 LCMXO2-1200HC translates reports; U4 FT2232HL provides the carrier's USB programming/console connection. The existing setup programs **U3**, not the CH9350L or FTDI EEPROM. Your working board already has this program; do not reflash it merely to run BASIC again.

To restore the tested BASIC keyboard program when needed:

1. Turn power off, disconnect cables and remove the FPGA card before programming the carrier keyboard translator.
2. Connect carrier USB-C 5 V power, turn SW2 on, and connect a micro-USB data cable to **CONSOLE + PROGRAM**. USB-C is power only.
3. Disconnect the external FPGA FT2232 adapter and any other FT2232 devices. The carrier utility requires exactly one `0403:6010` device.
4. With Python Tk and openFPGALoader installed, run:

   ```bash
   cd /home/jonathan/Macintosh/hardware/keyboard/c3-basic-reference
   python3 program_keyboard.py --detect-only
   python3 program_keyboard.py
   ```

   Detection writes nothing. In the GUI, **Program keyboard bridge** writes the checksum-pinned BASIC keyboard image. The wrapper uses FTDI **channel A (`0`)**, 1 MHz and `--status-pin 4`, checks the single Lattice ID `012ba043`, and rechecks USB identity before writing. Keep those checks intact.
5. After success, turn off and disconnect power before reinstalling the FPGA card. Fit carrier JP1 **pins 1–2** for keyboard input. Plug the keyboard into the carrier USB-A keyboard socket. Pins 2–3 select PC console; never bridge all three.

The copied local image is `../keyboard/c3-basic-reference/usb_keyboard/keyboard_bridge.bit`. It is ignored by Git; on a fresh clone supply the matching existing image before using the programmer. Do not substitute the older `keyboard_usb.bit` or `keyboard.bit`.

The Macintosh full-report firmware is separate and builds with `python3 scripts/build_keyboard.py` from the project root. Digital receiver/forwarder tests pass; physical Macintosh keyboard acceptance remains pending. Use the checked selector in [keyboard preparation](../../docs/KEYBOARD_AND_BOARDS.md) and preserve the BASIC recovery image.

## 2. Power and seat the FPGA card

With power disconnected, seat the repaired D3 in the C3 M.2 socket. Connect **card J2 pin 1 (square) to carrier J11 pin 1, 3.3 V**, and **card J2 pin 2 to carrier J11 pin 2, GND**. Card J2 is **3.3 V only**, not the carrier's 5 V USB power input. Do not connect 5 V there.

The socket does not power this card: J2 supplies power. The socket carries the carrier's 25 MHz clock, video and keyboard signals. An unseated powered card can answer JTAG but cannot run the complete BASIC computer. Turn off before moving the card or any power lead.

## 3. External USB adapter and FPGA JTAG

Use the same ordinary dual FT2232HL adapter that worked with BASIC. This is **separate from the onboard carrier USB keyboard-programming path**. Connect external adapter channel B to the card's J3 1×6 header. With gold fingers down, J3 pin 1 is the upper square pad:

- J3 pin 1: 3.3 V — leave the adapter's 3.3 V wire disconnected.
- J3 pin 2: GND → adapter GND.
- J3 pin 3: TCK → BD0.
- J3 pin 4: TMS → BD3.
- J3 pin 5: TDI → BD1.
- J3 pin 6: TDO → BD2.

Use FTDI **channel B (`1`)** with openFPGALoader. The working procedure needs no EEPROM setup; `empty` or `Can't read iSerialNumber` can describe the adapter's blank EEPROM, not a failed FPGA. Vivado builds the image, but this ordinary adapter is driven by openFPGALoader.

Disconnect the carrier micro-USB data cable and other FT2232 adapters during these commands so only the intended external adapter is selectable. Keep the carrier's separate USB-C power connected. USB device addresses change after reconnecting; do not reuse an old `--busdev-num` value. Do not use the BASIC GUI's F9 BOARD action, which targets another board flow and may grab this adapter.

Detect without writing:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
```

Expect exactly the Artix-7 100T target, ID `0x3631093` (leading zero optional), family `artix a7 100t`, model `xc7a100`. Merely reporting a JTAG frequency is not successful detection. Resolve power/wiring if the FPGA does not answer.

## 4. Load the preserved working BASIC image

A local recovery copy is provided with its checksum in `provenance.json`. It is copied from the working BASIC build, not rebuilt here. Bitstreams remain excluded from Git; keep the original BASIC project and obtain this exact image separately on a new clone.

```bash
cd /home/jonathan/Macintosh/hardware/programming
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 basic-recovery/jmr_a100t_m2_plug.bit
```

This loads **volatile FPGA configuration**. It is lost when power is removed. To deliberately store this same BASIC image in the card's W25Q128 boot flash instead:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f basic-recovery/jmr_a100t_m2_plug.bit
```

`-f` changes persistent boot firmware. After success, switch power off before removing JTAG leads, then power on with the card seated and J2 connected. BASIC should appear on VGA and accept keyboard input with JP1 on 1–2. A volatile load followed by power-off does not persist.

Do not substitute the wide FGG484 `jmr_a100t_m2.bit` or Nexys bitstream. The correct existing file is `jmr_a100t_m2_plug.bit` for CSG324.

## 5. What changes for Macintosh

The proven power, adapter, JTAG wiring and openFPGALoader path are reusable. Macintosh requires its own correctly constrained CSG324 image and full-report keyboard support. It does **not** require redesigning this tested board merely because the application is Macintosh.

Build the selected Macintosh board image and inspect its reports first:

```bash
cd /home/jonathan/Macintosh
python3 scripts/build_fpga.py --board jmr --bitstream
# Temporary configuration only, when intentionally beginning bench acceptance:
# Set BIT_FILE to the exact JMR .bit path printed by the successful build.
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 "$BIT_FILE"
```

Use the target-detection and physical setup steps above first. This command omits `-f`, so it preserves the existing BASIC boot flash. Power cycling restores the persistent image. The Macintosh image embeds your local ROM; it is not committed. Physical Macintosh behavior and RTL application save/reopen remain unaccepted. Use a dedicated test microSD with root `BOOT.DSK`, not valuable sole-copy data.

Macintosh also needs the separate U3 report image. See [keyboard build/selection](../../docs/KEYBOARD_AND_BOARDS.md). Returning to BASIC requires restoring its ASCII U3 firmware. No USB setup, EEPROM write, FPGA load or persistent flash write was performed by this work.

## Sources and historical copies

`reference/A100T_M2_BRINGUP.md` and `reference/D4_PROGRAMMING.md` are exact source snapshots; their relative links and repository-root paths refer to the BASIC repository. `provenance.json` records paths, source HEAD and file hashes. The original successful hardware record and the owner's confirmation establish BASIC hardware status; this guide does not extend that evidence to Macintosh operation or a manufactured D4.
