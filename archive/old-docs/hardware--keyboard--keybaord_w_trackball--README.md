# Keyboard with trackball — custom C3 motherboard

This separate package is named `keybaord_w_trackball` as requested. It targets the repaired JMR A100T D3 card on the C3 carrier. The original BASIC `usb_keyboard` program, programmer defaults and existing Macintosh keyboard/joystick bitstreams are preserved. No hardware is programmed by a build or `--check`.

## Two-drive correction

The owner has confirmed that this input path works with the trackball and a wireless Periboard keyboard, and boots/runs MacPaint. The original packaged Artix image still has two-drive controller defects. See [two-drive correction and tests](../../../docs/TWO_DRIVE_FIX.md). The corrected Artix build preserves the working keyboard/trackball code; U3 does not need another flash. Keep the original image as a rollback reference. The owner confirmed successful operation of the corrected build on the custom FPGA on 2026-10-23.

The [native menu update](../../../docs/FPGA_MENUS.md) adds five-page instructions/credits with a Macintosh-style striped title bar and rounded navigation buttons. It is packaged separately as `Macintosh-JMR-A100T-D3-Trackball-Menus.bit`; the hardware-confirmed TwoSlot image remains available below. Only the menu-overlay RTL differs from that image. The menu update needs a board visual/input check after loading; it requires no U3 or SD-card changes.

