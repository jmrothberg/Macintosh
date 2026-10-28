# M2_A200T_64MB — A200T FPGA card with 64 MB HyperRAM

**This is the second FPGA card for the existing C3 motherboard.** It uses an **AMD Artix-7 XC7A200T-1FBG484I** and one **Infineon S80KS5122GABHI020 HyperRAM**: 512 Mbit, or **64 MiB (67,108,864 bytes)**, called “64 MB” in the board name.

The original, working [A100T D4 card](../../board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/README.md) remains a separate design. This card preserves its corrected M.2 mating contact pinout and uses the same [C3 motherboard](../../board-reference/pcb/asic_carrier_m2_c3/README.md), without motherboard changes.

## Which revision to use

**Use this directory, `a200t_m2_hyperram_d2a1`, and the D2-A1 packages below.** D1 and D2 are historical revisions. D2-A1 retains D2 fabrication geometry and substitutes the qualified **Coilcraft XAL5030-102MEC, 1.0 µH, JLC C5379798** for the unavailable original inductor. Do not mix an older BOM with this release.

**Order status observed on 2026-10-28:** JLCPCB order **W2026102805042759** was paid and awaiting review, for **five complete, both-side assembled cards**. PCB reference: **Y22-10162481A**; assembly reference: **SMT026102765180**. This is a dated observation; check JLCPCB for current status. Standard manual production-file and placement confirmation remains selected.

**Manufacturing checks passed; physical hardware has not yet been tested.** First-article power, thermal, socket-fit, memory and motherboard checks remain required. A new A200T bitstream and HyperRAM controller integration are also required. The repository's `fpga/Macintosh.bit` and A100T programming commands do **not** target this FPGA.

## Directory guide

- **This README** — current revision, status, ordering workflow and bring-up requirements.
- **`M2_A200T_64MB_D2_A1_KICAD.zip`** — complete frozen editable design; extract separately to open in KiCad.
- **[manufacturing/](manufacturing/README.md)** — preserved submitted packages, impedance workbook and assembly documents; start with its file guide.
- **[renders/](renders/README.md)** — populated top and underside images.
- **[review/](review/README.md)** — subsequent engineering reviews, separate from the frozen release.

A local engineering checkout may also contain extracted native sheets, `library/`, `source/`, `evidence/` and `verification/`. These support engineering work; historical trial files are not manufacturing inputs. The release ZIPs are the portable GitHub handoff. Do not regenerate or overwrite an ordered release from working files.

## Open the design in KiCad

Download and extract [the complete D2-A1 KiCad package](M2_A200T_64MB_D2_A1_KICAD.zip) into its own folder. Open **`jmr_a200t_hyperram_d2.kicad_pro`** with KiCad **10.0.7** and its standard libraries installed. The archive includes the PCB, all 37 schematic sheets, custom libraries, nominal component models, pin constraints and release evidence.

The internal project filenames retain `d2`; the archive and this directory identify the **D2-A1 assembly revision**. The native KiCad project is authoritative. Historical routing scripts are not release inputs. Preserve the released archives when making a future revision.

## Manufacturing files

- [JLCPCB submission ZIP](manufacturing/M2_A200T_64MB_D2_A1_JLC_SUBMISSION.zip) — the compact attachment actually uploaded: fabrication package, impedance workbook, exact BOM, supplier placement file, polarity/orientation instructions and substitution evidence.
- [Full production and audit package](manufacturing/M2_A200T_64MB_D2_A1_PRODUCTION_PACKAGE.zip) — the retained manufacturing release with detailed checks. This larger archive is available here; the compact ZIP above was the uploaded attachment.
- [Panel fabrication ZIP](manufacturing/M2_A200T_64MB_D2_A1_JLCPCB_FAB.zip) — one 70 × 80 mm panel containing one card; includes the impedance workbook.
- [Impedance workbook](manufacturing/M2_A200T_64MB_D2_A1_IMPEDANCE.xlsx) — specified stack and impedance information for JLCPCB.
- [Manufacturing instructions](manufacturing/MANUFACTURING_NOTES.txt) and [release audit](manufacturing/RELEASE_AUDIT.txt) — process, assembly, inspection and bring-up requirements.
- [BOM](manufacturing/panel/assembly/BOM.csv), [JLC placement file](manufacturing/panel/assembly/JLC_CPL.csv), and [assembly orientation PDF](manufacturing/panel/assembly/M2_A200T_64MB_D2_A1_ASSEMBLY_ORIENTATION.pdf).

