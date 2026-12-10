# Enterprise C3 ASIC carrier — owner guide

![C3 ASIC carrier with CONSOLE + PROGRAM port](../review/final-views/asicboardconsoleprogram.png)

Current C3 render supplied by the owner. **CONSOLE + PROGRAM** is the micro-USB port at the upper right, above the FT2232HL USB bridge. **USB-C 5 V POWER** is at the upper left. The empty central M.2 socket receives the separate ASIC card. This is a render, not a photograph of tested hardware; some component bodies are simplified.

## What this board does

The Enterprise C3 is a 166 × 114 mm, four-layer carrier for the custom BASIC ASIC card. The ASIC runs the computer; the onboard keyboard logic only translates keyboard input. This version supports the ASIC only. A100T/T100 and A200T/T200 FPGA daughtercards and HDMI remain separate future-board plans.

The copper layers are top signal routing, an internal ground layer, an internal power/routing layer, and bottom routing. See the [layer diagrams](../review/final-views/copper-layers.pdf), [schematic](../review/final-views/schematic.pdf) and [assembly drawing](../review/final-views/assembly-top.pdf) for the actual electrical and placement detail.

## Connections and controls

- **USB-C 5 V POWER:** supplies board power. SW2 is the on/off switch.
- **USB KEYBOARD, USB-A:** keyboard input through the CH9350L USB host and U3 keyboard bridge.
- **USB CONSOLE / PROGRAM, micro-USB:** a PC data connection for programming U3 and using the ASIC serial console. Keep USB-C power connected when programming.
- **VGA:** analog monitor output. This board has no HDMI output.
- **microSD:** computer storage; use the card image appropriate to the ASIC software revision.
- **AUDIO OUT:** 3.5 mm audio output.
- **J7 GPIO:** numbered inputs and outputs; OUT means from the board, IN means to the board. Observe the separate isolated supply/ground labels; do not treat every ground or supply pin as interchangeable.
- **J8 JOYSTICK I2C:** 3.3 V joystick interface, with power, ground, SCL and SDA. Follow its printed pin numbers; it is not a USB joystick port.
- **SW1 RESET:** restarts the ASIC without changing the keyboard bridge's saved configuration.
- **M.2 socket:** accepts the matching custom ASIC daughtercard. The connector has a custom pinout; its shape does not imply compatibility with ordinary M.2 cards. Remove all power before inserting or removing the card.

## Jumpers

Change shunts only with power disconnected. A shunt bridges the two pins of the selected header.

For the current 25 MHz ASIC candidate: leave **JP2 and JP3 open for 25 MHz**; fit JP2 only for 12.5 MHz; JP3 only for 6.25 MHz; both for 3.125 MHz. These settings match the current C3 render above.

**JP1 selects ASIC UART input:** bridge pins **1–2 for keyboard** (normal use), or **2–3 for the PC USB console**. Do not bridge all three pins. Shunts and the card retention screw are installed by the owner; the assembler fits their headers and support.

## Indicator lights

**POWER** indicates switched power. **RAILS OK** indicates the supervised rails have reached their release thresholds. **RESET** indicates reset is asserted and should release after startup; it should light while RESET is held. These three indicators can work with the ASIC card absent and U3 unprogrammed.

**RUN, HALT and TRAP** reflect ASIC status once the matching card is installed and operating. They are not useful as a computer self-test with the card absent. LEDs do not prove that every connection, clock or peripheral works.

## Program the keyboard once

Follow the [USB keyboard programming guide](../programming/README.md). Use USB-C for power and a **micro-USB data cable** to the PC. The supplied utility writes U3's nonvolatile configuration through the onboard FT2232HL; no separate JTAG adapter is needed. Plugging in the cable alone does not flash it. After a successful write, U3 retains the configuration when unplugged.

The **CH9350L** is the USB keyboard host, **U3 LCMXO2-1200HC** is the programmable keyboard translator, and **U4 FT2232HL** is the PC USB/JTAG/serial bridge. The supplied operation flashes U3, not CH9350L, U4 or the ASIC.

## Current build record

JLCPCB has the C3 Gerbers, BOM, placement file and assembly guide for **five assembled carriers**. Its proforma invoice lists **JMR_C3_GERBERS_Y4**, assembly reference **SMT026090963699-Y4**, checkout batch **W2026091003386721**. Payment was left to the owner; payment, production and cancellation of the previous C2 order have not been independently verified. See [hardware build status](../../../docs/HARDWARE_BUILD_STATUS.md).

CAD and digital checks are recorded in [release checks](../review/RELEASE_CHECKS.md). No physical C3 programming or complete-computer test has been recorded. The retained [engineering qualification procedure](FIRST_BOARD_TEST.md) is an engineering record, not a request for the owner to perform measurements.
