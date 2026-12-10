# C3 fabrication review

Use only the C3 Gerber/drill set. This is an unbuilt first-article design; the user has authorized a new five-board order.

- Outline: 166 × 114 mm; four copper layers; nominal 1.6 mm thickness.
- Finish: ENIG; green mask and white silkscreen; 1 oz outer / approximately 0.5 oz inner copper.
- Stackup target: **JLC04161H-7628**. F.Cu 0.035 mm / prepreg 0.2104 mm (Dk 4.4) / In1.Cu 0.0152 mm / core 1.065 mm (Dk 4.6) / In2.Cu 0.0152 mm / prepreg 0.2104 mm / B.Cu 0.035 mm. Published nominal constituent thicknesses need not sum to the finished nominal thickness; use JLCPCB's accepted process values.
- Layer 1: components and signals. Layer 2: main and isolated ground regions. Layer 3: main and isolated power regions, plus two short local FTDI connections. Layer 4: signals. Preserve the isolation split.
- USB_CON_DP / USB_CON_DM: top layer, target **90 ohms differential** over In1.Cu. Long sections are 0.30 mm wide with 0.20 mm gap, with short 0.15 mm pad necks. Copper lengths approximately 41.558 / 40.645 mm, mismatch 0.913 mm. Confirm this geometry against the actual stackup before production; a 2D field-solver screen was completed; no physical coupon has been tested. Do not change copper widths without returning the proposed change for review.
- Via process: filled and capped plated-over vias, including via-in-pad. Standard through vias are 0.6 mm copper / 0.3 mm drill. **Do not fill connector, component or mounting holes.** Separate PTH and NPTH drill files are supplied.
- Native DRC uses 0.15 mm signal clearance. Apply normal netlist electrical test. Review isolated DC/DC and connector footprints against the exact BOM.

Source: [JLCPCB controlled-impedance stackup](https://jlcpcb.com/impedance), checked 2026-09-09. The native board contains this stackup for documentation; fabrication acceptance remains with JLCPCB.