Use **[build/Macintosh-JMR-A100T-D3-Trackball-TwoSlot.bit](build/Macintosh-JMR-A100T-D3-Trackball-TwoSlot.bit)** for the corrected two-drive implementation. `build/two-slot-manifest.json`, `build/two-slot-*.rpt` and `build/TWO-SLOT-SHA256SUMS` accompany it. The unsuffixed Artix image remains the original rollback reference. See the [board retest steps](../../../docs/TWO_DRIVE_FIX.md#board-retest).

After rebuilding, preserve that reference with:

```bash
python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY --two-slot
```

## What changes

```text
USB keyboard + trackball
        │
CH9350L USB host — state 2, 115200 baud
        │ complete keyboard AND relative-mouse reports
U3 Lattice: keybaord_w_trackball.bit
        │ KEYBOARD_TX / JP1 pins 1–2
Artix: Macintosh-JMR-A100T-D3-Trackball.bit
        ├── keyboard presses, releases and modifiers
        └── relative movement + Macintosh mouse button
```

The CH9350L is the USB host. Its working firmware already defines keyboard and mouse reports. The user-programmable U3 is a separate Lattice device: the original program converted keyboard input to ASCII; this image forwards the complete UART stream. The Artix decoder interprets both report types. This is not a replacement USB stack or a CH9350 firmware reflash.

**Both matching images are required.** The new U3 image is byte-identical to the existing Macintosh `build/keyboard-image/keyboard_reports.bit` (SHA256 `e57d16dc9b35c693ed47ec7c10f9657480a8c6d14f7a6598f8772c2a4427d87f`). If that raw-report image is already installed, do not reflash U3 just to enable the trackball; only the new Artix image is needed. Flashing U3 alone cannot add trackball input to the existing Macintosh joystick build. The new Artix variant selects trackball input instead of the joystick and leaves I²C released. The default board top and old packaged bits remain unchanged. Nexys uses different hardware and cannot use these images.

## Build and test

From the Macintosh project root:

```bash
hardware/keyboard/keybaord_w_trackball/build.sh
python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream
```

The completed local images are `build/keybaord_w_trackball.bit` for U3 and `build/Macintosh-JMR-A100T-D3-Trackball.bit` for Artix. Their targets are different.

The first command simulates U3 forwarding and the UART-to-Mac quadrature/button path, reruns the keyboard chord/queue/recovery suite, then synthesizes and packs U3. Its output is `build/keybaord_w_trackball.bit` within this folder, with a source/checksum manifest. The second builds the complete Artix Macintosh variant under this folder's `build/fpga/runs/bitstream/`; it never overwrites the existing board package. Routed timing and DRC must pass before a bitstream is emitted. Its manifest records source and ROM hashes. After a rebuild, run `python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY` with that successful run directory to validate its hashes and refresh the convenient Artix copy and reports in this package’s `build/` folder.

Tools: the existing OSS CAD suite, Verilator/C++/make, Python and Vivado. `build.sh` stages an unchanged-logic declaration-order adjustment to upstream `ps2_mouse.v` for Icarus; it never edits the upstream file. Generated Artix images include the installed Macintosh ROM and remain local.

## Programming and reverting

First read the [tested carrier power/JTAG procedure](../../programming/README.md). Remove the Artix card with all power disconnected before programming U3. Use carrier USB-C power and its micro-USB CONSOLE + PROGRAM data connection; disconnect other FT2232 programmers. The wrapper retains the original single-device, FTDI channel A, Lattice ID and checksum checks.

From this folder, verify files without accessing any hardware:

```bash
python3 program_keyboard.py --firmware trackball --check
python3 program_keyboard.py --firmware recovery --check
```

When deliberately testing the candidate:

```bash
python3 program_keyboard.py --firmware trackball --detect-only
python3 program_keyboard.py --firmware trackball --flash
```

Power off before reinstalling the Artix card. Keep JP1 on pins 1–2. Load the **new Trackball Artix image** with the existing external FT2232 channel B JTAG procedure, omitting `-f` for a temporary load. The U3 bit is for a Lattice part and the Macintosh bit is for an Artix part: never interchange them.

To restore the known working BASIC keyboard path, remove the Artix card with power off and use:

```bash
python3 program_keyboard.py --firmware recovery --detect-only
python3 program_keyboard.py --firmware recovery --flash
```

Then restore the BASIC FPGA image. `recovery/` contains an exact copy of the working BASIC keyboard sources and image, with checksums. `originals.json` records the originals and prior Macintosh bitstream hashes. The original BASIC programmer remains unchanged and is also a recovery option. Returning to the earlier Macintosh keyboard-plus-joystick image uses its existing raw-report U3 image; it is not the BASIC ASCII firmware.

## USB compatibility and physical test

WCH documents state-2 keyboard frames `57 AB 01` followed by 8 bytes, and relative mouse frames `57 AB 02` followed by buttons, signed X, signed Y and wheel. The new parser accepts both interleaved, consumes payload by length, validates UART stop bits and rejects partial frames. It preserves key-up and held modifiers. Mouse Y is converted to the existing Mac convention; the existing one-button Mac interface treats any of the three mouse button bits as its single button. Wheel data is decoded but not assigned a Macintosh action.

Sources: [WCH datasheet download](https://www.wch-ic.com/downloads/CH9350DS.PDF.html?type=en), [manufacturer V2.3 datasheet mirror](https://wiki.kamamilabs.com/images/b/bf/CH9350DS.pdf), and the board's original `sources/CH9350DS.pdf`. V2.3 mentions support for a single keyboard or mouse with a built-in hub. That is not a guarantee that both devices behind a combined keyboard/trackball's internal hub enumerate correctly. The chip revision and actual device descriptors still matter. U3 cannot forward a report the USB host never produces.

On the physical board, test plain keyboard input first, then the intended trackball with spare hub ports empty. Verify movement in all directions, click, held drag/drawing, release, typing while moving, Shift/Command chords, and unplug/replug. Confirm actual `57 AB 02` traffic if the trackball remains silent. State-2 disconnect handling is not proven; a quiet mouse cannot be distinguished from an unplugged one using silence alone. Reset if a held button/key remains latched after unplugging. Absolute-mode packets are rejected, not misinterpreted as keyboard data.

Digital tests and implementation reports do not prove USB enumeration or real hardware operation. See `VALIDATION.md` for the exact tested scope.

## Source ownership

- `recovery/`: byte-for-byte copies of the working original BASIC keyboard files.
- `keyboard_reports.sv` / `.lpf`: existing Macintosh U3 raw-report forwarder and proven C3 pins (4 clock, 11 host RX, 13 UART TX); unchanged logic.
- `mac_keyboard_trackball.sv`: the earlier prepared trackball candidate, derived from Macintosh `mac_keyboard.sv`, now tested with the original keyboard suite and real mouse-interface logic.
- `top_macintosh_a100t.sv`: isolated copy of the current board wrapper, with its keyboard/joystick input block replaced by the combined decoder.
- Build scripts: isolated adaptations of the project's existing flow. The Macintosh CPU, storage, video and native menus remain the shared current sources.
- `program_keyboard.py`: explicit candidate/recovery selector around the original checked C3 programmer; neither default is changed.
