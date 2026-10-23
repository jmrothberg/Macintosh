# Current interactive issues — October 22, 2026

## GUI mouse and display refresh

Reported: the computer mouse did not appear to move/control the Mac cursor.

Found: the backend drained all queued input before publishing a frame. Continuous input could therefore leave the displayed cursor stale. Every motion packet also advanced a fixed 600,000 cycles, even for one-pixel movement. The independent host and guest pointers made clicking confusing.

Changed: bounded 250,000-cycle frame slices, distance-based packet settling, adjacent-motion coalescing that preserves button edges, explicit first-click activation, hidden host cursor while active, and Escape/leave release. Pointer recentering is deliberately avoided because this desktop ignored warp/XTest pointer requests.

Verification: input-ordering and activation/release unit tests pass. Tk event input moved the actual guest cursor; 15 status/frame-loop updates occurred during a 20-event continuous-motion test. The already-booted RTL process was preserved during GUI replacement. Physical-user confirmation remains pending; synthetic event success is not a claim that the user's mouse experience is fixed.

## Earlier MacPaint disk-write error — final RTL acceptance outstanding

After the previously recorded startup and brush-stroke success, continued interaction produced “MacPaint is having trouble writing. Try another disk.” The hand tool was selected when the alert was observed; the exact triggering sequence has not yet been isolated. The server reported 20 SD write commands, compared with 16 at the initial successful drawing checkpoint. The SD status did not report a card-interface error.

The alert was acknowledged through the normal Macintosh keyboard path and the brush tool reselected for testing. This does not repair the underlying fault. Do not describe save/reopen or ongoing application use as accepted. Originals remain separate from the working disk.

Next investigation: reproduce with a separate working image and a recorded input sequence; inspect the guest disk error and GCR/controller transactions, then add a regression reproducing the failure before changing RTL. A successful standalone sector write or initial brush stroke is insufficient. Save, cold boot and reopen are required after the fix.

## Development phase

Board adapters and experimental Vivado implementation are now included. Physical operation remains unaccepted. The board uses FAT32 BOOT.DSK; the default RTL GUI still uses a raw 400 KiB MFS working image.

## October 22 storage follow-up

The cache now patches a committed sector without reloading/resetting the complete track. Sector/GCR tests pass, including immediate cached readback. This is a targeted improvement, **not confirmation that MacPaint save/quit/reopen is fixed**. The user's existing live backend retains its earlier implementation until explicitly restarted.

Closing a MacPaint drawing can leave the application's menus/tool palettes visible; File → Quit is the distinct application-exit operation. A screenshot of an empty document area alone does not establish a rendering fault.

## Read-only GUI regression — October 22 evening

The 19:47 screenshot shows “read-only disk” and MacPaint “can't find work space on the default drive.” The local GUI.py had reverted to an earlier version without `--writable` or working-copy creation. `run_gui.sh` correctly invoked that file; invoking it directly would have had the same fault. Backed up the reverted file under build/, restored the committed mouse fixes and writable backend, and added disk-copy/backend-mode/launcher tests. Both launch commands now share the same working-copy path. Close the old read-only GUI and relaunch; Cold reset preserves the old process's read-only flag. This fixes the launch regression, not the separate unresolved application save/write error above. No full ROM-to-MacPaint boot was repeated for this change.

## Browser acceptance is separate

The browser emulator passed draw/save/quit/download/cold-boot/reopen on the same original Write/Paint source disk in both 128K and 512K configurations. This establishes usable software/disk compatibility in Mini vMac. It does not establish correctness of the FPGA floppy/GCR/write path. See `web-emulator/VALIDATION.md` for actual screenshots and assertions.

## Fresh save and independent reopen — October 22 late evening

A fresh isolated RTL session booted MacPaint, drew an L-shaped stroke, accepted the keyboard filename `rtl`, and completed File → Save with 26 SD writes and the document title updated. No write alert appeared in this sequence. [RTL screenshot](evidence/rtl-saved-drawing.png) and [record](evidence/rtl-save-progress.json).

The second agent copied that resulting disk, changed only the copied startup-application field to Finder, cold-booted it in the independent 128K browser emulator and reopened `rtl`. The expected drawing persisted. [Independent screenshot](../web-emulator/evidence/rtl-disk-reopened.png) and [exact snapshot hashes](../web-emulator/evidence/rtl-cross-emulator.json).

This is stronger persistence evidence than the earlier sector tests. It does not reproduce the exact hand-tool failure trigger or establish final RTL cold-boot/reopen: the long-running session began before the BRAM/reset refactors. Final component tests and startup-equivalence tests cover those later changes separately. Keep the full application acceptance gate open.
