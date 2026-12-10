# Shared Macintosh disk library

The A100T FPGA, Xteink X4 Pro and desktop emulator use this top-level library. Each raw `.dsk` is a whole Macintosh floppy with its own applications, documents and free space.

- The `.dsk` files here include Write & Paint, games and Save Games. [512K/](512K/) holds additional disks for 512 KB machines. **BOOT** in a source filename marks a startup disk. **2** identifies a second disk.
- `games-128k.dsk` is a build input. `Write Paint-macpaint.dsk` is a simulator startup copy. Local `.card.img` files are complete simulated SD cards and can contain saved work.
- [downloads/](downloads/) holds original archives and source media. [conversion-tools/](conversion-tools/) contains disk conversion tools. A local `LC/` folder, when present, holds later Macintosh reference images outside the shared menu.

On the hardware microSD, Write & Paint is `BOOT.DSK`. The card tools give other images stable short filenames at the root. Use `python3 x4-pro/copy_disks.py --library` with the card inside the reader or `python3 a100t/scripts/copy_disks.py` with the card in your computer. [Card format and saves](../a100t/docs/MICROSD.md) · [Game guide](../a100t/docs/play-guide.md)
