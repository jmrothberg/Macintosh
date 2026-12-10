# Printer interface

The custom board has no connected ImageWriter. Its serial ports provide an always-ready virtual printer sink: bytes complete through the SCC transmitter, but there is no physical paper, PDF output or persistent print spool. MacPaint and MacWrite remain original: no menu disabling, application patch, or ROM patch is used.

## Circuit

`rtl/scc.v` is the project's derivative of the pinned MiSTer SCC. `rtl/scc_tx.sv` supplies a one-byte transmit holding register for each asynchronous channel, backed by the upstream UART serializer. The buffer-empty interrupt is generated when a previously full holding register transfers a byte to the serializer. Writing another byte or issuing WR0 Reset Transmit Interrupt Pending acknowledges it. RR0 buffer-empty and RR1 all-sent describe different stages of transmission.

CTS is an external handshake input, independent of the controller's transmit-busy state. Both virtual ports assert /CTS low. Advertising an unavailable printer is insufficient: original MacPaint 1.0 can issue a synchronous write without a timeout and wait indefinitely. Completing real SCC transmit requests lets the original application progress and process its own Cancel button. Mouse DCD signals keep their separate external/status interrupt paths.

The transmitter uses WR4/WR5 character settings and WR12/WR13 baud-rate constants, with the board's 32.5 MHz core clock and a nominal 3.6864 MHz SCC baud-rate clock. The underlying UART supports one or two stop bits; 1.5-stop-bit operation, synchronous protocols, AppleTalk, and physical printer wiring are not validated. Extremely slow settings exceeding the UART's 24-bit clock divider saturate at its maximum. This change does not add a printer, PDF export, or an SD print spool.

## Validation

Run `python3 scripts/test_scc.py` for both-channel register, handshaking, interrupt, reset, serialized-byte, sustained-stream and mouse-DCD checks. Run `python3 -m unittest discover -s tests` for project regression tests.

Full-system acceptance uses separate writable simulation card files with original MacPaint and MacWrite. Test the original Print command, cancel through the application's own controls, then edit and save a document. Also verify a short print job completes without cancellation. Confirm the mouse remains usable. Application-level results and candidate bitstream status must be recorded before promoting a release.

The old-controller comparison reproduced a blocked synchronous serial write in ROM at `0x40141A–0x40141E`: the driver request remained pending after the visible MacPaint Cancel button was clicked. It did not display the unavailable-printer alert. This was reproduced with a disposable card and real simulated mouse input, without writing guest RAM.

The SCC harness passes 1,098 checks, including complete 256-byte interrupt-driven streams through each transmitter; running it with `--compare-upstream` also confirms the original controller fails the printer-completion interrupt check with the original ROM’s 9600-baud, eight-data-bit, two-stop-bit settings. The project regression suite passes 40 tests. The initial offline-handshake candidate did not resolve MacPaint 1.0: its synchronous write has no effective timeout. It was not released. The always-ready virtual-printer candidate is under full-application validation.

The released `fpga/Macintosh.bit` is unchanged while this candidate is under validation. No keyboard/U3 firmware update is required by this circuit change. A new Artix bitstream resets the running Macintosh; it cannot recover unsaved RAM from an already stuck session.

## References

- [Zilog SCC/ESCC User Manual UM0109](https://zilog.com/docs/serial/UM0109.pdf), transmit interrupts/TBE and RR0 CTS descriptions.
- The installed original ImageWriter driver contains the unavailable-printer dialog and timed serial-write probe. It is not replaced by this project.
- [Code origins](CODE_ORIGINS.md) identifies the upstream controller and UART sources.
