# Nexys A7-100T target preparation

This target is prepared for the Nexys A7-100T, part `xc7a100tcsg324-1`. Both board targets pass synthesis and routed timing/DRC; physical Macintosh board acceptance remains pending. Do not treat the working BASIC bitstream as Macintosh validation. Complete simulator/storage acceptance before generating a new bitstream.

The target uses the BASIC project's tested pin assignments from `constraints/nexys_a7_100t.xdc`. The Macintosh-specific XDC retains only connected ports and uses its own timing constraints. A100T/JMR remains the default target.

- 100 MHz oscillator at E3; MMCM VCO 650 MHz, Macintosh core 32.5 MHz, VGA pixel clock 25 MHz. Center button resets; reset deassertion is synchronized independently in both domains.
- Nexys PIC24 USB keyboard bridge feeds PS/2 on F4/B2. Plug a compatible USB keyboard into the board's USB host socket. This is the board's existing PS/2 bridge, not the custom motherboard CH9350 UART forwarding firmware. Both adapters produce the same acknowledged set-2 make/break event stream for the Macintosh core.
- NULLLAB I2C joystick connects to Pmod JB: JB1/D14 SCL, JB2/F16 SDA, 3.3 V and ground. It drives the existing Macintosh mouse adapter.
- Built-in VGA and microSD slot use the tested BASIC pinmap. SD_RESET E2 is held low to power the slot. SD MISO has a pull-up.
- Audio A11 is open drain (low/high-impedance); D12 enables the amplifier. No push-pull high output is used.
- LED0: clocks/reset released. LED1: cache and joystick ready. LED2: keyboard/joystick/storage fault or stopped CPU.

## Build selection

After simulator/storage acceptance, use:

```bash
python3 scripts/build_fpga.py --board nexys
python3 scripts/build_fpga.py --board nexys --implement
python3 scripts/build_fpga.py --board nexys --bitstream
```

These commands only create local outputs and never program hardware. Every invocation writes a new timestamped run directory under `build/fpga-nexys/runs/<stage>/` or `build/fpga/runs/<stage>/`. Existing bits, reports and manifests are preserved. Bitstream filenames are `macintosh_nexys_experimental.bit` and `macintosh_a100t_experimental.bit` respectively. The exact run/log path is printed. Build manifests identify the selected board. Source changes during a build invalidate its success marker. Bitstream generation also requires implementation timing and DRC gates.

## Temporary JTAG test

Use the board’s existing programming USB connection and normal powered setup. The installed `openFPGALoader --list-boards` includes `nexys_a7_100`. When intentionally beginning bench acceptance, detect the target first, then load only the Nexys image:

```bash
cd /home/jonathan/Macintosh
openFPGALoader -b nexys_a7_100 --detect
openFPGALoader -b nexys_a7_100 -m build/bitstreams/Macintosh-Nexys-A7-100T.bit
```

The `-m` option selects volatile FPGA SRAM. Do not add `-f`: that selects persistent flash. Power cycling restores the existing boot image. These commands are instructions, not a record of a hardware test; no board was programmed by this work. Use a dedicated prepared test card and the wiring above.

## Keyboard acceptance

The receiver is a new framed/event-queue implementation informed by BASIC `rtl/phys/ps2_rx.sv`. It validates start/odd-parity/stop, times out partial frames, decodes E0/F0, skips Pause and PrintScreen fake shifts, and queues 64 events under downstream backpressure. Queue overflow sets a sticky fault; reset to recover rather than continuing with potentially lost release events. This is not hardware flow control on the PS/2 wire.

```bash
verilator --cc --exe --build -Wno-fatal --top-module mac_ps2_keyboard \
  --Mdir /tmp/mac-ps2-test rtl/board/mac_ps2_keyboard.sv \
  "$PWD/sim/test_ps2_keyboard.cpp"
/tmp/mac-ps2-test/Vmac_ps2_keyboard
```

Observed PASS: serial make/break, extended make/break, stable queued head while stalled, sixteen queued events in order, and corrupt parity rejection followed by a valid frame. No physical keyboard or joystick test has been performed on this Macintosh target.

## Routed implementation

The shared native-menu/two-drive source passes implementation on Nexys with 19,288 LUTs, 15,410 registers and 64.5 block RAM tiles. Worst setup slack is +0.696 ns and hold slack +0.044 ns. There are no DRC errors or unconstrained internal endpoints; eleven DSP pipelining advisories remain. These are source-specific implementation results, not physical testing.

[Two-board evidence](evidence/two-board-implementation.json) records the complete source hashes and local report paths. The local package is `build/bitstreams/Macintosh-Nexys-A7-100T.bit`, with matching reports and checksums. RTL MacPaint persistence passes; full guest game eject/reinsert and physical-board acceptance remain separate checks.
