Native KiCad files are the source of truth. `selected-parts.json` stores exact purchasing data and as-built footprint positions. `assembly_files.py` exports the five-board BOM/CPL. `export_status_revision.py` exports native plots, then `label_layer_pdf.py` builds the explained layer pages. `audit_interface.py` compares C3 to the preserved ordered C2 board. Routing helpers in this directory are incremental edit utilities. They are not required to open or manufacture the finished board. Historical one-time scripts are isolated in `history/` and must not be rerun as a build pipeline.

## Process for a later board

C3 was finished with KiCad 9.0.8 and Freerouting 2.4.1, then checked with the scripts already in this folder and in `simulation/`. Use those programs. Do not write a replacement autorouter, DRC, or simulator.

The Freerouting run that matches this flow is recorded in `pcb/Draft Boards/a200t_daughtercard_d1/review/routing/v7/freerouting.log`: Freerouting 2.4.1, headless Java (`JAVA_TOOL_OPTIONS=-Djava.awt.headless=true -Xmx5g`), a Specctra `.dsn` in, a `.ses` out. KiCad exports and imports that session with `pcbnew.ExportSpecctraDSN` and `pcbnew.ImportSpecctraSES`. Those two calls are what `history/prepare_routing.py` and `history/import_route.py` use. Copy the calls for a new board. Do not rerun those scripts on the finished C3 files: they also move parts and rewrite rules.

Do this in order:

1. Draw the schematic and the PCB in KiCad. Put clearance, track width, via diameter, and drill in the `.kicad_pro` net classes. C3 signals are 0.15 mm clearance and 0.20 mm tracks, with wider classes for the power nets. A later board keeps its own numbers in its own project file.
2. Draw planes as zones before routing. Freerouting 2.4.1 treats a layer whose copper covers more than half the board as a plane. Lock the short, wide regulator traces in KiCad so the autorouter keeps them. C3 did that for the buck switch nodes.
3. Export the Specctra DSN from that pre-route board. Run the downloaded Freerouting 2.4.1 on it. Import the SES onto the same pre-route board and fill the zones.
4. Accept the copper only when KiCad DRC says so. Read `violations` and `unconnected_items` in the JSON report. `kicad-cli` still exits 0 when that report has violations, unless `--exit-code-violations` is set. Freerouting's own score is not the signoff. The v7 log above finished with nets still open.
5. Run ERC, the schematic-to-PCB pad audit, the manufacturer pin audit, the startup audit, BOM/CPL, and the gerber/plot export. The commands are below. `package_c3.py` only packs a review zip after those reports already exist. It does not route.
6. Run the simulations already recorded in `../simulation/README.md`. That means `run_reset_stress.py`, `sby -f reset.sby`, `sby -f cover.sby`, `check_vga_dac.py`, and `run_impedance.py`, plus `../programming/usb_keyboard/build.sh` and `../programming/test_program_keyboard.py`. OSS CAD Suite is `/home/jonathan/opt/oss-cad-suite/bin`. atlc 4.6.1 and ngspice 45.2 are the solvers named in that README. `run_power_simulations.py` tests an older regulator and is not approval evidence for the TLV761 BOM.

From `pcb/asic_carrier_m2_c3`:

```
kicad-cli sch erc --format json \
  --severity-error --severity-warning --severity-exclusions \
  --exit-code-violations \
  -o review/erc.json jmr_carrier_c3.kicad_sch

kicad-cli sch export netlist --format kicadxml \
  -o review/netlist.xml jmr_carrier_c3.kicad_sch

kicad-cli pcb drc --format json --all-track-errors --schematic-parity \
  --severity-error --severity-warning --severity-exclusions \
  --exit-code-violations \
  -o review/drc.json jmr_carrier_c3.kicad_pcb

python3 source/audit_netlist.py jmr_carrier_c3.kicad_pcb review/netlist.xml review/netlist-audit.json
python3 source/audit_power_pins.py
python3 source/audit_startup.py
python3 source/audit_interface.py
python3 source/assembly_files.py jmr_carrier_c3.kicad_pcb manufacturing/assembly
python3 source/export_status_revision.py
python3 source/label_layer_pdf.py
```

The saved C3 reports are `review/drc.json` and `review/erc.json` from 2026-09-09, KiCad 9.0.8: zero DRC violations, zero unrouted connections, empty schematic parity, zero ERC violations on 15 sheets. `review/RELEASE_CHECKS.md` is the scorecard. A clean report is not a fabricated board and not factory impedance acceptance.
