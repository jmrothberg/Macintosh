# A100T D4 M.2 — latest corrected revision

**Use this directory for the current A100T M.2 daughtercard.** As of
2026-10-22, **D4-3V3-U2VIN is the latest corrected design and manufacturing
package**. D3 and earlier directories are historical; do not reorder them.
This board is separate from the KU5P motherboard and stackable module.

D4 fixes the D3 core-regulator wiring: **U2 pin 4 (VIN) connects to 3.3 V;
pin 5 (FB) connects to the feedback divider**. Component positions, pad
geometry and outline were preserved. This is a copper correction, not a
component rotation change. The native board is the design source of truth.

## Where the files are

- `jmr_a100t_m2_plug.kicad_pro`, `.kicad_pcb`, `.kicad_sch`: native KiCad
  project, routed board and schematic.
- `plug.kicad_sym`, `sym-lib-table`, `fp-lib-table`, `library/`: local symbols,
  footprint mappings and custom footprints. The M.2 footprint is now copied
  locally; its mapping no longer depends on a Draft Boards directory.
  KiCad's standard libraries are still required. Some inherited library names
  contain D2/D3; those names do not make this routed board an older revision.
- `review/JMR_A100T_D4_3V3_U2VIN_gerbers.zip`: submitted D4 fabrication ZIP.
- `review/jlc-bom.csv` and `review/jlc-cpl.csv`: submitted supplier BOM and
  placement file; **49 assembly positions, both sides, including J2/J3**.
- `review/gerbers/`: individual exported Gerbers and drill file.
- `review/bom.csv`, `review/cpl.csv`, `review/quote-parts.json`: native exports
  and purchasing selections. Do not substitute the native CPL for the supplier CPL.
- `review/full-drc.json`, `review/erc.json`, `review/u2-eco-audit.json`:
  saved CAD and D3-to-D4 correction evidence. These dated audit snapshots
  contain historical order-status text; current status is below.
- `review/assembly-front.svg`, `review/assembly-back.svg`: assembly plots.
  These do not substitute for final supplier placement approval or a complete
  manufacturer-dimension footprint audit.
- `review/production_y15_2026-10-22/`: downloaded JLCPCB production ZIP,
  original/processed copper images, connectivity results, download comparison,
  review script and pending-confirmation screenshot.
- `programming/jmr_a100t_m2_plug.bit`: local copy of the CSG324 BASIC image.
  See [programming/README.md](programming/README.md) for detect/load/flash commands.
- [CONNECTIONS.txt](CONNECTIONS.txt): D4 power and JTAG wiring.
- [REORDER.txt](REORDER.txt): the three manufacturing files and order identifiers.
- `source/`: supporting schematic, purchasing and ECO-audit scripts. The ECO
  audit requires the preserved sibling D3 directory. Export scripts can overwrite
  review evidence; do not run them over the frozen submitted files casually.

## Existing order and review status

JLCPCB batch **W2026102013247156**:

- PCB **Y15-10162481A**: five fabricated boards, four layers, 0.8 mm.
- PCBA **SMT026102060832-10162481A**: three assembled cards, both sides.
- On 2026-10-22, the order showed Data Preparation and requested production-file
  confirmation. The downloaded panel settings are 70 × 70 mm; the individual
  card is 22 × 44 mm. The panel includes assembly rails.
- All 13 original files embedded in JLCPCB's download match the submitted D4
  files byte-for-byte. Static processed-copper analysis mapped 505 connected
  pads without detected missing pads, inter-net shorts or split pad-net groups.
  U2's corrected VIN/FB connections are preserved.
- The user authorized continuing the confirmation on 2026-10-22, but automatic
  approval review blocked the browser click again. **No supplier production
  confirmation was submitted by this chat.** Any later owner confirmation must
  be checked in the portal; it is not established by this local record.

[Open the existing order](https://jlcpcb.com/user-center/orderDetails/?batchNum=W2026102013247156&type=myOrdersBatchSecendLevelRecord&batchOrderStatus=inProduce&batchBookingStatus=0&orderType=1,4).
Do not create another order merely because an old audit says “not ordered.”

## Power and programming

**J2 is 3.3 V only. Never connect 5 V, and never put a jumper cap across J2.**
The M.2 power fingers are disconnected; power enters through J2. Install the
card and both power leads with all power off. J3 is the card's external JTAG
header; the motherboard keyboard JTAG header does not program this FPGA.

The shared, detailed instructions are in
[A100T_M2_BRINGUP.md](../../docs/A100T_M2_BRINGUP.md), including the FT2232HL
channel B wiring, flash programming, C3 clock, VGA and keyboard jumper.
The local bitstream is for **XC7A100T-1CSG324C**, not the wide FGG484 card or Nexys.

## D3 error, hand-wired repair and successful test

The D3 PCB had **U2 (TLV62569DBVR) pins 4 and 5 wired to the wrong nets**:
VIN pin 4 went to the feedback divider, and FB pin 5 went to 3.3 V. The
FPGA's 1.0 V core supply stayed at 0 V, so the FPGA did not answer JTAG.

We repaired a D3 card by **lifting U2 pins 4 and 5 from their original pads
and hand-wiring them to the correct nets**: physical pin 4 to 3.3 V, and
physical pin 5 to the feedback divider. The two nets were crossed to correct
their assignment; the pins were not shorted together and the chip was not rotated.

**The hand-repaired D3 worked in the C3 carrier on 2026-10-21.** We detected
and programmed the FPGA, programmed its boot flash, and ran **JMR Level II
BASIC** successfully, with the BASIC display on VGA and typing from the
carrier's USB keyboard. This demonstrated a working BASIC system after the
repair, rather than merely a lit LED or a successful programming transfer.

**D4 implements that same pin 4/5 correction in PCB copper**, eliminating
the need for this hand-wired repair on the new revision.

## What has and has not been tested

A physically repaired D3 ran BASIC with VGA and the C3 USB keyboard on
2026-10-21. D4 incorporates the regulator correction into copper, but **a
manufactured D4 has not yet been powered or functionally tested in this record**.
“Latest corrected revision” does not mean every package is dimensionally
qualified, actual supplier placement approved, or delivered hardware tested.
The processed-copper review has the limits stated in its `REVIEW_STATUS.txt`.

## Local integrity inventory

`LOCAL_FILE_MANIFEST.json` lists the files and SHA-256 hashes captured after
this documentation update. It excludes itself and transient KiCad `.kicad_prl`
and lock files. The ordered PCB, schematic, Gerber ZIP, supplier BOM and CPL
were hash-checked unchanged during the documentation update.

This package, including the local firmware copy, is versioned in this repository.
On another computer, update `main` with `git pull` and start with this README.
Install KiCad for CAD editing, openFPGALoader for programming, and Vivado only
if rebuilding the FPGA image. The saved files do not include these applications.
