# Two virtual drives on one microSD card

The FPGA presents two Macintosh floppy drives backed by files on one FAT32 microSD card. Keep `BOOT.DSK` (Write & Paint/System/Finder) in the internal slot, and select a game from the native Disks menu for the external slot. Eject the game in Finder before replacing it. Do not initialize a known-good image when Finder reports an unexpected format.

The short hexadecimal `.DSK` filenames produced by `scripts/copy_disks.py` are intentional FAT short names. The Disks menu reads each Macintosh volume's name from inside the image. Renaming a Macintosh volume does not require renaming its host `.DSK` file.

## Corrected Artix build

[Macintosh-JMR-A100T-D3-Trackball-TwoSlot.bit](../archive/two-slot/Macintosh-JMR-A100T-D3-Trackball-TwoSlot.bit) is the archived hardware-confirmed custom-board build. Use [fpga/Macintosh.bit](../fpga/Macintosh.bit) for the current release, which also includes the menu refinement. The original unsuffixed Trackball bitstream is preserved. U3 is unchanged.

SHA256: `6f8fda0d127d71b4bc5961b6fc6ce943f4cf263a7d09c4f49340ddd1c7eff948`. Routed setup/hold slack is +0.292/+0.061 ns, with zero DRC errors, unsafe/unknown CDC endpoints or unconstrained internal endpoints. Eleven DSP pipeline advisories remain. Full reports and exact source/ROM hashes are in the archive’s `two-slot/two-slot-*` files. [Validation summary](evidence/two-drive-correction.json).

## Controller fixes

Apple’s [SWIM reference, IWM mode pp. 10–11](https://device.report/m/3ae38a06fd389d852035f5815dd9bd1e14b66eec07cc4c2d2583c1c112d86991.pdf) specifies one interface-enable latch. Drive selection routes that enable to the chosen drive; the Sony drive's own motor state remains independent. Code that keeps separate interface-enable latches can leave the external drive disabled after the ROM switches selection without issuing another enable command. The IWM status register must report either active enable, not require both.

Sector writes also need an owner independent of read selection. A decoded sector may still be draining to SD when the CPU selects the other drive. `mac_disk_write_mux.sv` retains its owner for all 256 words, routes every acknowledgement back to that producer, and releases ownership after the final persisted-write acknowledgement and request release. `track_cache.sv` receives separate read and write drive identities. Another pending producer waits until that complete transaction finishes.

A guest eject also preserves an already-validated sector until its committer finishes. Both unmapping and insertion wait for the real committer-busy signals, including the just-validated sector edge. Decoder reset does not erase the accepted sector buffer.

These changes preserve the input adapter and existing card contents. They do not require new keyboard/USB firmware or reformatting the card.

## Verification

- `python3 scripts/test_iwm.py`: enable once, switch drives, check motor/step/eject isolation and status. The prior controller failed the external motor command after selection alone.
- `python3 scripts/test_floppy_eject.py`: genuine floppy eject during word 128 and delayed final acknowledgement; all sector words survive, completion occurs once, and busy clears. Restoring the old reset behavior makes this test fail.
- `python3 scripts/test_disk_write_mux.py`: ownership across partial transfers, delayed final acknowledgement, competing producer, consecutive sectors and reset.
- `python3 scripts/test_multidisk_cache.py`: switch the read drive halfway through an external sector write; check persistence, cache readback and complete other-disk/metadata isolation. The prior cache failed to acknowledge that write.
- `python3 scripts/test_iwm_gcr.py`: real phased IWM, floppy encoder/decoder, FAT32 mapper and SPI card model; compare all twelve sectors of track zero while switching internal/external/internal/external after one interface enable.
- FAT32 regression in `sim/test_fat32.cpp`: fragmented external image with 64 sectors per cluster, all 800 sectors interleaved with BOOT reads, boundary writes and remount; compare complete card contents to detect unintended writes.

The owner confirmed on 2026-10-23 that the corrected build works on the custom FPGA, following the reported two-slot failure. Keyboard, trackball (including a wireless Periboard keyboard), boot and MacPaint had already been confirmed. This is an owner-reported hardware result; an exhaustive game, save/reopen and power-cycle matrix has not been recorded.

## GUI evidence

The final RTL core booted the original ROM into Finder, then accepted Alice & Amazing through the native Disks menu with BOOT retained. Reads and metadata writes continued without a format dialog. This run ended after the owner reported successful FPGA operation; the external Finder icon, opening its contents and eject/reinsert were not completed in this GUI run. [Recorded scope and status](evidence/two-drive-gui.json).

The disposable simulation card used copies of the owner's BOOT and Alice files in a new FAT32 fixture with one sector per cluster. It was not a raw clone of the physical card; 64-sector clusters were tested separately in the FAT32 regression. The physical card was not written by this test.

![Original startup on the corrected RTL core](evidence/two-drive-startup.png)

![Finder booted from Write & Paint](evidence/two-drive-finder.png)

## Removing the physical card

Guest floppy eject and physical microSD removal are different operations. The two virtual slots share the same physical card and cached mapping. Live card removal/reinsertion is not a supported recovery procedure. Save and quit, shut the board down, insert the card, then boot again. Existing Finder windows or cached data can remain visible after physical removal; that is not proof the card is still accessible.

A black desktop icon can mean selected; an outlined/dimmed disk can represent an ejected volume. Diagnose from the actual Finder display and slot state, not the Linux file manager's generic `.DSK` icons.

## Board retest

1. With board power off, reinstall the existing microSD. Keep the working U3 keyboard/trackball firmware.
2. Load the corrected **Trackball / TwoSlot Artix** candidate using the existing JTAG procedure. A temporary load is sufficient for this test; it is lost when power is removed.
3. Boot Write & Paint. Leave its startup disk mounted.
4. Choose Alice & Amazing (or another known-readable game image) from Disks. Finder should show both disks and open the game's contents without an initialize prompt.
5. Run and quit the game, then open MacPaint from the still-mounted startup disk.
6. Eject only the game in Finder, choose another game from Disks, and repeat. Do not remove the physical card during the test.

If an initialize prompt or red error LED returns, cancel rather than initialize and record whether the LED appeared before or after guest eject. The owner has reported successful operation of the corrected circuit. These steps remain the repeatable regression procedure; no script has flashed it automatically.
