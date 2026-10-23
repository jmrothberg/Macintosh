# Native FPGA Disks menu

`rtl/board/mac_disk_menu.sv` implements the menu in synthesizable logic. It composes the output raster before VGA capture and the Verilator framebuffer. It does not write Macintosh RAM or substitute a drawn desktop. The local browser hides its HTML menus when the backend reports `core_menu`, leaving the native menu visible.

The controller observes the unmodified guest menu bar and uses two-present/three-absent frame hysteresis. Startup screens and games that hide the Macintosh menu bar receive no overlay. Actual CPU-written Mouse coordinates are shadowed by the core; relative motion continues to the guest. Clicks owned by the menu are suppressed until release, including clicks that close the menu outside its border.

Disks lists twelve actual MFS volume names per page, with Previous/Next controls. Mounted images have a checkmark and cannot be inserted twice. Selection uses an empty drive and waits for the storage handshake; it never forces guest ejection. Quit software and use Finder File → Eject before replacing its disk. Rescan requires both drives ejected. Instructions/credits opens a short native help panel with a close box. There is no Downloads menu in the FPGA.

![Native menu rendered by RTL](../web-emulator/evidence/native-disks-menu.png)
![Native instructions rendered by RTL](../web-emulator/evidence/native-menu-help.png)

## Font and resources

`scripts/generate_menu_font.py` converts the existing original Chicago12 and ROM-arrow JSON assets into `rtl/board/mac_menu_font.vh`; artwork retains its original attribution. One sequential glyph renderer builds a 175,104-bit text plane after content changes, using six inferred block RAM tiles. Rectangles, selection inversion and the original arrow compose over that plane. A one-pixel-ahead synchronous read preserves the guest raster phase. Text may briefly disappear while the changed plane is rebuilt.

Standalone Vivado 2026.1 synthesis estimated 4,400 LUTs, 3,139 registers, 6 block RAM tiles and 0 DSPs. Internal pre-route setup slack was +21.304 ns with a 32.5 MHz clock constraint. This is an out-of-context estimate, not full-system timing closure or physical-board acceptance. The standalone DRC lacked board configuration properties; board XDC files supply them.

## Validation and limits

Run `python3 tests/test_native_menu.py` with Verilator, a C++ compiler and Pillow installed. It uses a saved actual Finder raster, drives the native module, and tests menu recognition, relative-motion preservation, withheld guest clicks, mounted/occupied-drive refusal, pagination, ready/done handshakes, rescan, help and full-screen hiding. It also checks that pixels outside the overlay remain identical to the guest. Test images are unit-renderer evidence; integrated ROM/Finder disk-switching and physical joystick/VGA acceptance are separate gates.

The bar detector is a pixel heuristic, not a universal guest-OS API. Mouse coordinates depend on classic Macintosh low-memory behavior. Menu selection does not make an incompatible program run on 128K. Full-system synthesis/timing and application save/reopen acceptance must be repeated after integration before generating a board bitstream.
