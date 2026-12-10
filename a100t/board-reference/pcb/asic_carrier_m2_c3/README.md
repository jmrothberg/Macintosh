# JMR C3 — routed ASIC-only carrier

**C3 fabrication and assembly files have been uploaded to JLCPCB for five assembled ASIC carriers. Payment was left to the owner; production is not yet independently verified.** Native CAD checks reported zero ERC/DRC violations, zero unrouted connections and matching schematic/PCB netlists. Physical operation remains untested.

See the [owner guide](docs/OWNER_GUIDE.md) for connector, LED and jumper descriptions and [USB programming instructions](programming/README.md). 

![C3 populated render with console and programming connector](review/final-views/asicboardconsoleprogram.png)

Current C3 render: CONSOLE + PROGRAM at the upper right, USB-C power at the upper left, and the ASIC socket fitted empty.

## Open these files

- [Current populated-board 3D view](review/final-views/asicboardconsoleprogram.png)
- [Straight top view and labels](review/final-views/board-top.png)
- [Schematic — 15 sheets](review/final-views/schematic.pdf)
- [Four copper layers explained](review/final-views/copper-layers.pdf)
- [Assembly drawing](review/final-views/assembly-top.pdf)
- [Native KiCad project](jmr_carrier_c3.kicad_pro), [PCB](jmr_carrier_c3.kicad_pcb), [schematic](jmr_carrier_c3.kicad_sch)
- [3D-printed case](case/) — STL files, board CAD, and print notes below
- [Check results and remaining qualification](review/RELEASE_CHECKS.md)
- [CAD process for a later board](source/README.md) — KiCad 9.0.8 and Freerouting 2.4.1, in the order C3 used them
- [First-board power-up and functional tests](docs/FIRST_BOARD_TEST.md)

The 166 × 114 mm, four-layer board supports the custom ASIC M.2 card only. It preserves the C2 ASIC socket and external connector wiring. FPGA A100T/A200T cards and HDMI are future revisions, not supported by this order. The socket is fitted empty; the ASIC is soldered to its separate card.

C3 adds cable-only programming of the keyboard CPLD through the micro-USB console connector. It retains POWER, RAILS OK and RESET LEDs and uses fixed core-rail supervisors with a lower release threshold. The jumper diagrams match the current 25 MHz ASIC candidate: neither shunt = 25 MHz; JP2 only = 12.5 MHz; JP3 only = 6.25 MHz; both = 3.125 MHz.

The 3D images show actual component locations, with simplified bodies for some connectors, the isolated supply and oscillator. They are orientation aids, not certified mechanical models.

## 3D-printed case

The printable case for this 166 × 114 mm board is in [case/](case/). Start with [case/README.md](case/README.md), which lists every file. It has not been test-fit on a printed part. The openings were taken from the footprint courtyards and the USB-A datasheet height, so check them against the board CAD below before a final print, and expect to file a hole if a plug is tight.

### Files to print

| File | What it is |
|---|---|
| [case/c3_case_base.stl](case/c3_case_base.stl) | Bottom shell, 192 × 119 × 25 mm |
| [case/c3_case_lid.stl](case/c3_case_lid.stl) | Lid |
| [case/c3_case_reset_button.stl](case/c3_case_reset_button.stl) | Loose plunger for the reset button |

Print the base with the floor on the bed and the open side up. Print the lid flat. Print the plunger with the cap on the bed and the shaft up. Use 0.2 mm layers, 4 perimeters, about 15% infill, PLA or PETG. The wall holes bridge; no supports.

The USB-C, keyboard, VGA, and micro-USB openings are on one long wall. Audio and the microSD finger slot are on the opposite wall. The lid has one hole over each LED (POWER, RAILS OK, RESET, RUN, HALT, TRAP), a finger slot over the power switch, and the round reset hole.

### Hardware

- 4× M3×6 screws and 4× M3 nuts hold the board. Drop a nut into each standoff, set the board USB edge toward the connector wall, and screw down from the top of the board.
- 4× M3×8 screws and 4× M3 nuts hold the lid. Drop a nut into each corner post before the lid goes on.
- Drop the reset plunger into the round lid hole. The cap stays above the lid.

