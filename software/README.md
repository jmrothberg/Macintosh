# Software staging

Run `python3 scripts/prepare_microsd.py --image disks/MacWrite-1.0-MacPaint-1.0.dsk --output software/microsd-fat32` from the repository root. Copy the generated **BOOT.DSK** to the root of a normal MBR/FAT32 card. Programs and Finder belong inside that image.

The hardware loader is implemented and simulated; the board bitstream is not ready. No physical card is modified by this script. See [microSD guide](../docs/MICROSD.md). Generated packages and software assets are ignored by Git.
