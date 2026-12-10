# rtl

The circuit that is both the slow simulator and the Artix bitstream. A plain-language map of which files we wrote and which we used is in [How the Macintosh runs](../docs/HOW_THE_MAC_RUNS.md).

`mac128_top.sv` wires the Macintosh together. `board/` is the VGA, audio, keyboard, joystick, and the two board tops. The 68000 and the classic Macintosh chips are the MiSTer files, some of them edited in this folder. `sd_spi_master.sv` is from the JMR BASIC board.

`build.py` compiles this folder for the PC simulator. Vivado compiles it for the chip. Neither step programs the board.
