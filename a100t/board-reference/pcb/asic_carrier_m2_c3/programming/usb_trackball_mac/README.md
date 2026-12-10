# C3 keyboard and trackball input for Macintosh

Prepared for the JMR C3 carrier and A100T Macintosh project. This is a separate
candidate; the working BASIC ASCII keyboard firmware is unchanged.

## What is ready

- `keyboard_reports.sv`: the Macintosh project's existing U3 waveform forwarder,
  copied unchanged. CH9350L remains the USB host. U3 passes its UART waveform
  through to KEYBOARD_TX; it does not decode USB or convert to ASCII.
- `mac_keyboard_trackball.sv`: main Artix FPGA adapter, derived from the current
  Macintosh `mac_keyboard.sv`. Preserves its keyboard report FIFO, held-key
  make/break events and key_valid/key_ready handshake, and adds trackball input.
- `build/keyboard_reports.bit`: separately built U3 image after running build.sh.
  This is for the Lattice LCMXO2-1200HC, NOT an Artix Macintosh bitstream.
- `tb_*.sv` and `build/*simulation.log`: digital tests and results.
- `macintosh-integration.patch`: proposed custom-board integration, NOT applied.
- `sources.json`: original source paths and hashes. The reference `.sv.txt` is
  an audit snapshot, not another file to compile.

## Wire protocol

CH9350 state 2, UART 115200 baud, 8N1:

- `57 AB 01` + 8 bytes: modifiers, reserved, six held HID keyboard usages.
- `57 AB 02` + 4 bytes: buttons, signed X, signed Y, signed wheel.
- `57 AB 80` + 1 byte: indicator status, consumed without a key event.
- `57 AB 04` + 7 bytes: absolute mouse mode, consumed and faulted; not supported.

Source: carrier `sources/CH9350DS.pdf`, version 2.3, section 7 state 2/3/4.
Packet bodies are consumed by length, including bytes equal to 57 or AB.
The UART receiver rejects invalid stop bits. Partial frames time out at 20 ms.
CH9350 keyboard/mouse enumeration and internal-hub compatibility are NOT proven
by synthesized reports. Unknown command IDs are not a general protocol decoder.
USB unplug notification/held-button recovery needs real traffic qualification;
quiet/stationary input cannot by itself be treated as disconnection.

## Macintosh output

Default `CLK_HZ=32500000`, BAUD=115200, matching the Macintosh core clock.
`key_event[9]` is pressed, `[8:0]` the existing set-2 code; consumer acknowledges
with key_ready. Keyboard mapping/rollover behavior is inherited from the source.
`mouse[24]` toggles on each complete relative report. Bits 23:16 are PS/2 signed
Y, 15:8 signed X, 7:0 the PS/2 status byte: overflow zero, Y/X signs, constant
bit3=1, then middle/right/left button bits. USB positive Y down is inverted to
PS/2 positive Y up. Defensive -128 input saturates inverted Y to +127; documented
CH9350 offsets are -127..127. `mouse_valid` pulses one clock; `wheel` preserves
the signed wheel byte separately. The 128K guest uses left-click; wheel behavior
is not added to the guest by this adapter.

Use this as the sole mouse source initially. Do not OR trackball and joystick
packets/toggles. A later source selector must preserve ordered movement and
button-release events. No ASCII repeat generator is used; the guest sees held
keys and actual releases. The old BASIC FPGA/ASIC receiver expects ASCII and is
incompatible with this raw-report image. Restore its original U3 image before
returning to that BASIC input path.

## Integration with the other Macintosh work

Project observed at `/home/jonathan/Macintosh`, chat `Mac 128k on 100T FPGA`.
A handoff copy is under its `hardware/keyboard/c3-trackball-preparation/` folder.
No files being edited by that agent were changed. No message sent to the chat.

1. Add mac_keyboard_trackball.sv to the custom-board synthesis sources.
2. In top_macintosh_a100t replace mac_keyboard with mac_keyboard_trackball,
   connect mouse to the existing Mac mouse input, and expose/tie off mouse_valid
   and wheel. The proposed patch makes this selection instead of the joystick.
3. Keep the existing C3 UART pin mapping and 32.5 MHz parameter. U3 pin constraints
   are clk25=4, host_rx=11, uart_tx=13 at LVCMOS33. Do not use these as Artix pins.
4. Rebuild the WHOLE Macintosh Artix image and run that project's regression and
   routed timing checks. These adapter simulations are not a complete Mac build.
5. With the known working keyboard first, verify modifiers, held keys/releases
   and mouse buttons; then test the Perixx PERIBOARD-505H with its hub ports empty.
   Confirm both devices enumerate and observe raw 57 AB 02 reports while rolling
   the ball before concluding compatibility. Test click/drag/release and unplug.

The Nexys board uses a different PIC24/PS2 path. This C3 U3 image is not a Nexys
USB-host update. The same Perixx hub may need separate Nexys compatibility tests.

## Build and recovery

Run `./build.sh`; it only simulates, synthesizes, places/routes and packs U3.
Default tools: /home/jonathan/opt/oss-cad-suite/bin (override OSS_CAD_BIN).
The script does not connect to a programmer or flash any hardware.
The existing Macintosh programmer's explicit-image option can be used after
reviewing the complete board setup; do not replace BASIC programmer defaults.
Recovery image: ../usb_keyboard/keyboard_bridge.bit.

Not yet verified: actual Perixx enumeration, physical UART/mouse behavior,
Macintosh integration/full Artix timing and hardware click/drag tests. Source
hashes identify the snapshot to reconcile with concurrent Macintosh changes.
