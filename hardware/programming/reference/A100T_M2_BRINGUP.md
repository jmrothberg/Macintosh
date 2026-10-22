# A100T M.2 plug — bring-up

**Latest corrected design: [A100T D4 M.2](../pcb/a100t_m2_plug_d4_3v3_u2vin/README.md).** Use D4 for new builds. The successful hardware test below was on a manually repaired D3, not a delivered D4.

The 22 mm Artix-7 card seats in the C3 carrier and runs the same BASIC as the Nexys image. On 2026-10-21 a repaired D3 card did this: VGA showed **JMR Level II BASIC**, and a USB keyboard on the carrier typed into it.

| Item | Value |
|---|---|
| Card | `pcb/a100t_m2_plug_d3_3v3_jtag254`, silk `A100T D3 3V3` |
| Part | XC7A100T-1CSG324C |
| Carrier | `pcb/asic_carrier_m2_c3` |
| Bitstream | `build/a100t_m2_plug/jmr_a100t_m2_plug.bit` |
| Tool | `openFPGALoader -c ft2232`, channel B |
| Expected detect | `family artix a7 100t`, idcode `0x3631093` |

`pcb/a100t_m2_plug_d1` is an older 5 V card. Do not use its power or JTAG notes on a D3 or D4 card. Do not load `build/a100t_m2/jmr_a100t_m2.bit` (that file is the wide FGG484 card) or `build/nexys_a7/jmr_nexys_a7.bit`.

## Power

J2 on the plug card is **3.3 V only**. The square pad is pin 1.

| J2 pin | Connect to |
|---|---|
| 1 (square) | C3 J11 pin 1 (3.3 V) |
| 2 | C3 J11 pin 2 (GND) |

The M.2 power fingers on the card are open. The socket does not power the FPGA. J2 does.

Turn the carrier off before seating the card or moving the J2 leads. Both leads go on before the carrier is switched on.

## What the socket is for

JTAG can see the FPGA with the card out of the socket, as long as J2 has 3.3 V. BASIC does not run that way. The carrier supplies the 25 MHz clock on M.2 contact 49. The bitstream turns that into the 30 MHz core and the 25 MHz pixel clock. VGA and the keyboard also go through the socket.

Seat the card, then load or power on.

## JTAG

J3 is a 1×6 pin header, 2.54 mm pitch. With the gold fingers at the bottom, pin 1 is the upper square pad.

| J3 pin | Name | FT2232HL channel B |
|---|---|---|
| 1 | 3.3 V | leave the adapter’s 3.3 V wire off |
| 2 | GND | GND |
| 3 | TCK | BD0 |
| 4 | TMS | BD3 |
| 5 | TDI | BD1 |
| 6 | TDO | BD2 |

Channel B is `--ftdi-channel 1`. The names are also printed on the front of the card. Use an ordinary dual FT2232HL (`0403:6010`). Vivado does not drive this cable. `openFPGALoader` does.

`empty` and `Can't read iSerialNumber` come from a blank EEPROM in the adapter. They do not describe the FPGA.

Plug in one FT2232. If a second one is also attached, the tools open the first match. The USB device number changes every time the adapter is replugged, so leave `--busdev-num` off unless you have just read the number from `lsusb`.

## Software

Build, only when the bitstream is missing or the RTL changed:

```bash
make -C tools/board_flow bit_m2_plug
```

That writes `build/a100t_m2_plug/jmr_a100t_m2_plug.bit`. The file used on 2026-10-21 is the 2026-10-02 build (`7a100tcsg324`, design `top_a100t_m2`).

Test the cable and the FPGA. This writes nothing:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
```

A live chip prints:

```text
index 0:
        idcode 0x3631093
        manufacturer xilinx
        family artix a7 100t
        model  xc7a100
        irlength 6
```

A line that only says the JTAG frequency was set means the cable opened and the FPGA did not answer. Check 3.3 V on J2, the core near 1.0 V, and the channel B wiring.

Load into the FPGA for this power-on only. Switching J2 off clears it:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 \
  build/a100t_m2_plug/jmr_a100t_m2_plug.bit
```

Store it in the W25Q128 on the card so the next power-on loads by itself. The card is already strapped for that. `-f` is the store. Run it while J2 is on and JTAG is still connected:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f \
  build/a100t_m2_plug/jmr_a100t_m2_plug.bit
```

When that finishes, power off, seat the card if it is not already seated, connect J2, and unplug the JTAG jumpers. Power on. BASIC comes up from the flash. JTAG stays in the drawer until you want a different bitstream.

The order that matched the working board: write the flash while detect already sees the Artix, then power off, then seat the card. Loading first and then removing power erases an SRAM load.

## Keyboard and picture

The picture is the carrier VGA connector. The GUI is not on this path. **F9 FPGA-SIM** is the simulator. **F9 BOARD** talks to a Nexys cable and will grab this FT2232 if it is plugged in.

The carrier keyboard program is already in U3. Keys reach the FPGA only when JP1 is bridged:

| JP1 | Use |
|---|---|
| pins 1–2 | keyboard (the silk says `1-2 KBD (DEFAULT)`) |
| pins 2–3 | PC console |
| all three | do not |

The silk names the normal shunt position. The two pins are separate nets until the shunt is fitted. Plug the USB keyboard into the carrier USB-A socket (J2 on the carrier, not J2 on the plug card).

If a scatter of keys stops working, unplug that keyboard and plug it back in. The columns that failed once (`7 8 9 0`, `U I O P`, `J K L M`, and Shift on `7 8 9 0`) came back after a replug. That was the USB keyboard link, not the bitstream.

## D3 regulator, and the D4 reorder

Every assembled D3 card left the factory with U2 (TLV62569) pins 4 and 5 swapped. Pin 4 is the chip’s 3.3 V input and pin 5 is feedback. D3 ties pin 5 to 3.3 V and pin 4 to the divider, so the 1.0 V core stays at 0 V and JTAG sees no FPGA.

The card that runs had those two pins lifted and crossed: the lower inductor-side pin wired to the marked pin (3.3 V), and the upper inductor-side pin wired to the pad the lower pin left. An unrepaired D3 still needs that repair.

Electrically, the hand repair connects **physical U2 pin 4 (VIN) to 3.3 V**
and **physical U2 pin 5 (FB) to the feedback divider**, with both pins lifted
from their original pads. It does not short pins 4 and 5 together or rotate
the chip. On **2026-10-21**, the repaired D3 passed FPGA detection and
programming, boot-flash programming, and the practical system test: **JMR
Level II BASIC ran on VGA and accepted the C3 carrier's USB keyboard input**.
D4 incorporates this same correction in copper. This successful D3 repair
test is not a claim that a manufactured D4 has already been bench-tested.

`pcb/a100t_m2_plug_d4_3v3_u2vin` is the same card with that swap corrected in copper. Its JLCPCB files are `review/JMR_A100T_D4_3V3_U2VIN_gerbers.zip`, `review/jlc-bom.csv`, and `review/jlc-cpl.csv` (0.8 mm, 4 layers, same stack as D3). U2 and U4 stay at the 180° rotation already in the placement file. D4 is ordered as PCB **Y15-10162481A** / PCBA **SMT026102060832-10162481A**, batch **W2026102013247156** (five fabricated, three assembled). On 2026-10-22 production files were downloaded and the corrected copper connectivity checked. No supplier production confirmation was submitted by this chat; check the portal for subsequent owner action. D4 hardware testing remains pending. The D4 folder now includes a `programming/` copy of the bitstream and its commands.
