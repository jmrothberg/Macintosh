# Buggy: trying to improve disk control (2026-10-31)

This folder keeps an attempt that **does not work on the board**. Do not build or flash from here. The working 512K image is [fpga/Macintosh-512k-2.bit](../../fpga/Macintosh-512k-2.bit), and the project sources were put back to the code that built it.

## What it tried to add

- **Esc** opens the Disks menu on any screen, even when a game hides the menu bar. Esc again closes it.
- **Eject swap.** After a two-disk `- Boot` pick, when the game ejects drive 2, Save Games goes in half a second later. Ejecting Save Games brings disk 2 back.
- **Restart Write & Paint** replaces the Rescan row. It waits for disk writes to finish, then resets the Mac side for 2 ms, like power-on.

## What went wrong

`Macintosh-512k-esc-swap-restart-X-disk.bit` (SHA256 `fc0b133834faeeff85e66c1d4087dda44b3f7aa90a70ac6f79ab234d4a48aeb4`) shows a disk with an X at power-on, then a blinking question mark. The working image boots on the same card when loaded the same way, so the card and `copy_disks.py` are fine.

The cause was not found:

- The 128K and 512K machines were simulated with this code. They booted to "Welcome to Macintosh." exactly like the working code, frame for frame.
- Vivado met timing and gave the same warnings and clock-crossing report as the working build.
- Nothing new runs at power-on. Esc needs a key press, the swap needs a menu boot, and Restart needs a click in the open menu.

## Files

These are copies of the project files as they were for that build:

- `mac_disk_menu.sv` (from `rtl/board/`) has Esc, swap, Restart and the Save Games search.
- `mac128_top.sv` (from `rtl/`) takes Esc out of the keyboard stream and passes Restart out only when storage is idle.
- `top_macintosh_a100t.sv` (from `hardware/keyboard/keybaord_w_trackball/`) turns Restart into a 2 ms reset of the Mac clock domain.
- `mac_keyboard_trackball.sv` (from the same folder) maps USB Esc (usage 41) to code 76. It was unmapped before.
- `test_disk_menu.cpp` (from `sim/`) adds unit tests for Restart, Esc and the swap. They pass.

## Next time

Add one feature at a time to the working code, build, and test on the board after each one. The Restart reset in the board top file and the Esc keyboard change are the parts the full simulator does not cover, so test them first.
