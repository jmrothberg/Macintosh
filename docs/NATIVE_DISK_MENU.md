# Native FPGA Disks menu

`rtl/board/mac_disk_menu.sv` implements the menu in synthesizable logic. It composes the output raster before VGA capture and the Verilator framebuffer. It does not write Macintosh RAM or substitute a drawn desktop. The local browser hides its HTML menus when the backend reports `core_menu`, leaving the native menu visible.

The controller observes the unmodified guest menu bar and uses two-present/three-absent frame hysteresis. Disks is drawn in the last position of any Macintosh menu bar. Screen is drawn only on Finder's menu bar, recognized by the Special title and a blank right side, so a game keeps its own menus. Startup screens and games that hide the Macintosh menu bar receive no overlay. Actual CPU-written Mouse coordinates are shadowed by the core; relative motion continues to the guest. Clicks owned by the menu are suppressed until release, including clicks that close the menu outside its border.

Disks lists twelve actual MFS volume names per page, with Previous/Next controls that highlight under the cursor. Mounted images have a checkmark and cannot be inserted twice. An ordinary selection uses an empty drive and waits for the storage handshake; it never forces guest ejection. A name ending in - Boot restarts onto that image. The next file on the card, written there by copy_disks.py, is mounted in the other drive first and both drives are cleared if they were already full. A boot disk with no such next file leaves drive 2 as it was. That behavior is in the working 512K image, `fpga/Macintosh-512k-3.bit`. The 128K file was not rebuilt, and `fpga/Macintosh-512k.bit` does not mount the next file. In the working 512K image the bottom row is Restart with Write & Paint: a boot pick of `startup_index`, the catalog index `fat32_image` records when it mounts BOOT.DSK. The row highlights under the cursor. The other images use a power cycle to return to Write & Paint. Quit software and use Finder File → Eject before replacing its disk. Insertion waits only for the target drive to be empty, stopped and past its eject interval; the other drive may keep its motor running. The mapper retains the other drive’s cached track and yields to any new save before retrying its FAT walk. A malformed candidate is rejected without discarding the boot mapping. On the 128K image, Rescan requires both drives ejected and stopped. Instructions/credits opens a short native help panel with a close box. There is no Downloads menu in the FPGA.

![Native menu rendered by RTL](../web-emulator/evidence/native-disks-menu.png)
![Native instructions rendered by RTL](../web-emulator/evidence/native-menu-help.png)

## Font and resources

`scripts/generate_menu_font.py` converts the existing original Chicago12 and ROM-arrow JSON assets into `rtl/board/mac_menu_font.vh`; artwork retains its original attribution. One sequential glyph renderer builds a 175,104-bit text plane after content changes, using six inferred block RAM tiles. Rectangles, selection inversion and the original arrow compose over that plane. A one-pixel-ahead synchronous read preserves the guest raster phase. Text may briefly disappear while the changed plane is rebuilt.

Vivado 2026.1 standalone synthesis of the complete menu and About overlay uses 4,983 LUTs, 3,171 registers, six block RAM tiles and no DSPs, with +20.673 ns internal pre-route slack at 32.5 MHz. Both complete board builds pass routed timing and DRC; see [board evidence](evidence/two-board-implementation.json). Physical-board acceptance is separate.

## Validation and limits

Run `python3 tests/test_native_menu.py` with Verilator, a C++ compiler and Pillow installed. It uses a saved actual Finder raster, drives the native module, and tests menu recognition, relative-motion preservation, withheld guest clicks, mounted/occupied-drive refusal, pagination, ready/done handshakes, rescan, help and full-screen hiding. It also checks that pixels outside the overlay remain identical to the guest. Test images are unit-renderer evidence; integrated ROM/Finder disk-switching and physical joystick/VGA acceptance are separate gates.

The bar detector is a pixel heuristic, not a universal guest-OS API. Mouse coordinates depend on classic Macintosh low-memory behavior. Menu selection does not make an incompatible program run on 128K. Source-matched full-system synthesis/timing and MacPaint cold reopen pass. Changes to this circuit require new implementation and application checks.

## Finder About artwork

The circuit recognizes the two actual customized Finder About text lines in the
raw guest raster, excluding the CPU-tracked cursor rectangle. Only that dialog
gets the shared 190×95 monochrome Enterprise bitmap; the original ROM arrow
retains priority above it. No guest RAM changes or substitute desktop are made.
`generate_about_logo.py` derives the PNG and RTL row lookups from the existing
artwork and recognition signatures. The browser uses the same PNG and suppresses
its HTML logo when the native circuit provides it. Signature mismatch removes
the overlay on the next frame. Unit tests use a real About screenshot with host
decorations removed and verify exact output, negative signatures and cursor
priority. Full application/storage acceptance remains a separate gate.

![Native RTL overlay component raster](../web-emulator/evidence/native-about-overlay.png)

## Integrated GUI evidence

The final core displays actual FAT32 labels and mounted checks, and refuses a replacement when both drives are occupied. MacPaint File → Quit removes its palettes and Finder’s regular menu bar returns. See [integration evidence](evidence/rtl-native-integration.json).

![Actual native catalogue](evidence/rtl-native-catalogue.png)
![Occupied-drive protection](evidence/rtl-native-occupied.png)

Actual native insertion, Finder eject and reinsertion pass on the corrected core using a disposable repaired card. The boot disk remains mounted throughout. [Disk-exchange acceptance](RTL_DISK_EXCHANGE_ACCEPTANCE.md) provides the actual guest screenshots, card/core hashes and test limits. Physical joystick/VGA acceptance remains pending.
