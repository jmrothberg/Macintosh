# Current keyboard, trackball and board setup

Use the repaired **A100T D3 card on the C3 carrier** with the [current trackball implementation](../hardware/keyboard/keybaord_w_trackball/README.md). The owner confirmed it with a trackball and wireless Periboard keyboard.

The CH9350L USB host emits keyboard and relative-mouse reports. U3 forwards them; the Artix decoder supplies Macintosh keys, movement and the single mouse button. U3 is the programmable Lattice chip, not the USB host firmware.

Current images are in [fpga/](../fpga/README.md). Follow [the power, U3 and JTAG procedure](../hardware/programming/README.md). If keyboard/trackball already work, leave U3 alone. Keep JP1 on pins 1–2 for input.

Nexys has different hardware and pin assignments; do not use these images on it. Superseded keyboard-only and joystick setups are retained in [archive/](../archive/README.md).
