# Open acceptance items

## Application acceptance

MacPaint saved a drawing through the simulated SD path. A cold start of the final two-drive FAT32/native-menu core reopened it with zero differing pixels in the drawing region; the exported image also reopened in Mini vMac. See [reproducible evidence and source hashes](RTL_MACPAINT_ACCEPTANCE.md). The corrected native Disks menu passes actual Finder game insertion, eject and reinsertion. This used a disposable card whose directory Finder repaired; it is not a clean-card or power-loss acceptance claim. See [disk-exchange evidence](RTL_DISK_EXCHANGE_ACCEPTANCE.md).

MacPaint requires a writable image with free space inside its Macintosh filesystem. More free space on the surrounding SD card does not increase image capacity. Closing a document can leave MacPaint palettes visible; File → Quit exits the application.

## Physical boards

Neither Macintosh board implementation has been bench-accepted. BASIC established the underlying custom-board interfaces, but its ASCII keyboard firmware is insufficient for Macintosh key releases/modifiers. Use the documented Mac report-forwarder image and preserve BASIC recovery. Verify real keyboard packets, joystick drag/release, monitor, card read/write and audio on each target.

## Deliberate limitations

- Fixed 128 KiB FPGA RAM, original 64 KiB ROM and raw 400K MFS images.
- FAT32 in-place writes only; no image growth, host filesystem repair or power-loss recovery.
- No active-card removal or simultaneous computer/FPGA ownership.
- Single VGA framebuffer can tear; RTL browser audio playback is not implemented.
- Native FPGA menu is Disks only; browser Downloads/Load file controls are replaced by ordinary SD file copying and persistent saves.

See [acceptance order](FPGA_COMPLETION.md), [storage limits](MICROSD.md), [browser validation](../web-emulator/VALIDATION.md) and the per-source build reports before treating an experimental build as released hardware.
