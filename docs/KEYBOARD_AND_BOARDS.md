# Keyboard preparation and board portability

Updated October 22 evening: the main FPGA receiver, queue and handshake are implemented and digitally tested. U3 report-forwarding firmware builds locally. **Physical Macintosh keyboard acceptance is pending.** The original BASIC programmer backend is reused with an explicit new image selector.

## Build and select the Mac keyboard firmware

```bash
cd /home/jonathan/Macintosh
python3 scripts/test_board_inputs.py
python3 scripts/build_keyboard.py
python3 hardware/keyboard/program_keyboard.py --firmware mac-reports --detect-only
# Only when deliberately programming the prepared C3 U3:
python3 hardware/keyboard/program_keyboard.py --firmware mac-reports --flash
# Restore the preserved BASIC firmware when returning to BASIC:
python3 hardware/keyboard/program_keyboard.py --firmware basic --flash
```

Follow the power/card-removal/adapter procedure below and in the [programming guide](../hardware/programming/README.md). The wrapper verifies source/image manifest, target ID and all original backend checks. U3 uses onboard FT2232 channel A; main Artix JTAG uses the separate external adapter's channel B. No EEPROM setup is added.

`rtl/board/mac_keyboard.sv` parses 115200 8N1 full reports, queues 64 whole reports, compares all held keys, aggregates modifiers, and supplies valid/ready events through `ps2_kbd`. Queue overflow releases delivered keys and records a fault. Rollover retains prior valid state; malformed/partial packets are discarded. No inactivity release is synthesized; real unplug behavior needs bench testing. Mac inquiry tests cover letters, modifier releases and arrow prefixes. Caps Lock and real MacWrite typing remain application acceptance tasks.

The following describes the reused electrical interface and remaining physical acceptance.

## Can we reuse the BASIC keyboard hardware?

Yes, where the motherboard has the same CH9350L → U3 → keyboard UART circuit. The existing BASIC U3 firmware converts USB reports to ASCII and repeats characters. That loses key-up, held modifiers and simultaneous keys. ASCII is sufficient for a limited typing terminal, but not a faithful Macintosh keyboard. We should preserve full reports instead of trying to reconstruct missing state from characters.

The new `hardware/keyboard/c3-mac-reports/keyboard_reports.sv` forwards the CH9350L serial waveform through U3 unchanged. It needs no packet buffering, baud conversion or repeat timer. The destination FPGA must synchronize and decode the UART. The pin constraints preserve the reference U3 pins: clock 4, CH9350 input 11, UART output 13, LVCMOS33. These are **MachXO2 pins**, not Artix pins. The module has no USB implementation: CH9350L remains the USB host.

This source is deliberately separate from the preserved BASIC firmware. Once eventually flashed, report mode will no longer produce BASIC characters. Restore the checked BASIC image to return to the old behavior. The new local report image is experimental; commands above explicitly select it.

## Copied programming program and instructions

The exact existing files are in `hardware/keyboard/c3-basic-reference/`, with SHA-256 hashes and source commit in `hardware/keyboard/provenance.json`. Its programmer is unchanged and still accepts **only the existing BASIC image**. Its README is an archival copy, including old paths, relative image links and historical status text; use the local instructions here for this project. The existing image is copied locally but ignored by Git. A fresh clone must obtain that matching image separately; the programmer refuses a missing or different image.

For the **matching C3 board only**, the original procedure is:

1. Power off, disconnect cables and remove the plug-in computer card before beginning. The source procedure specifies removing the ASIC card; do not infer compatibility with another carrier from connector shape.
2. Connect USB-C 5 V power, switch SW2 on, then connect a micro-USB data cable to CONSOLE + PROGRAM. USB-C is power only.
3. Use Python with Tk and openFPGALoader. Disconnect other FT2232 devices so the wrapper can identify exactly one device.
4. Launch the copied application when intentionally restoring BASIC firmware:

   ```bash
   cd /home/jonathan/Macintosh/hardware/keyboard/c3-basic-reference
   python3 program_keyboard.py --detect-only
   python3 program_keyboard.py
   ```

   Detection does not flash. The GUI's **Program keyboard bridge** button does flash BASIC firmware; it is not needed for current Macintosh simulation. The wrapper checks the image checksum, one LCMXO2-1200HC ID `012ba043`, and the USB address. It uses FTDI channel A, 1 MHz JTAG and `--status-pin 4` for the TDO buffer. Preserve these checks.
