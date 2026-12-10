# C3 ASIC-only carrier engineering record

C3 is the ASIC-only revision intended for a new five-board order. The user will arrange cancellation of the old C2 order separately. Use the complete C3 Gerber/BOM/placement set together. C3 has not been submitted or physically tested. Final routing results and file hashes belong in `review/RELEASE_CHECKS.md`; this document alone is not a release certificate.

The custom M.2 Key E contact assignments, socket location, edge connectors, ASIC clock input and peripheral interfaces are preserved. VGA is the display interface. A100T/A200T daughtercards and HDMI remain future work requiring a separate carrier revision. An ordinary Wi-Fi M.2 card must not be inserted. The carrier is checked against the saved reference M.2 card, not an unseen final delivered card. The repository package CSV calls QFN pad 19 VSSIO/GND while the reference card leaves that pad NC. Resolve this in the project’s final ASIC/package/card contract; C3 preserves C2 and does not silently rewire it. This is a card-level release check, not a request for somebody else to define the ASIC reset logic.

## Changes from C2

- U4 changes from CH340C to FT2232HL. The existing micro-USB connector provides keyboard CPLD programming on channel A and the ASIC serial console on channel B.
- U28–U30 buffer programming outputs using the destination's main 3.3 V supply. U31 buffers TDO using the USB bridge supply. These parts support partial-power-down operation; the PC must not power the ASIC through JTAG or UART signal pins.
- The supplied programmer uses ADBUS4 to enable U31 only for MPSSE access. R103 limits current if inappropriate serial software drives the interface before it changes modes. Use channel B for the console. Do not connect an external JTAG driver to J11 while using the onboard programmer.
- A 12 MHz crystal, PHY/PLL ferrites, bypass capacitors and the FTDI internal-regulator capacitor support the new bridge. FTDI's 1.8 V supply is a separate net and never connects to ASIC VDD_CORE.
- U6 and U25 change to TPS3808G18DBVR, fixed 1.67 V nominal threshold. R8 and R96 become 0 ohms; **R97 is not fitted; R9 is now a fitted 1.5k minimum-load resistor**. U7 and U26 retain their 3.3 V supervisors.
- Speed markings follow the current 25 MHz ASIC candidate: JP2/JP3 open = 25 MHz; JP2 fitted only = 12.5 MHz; JP3 fitted only = 6.25 MHz; both fitted = 3.125 MHz. Change jumpers with power off. Earlier ASIC revisions use different rates; check the card revision.

## Reset and startup

The original TLV1117LV18 static tolerance screening exposed a negative reset-release margin. U2 is now **TLV76118DCYR**, using the same verified pinout and SOT-223 footprint. R9 provides at least approximately 1.17mA load (R8=0); it does not form a divider. D12, PMEG2010ER,115, provides the external reverse-current bypass recommended by TI: anode to VCORE_REG, cathode to VDD_IO. Both new diode traces are routed and pass native DRC. U2 requires JLCPCB global sourcing/consignment confirmation; there is no verified LCSC code.

TI specifies the new regulator at ±1.75% over -40 to 125°C junction temperature and 1mA–1A load with VIN ≥3V. Its minimum specified output is 1.7685V, compared with a maximum supervisor release of 1.737426V: **31.07mV before R3/copper voltage drop**. Do not separately stack the load error already covered by that accuracy condition. This is not a claim that the PCB supports 1A thermally. At an assumed total 0.1Ω path and 150mA core load, about 16mV remains; at 300mA about 1mV remains. Those are sensitivity assumptions, not extracted interconnect resistance or a validated ASIC current limit. See `review/startup-audit.json`.

The previous C2 adjustable supervisor could release as high as approximately 1.802V. The fixed supervisor removes its divider tolerance. The IO supervisor maximum rising threshold is 3.1940V, below the 3.234V regulator lower bound.

Both reset supervisors pull the same external reset low. Each must release before either ASIC reset input rises. Their 10 nF timing capacitors give approximately 47 ms nominal delay. A threshold violation or reset-button press rearms the delay. The separate LED supervisors do not control reset.

