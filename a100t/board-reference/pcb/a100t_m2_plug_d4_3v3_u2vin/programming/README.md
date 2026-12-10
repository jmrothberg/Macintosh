# Program the A100T D4 M.2 card

`jmr_a100t_m2_plug.bit` is a local copy of the existing
`build/a100t_m2_plug/jmr_a100t_m2_plug.bit`, built on 2026-10-02 for
XC7A100T-CSG324. This image ran on a repaired D3 on 2026-10-21; D4 hardware
testing remains pending. The D4 copper repair does not change the FPGA pin map.

Use the repository-root [bring-up guide](../../../docs/A100T_M2_BRINGUP.md)
for power, FT2232HL channel B wiring, VGA and keyboard instructions. Install
`openFPGALoader` separately on the programming computer; it is not bundled here.

From this `programming` directory, with the board correctly powered at 3.3 V:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --detect
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 jmr_a100t_m2_plug.bit
```

The second command loads volatile FPGA memory. To write the card's boot flash:

```bash
openFPGALoader -c ft2232 --ftdi-channel 1 --fpga-part xc7a100tcsg324 -f jmr_a100t_m2_plug.bit
```

The C3 carrier provides the clock, keyboard and VGA through the seated M.2
connector. An SRAM load is lost when power is removed. For normal keyboard
operation fit the C3 JP1 shunt on pins 1–2. Disconnect power before moving leads.

To rebuild from source, run from the repository root:

```bash
make -C tools/board_flow bit_m2_plug
```

Build inputs include `tools/board_flow/vivado_build_a100t_m2_csg324.tcl`,
`constraints/a100t_m2_csg324.xdc` and the repository RTL. Vivado is required
for rebuilding. After a deliberate firmware update, refresh this copy and
the local file manifest; do not silently replace the recorded working image.
