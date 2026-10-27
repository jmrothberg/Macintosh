# Boards you can rebuild from this download

This directory contains the C3 motherboard and working A100T D4 card. Both were copied from the JMR BASIC project so this directory stands alone.

**Motherboard, the one in use: C3.** `asic_carrier_m2_c3/`

Open `jmr_carrier_c3.kicad_pro` in KiCad to change it. KiCad's own standard libraries still have to be installed. The custom footprints are in each board's `library/` folder. To order it as built, send `manufacturing/JMR_C3_GERBERS.zip` plus `manufacturing/assembly/BOM.csv` and `manufacturing/assembly/CPL.csv`. The board is 166 × 114 mm, four layers. USB-C is power. The micro-USB port is CONSOLE + PROGRAM. The M.2 socket takes the FPGA card. The socket does not power that card.

**FPGA card, power wiring corrected: D4.** `a100t_m2_plug_d4_3v3_u2vin/`

This is the M.2 card to reorder. D3 had the core regulator U2 pins 4 and 5 swapped, so the 1.0 V rail stayed off until those pins were rewired by hand. D4 connects U2 pin 4 (VIN) to 3.3 V and pin 5 (FB) to the feedback divider. Open `jmr_a100t_m2_plug.kicad_pro`. To order it, send `review/JMR_A100T_D4_3V3_U2VIN_gerbers.zip` plus `review/jlc-bom.csv` and `review/jlc-cpl.csv`. J2 is 3.3 V only. Do not connect 5 V.

The folder `a100t_m2_plug_d3_3v3_jtag254/` in this tree is only a pin list of the earlier card. Do not order that board.

These files build the printed boards. They do not build the Macintosh chip file. That file is `fpga/Macintosh.bit`.

There is also a **second FPGA card: A200T with 64 MB of HyperRAM** (64 MiB). Its current manufacturing release is [D2-A1](../../hardware/a200t_m2_hyperram_d2a1/README.md), prepared for five assembled cards at JLCPCB. It preserves the corrected D4 connector pinout and external 3.3 V feed for this motherboard. First-board testing and A200T firmware integration remain pending. The `fpga/Macintosh.bit` image above is for the A100T only. D1 and D2 are historical A200T revisions; use the D2-A1 README and matching packages.
