# Current FPGA release

The supported current programming path is the repaired **JMR A100T D3 / C3 with keyboard and trackball**. Use [fpga/Macintosh.bit](../fpga/Macintosh.bit) and the [programming guide](../hardware/programming/README.md). Existing working U3 installations need no update for the menu release.

The owner confirmed keyboard/trackball, boot, MacPaint and the two-drive correction on the custom FPGA. The latest release changes only the menu RTL: five help pages, Macintosh-style window chrome and correct navigation. It passes native raster simulation and routed timing/DRC; the new layout awaits a physical visual/input check. [Menu evidence](FPGA_MENUS.md) · [Two-drive evidence](TWO_DRIVE_FIX.md).

Routed setup/hold slack is +0.441/+0.036 ns, with zero DRC errors, unsafe/unknown CDC endpoints or unconstrained internal endpoints. Eleven DSP pipeline advisories remain. Utilization is 21,294 LUTs, 16,147 registers and 64.5/135 BRAM tiles. Exact source/ROM hashes and reports are in `fpga/`.

The circuit includes a 68000 CPU, 128K RAM, original ROM, video/audio/input peripherals, two virtual floppy drives and FAT32 SD storage. Save writes into the image on microSD. Live physical card removal is unsupported; power off before removing/reinserting it. Fullscreen applications can hide the native menu overlay.

Build with `python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream`, then publish with `python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY`. The package command archives the previous release before replacing `fpga/`; it does not flash hardware.

Nexys and joystick-only release images are archived, not alternate current defaults. Their source remains available for development. Never load the current custom-board image onto Nexys. Earlier acceptance evidence applies only to the source hashes recorded in each report.
