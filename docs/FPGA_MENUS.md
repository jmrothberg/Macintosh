# FPGA menus and instructions

The FPGA adds one **Disks** menu. It has no Downloads menu: Macintosh applications save into their mounted disk images on the microSD card. The web emulator has separate browser controls and help content.

Choose **Disks > Instructions / credits** for five pages: Using your Macintosh, Changing disks, Saving your work, JMR integration, and Core credits. Previous and Next buttons are inside that window; unavailable directions are drawn dimmed and do not respond. The centered footer shows the current page out of five. The upper-left close box returns to Finder. Reopening help starts at page one. Disk-list Previous/Next controls only appear when needed for more than twelve catalog entries; those controls page the disk list, not help.

## Appearance and implementation

Finder and applications draw their original windows and dialogs through the original ROM/software. The added Disks menu and help window are custom RTL overlays, not Macintosh Window Manager or Dialog Manager windows. They use the extracted Macintosh font and original arrow artwork. The striped document title bar, close box, rounded footer buttons and centered page count follow the browser overlay. Their drawing and event handling are custom; they are not a pixel-identical reproduction of native Macintosh dialogs. They do not modify guest RAM or replace the desktop/startup graphics.

The overlay observes the guest menu bar, receives the guest cursor position, and captures clicks only for its own controls. Its text is rendered into a monochrome bitmap. Help pagination is independent of disk catalog pagination.

## Custom-board image

Load [Macintosh-JMR-A100T-D3-Trackball-Menus.bit](../hardware/keyboard/keybaord_w_trackball/build/Macintosh-JMR-A100T-D3-Trackball-Menus.bit) using the existing custom-board JTAG procedure. U3 firmware and the microSD contents need no changes. The original and hardware-confirmed TwoSlot images remain available for rollback. This is for the custom A100T D3 / C3 board, not Nexys.

SHA256: `e97bac941ca7028c7c6f2bb98e13a74f60de970fc082fe88ecb78601b4276783`. Routed setup/hold slack is +0.441/+0.036 ns; zero DRC errors, unsafe/unknown CDC endpoints or unconstrained internal endpoints. Eleven existing DSP pipeline advisories remain. Reports and source hashes are in `hardware/keyboard/keybaord_w_trackball/build/menus-*`; [validation summary](evidence/fpga-menu-validation.json).

After loading, choose Disks > Instructions / credits. Check Next through all five pages, Previous back to the first, the disabled first/last buttons, and the close box. This new menu layout has not yet been physically retested. The underlying two-drive and trackball RTL matches the confirmed TwoSlot build.

Rebuild with `python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream`, then package with `python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY --menus`.

## Validation

Run `python3 tests/test_native_menu.py`. It drives the RTL overlay over a saved genuine guest raster, exercises all five help pages in both directions, checks page boundaries and round-trip bitmap equality, and verifies the single-page disk list has no Previous/Next text. It also checks disk insertion handshakes, mouse input isolation, startup/fullscreen hiding and About artwork. Packed text strings are checked for exact width to prevent clipping. This is a component raster test, not a new full-system or hardware acceptance run.

![Using your Macintosh](evidence/fpga-menu-help.png)

![Changing disks](evidence/fpga-menu-help-page2.png)

![Saving your work](evidence/fpga-menu-help-page3.png)

![JMR integration](evidence/fpga-menu-help-page4.png)

![Core credits](evidence/fpga-menu-help-page5.png)
