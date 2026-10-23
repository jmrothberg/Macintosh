# Use the existing joystick as the mouse

The selected C3 build uses the **existing NULLLAB I2C joystick on J8**, address `0x5A`. Keep its proven BASIC wiring and power arrangement. Move the stick to move the Macintosh pointer; button **A** supplies the left mouse button. Holding it while moving is intended to drag or draw. No Amazon mouse purchase or PS/2 adapter is needed for this first build.

`mac_joystick.sv` reuses BASIC's joystick engine and I2C master. Center is 128, dead zone 16, and displacement selects 1–7 pixels per 10 ms report. The adapter converts Y direction into the existing mouse packet convention. NACK removes motion/button state; a 500 ms stalled transaction watchdog resets the reader. Button interpretation follows BASIC's existing register reduction and must be confirmed on the real module before calling drag/hold accepted.

The open-drain I2C test checks actual address/register transactions, both directions, neutral, click/drag/release, missing device and stuck SCL. It does not prove real joystick mechanics or connector continuity.

```bash
python3 scripts/test_board_inputs.py
```

The [PS/2 mouse adapter](mouse-wiring.md) remains an alternative. It is not selected in this board top; do not attach two incompatible devices to shared pins. For PC testing, use the computer mouse in the browser or RTL GUI instead.