### Board CAD, for checking the fit

The source design is the KiCad board [jmr_carrier_c3.kicad_pcb](jmr_carrier_c3.kicad_pcb), with the component models in [library/3dmodels](library/3dmodels). These exports are the same board, with the origin moved to the USB/VGA corner of the board outline (KiCad coordinates 18 mm, 18 mm):

| File | Use it for |
|---|---|
| [case/c3_board.step](case/c3_board.step) | Measuring in FreeCAD or any STEP tool. Millimetres, Z up. |
| [case/c3_board.glb](case/c3_board.glb) | A quick look in a 3D viewer. Metres, Y up. |
| [case/c3_board_assembly.wrl](case/c3_board_assembly.wrl) | The full set of models we have, including the simplified connector bodies. Open it with [case/c3_board_models](case/c3_board_models/) beside it. |
| [case/c3_board.wrl](case/c3_board.wrl) | One-file mesh of the solid parts only. |

KiCad could not turn the simplified visual models into STEP or GLB solids. Those parts are only in the assembly VRML and the original KiCad board: USB-C (J1), VGA (J3), micro-USB (J4), audio jack (J9), power switch (SW2), the M.2 socket (U5), the GPIO header visual, the isolated supply, the fuse, and the 25 MHz oscillator. Their bodies are simplified stand-ins, not manufacturer mechanical models. The USB keyboard jack (J2), the microSD socket (J5), and the reset button (SW1) are real STEP models and are in `c3_board.step`.

To sit the STEP on the case, both in millimetres with Z up: move the board by **X +12.7, Y +2.6, Z +7.8**. X runs from the USB-C end toward the micro-USB end. Y runs from the USB/VGA wall toward the microSD/audio wall. Z +7.8 puts the bottom of the 1.6 mm board on the standoffs.

In the GLB, X is board X, Z is board Y, and Y is up, all in metres. The same placement is X × 1000 + 12.7, Z × 1000 + 2.6, and Y × 1000 + 7.8, into the case's X, Y, and Z.

`make_case.py` is the script that wrote the three case STLs. The STL files in this folder are already built.

## Existing order and replacement package

The new JLCPCB record is **SMT026090963699-Y4**, filename **JMR_C3_GERBERS_Y4**, batch **W2026091003386721**, for five assembled C3 carriers. Gerbers, BOM, CPL and assembly guide were uploaded. Payment was handed to the owner; payment and manufacture have not been verified. The owner handles cancellation of the previous C2 order **SMT026090763236**; no cancellation is recorded here.

The C3 assembly set specifies **5 boards, 227 fitted positions per board, 76 BOM groups**. R97 is DNP; R9 is a fitted 1.5k minimum-load resistor. The assembler fits the headers and empty M.2 socket; the user installs shunts/screw and programs U3 over USB. No external JTAG adapter or factory custom programming is required.

Use [JMR_C3_JLCPCB_REVIEW.zip](manufacturing/JMR_C3_JLCPCB_REVIEW.zip) as the complete engineering handoff. The separate [Gerber ZIP](manufacturing/JMR_C3_GERBERS.zip), [BOM](manufacturing/assembly/BOM.csv) and [CPL](manufacturing/assembly/CPL.csv) are supplied for the respective upload fields. [Assembly instructions](manufacturing/assembly/READ_ME.md), [fabrication notes](manufacturing/FABRICATION.md) and an [unsent email draft](docs/JLCPCB_REPLY_DRAFT.md) describe the changes.

The checkout specifies JLC04161H-7628, 90-ohm USB differential impedance and filled/capped vias, with all BOM groups matched. The internal final ASIC card/package pad-19 discrepancy remains an engineering qualification item. Power-up, load/temperature margins, shutdown and keyboard operation still require first-article qualification. The replacement TLV76118 uses its specified temperature/load accuracy; the static budget does not qualify transients or the complete assembled board. See the engineering record for the actual limits.

Only `review/final-views` contains current presentation images. Other routing logs and render-only copies are intermediate engineering records. Historical construction scripts in the repository’s `source/history` are not the release build pipeline and are omitted from the manufacturing handoff.
