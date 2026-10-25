# scripts

Tools you run by hand, and the circuit checks that go with them. They are needed. They are not extra copies of the Macintosh.

Day-to-day:

- `copy_disks.py` copies the `disks/` images onto a microSD card.
- `prepare_microsd.py` checks those images and stages names for that copy.
- `serve_rtl.py` is the connection behind `./run_gui.sh`. It keeps sending the circuit’s screen to `http://127.0.0.1:8089/rtl.html` for as long as it runs.
- `make_sim_card.py` builds the fake SD card the simulator uses.
- `bootstrap_ghdl.sh` installs the VHDL tool the simulator build needs.

Making a chip file for the trackball board is **not** these scripts. That is `hardware/keyboard/keybaord_w_trackball/build_fpga.py`, then `package_fpga.py` in that same folder, which copies the result to `fpga/Macintosh.bit`.

The files here with the same names are the older two-board builder:

- `build_fpga.py` and `build_fpga.tcl` compile the Nexys or non-trackball JMR image.
- `package_fpga.py` here gathers those two older images. It does not update `fpga/Macintosh.bit`.
- `build_keyboard.py` only runs the trackball U3 build script.

Picture and font helpers: `generate_about_logo.py`, `generate_menu_font.py`, `extract_menu_font.py`. `prepare_site.py` packs the browser site.

`test_*.py` in this folder are circuit checks (floppy, SD cache, keyboard, SCC, and so on). Run them when you change `rtl/`. The Python checks of menus, disk copy, and the library are in `tests/`.