Use **`JLC_CPL.csv`** for JLCPCB: it includes the checked supplier-model rotation corrections. `CPL.csv` inside the full package is the native reference. Use the panel files together; separate bare-card plots are reference outputs. All **137 components**, including both headers, are fitted.

Saved setup: **8 layers, nominal 0.8 mm FR4, JLC08081H-1080 stack, ENIG**, filled/capped circuit vias and controlled impedance. **Remove the rails and tabs after assembly**, delivering five individual cards. Keep manual CAM and placement approval enabled; L1/J3 did not have usable supplier viewer models and require the supplied physical orientation instructions.

The preserved archives contain pre-submission status text such as “Order submitted: NO.” That text records when the engineering gate ran. This README records later order observations and engineering reviews; archives have not been rewritten after upload.

## Ordering and supplier questions

**Leave special-request remarks blank unless there is a genuine exception.** Select quantity, both-side assembly, depaneling and manual confirmation through JLCPCB's standard order controls. Supply the correct BOM, JLC placement file and assembly drawings through the normal file channels. Routine polarity, full population and normal manufacturer handling are not special handling requests.

Use the normal DFM/production-file and placement confirmations to verify the result, including parts missing from the preview's 3D library. Do not paste the old long order remark into new orders. The detailed manufacturing notes are engineering reference, not a special-request template. Real nonstandard requirements still need an explicit resolution: the retained notes' **≤0.6 mm header-tail limit** is a clearance requirement to check, not something to silently waive when dismissing routine remarks.

**2026-10-28 impedance proposal:** the listed changes to 4.2 mil main traces, 4.2 mil RESET launch and 4.3 mil short signal launches were checked on a temporary copy of the native PCB. Full refill and DRC found zero violations and zero unconnected items. The engineering recommendation was to accept that specific proposal. This does not claim that a reply was sent or that JLCPCB's final CAM files have been checked. See [the proposal review](review/jlc-impedance-proposal-2026-10-28/review.txt). The released archives still contain the originally submitted geometry; compare the final supplier files during the standard confirmation step.

## Fit, power and the corrected 1 V rail

- Finished card: **46 × 53 mm**, with the original **22 mm mating neck**. Mount with **tape** as on the working FPGA card. The motherboard's ASIC retention post is not used.
- **Custom M.2 pinout:** use only the intended C3 motherboard. This is not a standard PC M.2 module.
- **External 3.3 V input at J2:** pin 1 = 3.3 V, pin 2 = ground. The M.2 edge does not supply card power. **Do not apply 5 V.** J3 is 3.3 V JTAG.
- The A200T uses **TPS54618 U2**, a different regulator/pinout from the older A100T design. Its feedback input is **pin 6 (VSENSE)**. R1 **26.1 kΩ** connects output to feedback; R2 **100 kΩ** connects feedback to ground. The checked setpoint is **1.0075 V nominal**, approximately **0.993–1.022 V** including reference/resistor tolerances. The historical A100T VIN/FB pin swap must not be copied into this design.
- The motherboard's shared **2 A 3.3 V regulator** and **1.1 A 5 V input PTC** still limit the system. Validate the intended bitstream's consumption and cooling; the larger FPGA does not increase available input power.
- Keep the requested standard **0.8 mm FR4** process. Its manufacturing tolerance does not guarantee every card meets the socket's **0.72–0.88 mm** thickness range. Measure the mating neck and check fit before insertion.

## What has been checked, and what remains

The retained release evidence covers native card/panel DRC, schematic ERC/parity, package dimensions and pin numbering, independent final Gerber copper/mask/paste/drill checks, D4 connector compatibility, power analysis and the Infineon memory-model checks. These are engineering checks, not physical operating measurements.

For first-board bring-up, use current-limited 3.3 V; measure the core and 1.8 V rails, startup sequencing, ripple and temperatures before configuration. Verify JTAG/flash, motherboard signals and mechanical clearances. Begin HyperRAM testing at **50 MHz**. The memory contains two 256 Mbit dies: initialize both, split bursts at the **32 MiB boundary**, and test the entire 64 MiB. The I/O timing probe is not timing closure for the eventual Macintosh application; 200 MHz memory operation is not qualified by this release.

## Populated renders

These are the retained **D2 geometry renders**. D2-A1 uses the same inductor package geometry; the images were not regenerated after the MPN substitution. Nominal 3D bodies illustrate population and are not package-fit evidence.

![Populated A200T and 64 MB HyperRAM card, top](renders/M2_A200T_64MB_D2_POPULATED.png)

![Populated A200T card, underside](renders/M2_A200T_64MB_D2_BOTTOM.png)
