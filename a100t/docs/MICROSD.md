# microSD disks and saves

The FPGA uses a normal **MBR-partitioned FAT32 microSD card**. Each root-level `.DSK` file is a complete 400 KiB Macintosh MFS disk. Finder reads the internal Mac filesystem to display application and document icons. The SD card can hold many images; it is not limited to the capacity of one floppy.

## Share the card with the Xteink X4 Pro

With the card inside the X4 Pro, `python3 x4-pro/copy_disks.py --library` adds missing catalog images over USB-C using the A100T root filenames. Existing disk images retain their saves. Save and close the current document, then shut down before moving the card to the other machine. [Xteink USB transfer instructions](../../x4-pro/README.md#copy-disks-over-usb-c)

## Copy the installed library

Stop the FPGA, insert the card, then run:

```bash
cd /home/jonathan/Macintosh
python3 scripts/copy_disks.py
```

The source is `disks/` and `disks/512K/`. The browser and RTL simulator use `disks/`, and the browser also opens `disks/512K/`. With one FAT32 card mounted, that card is used. When several are mounted, the script asks which one. You can still pass a folder. An empty card is formatted as MBR FAT32. A card that already has files is left alone. The script validates installed images, adds `BOOT.DSK` and stable eight-character `.DSK` names, and prints their labels. A disk already in the current set keeps its saves. An older image of the same game, left under a previous filename, is removed. Safely eject the card before moving it to the board. An existing staging directory also works.

To add another compatible image manually, copy it into the card root with an unused 8.3 `.DSK` filename. It must be a raw 409,600-byte MFS image. Its Macintosh volume name appears in Disks; it need not match the PC filename. Archives, DC42 headers, HFS/800K images and loose application files are not supported. Merely renaming an archive does not convert it.

## Use the disks

`BOOT.DSK` starts the Mac automatically as Write & Paint. Disks lists the actual card catalogue, twelve names per page, and marks mounted images. Select an unmounted image for an empty drive. Eject a software disk inside Finder before replacing it; leave the boot disk available. A writable image cannot be mounted twice. Selection waits for the storage controller to be idle.

Files whose 8.3 name starts with `Z` are marked **- Boot**. On the working 512K image, `fpga/Macintosh-512k-3.bit`, choosing one clears both drives, restarts onto that disk, and mounts the next card file in the other drive. That next file starts with `Y` and the same seven letters. A boot disk with no partner leaves the other drive empty. The 128K image, `fpga/Macintosh.bit`, and the earlier 512K image, `fpga/Macintosh-512k.bit`, do not mount that next file, so a two-disk game still asks for its second disk. On the working 512K image, **Disks → Restart with Write & Paint** returns to Write & Paint. On the others, power off and on. The card's `BOOT.DSK` is not changed. `disks/Save Games.dsk` is a blank volume named **Save Games**. On the 128K image, mount it in drive 2 before a `- Boot` pick when a game asks for a separate save disk. On the working 512K image, Disks stays on the game's menu bar, so Save Games can be chosen from there when the game asks for a disk. `scripts/copy_disks.py` adds it and keeps existing files, including later saves inside that image.

Normal Macintosh Save updates sectors **inside the existing image on SD**. The FPGA therefore has no Downloads menu. Browser Mini vMac copies instead live in browser memory and still need Downloads. The RTL browser frontend writes its simulated card file automatically; those writes do not modify the original library images.

On the 128K image, Rescan is allowed only with both drives ejected and storage idle. The working 512K image has Restart with Write & Paint in that row instead. Copy new files while the FPGA is stopped, then restart. Do not remove an active card or let the computer and FPGA own its filesystem simultaneously. Rescan is not hot-swap support. Back up valuable saved images on your computer.

## Controller limits

- First MBR partition type 0B/0C; 512-byte sectors; 1–128 sectors per cluster.
- Up to 64 root-level 400K `.DSK` entries; the menu pages the catalogue. Overflow is reported.
- Fragmented image files and chained root directories (bounded to 128 clusters).
- One or two mirrored FATs; active-FAT selection is unsupported.
- Two independent validated sector maps, read-only attributes, duplicate-mount rejection and serialized SD I/O.
- In-place writes only: no FAT allocation, image resizing, directory creation or filesystem repair.

GPT, exFAT, FAT16, long-filename-only lookup, subfolders, card hot-swap and power-loss recovery are not implemented. Macintosh free space is the free space **inside its disk image**, not free space on the surrounding card. MacPaint needs writable workspace inside its image.

## Test the same path locally

```bash
./run_gui.sh
```

The launcher creates a persistent FAT32 card file at `disks/write-paint-missile.card.img` on first use and opens the RTL display at port 8089. Subsequent runs preserve it. Use `--card /absolute/path/card.img` for another existing card file. `--macpaint` chooses a separate application-startup working card. Boot is much slower than Mini vMac because every FPGA clock is simulated.

For an explicit new fixture:

```bash
python3 scripts/make_sim_card.py --boot "disks/Write & Paint.dsk" \
  --disk "disks/Missile & Orion.dsk" --output build/test-card.img
python3 GUI.py --card build/test-card.img
```

The fixture tool creates a regular file using `mkfs.fat`; it never formats a physical device and refuses existing output. The older `prepare_microsd.py` and raw-LBA backend remain engineering regression tools, not the default transfer workflow.

## Validation boundary

FAT32 and two-drive cache tests cover fragmentation, labels, mount/unmount, rejected selections, sector write/readback and isolation of the other disk and FAT metadata. Native menu tests cover selection, mounted checks, paging, help and startup visibility. MacPaint saved through the RTL SD path and reopened on a cold start of the final core with an exact pixel match ([evidence](RTL_MACPAINT_ACCEPTANCE.md)). Actual native-menu insertion, Finder eject and reinsertion also pass on a disposable repaired card ([evidence](RTL_DISK_EXCHANGE_ACCEPTANCE.md)). Physical card operation confirmed on the custom board 2026-10-23: owner copied the library with `scripts/copy_disks.py`, booted Write & Paint and launched games from the card; see [FPGA completion](FPGA_COMPLETION.md).

## Disk exchange and saves

Inserting into an ejected, stopped drive does not require the other drive’s motor to stop. The controller retains the other drive’s cached track. A save arriving during a FAT mapping walk gets priority at the next completed SD read; the controller commits the save and retries insertion. Invalid candidate cluster chains leave the existing boot mapping usable. Physical SD transport failures still stop storage until reset; the controller does not promise power-loss recovery.
