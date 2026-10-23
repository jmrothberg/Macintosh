# Mouse through the joystick connector

> October 22 evening update: board adapters and build scripts are now implemented; experimental implementation checks followed the later `.bit` request. Physical operation and RTL application save/reopen remain unaccepted. See [current status](FPGA_READINESS.md). Fast interactive software testing is available in the browser emulator.

**Status: proposed adapter wiring, checked against carrier schematic/PCB net names; not assembled or electrically tested. The Macintosh PS/2 host RTL now exists with simulated device tests; it is not yet connected in a checked board top.** This is not a plug-in mouse feature of the current BASIC bitstream.

Use a native **PS/2 mouse**, such as the PS/2 version of the Perixx PERIMICE-201 P. A USB mouse with a passive plug adapter is not a substitute unless the mouse itself explicitly supports PS/2.

## Proposed hookup

Use two channels of a bidirectional open-drain level shifter, for example the **SparkFun BOB-12009** module. Its LV side operates from the carrier's 3.3 V; its HV side and the mouse use a regulated 5 V supply. The module translates signal voltages; **it does not generate the 5 V supply**.

![Mouse wiring](diagrams/mouse.svg)

This is an electrical connection diagram, not a connector face/pin-position drawing. Wire by verified pin number and signal label. A socket's solder-side view is mirrored relative to its mating face; do not infer physical positions from the rows in this diagram or from wire colors.

### Carrier J8 connections

- **J8 pin 1 — VDD_IO / 3.3 V:** level-shifter **LV** reference/supply input only. Do not use this to power a nominal 5 V PS/2 mouse.
- **J8 pin 2 — GND:** level-shifter GND, mouse ground and 5 V supply negative share this ground.
- **J8 pin 3 — I2C_SCL:** level-shifter **LV1**; paired **HV1** goes to PS/2 mouse **pin 5, Clock**.
- **J8 pin 4 — I2C_SDA:** level-shifter **LV2**; paired **HV2** goes to PS/2 mouse **pin 1, Data**.
- **Regulated 5 V supply positive:** level-shifter **HV** and PS/2 mouse **pin 4, +5 V**.
- **PS/2 mouse pin 3:** common GND.
- **PS/2 pins 2 and 6:** leave unconnected.
- Unused level-shifter signal channels remain unconnected.

The proposed bench supply is a separate regulated 5 V source with common ground; no unverified carrier 5 V tap is designated. Choose the supply current capability for the exact mouse. Keep the carrier, level shifter and mouse correctly powered together; avoid leaving a powered signal side feeding an unpowered device. Power down before wiring. Never connect 5 V to J8 pin 1, 3 or 4.

A PS/2 socket/breakout and a correctly pinned JST-PH cable are also required. The carrier drawing identifies J8 as a JST **S4B-PH-K-S(LF)(SN)**, 2.00 mm pitch. Check the actual connector, pin-1 marking and cable continuity before use. No new PCB footprint or adapter board has been designed or qualified here.

## Verified carrier and card mapping

The exported carrier schematic and PCB pads agree:

- J8 pin 1: `VDD_IO`.
- J8 pin 2: `GND`.
- J8 pin 3: `I2C_SCL` → M.2 contact **46** → FPGA ball **V12**, bank 14, LVCMOS33.
- J8 pin 4: `I2C_SDA` → M.2 contact **44** → FPGA ball **U12**, bank 14, LVCMOS33.

R45 and R46 are existing **4.7 kΩ pull-ups to VDD_IO** on clock and data. They remain installed. The proposed module adds its own pull-ups; check the combined pull-up resistance, low-state sink current and cable rise time against the actual module/mouse before release. Do not blindly add another pair of pull-ups.

The same signal nets reach **J7 PMOD pins 7 and 8**. Disconnect the joystick and anything driving those PMOD pins while using PS/2. The Macintosh bitstream must disable all I2C transactions on those two pins. They retain their schematic names but carry PS/2, not I2C.

Evidence: [mouse-port.json](evidence/mouse-port.json), the copied [card XDC](../board-reference/constraints/a100t_m2_csg324.xdc), and [card pin map](../board-reference/pcb/a100t_m2_plug_d3_3v3_jtag254/pins.csv). Schematic/PCB net agreement does not establish physical continuity on an assembled board or qualify a connector footprint.

## FPGA behavior required

Both Clock and Data must be **open drain**: drive low or release to high impedance. Never drive either signal high actively. Synchronize/filter inputs and use suitable reset states.

`rtl/board/ps2_mouse_host.sv` implements power-up delay, FF reset, ACK/self-test/ID validation, F4 enable-reporting, three-byte packet assembly, parity checks, synchronized clock/data sampling, and frame/packet/command timeout recovery. Run `python3 build.py --test-mouse`. Its output is the existing 25-bit packet format; only left click maps to the Mac button, and overflow motion is dropped while preserving button state. The board top must still connect its open-drain low-enable ports and run it in the core clock domain. Decode signed X/Y movement and button state, then feed the upstream Macintosh mouse mapper. Start with left click as the Mac's single button; validate coordinate direction and motion scaling, including held-click dragging.

Upstream `rtl/ps2_mouse.v` takes a 25-bit event bus containing status, X, Y and a toggle strobe. It generates the Mac's quadrature outputs and active-low button. Its name does not mean it already implements the electrical PS/2 host. Its current mapping merges all three buttons and its movement accumulation requires review before reuse.

## Bench validation before connection to the FPGA

1. With power removed, verify J8 pin numbers and end-to-end cable continuity. Check there is no connection from the 5 V positive wire to J8's 3.3 V rail.
2. Verify module LV/HV/GND and PS/2 socket pin numbering using the exact module/socket documentation.
3. With all intended supplies present and no FPGA driving the lines, confirm idle high is about 3.3 V on the LV side and about 5 V on the mouse side.
4. Check waveform rise times and low levels with the actual mouse/cable, then test reset, reporting, movement and buttons with the new PS/2 host.
5. Verify Mac desktop motion, single clicks, double clicks and dragging in MacPaint. Do not claim a working mouse until these pass.

Manufacturer references: [Perixx PS/2 mouse option](https://perixx.com/products/perimice-201), [SparkFun BOB-12009](https://www.sparkfun.com/sparkfun-logic-level-converter-bi-directional.html), [SparkFun module source/schematic](https://github.com/sparkfun/Logic_Level_Bidirectional), [Digilent PS/2 reference manual](https://digilent.com/reference/pmod/pmodps2/reference-manual). Protocol electrical mapping: PS/2 pin 1 Data, pin 3 GND, pin 4 supply, pin 5 Clock; pin numbers are not a viewing-orientation drawing.

## Protocol test scope

The C++ device fixture supplies physical clock/data transitions and receives the host command bits. It checks FF/parity/ACK, AA/00, F4/FA, signed motion, left-button release, overflow, bad parity, truncated frames/packets and absent-device retry. Test delays are scaled; this is not analog signal-integrity, actual clock-frequency or physical-mouse qualification. The module is new project code; the Altera university controller was inspected but not copied or added. Protocol references: [Digilent manual](https://digilent.com/reference/_media/pmod:pmod:pmodPS2_rm.pdf) and [University of Toronto controller guide](https://www.eecg.toronto.edu/~pc/courses/241/DE1_SoC_cores/ps2/ps2.html).
