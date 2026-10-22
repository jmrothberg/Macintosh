# Local software preparation

Put compatible raw 400 KiB MFS boot disk images under the repository's ignored `disks/` directory. Programs must be installed inside those images with their Macintosh resource forks and metadata preserved.

From the repository root:

```bash
python3 scripts/prepare_microsd.py \
  --image disks/MacWrite-1.0-MacPaint-1.0.dsk \
  --output software/microsd
```

The new `software/microsd/` folder contains an image, checksum, manifest and instructions. It is a local staging package, **not** a folder that the current FPGA can read from FAT32. All generated `software/microsd*` folders are ignored by Git. Use a new output directory for each revision; the tool refuses an existing directory.

No card is written. No Macintosh `.bit` is ready. Read [the complete storage guide](../docs/MICROSD.md) before preparing physical media; read [FPGA readiness](../docs/FPGA_READINESS.md) for the remaining hardware work.
