# RTL MacPaint save and cold-reopen acceptance

**Passed on 2026-10-23.** This test used actual Verilator Macintosh frames and
browser mouse/keyboard events, with the FAT32 microSD model. It did not substitute
Mini vMac for the RTL processor. The final drawing region matched exactly after
a new simulator process booted the saved card: **691 black pixels, zero differing
pixels** in native coordinates `(240,120)` through `(369,214)`. Both comparison
screenshots place the guest cursor outside that region.

![Saved by the original RTL run](evidence/rtl-macpaint-saved.png)
![Reopened by the corrected RTL core after cold boot](evidence/rtl-macpaint-corrected-cold-reopened.png)

## Observed sequence

1. The real ROM displayed Happy Mac and Welcome, then MacPaint created its
   writable workspace and opened an untitled document.
2. Real mouse input drew the black L. File → Save opened the original dialog;
   keyboard input entered `rtlproof`, and Enter saved it. The document title
   changed to `rtlproof`; the run reported 26 disk writes.
3. File → Quit removed MacPaint's window and tools, with 29 writes. Finder was
   still loading when the process was stopped; this does not claim a completed
   return to Finder.
4. The stopped FAT32 card and its extracted BOOT disk were preserved and hashed.
   A fresh process booted that same card with the final core.
5. After MacPaint initialized, File → Close closed the empty document; File →
   Open listed `rtlproof`. Selecting it and clicking Open restored the complete
   drawing. The final core performed workspace writes and read the saved file
   without a storage alert.

An independent original-128K Mini vMac browser also reopened the RTL-written
file and displayed the same drawing. This additional cross-emulator check was
performed on a copy, whose file hash remained unchanged. It is supporting
evidence, separate from the final RTL cold-reopen result.

## Provenance and limits

The original save core SHA256 was
`a614ebcb8a9bfdebf2630d04639e7677b0b207966168ff0850eee276fae8fe4e`.
The current corrected cold-reopen core SHA256 is
`5b948215404f7bbe1f5b2195cf5cf4453ac72d570a04d7a90cb8f770041c5d92`.
It includes the target-drive insertion guard and preemptible FAT mapping, in
addition to the earlier media protection, drive isolation and native About work.
A new disposable copy of the saved card booted this core; after Open, MacPaint
completed 24 workspace writes and returned to its normal arrow outside the
comparison area. At 1,183,961,024 cycles the complete drawing again matched all
691 black pixels with zero differences. The secondary test service was stopped
only after storage/input were idle; its output card was preserved and hashed.

This was **not an identical-binary save/restart**. Current hashes, the exact
snapshot and pixel comparison are in
[evidence/rtl-macpaint-corrected-acceptance.json](evidence/rtl-macpaint-corrected-acceptance.json).
The earlier independent cold-reopen result on core `970784c…` remains in
[evidence/rtl-macpaint-acceptance.json](evidence/rtl-macpaint-acceptance.json).

No physical board test or multi-disk menu acceptance is implied. Those are
separate release checks. Original ROM and source application disks were not
modified. Writable evidence images remain local and are not committed.

## Repeat the GUI test

Start `scripts/serve_rtl.py` on a disposable FAT32 card file, then run
`scripts/rtl_gui_acceptance.py --url http://127.0.0.1:8090 --output /tmp/rtl-check`
using Python with Playwright and Pillow installed, and Chrome available.
The driver accepts JSON commands on stdin and records actions/results. It uses
real browser mouse/keyboard events; cursor positioning reads the guest's
observer coordinates and corrects for classic Macintosh acceleration.

Use screenshots to wait for each real application state. File-menu positions
are native pixels: title `(53,9)`, Close row `59`, Open row `43`, Save row `75`,
Quit row `155`. Press on the title, move to the row, then release. In the Open
dialog select the first filename around `(175,89)` and Open at `(300,107)`.
These coordinates are specific to this MacPaint version, not universal UI tests.
The source application's Open command is disabled while a document is open;
Close retains its tools, while Quit exits the application.
