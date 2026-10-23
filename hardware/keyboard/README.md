# Current keyboard and trackball support

Use [keybaord_w_trackball](keybaord_w_trackball/README.md). Its checked programmer selects the current Lattice image in [fpga/](../../fpga/README.md). Existing working keyboard/trackball installations do not need reflashing for an Artix menu update.

`c3_programmer.py` contains the shared target-ID, image-hash and USB-connection checks. It is called by the current firmware selector, not directly.

Older BASIC/keyboard-only/preparation packages are in the top-level [archive](../../archive/README.md).