The current `asic/jmr/chip/25mhz/jmr_openframe_chip_top.v` combines external reset with the pad-frame POR, counts 64 reference-clock cycles, and retimes core reset release to the core clock. `rtl/asic/jmr_core_clock.v` samples speed selection during reset. No RTL was changed for C3.

The power path remains 5 V → 3.3 V buck → 1.8 V LDO. Cascading these regulators does **not** establish a guaranteed independent rail sequence. External reset provides rail qualification; it does not control analog pad behavior. Supervisor assertion propagation is specified as 20 µs typical, not a guaranteed maximum. Digital reset simulations and formal proof cover the checked logic properties. No available complete analog card model qualifies arbitrary brownouts, pad behavior or first-board operation; no measurement task is assigned to the owner.

D12 provides the manufacturer-recommended reverse bypass; it does not establish guaranteed rail sequencing or make hot insertion supported. The diode's forward voltage varies with temperature/current, and its external path has impedance. Do not treat this protection as a simulated guarantee under arbitrary externally driven rails. Insert/remove the ASIC card with power off.

## Diagnostics and their limits

POWER indicates switched 5 V. RAILS OK indicates that independent undervoltage monitors have released. RESET indicates the external ASIC reset signal is low while its buffer supply operates. Existing RUN/HALT/TRAP indicators need the ASIC. These LEDs neither prove every connection nor detect overvoltage. A clock test point provides a direct 25 MHz measurement; there is no CLOCK OK LED or comprehensive onboard self-test.

## Routing and fabrication

The repeatable order is in [source/README.md](../source/README.md): KiCad 9.0.8 for the board and the DRC/ERC gate, Freerouting 2.4.1 for the Specctra route, then the audit and simulation scripts already in this tree. Do not replace those programs.

The carrier uses four copper layers: top signals/components, ground planes, power planes with two short local FTDI connections, bottom signals. The isolated GPIO section has its own ground and supply islands. Ordinary GPIO is 3.3 V logic, not a motor or relay output.

The FTDI USB pair is routed on the top layer over the main ground plane. Its long coupled sections use 0.30 mm tracks with 0.20 mm spacing, with short pad fanouts. Specify 90 ohm differential impedance and obtain JLCPCB's stackup/width confirmation before release; do not silently substitute a different stackup. A 2D atlc field-solver screen gives 86.1–86.8Ω for nominal modeled geometry; individual sensitivity cases span 80.4–93.5Ω. These are not combined manufacturing corners or a USB eye test. JLCPCB still must approve the actual stackup. The crystal signal connections stay on the top layer. FTDI_REF and a short FTDI_1V8 connection use layer 3 between existing through vias; layer 2 remains the USB ground reference.

Retain the C2 requirement for filled and capped vias (POFV), including via-in-pad locations, and the mixed SMT/through-hole assembly process. The M.2 socket is assembled empty. The user installs the retention screw and removable shunts. U11 remains TRACO TRN1-0511SM: pins 1/2 = main GND/5 V; pins 3/5 = isolated +5 V/ground; pins 6/7 are not connected.

## Sources

- [TI TPS3808 datasheet](https://www.ti.com/lit/ds/symlink/tps3808.pdf), local copy `sources/TI-TPS3808.pdf`.
- [FTDI FT2232H datasheet](https://ftdichip.cn/Support/Documents/DataSheets/ICs/DS_FT2232H.pdf), local copy `sources/FTDI-FT2232H.pdf`.
- [openFPGALoader Lattice implementation](https://github.com/trabucayre/openFPGALoader/blob/master/src/lattice.cpp) supports the MachXO2 internal-flash programming path used by the application.

- [TI TLV761 datasheet](https://www.ti.com/lit/ds/symlink/tlv761.pdf), local copy `sources/TI-TLV761.pdf`.
- [Nexperia PMEG2010ER datasheet](https://assets.nexperia.com/documents/data-sheet/PMEG2010ER.pdf).
