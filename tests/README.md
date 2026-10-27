# tests

Python checks for the tools and the menu. They are needed. They do not build a bitstream and they do not program the board.

- `test_native_menu.py` checks the Disks and help screens. Run this before making a new chip file.
- `test_copy_disks.py` and `test_prepare_microsd.py` check the microSD copy.
- `test_mac_software.py` and `test_personalize_finder.py` check the disk library and the Finder wording.
- `test_gui_input.py`, `test_gui_launch.py`, and `test_rtl_card.py` check the slow circuit window and its card file.
- `test_keyboard_programmer.py` checks the U3 programmer's file checks. It does not plug into the board.

Circuit checks that compile Verilog live in `scripts/test_*.py` and `sim/`.
