# First-board checks — C3

This is a retained engineering qualification procedure, not a task assigned to the owner and not a request included in the assembler note.

No assembled C3 has been tested. Use one board to establish operation before relying on the other four. Keep the ASIC card out for the initial checks. The rail tests do not require a programmed keyboard CPLD.

1. With all cables removed, inspect connector polarity, U11 orientation, solder bridges, the empty M.2 socket, and the empty R97 position and fitted 1.5k R9. Confirm R8/R96 are 0 ohms. Compare the assembly drawing and BOM.
2. Check for a sustained low resistance from each power test point to TP4 (main ground). Capacitors may initially make a meter beep. Do not infer a short solely from that first beep. Verify representative connector power/ground contacts against the schematic.
3. Use a regulated 5 V USB-C source. For bench qualification, a current-limited source is preferable; investigate unexpected current before raising its limit. Leave keyboard, monitor, SD card, joystick and ASIC disconnected. Turn SW2 on.
4. POWER and RAILS OK should light. RESET should release after startup. Measure TP1 ≈5 V, TP2 ≈3.3 V and TP3 ≈1.8 V relative to TP4. Compare with the regulator limits in the engineering record, accounting for meter accuracy. An LED is not a voltage measurement.
5. Hold SW1: RESET should light and TP6/TP7 should be low. RAILS OK should remain lit if the rails remain good. Release SW1 and verify reset returns high. Scope both rails and reset together to verify the startup delay and response to interrupted power.
6. Check TP5 with a suitable oscilloscope probe: 25 MHz, referenced to TP4. A multimeter cannot establish clock integrity. Leave JP2/JP3 open for the current 25 MHz ASIC candidate; install JP1 on pins 1–2 for keyboard input.
7. Connect a micro-USB data cable to CONSOLE + PROGRAM, with USB-C power still on. Run `programming/program_keyboard.py` and press **Program keyboard bridge**. No external JTAG adapter is needed. The supplied application checks the expected CPLD ID and image hash. Programming success must be followed by a power-cycle and keyboard test.
8. With the PC cable connected, turn SW2 off and check that TP2/TP3 decay toward zero. This tests unintended back-powering in the actual assembly. Record the decay and any residual voltage; investigate a rail that stays powered.
9. Measure isolated TP11 relative to TP10, never relative to TP4 for its supply reading. Check the separate isolated +5 V at U11 pins 3/5. Confirm the main and isolated ground regions have not been accidentally bridged.
10. After the preceding checks pass, power down and disconnect cables. Insert and retain the matching ASIC M.2 card, then power up. Measure voltage at the card under load and test VGA, keyboard, console, SD read/write, audio and joystick. Check GPIO direction and pin numbering before attaching external circuitry.

Record board identifier, BOM revision, voltages, supply current, scope captures, programming output and functional results. Repeat cold starts and reset recovery with peripherals attached. Stop if rails overshoot, oscillate, sag, run hot or keep reset asserted. Digital simulation and a clean CAD check do not substitute for these physical tests.
