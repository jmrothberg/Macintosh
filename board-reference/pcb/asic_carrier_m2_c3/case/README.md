# C3 carrier case

Everything for the printed case is in this folder. Pull `main` and open this directory.

## Print these

| File | What it is |
|---|---|
| `c3_case_base.stl` | Bottom shell. Floor on the printer bed, open side up. |
| `c3_case_lid.stl` | Lid. Print it flat. |
| `c3_case_reset_button.stl` | Reset plunger. Cap on the bed, shaft up. |

0.2 mm layers, 4 perimeters, about 15% infill, PLA or PETG. No supports.

USB-C, the keyboard jack, VGA, and micro-USB are on one long wall. Audio and the microSD slot are on the opposite wall. The lid has the LED holes, the power-switch slot, and the reset hole.

Screws are not in this folder. Use 4× M3×6 and 4× M3 nuts for the board, and 4× M3×8 and 4× M3 nuts for the lid.

## Board model, if a hole does not line up

| File | What it is |
|---|---|
| `c3_board.step` | Board solids, millimetres. Open this in FreeCAD to measure. |
| `c3_board.glb` | Same solids, for a quick look. |
| `c3_board_assembly.wrl` | Full board, including USB-C, VGA, micro-USB, audio, and the power switch. Keep `c3_board_models/` next to it. |
| `c3_board.wrl` | One-file mesh of the solid parts only. |
| `make_case.py` | Script that wrote the three STLs. The STLs are already built. |

The KiCad board those exports came from is one level up: `../jmr_carrier_c3.kicad_pcb`.
