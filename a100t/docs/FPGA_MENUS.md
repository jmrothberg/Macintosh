# FPGA menus and instructions

The FPGA adds a **Disks** menu and a **Screen** menu. Disks is the last menu on the right, including while a game is showing its own menu bar, so a disk can be changed without returning to Finder. Screen is drawn only on Finder's menu bar. One title in the last position leaves the game's own menus visible. Two titles there covered the game's last menu. **Screen → 512 x 342** is the centered picture in 640×480. **Screen → 1024 x 600** fills a 1024×600 panel; the picture is slightly wider than the original Mac, and 84 of the 342 rows are one line shorter than the others. It has no Downloads menu: Macintosh applications save into their mounted disk images on the microSD card. The web emulator has separate browser controls and help content.

Choose **Disks > Instructions / credits** for five pages: Using your Macintosh, Changing disks, Saving your work, JMR integration, and Core credits. Previous and Next buttons are inside that window; unavailable directions are drawn dimmed and do not respond. The centered footer shows the current page out of five. The upper-left close box returns to Finder. Reopening help starts at page one. Disk-list Previous/Next controls only appear when the catalogue has more than twelve entries; those controls page the disk list, not help. The row highlights under the cursor, and the click split follows the drawn words (Previous on the left, Next on the right).

## Appearance and implementation

Finder and applications draw their original windows and dialogs through the original ROM/software. The added Disks menu and help window are custom RTL overlays, not Macintosh Window Manager or Dialog Manager windows. They use the extracted Macintosh font and original arrow artwork. The striped document title bar, close box, rounded footer buttons and centered page count follow the browser overlay. Their drawing and event handling are custom; they are not a pixel-identical reproduction of native Macintosh dialogs. They do not modify guest RAM or replace the desktop/startup graphics.

The overlay observes the guest menu bar, receives the guest cursor position, and captures clicks only for its own controls. Its text is rendered into a monochrome bitmap. Help pagination is independent of disk catalog pagination.

## Custom-board image

Load [fpga/Macintosh.bit](../fpga/Macintosh.bit) using the existing custom-board JTAG procedure. U3 firmware needs no change when the keyboard and trackball already work. This is for the custom A100T D3 / C3 board, not Nexys.

The image confirmed on the board on 2026-10-23, before the Screen menu, is [archive/previous-working/Macintosh.bit](../archive/previous-working/Macintosh.bit), SHA256 `4a89449bd03d63758327601b83de40482b8c230274efc1e4b1045fabcbc85a2c`. Trackball, keyboard, five-page help, `- Boot` selection and disk-list paging were confirmed on that image.

A catalogue name ending in **- Boot** mounts that image on drive 0 and restarts the guest. `BOOT.DSK` is not rewritten, so the next power-on is Write & Paint again. On the working 512K image, [fpga/Macintosh-512k-3.bit](../fpga/Macintosh-512k-3.bit), **Disks → Restart with Write & Paint** leaves a booted game. It is a `- Boot` pick of the card's `BOOT.DSK`, whose place in the list the card reader records at power-on, so it never restarts into the game that was running. Drive 2 keeps its disk. On the other images, power off and on. While a game hides the menu bar there is no Disks menu. While it shows its own menu bar, the working 512K image keeps Disks in the last position, so Save Games can be chosen there. On the working 512K image, that - Boot pick also clears both drives and mounts the next card file. [fpga/Macintosh.bit](../fpga/Macintosh.bit) is the working 128K image and leaves drive 1 as it was. [fpga/Macintosh-512k.bit](../fpga/Macintosh-512k.bit) boots 512K but does not mount the next file, so two-disk games still ask for the second disk. Ordinary non-boot picks still use an empty drive and do not restart.

With [Macintosh-512k-4.bit](../fpga/Macintosh-512k-4.bit), a paired game can eject either floppy and get it back in the same drive. This handles repeated disk changes, including a return to the startup disk. The menu’s **Restart with Write & Paint** command still boots Finder.

### Ideas for later

- **Instructions row.** Instructions works but does not highlight under the cursor the way the disk names, Previous, Next and Restart do. On the 128K image, Rescan also does not highlight, and it only acts when both drives are empty, which does not happen while Write & Paint stays in a drive.
- **Esc, Eject swap and Restart.** A 2026-10-31 build added Esc to open Disks on any screen, a drive 2 swap between disk 2 and Save Games when a game ejects it, and Restart Write & Paint. On the board it showed a disk with an X at power-on, then a blinking question mark. The previous image booted on the same card. In simulation the 128K and 512K machines booted the same as before, so the cause was not found. That code and image are kept in [archive/buggy-trying-to-improve](../archive/buggy-trying-to-improve/README.md). Add these back one at a time, with a board test after each build.
- **Quit screens without a menu bar.** When Déjà Vu quits, it shows a full-screen box with Finder and Restart buttons. Neither button worked on the board. That screen has no menu bar, so Disks is not drawn there; that is intended, not a special case. Power off and on to leave it. Why the buttons fail was not investigated; the game disk may not have a Finder to return to.

Rebuild with `python3 hardware/keyboard/keybaord_w_trackball/build_fpga.py --bitstream`, then package with `python3 hardware/keyboard/keybaord_w_trackball/package_fpga.py RUN_DIRECTORY`.

## Validation

Run `python3 tests/test_native_menu.py`. It drives the RTL overlay over a saved genuine guest raster, exercises all five help pages in both directions, checks page boundaries and round-trip bitmap equality, and verifies the single-page disk list has no Previous/Next text. It also checks disk insertion handshakes, mouse input isolation, startup/fullscreen hiding and About artwork. Packed text strings are checked for exact width to prevent clipping. This is a component raster test, not a new full-system or hardware acceptance run.

![Using your Macintosh](evidence/fpga-menu-help.png)

![Changing disks](evidence/fpga-menu-help-page2.png)

![Saving your work](evidence/fpga-menu-help-page3.png)

![JMR integration](evidence/fpga-menu-help-page4.png)

![Core credits](evidence/fpga-menu-help-page5.png)
