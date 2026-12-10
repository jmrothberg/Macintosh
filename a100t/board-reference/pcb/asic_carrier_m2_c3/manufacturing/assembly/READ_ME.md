# C3 assembly instructions — new order, five boards

Use the supplied C3 Gerbers, BOM and CPL together. Quantity: **5 assembled boards**, **227 fitted positions per board**, **76 BOM groups**. This file set has not been ordered.

- Populate the exact BOM parts. **Do not fit R97. Fit R9 (1.5k).** Test pads and bare mounting holes are not purchased parts.
- Fit all BOM-listed headers, including J7 and J11, as exposed pins **without jumper shunts**.
- Fit U5, TE **2199230-4**, as an **empty M.2 socket**, and fit H5 retention support. No ASIC card or retention screw installation is requested.
- **No device programming or custom functional testing is requested.** Apply normal fabrication electrical testing and assembly inspection.
- Orient U11 **TRN1-0511SM** using its supplied manufacturer drawing: pin 1 main GND; pin 2 main +5V; pin 3 isolated +5V; pin 5 isolated GND; pins 6 and 7 NC.
- Mixed SMT/through-hole assembly is required. CPL uses native KiCad footprint anchors and rotations referenced to the drill origin. Use assembly-top.pdf and manufacturer drawings for placement; 3D models are illustrative.
- Follow FABRICATION.md, including filled/capped **vias**. Leave component through-holes and mounting holes open. Flag unavailable parts, substitutions and process or placement discrepancies before production.

U2: TLV76118DCYR / C31349073. C100/C101: 0402CG120J500NT / C1547. Y2: X322512MMB4SI / C50430, same 12MHz/10pF four-pad footprint.
