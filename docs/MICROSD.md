# microSD software transfer

## Copy the installed library without replacing saves

With the FPGA stopped, mount an MBR/FAT32 microSD card on your computer and run:

```bash
cd /home/jonathan/Macintosh
python3 scripts/copy_disks.py /media/jonathan/YOUR_CARD
```

Use the actual mounted card path. The script does not format anything. It copies the default image as `BOOT.DSK` and other installed images as stable eight-character `.DSK` filenames in the card root. It prints each filename and its software label. Existing names are preserved, including modified images containing your saves. Safely eject the card afterward. You can also use an existing empty staging folder as the destination.

**Current limit:** the existing FPGA controller boots only `BOOT.DSK`. Copying the other images does not make them selectable yet. Directory discovery, two mounted drives, safe eject and the on-screen Disks menu are specified in [FPGA completion contract](FPGA_COMPLETION.md) and remain required work.

Macintosh Save writes files inside the mounted disk image. The finished FPGA path will persist those writes directly to microSD, so it will not need the browser's Downloads menu. The browser still needs Downloads because its modified disks live in browser memory. Loose PC application files cannot be copied into an image merely by putting them beside it.

## Easy software transfer: one BOOT.DSK file

**The card-loader RTL is implemented and tested in simulation. An experimental board build now exists; physical Macintosh operation remains unaccepted.** No physical card has been written or tested.

Use the same host-card approach as BASIC: an ordinary **MBR-partitioned FAT32 microSD card**. Copy one file named `BOOT.DSK` to its top level, safely eject it, and eventually insert it into the carrier. No raw-card flashing is needed for this workflow. The FPGA build must select `FAT32_CARD=1`.

`BOOT.DSK` contains the Mac's System, Finder, applications and documents. Finder reads that internal Mac filesystem and displays its disk/application icons. FAT32 is just the PC-friendly container outside it. Copying loose MacPaint files or archives beside BOOT.DSK does not install them inside the Mac.

## Prepare the file now

```bash
python3 scripts/prepare_microsd.py \
  --image disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output software/microsd-fat32
```

This creates a new folder containing `BOOT.DSK`, `SHA256SUMS`, `manifest.json` and instructions. Copy **BOOT.DSK itself** to the card root, not its containing folder. The tool refuses an existing output folder, checks the 400KiB length and boot/MFS signatures, and preserves all image bytes. These checks do not prove application compatibility or filesystem integrity.

Keep an original backup. Export a working disk only after the guest application and simulator have stopped writing. The current GUI uses copies under `disks/working/`; unsaved guest RAM is not part of an exported image. MacPaint save/reopen acceptance remains incomplete.

## What the hardware loader supports

- First MBR partition, type 0B or 0C; FAT32 with 512-byte sectors and 1–128 sectors per cluster.
- Root-level 8.3 name `BOOT.DSK`, exactly 409,600 bytes; one image/drive, no image chooser.
- Fragmented files, a chained root directory (bounded to 128 clusters), one or two mirrored FATs. Active-FAT selection is not supported.
- Reads and in-place sector writes within the existing image. No FAT allocation, resizing, directory creation, filesystem conversion or metadata writes.
- Bounds checks, full image-chain validation, file-cycle/root-overlap rejection, read-only file attributes, fail-closed errors. Card filesystem ownership must remain exclusive while the FPGA is running.

The loader uses the existing JMR SDHC SPI controller. Its new FAT-to-image block mapper is separate from BASIC's sequential text-file engine. A 3,200-byte sector map is built during initialization; the complete disk is not loaded into FPGA RAM. No exact historical floppy speed is a design goal. Existing Mac-compatible controller/GCR logic is retained because the unmodified ROM calls it.

GPT, exFAT, FAT16, unpartitioned FAT volumes, long-name-only lookup, folders, card hot-swap and power-loss recovery are not supported. Use a normally formatted, healthy FAT32 card. The FPGA does not repair cross-linked files. Write tests prove sector routing, not crash-safe Macintosh application saves.

