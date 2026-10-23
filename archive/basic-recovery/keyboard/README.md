# U3 USB keyboard program

This is the program stored in U3, the Lattice LCMXO2-1200HC on the C3 carrier. It reads the CH9350L keyboard chip and sends characters to the ASIC.

The USB keyboard plugs into J2. The CH9350L turns keypresses into reports. U3 turns each report into one character at 115200 baud, 8 data bits, no parity, 1 stop bit, on U3 pin 13 (`KEYBOARD_TX`, JP1 pin 1).

## What a key becomes

| Key | Byte sent | What the monitor prints |
|---|---|---|
| Letters, numbers, symbols | the character | `a`, `A`, `1` |
| Enter | 13 | `<Enter>` |
| Tab | 9 | `<Tab>` |
| Backspace | 8 | `<Backspace>` |
| Esc | 27 | `<Esc>` |
| Arrows | 17, 18, 19, 20 | `<Left>` `<Right>` `<Up>` `<Down>` |

Backspace and Esc are those two bytes, not the words. The ASIC uses the bytes. `monitor_keyboard.py` in the parent folder prints the names so they are visible on a terminal.

Shift changes letters and the symbol keys. Caps Lock changes letters only. Holding a key sends the first character at once, waits half a second, then repeats about 30 times a second until the key is released.

## Files

| File | What it is |
|---|---|
| `keyboard_bridge.sv` | the program |
| `keyboard_bridge.lpf` | U3 pins: clock 4, keyboard data 11, serial out 13 |
| `keyboard_bridge.bit` | the image written into U3 |
| `tb_keyboard_bridge.sv` | check of letters, Caps Lock, repeat, Backspace, and Esc |
| `build.sh` | rebuilds the image with the open-source Lattice tools |
| `SHA256SUMS` | checksum of `keyboard_bridge.bit` |

Rebuild from this folder with `./build.sh`. The tools are `/home/jonathan/opt/oss-cad-suite/bin`.

The parent `program_keyboard.py` writes `keyboard_bridge.bit` from this folder. The older `../keyboard_usb.bit` is a larger build that stayed silent on this board. Do not write that file back over U3.
