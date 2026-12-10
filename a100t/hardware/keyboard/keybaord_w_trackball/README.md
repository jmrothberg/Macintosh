# Keyboard and trackball — custom Macintosh FPGA

This is the current input implementation for the repaired A100T D3 card on the C3 motherboard. The spelling `keybaord_w_trackball` is retained for existing commands.

Use **[fpga/Macintosh.bit](../../../fpga/Macintosh.bit)** for Artix and **[fpga/keyboard-trackball.bit](../../../fpga/keyboard-trackball.bit)** for Lattice U3. The two files target different chips. If the keyboard and trackball already work, leave U3 unchanged and update only Artix. Follow the [programming guide](../../programming/README.md).

The CH9350L hosts USB devices; U3 forwards its complete keyboard/mouse reports. `mac_keyboard_trackball.sv` interprets them for the Macintosh. This is not a replacement USB stack. Keyboard/trackball operation, including a wireless Periboard keyboard, and corrected two-drive operation have been confirmed by the owner. The newest help-menu layout passes raster and routed timing checks and awaits a board visual check.

## Check and program U3

From the project root:

```bash
python3 hardware/keyboard/keybaord_w_trackball/program_keyboard.py --firmware trackball --check
```

This verifies files only. For initial U3 setup, follow the power/card-removal and cable steps in the programming guide before using `--detect-only` and `--flash`. The selector preserves the original target-ID, checksum and single-device checks.

## Build

```bash
bash hardware/keyboard/keybaord_w_trackball/build.sh
python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream
python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY
```

The first command builds/tests U3 and the input decoder. The second builds the whole Artix system. The third validates both builds, archives the previous current release, and publishes `fpga/`. Generated build files are not the release-selection directory. No build step programs hardware.

The Macintosh CPU, disk controller, video and menu logic remain shared project sources. Keyboard/trackball RTL and the board wrapper here provide the custom-board input path. `keyboard_reports.sv` and `.lpf` retain the proven U3 forwarding logic and pins.

[Validation](VALIDATION.md) · [Menu layout](../../../docs/FPGA_MENUS.md) · [Previous board image](../../../archive/previous-working/README.md)
