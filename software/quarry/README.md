# Quarry

Quarry is the original first-person block game for the 512K Macintosh. The source is C, cross-compiled to 68000 code by `m68k-linux-gnu-gcc` in a Docker image. `pack.py` wraps the image as a single-segment application. `build_disk.py` writes `disks/512K/Quarry.dsk`.

```
make -C software/quarry disk     # cross-compile, pack, write the disk
make -C software/quarry host     # run the game logic checks on this computer
```

`make` does not rebuild `quarry.elf` when only the flags change. Delete `quarry.elf` first.

## Status (2026-11-14)

- The browser (Mini vMac, 512K) plays it.
- The 512K FPGA (`fpga/Macintosh-512k-3.bit`) runs it, but it is too slow to play. Speeding it up is still to do.

## Rules for the real 68000

The browser's Mini vMac does not raise address errors. The FPGA's 68000 does. A word or long access at an odd address is system error **ID 2** on the board, even when the browser runs the game.

- `-fno-store-merging` stays in the Makefile. Without it, GCC joined `hp` and `on_ground` into one word store at odd offset 0xB195 of the game record, and the board crashed while making the world.
- `-Werror=frame-larger-than=2048` stays too. An application gets about 8 KB of stack. `save_import` once copied the whole 45 KB game record onto the stack, and loading a save ran over the heap.
- The game record and the save buffer come from `NewPtrClear`, not the stack.
- Byte buffers given to the Toolbox (`GetKeys`, Pascal strings) are on even addresses.

Before a new build goes on the card, check the disassembly for word or long accesses at odd offsets. A Mini vMac built with an odd-address trap in `get_word`, `put_word` and the long accessors in `MINEM68K.c` finds the rest while the game runs.
