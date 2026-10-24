# docs

Guides and the pictures that prove a test passed. Start with [How the Macintosh runs](HOW_THE_MAC_RUNS.md) for what is on the chip, and [the main README](../README.md) for how to run the browser or load the board.

Use these when you are doing that job:

- [MICROSD.md](MICROSD.md) — copy disks to the card.
- [play-guide.md](play-guide.md) — which game disk is which. File names are the game, plus `BOOT` or `2`. The browser menu matches those names. The FPGA menu uses the name inside the floppy and adds `- Boot`.
- [FPGA_MENUS.md](FPGA_MENUS.md) — the on-screen Disks and help menu.
- [KEYBOARD_AND_BOARDS.md](KEYBOARD_AND_BOARDS.md) and [JOYSTICK.md](JOYSTICK.md) — input on the custom board.
- [NEXYS_A7.md](NEXYS_A7.md) — the other board. Do not load its file on the custom card.
- [simulator.md](simulator.md) — the slow PC circuit simulator.
- [CODE_ORIGINS.md](CODE_ORIGINS.md) — where each piece of code came from.

`evidence/` and `diagrams/` are screenshots and drawings those guides link to. `program-usb-controller.png` and `program-fpga-jtag.png` are the wiring pictures. The commands drawn inside those pictures are old. Follow [the programming guide](../hardware/programming/README.md).
