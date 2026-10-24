# disks

The Macintosh floppy images. The browser, the slow circuit simulator, and `python3 scripts/copy_disks.py` all read this folder. `DISK_512K/` is a separate folder and is not copied to the FPGA card.

A `.dsk` file is named for the game. `BOOT` at the end means that game has to be the startup disk. `2` is the second disk of a set. The browser menu uses these names, in alphabetical order. The FPGA menu uses the name written inside the floppy and adds `- Boot` for a startup-only game.

Two files in this folder stay out of the menus. `games-128k.dsk` is the build input for Missile & Orion. `Write Paint-macpaint.dsk` is the simulator’s startup copy.

`write-paint-missile.card.img` is the simulator's fake SD card, not a floppy. Leave it here. The other `.dsk` files are the floppies that get copied onto a real card. [The play guide](../docs/play-guide.md) names each game.
