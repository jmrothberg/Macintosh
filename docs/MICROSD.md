# Software installation and microSD preparation

**Current status: simulation works; the Macintosh board bitstream is not ready.** This guide distinguishes preparing an image now from writing/testing a physical card later. No physical card has been written by this project workflow.

## Three different things

1. A `.bit` file configures FPGA circuits. It is not a Macintosh application and is not produced by `build.py`.
2. A Macintosh disk image contains System, Finder, applications, documents and filesystem metadata. Applications often have both data and resource forks.
3. A PC staging folder holds an image and its checksum/instructions. Copying that folder to a FAT32 card is **not supported by the current RTL**.

The current controller maps raw Macintosh image byte zero to SD sector zero (LBA 0), with 512-byte sectors and 800 sectors per 400 KiB image. There is no partition parser, FAT32 file reader, filename lookup or multiple-image menu. ROM bytes are initialized from the build's `mac-rom.hex`; no SD ROM loader exists yet.

```text
Programs + System/Finder INSIDE a raw 400 KiB MFS image
                |
                +--> GUI.py --disk ...       [available now]
                |
                +--> prepare_microsd.py      [available now]
                         |
                         +--> software/microsd/macintosh-card.img
                                      |
                                      +--> raw card write at LBA 0
                                           [future board test; no .bit yet]
```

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

## Prepare the folder on this computer

From the repository root:

```bash
python3 scripts/prepare_microsd.py \
  --image disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output software/microsd
```

The command requires a regular file, exactly 409,600 bytes, an MFS volume signature and a Macintosh boot-block signature. Those are structural checks; they do not prove complete filesystem integrity, bootability or application compatibility.

It creates a **new** directory containing:

- `macintosh-card.img`: byte-for-byte copy of the selected image.
- `SHA256SUMS`: checksum to verify the staged image and eventual card readback.
- `manifest.json`: source identity, size, format, sector mapping and limitations.
- `README.txt`: storage-mode reminder.

An existing output directory is refused, so use a new destination for each revision, for example `--output software/microsd-paint-v2`. Generated folders and software binaries are ignored by Git. The tool opens no block device and requires no administrator privileges. Tests cover byte preservation, checksum/manifest fields, refusal to overwrite an existing package, and rejection of wrong sizes, non-MFS/non-boot images and non-file inputs:

```bash
python3 -m unittest discover -s tests -p 'test_prepare_microsd.py' -v
```

To export a **working disk containing changes**, save and close the guest application, shut down/close the simulator, then select its working image:

```bash
python3 scripts/prepare_microsd.py \
  --image disks/working/MyBootDisk.dsk \
  --output software/microsd-my-work
```

Do not export while the GUI writes the same image. A staged copy cannot include unsaved guest RAM. MacPaint save/cold-boot/reopen acceptance is still pending.

## Physical microSD writing — deferred until board support exists

The following is the manual procedure for the **current raw-sector design**, once the matching FPGA build is validated. It is not a claim that a card prepared today will run on the board.

Use a dedicated backed-up card. A raw write overwrites its partition table/filesystem; it cannot also be treated as an ordinary FAT32 program folder. Identify the exact card with `lsblk`, check its capacity/model, and unmount its mounted partitions. Never substitute the computer's system disk. `/dev/sdX` below is a placeholder for the **whole card**, not `/dev/sdX1`.

```bash
# Inspect devices; no write:
lsblk -o NAME,SIZE,MODEL,MOUNTPOINTS

# Once the exact removable card is identified and unmounted:
cd software/microsd
sha256sum -c SHA256SUMS
sudo dd if=macintosh-card.img of=/dev/sdX bs=1M conv=fsync status=progress
sync

# Verify the first 800 sectors; compare with SHA256SUMS:
sudo dd if=/dev/sdX bs=512 count=800 status=none | sha256sum
```

These write commands are instructions only and have not been executed. The SDHC addressing/initialization logic is simulated; physical card compatibility is untested. The host may offer to format the raw card afterward—do not format it or expect a browsable folder. Unused space outside the first 400 KiB is not used by the core.

After hardware use, stop the Macintosh cleanly and power down before removing the card. Back up the current raw image using an explicit new output filename:

```bash
sudo dd if=/dev/sdX of=macintosh-card-backup.dsk bs=512 count=800 status=progress
```

That image can later be selected in the simulator. A disk snapshot is not a guarantee against interrupted filesystem writes; power-loss recovery is not yet validated. Card-image files do not program the FPGA. JTAG/flash programming remains a separate, future board procedure.

## Optional future folder-based workflow — deferred

The owner selected the simpler raw-image approach on October 22, 2026. FAT32 is not a requirement and will not block the initial hardware port. If ordinary folder copying becomes a later requirement, an optional loader could support a FAT32 card with a folder such as:

```text
Macintosh/
    disks/
        System-and-MacPaint.dsk
        MyPrograms.dsk
```

A future loader would locate/select those image files, translate their file sectors to physical SD addresses, and route writes back to the selected image. It needs partition/FAT support, bounds and fragmentation handling, mount/eject/write-protect behavior, and tests for removal/interrupted writes. A second virtual drive would make program/document transfer easier. ROM loading from a file would be an additional feature.

Do not create this folder and expect the present design to use it. Even in that future design, applications belong **inside Macintosh images** unless a separate application-import feature is implemented. A PC folder of loose programs is not automatically a Macintosh disk.
