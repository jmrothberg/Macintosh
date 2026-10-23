# Open acceptance items

## Final RTL application persistence

The final two-drive FAT32/native-menu integration still requires full MacPaint draw/save/quit/cold-boot/reopen acceptance. Component storage tests prove sector routing, readback and neighboring-data isolation; they do not prove an entire application session. A saved RTL drawing has independently reopened in Mini vMac, but that evidence belongs to an earlier source snapshot.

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
