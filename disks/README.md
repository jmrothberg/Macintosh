# disks

The Macintosh floppy images. The browser, the slow circuit simulator, and `python3 scripts/copy_disks.py` all read this folder. `DISK_512K/` is a separate folder and is not copied to the FPGA card.

A `.dsk` file is named for the game. `BOOT` at the end means that game has to be the startup disk. `2` is the second disk of a set. Both the browser menu and the FPGA menu show that startup disk as `Name - Boot`. `scripts/copy_disks.py` writes the game name into the floppy so the FPGA is not left with an older title such as PENGUIN or $$$$.

Two files in this folder stay out of the menus. `games-128k.dsk` is the build input for Missile & Orion. `Write Paint-macpaint.dsk` is the simulator’s startup copy.

`write-paint-missile.card.img` is the simulator's fake SD card, not a floppy. Leave it here. The other `.dsk` files are the floppies that get copied onto a real card. [The play guide](../docs/play-guide.md) names each game.