5. After successful programming, power off and disconnect before reinstalling the appropriate computer card. On the matching C3, JP1 pins 1–2 select keyboard input; pins 2–3 select PC console. Never bridge all three.

Do not use the older `keyboard_usb.bit` or `keyboard.bit`. Use `scripts/build_keyboard.py` for the separate Mac image; the archived `build.sh` targets BASIC. A rebuilt image is not automatically accepted by the checksum-pinned programmer.

## Full-report interface in the main FPGA

The existing BASIC parser recognizes `57 AB 01` followed by an eight-byte boot keyboard report: modifier byte, reserved byte and six key usages. It also recognizes `57 AB 80` followed by indicator status. This is evidence from the existing source, **not a complete validation of every CH9350 packet type or disconnect behavior**. Capture real board traffic before accepting the receiver.

The implemented chain is:

```text
USB keyboard → CH9350L USB host → U3 report forwarding
             → 3.3 V UART, 115200 8N1 → FPGA UART/parser
             → report-state comparison → queued down/up events
             → existing ps2_kbd Mac protocol bridge → VIA → 68000
```

The receiver implements start/stop validation, packet resynchronization, partial-packet timeout, rollover handling and reset/overflow releases. Real disconnect packet behavior remains to be captured. Do not synthesize releases just because a held key has generated no new packets; idle can mean a legitimately held key. Compare all six key slots as a set, not just the first slot, and preserve modifier transitions. Repeated identical reports must not create repeated down events; the Mac handles repeat.

The core already takes an 11-bit decoded event: bit 10 changes per event, bit 9 is down/up, bit 8 is extended, bits 7–0 are PS/2 set-2 code. This is an internal encoding; the physical keyboard does not need to be PS/2. Preserve the GUI convention: Alt maps to Mac Command, Super/Windows to Option, Shift to Shift. The original keyboard has no Control key; the imported mapping leaves Control and many modern keys unmapped. Both physical Shift keys must aggregate into one Mac Shift state so releasing one does not release the other. Apply the same rule to duplicate Command/Option keys.

The original bridge had one pending slot and could discard events while busy. The optional `STREAM_INPUT` mode now acknowledges acceptance and holds the UART queue until the Mac protocol can take another event, including the two-part arrow sequence. Default legacy toggle mode remains for the existing GUI. Caps Lock behavior and full MacWrite typing/save still need application acceptance.

## Motherboards and development boards

Keep the Macintosh CPU, memory, disk mapper and guest software common. Change the outer board wrapper for oscillator/reset, pin assignments, VGA/audio, SD wiring and keyboard/mouse electrical interfaces.

The owner has confirmed the intended board is the already-working BASIC FPGA hardware. The newer BASIC bring-up record identifies it as the **repaired A100T D3 on the C3 carrier**, tested with VGA, USB keyboard, JTAG and boot flash on October 21, 2026. This resolves the earlier uncertainty caused by the older ASIC-only owner guide. Use [the copied and updated setup/JTAG guide](../hardware/programming/README.md). Its external FT2232 channel B FPGA path is distinct from the carrier's onboard channel A U3 programmer. A manufactured D4 remains untested.

For a standard FPGA development board, select its input front end after identifying the exact model:

- An existing USB keyboard host or PS/2 translator can supply decoded key events through its documented interface.
- A USB connector used for programming or USB-to-UART is not automatically a keyboard host.
- For early bench testing, a PC may supply **key events** over a board's 3.3 V UART, with a defined framed protocol and buffering; ordinary terminal ASCII loses the same state as the BASIC bridge. This host tool is not yet implemented.
- Alternatively, a compatible external keyboard host can supply full reports to the shared receiver. Check voltage and pinout before connection; do not feed RS-232 or 5 V logic into Artix I/O.

The primary board is now identified as the owner’s repaired A100T D3/C3 setup. Any additional commercial development board would need its own identified model and pin file. Do not connect two UART transmitters to the same FPGA input.

## Validation and remaining gates

`tb_keyboard_reports.sv` checks forwarding of every byte value, idle, break and partial framing independently of the U3 clock phase. This proves only the digital forwarding module. The copied programmer tests use mocks and never touch USB hardware. They do not prove a new board can be programmed.

Still required: ROM-level typing/shortcuts and Caps Lock acceptance, MacWrite save/reopen, real UART captures including unplug/replug, and physical keyboard testing. The requested multi-week simulation soak has not been completed. Experimental build success does not establish physical acceptance.
