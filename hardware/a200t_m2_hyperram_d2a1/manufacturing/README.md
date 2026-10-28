# D2-A1 manufacturing files

These are the preserved release files for the A200T + 64 MB HyperRAM card. Start with the [card README](../README.md) for current status and the ordering workflow.

## Choose the right package

- **M2_A200T_64MB_D2_A1_JLC_SUBMISSION.zip**: compact attachment actually uploaded to JLCPCB; includes the matching fabrication package, impedance workbook, BOM, supplier placement and orientation information.
- **M2_A200T_64MB_D2_A1_PRODUCTION_PACKAGE.zip**: full retained manufacturing and audit package.
- **M2_A200T_64MB_D2_A1_JLCPCB_FAB.zip**: fabrication upload for the 70 × 80 mm one-card assembly panel. Finished card is 46 × 53 mm.
- **M2_A200T_64MB_D2_A1_IMPEDANCE.xlsx**: submitted impedance requirements and route sections.
- **panel/assembly/**: exact BOM, JLC_CPL.csv and polarity/orientation PDF. Use JLC_CPL.csv for supplier placement; native CPL.csv inside the archive is reference only.
- **MANUFACTURING_NOTES.txt / RELEASE_AUDIT.txt**: frozen technical records, including historical pre-submission status text.
- **RELEASE_SHA256SUMS.txt**: checksums of the four frozen release archives, with paths relative to the card directory.

## Ordering

Use standard order controls for five cards, both-side assembly, depaneling and manual DFM/placement confirmation. Leave special-request remarks blank unless an actual exception requires them. Do not copy the previous long assembly remark or these technical notes into the special-request field.

The PCB and assembly drawings retain all engineering requirements. Check final supplier production files and placement through the normal confirmation process. Real exceptions, including a mandatory custom header-tail length, must be resolved explicitly.

Do not overwrite these packages after supplier CAM changes. Record proposed changes and their checks under `../review/`, preserve the original submission, and distinguish the final supplier production files from the submitted design. The October 28 impedance proposal review is linked from the card README; it is not a revised fabrication ZIP.