## Test the card path without hardware

The default GUI/backend remains the existing raw-image test path. It is not disturbed when the separate FAT32 backend is built:

```bash
python3 build.py --fat32 --test-fat32
python3 scripts/make_sim_card.py \
  --boot disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output build/fat32-card.img
cd build
./core-fat32/Vmac128_top fat32-card.img
```

The server accepts `RUN 25000000`, `STATUS`, `FRAME /tmp/mac.pgm` and `QUIT`, like the GUI backend. Add `--writable` only to work on a disposable card-image file. `make_sim_card.py` uses the installed `mkfs.fat` utility to create a standard FAT32 **file** for simulation and inserts BOOT.DSK; it never formats a physical card. It requires a new output path.

The legacy raw-LBA backend and `prepare_microsd.py --raw` remain available for regression. Raw mode is not the recommended card-transfer workflow. Do not use raw-image write commands on the FAT32 card.

## Put programs into the Macintosh image

The easiest supported input is a complete **raw 400 KiB MFS boot disk** already containing compatible System/Finder and the desired program. The existing `disks/MacWrite-1.0-MacPaint-1.0.dsk` is the demonstrated example. Choose software versions that run in 128 KiB; putting a larger-machine game on this image does not make it compatible.

Do not copy a loose MacPaint application, `.sit`, `.hqx`, `.zip`, or host folder directly into the raw card. The original Mac cannot see those as installed programs. Nor can this simulator consume a DC42 header, compressed archive, HFS image, 800K disk or arbitrary hard-disk image simply by renaming it `.dsk`.

For adding software from another disk, a practical **external image-authoring workflow** is:

1. Make a separate copy of an existing bootable 400 KiB MFS image with enough free space. Keep its System and Finder files.
2. Open that copy and the source software disk in a separately configured classic-Mac emulator, such as Mini vMac with a suitable System. Copy the application using the **classic Macintosh Finder**, which preserves its resource fork and file metadata. This project currently has only one simulated drive and no hot-mount UI, so it does not yet provide this transfer workflow itself.
3. If starting with an archive, extract it inside a suitable classic-Mac environment first. Mini vMac's ImportFl imports only the data fork, so use it for an archive/container, not a loose application. Preserve the resource fork through a compatible archive/unpacker. The archive tools' own RAM/System requirements may exceed our 128K target; authoring in a larger environment does not change the final application's requirements. See the [ImportFl documentation](https://minivmac.github.io/gryphel-mirror/c/minivmac/extras/importfl/index.html).
4. Keep the destination **400 KiB MFS**. The original 128K cannot read HFS, and Mini vMac accepts image sizes that this RTL does not. If creating a blank disk, choose the MFS version of the 400K image, then populate a valid boot system using the classic Finder. See [Mini vMac's blank-image formats](https://www.gryphel.com/c/minivmac/extras/blanks/index.html).
5. Eject the destination in the authoring emulator and close it before copying/exporting. Place the resulting raw file at `disks/MyBootDisk.dsk`, with a distinct basename.
6. Test with `python3 GUI.py --disk disks/MyBootDisk.dsk`. The GUI creates `disks/working/MyBootDisk.dsk` once and reuses it. Replacing the source later does not refresh an existing working copy; use a new basename to test a new revision.

This external authoring recipe is documented from the emulator's own instructions; it has not been end-to-end tested here. The Write/Paint disk already used in the GUI is verified. This repository does not yet provide an MFS file-injection/conversion utility. Back up valuable images before editing them.

## Remaining hardware gates

Board clock/reset, VGA/audio, UART keyboard/joystick, constraints and target-device build/implementation are now included; physical interfaces remain unaccepted. Reliable MacPaint save/cold-boot/reopen and the requested multi-week simulation period also remain release gates. See [FPGA readiness](FPGA_READINESS.md).

The ROM is initialized by the build; it is not loaded from BOOT.DSK. No ROM or proprietary application is committed in these preparation scripts.
