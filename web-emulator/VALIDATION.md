# Browser validation — 2026-10-22

Tested in headless Google Chrome on this Linux computer using real browser mouse and keyboard events, the project's original 64 KiB ROM, and original 400K MacWrite/MacPaint disk. No guest-RAM shortcuts or replacement desktop were used.

## Passed for both 128K and 512K

1. Boot to real Finder; desktop visible after the test's 5-second boot wait (not an exact benchmark).
2. Double-click disk and MacPaint; writable workspace opens without the RTL simulator's write alert.
3. Draw a diagonal with mouse drag.
4. File → Save, type `browsertest` using the computer keyboard, Return.
5. File → Quit returns to Finder; new document icon appears, available space decreases from 49K to 46K.
6. Download the full working disk. Its bytes differ; original disk SHA256 remains unchanged.
7. Close browser, start a fresh browser with downloaded disk, reopen `browsertest`. Drawing survives. Automated test asserts saved filename and dark pixels in the previously drawn region; screenshots were also visually inspected.

![Finder with saved document](evidence/quit.png)
![Saved drawing after a fresh browser boot](evidence/reopened.png)

Both final configurations passed the full automated acceptance script. The successful disk images are kept locally outside Git for comparison. ROM SHA256: `13fe8312cf6167a2bb4351297b48cc1ee29c523b788e58270434742bfeda864c`. Original boot disk SHA256: `3e84410645da6251d2a96f1f76bc170b40015a95cbd277f84b5f62393ad400c0`.

## Repeat the integration test

Start `python3 serve.py`, then in a separate terminal with Playwright and Pillow installed (`pip install playwright pillow`; uses system Chrome):

```bash
MAC_ROM=/home/jonathan/Macintosh/roms/Macintosh-128K-28BA61CE.rom \
MAC_DISK=/home/jonathan/Macintosh/disks/MacWrite-1.0-MacPaint-1.0.dsk \
python3 test_browser.py
```

`CHROME` can override `/usr/bin/google-chrome`; `MAC_URL` can override the local URL; `MAC_TEST_OUTPUT` can override `/tmp/mac-browser-test`. Fixed display coordinates assume the test's specified viewport and unchanged demo disk layout. This is an application acceptance test, not a general disk-format test.

## Limits

MacWrite formatting/long documents, sound quality, physical keyboard layouts, Firefox/Safari/mobile input, alternate ROMs and other games have not been accepted. Mini vMac's legacy SDL audio emits a ScriptProcessor deprecation warning in Chrome. No public deployment, RTL verification, FPGA synthesis or physical hardware test is implied. The browser disk-save success does not resolve the independent RTL write issue.

For the 512K test, also set `MAC_URL=http://127.0.0.1:8088/512.html`.

![512K build reopening the saved drawing](evidence/reopened-512k.png)

## Independent check of the RTL-written disk

A snapshot of `build/acceptance/paint.dsk` was copied to `build/browser-test-output/rtl-save-snapshot.dsk`. Only the snapshot startup-application field (bytes90–105) was changed from MacPaint to Finder, for convenient document navigation. The RTL source disk was not modified. The snapshot was loaded into the128K browser emulator, its disk opened, and the saved `rtl` document double-clicked.

**Passed:** MacPaint reopened `rtl` with the expected black horizontal stroke followed by a downward stroke in the lower-right of the drawing. This verifies that the RTL-produced disk contains a readable saved MacPaint document in an independent emulator. It is **cross-emulator persistence evidence**, not an RTL cold-boot test or physical SD-card acceptance. Snapshot hashes and details are in `evidence/rtl-cross-emulator.json`.

![RTL-written drawing reopened in the independent browser emulator](evidence/rtl-disk-reopened.png)

## MacWrite 1.0 on the 128K browser build

Passed a separate application test using a fresh in-memory copy of the original Write/Paint disk: launched MacWrite, typed `hello from the browser macintosh` through browser keyboard events, chose File → Save, entered `browserwrite`, saved, and chose File → Quit. Finder displayed the new document and available space changed from 49K to 47K. Downloaded the working disk, closed the browser, booted the downloaded disk in a fresh browser, and reopened `browserwrite`. Both the title and the complete typed line were visually verified.

The downloaded disk contains the filename and text; its SHA256 is `095cd4d9f2dd8b4d0ae3c39dcdda5d7ec3c35b7d8b0df4d8b3329929fb88d133`. The original disk remains unchanged at SHA256 `3e84410645da6251d2a96f1f76bc170b40015a95cbd277f84b5f62393ad400c0`. Local saved disk: `build/browser-test-output/macwrite-saved.dsk` (ignored, outside the served app). This validates basic MacWrite typing and persistence in the128K software emulator; formatting, long documents, printing,512K MacWrite mode and RTL MacWrite behavior were not tested here.

![MacWrite document reopened after a fresh browser boot](evidence/macwrite-reopened.png)


## Live disks and compact interface — 2026-10-22

Chrome/Playwright testing on the current 128K interface passed: automatic default boot, one visible disk picker, hidden Start/model selector after boot, live insertion of the second library disk, guest Finder File → Eject, and reinsert of the same retained working copy without a page reload. Download-all produced a valid CRC-checked ZIP containing two 409600-byte images. The same compact-interface test also passed on the 512K core. Reproduce with `python3 web-emulator/test_live_disks.py` while the local server is running, or set `MAC_WEB_URL=http://127.0.0.1:8088/512.html` for 512K. It requires Playwright and `/usr/bin/google-chrome`, and writes temporary evidence to `/tmp/clean-ui-*`.

The regenerated master images visibly show **Write & Paint** and **Missile & Orion** as distinct Finder disk icons. The boot disk remained inserted throughout; the software disk ejected normally. The UI exposes no forced eject. Desktop 1200×1000 and narrow 390×844 screenshots were visually reviewed; the narrow layout has no horizontal page overflow. Narrow-layout QA is not a claim of touch-screen Macintosh input support.

Evidence: [desktop](evidence/live-disks-desktop.png), [narrow](evidence/live-disks-narrow.png). Live-disk evidence verifies software-emulator behavior, not FPGA hardware. Changes remain in browser memory until downloaded; browser downloads cannot save unsaved application documents.


## In-screen Disks / Downloads menus

The newer interface removes the external toolbar and frame. Host menus overlay the otherwise unused right end of the Macintosh menu bar, with the original guest menus still usable on the left. Regression checks cover boot, second-drive insertion from Disks, original Finder File → Eject, same-copy reinsertion, and CRC-verified ZIP download. Menu keyboard navigation, Escape, outside-click closing, no JavaScript page errors, and no horizontal overflow at390px were checked. Live library refresh is tested using a temporary intercepted catalog response that adds an entry while the CPU continues running; no real library files are modified. Superseded by the screen-only update below: host menus now disappear when the guest hides its menu bar.

The final host menus use the supplied original Chicago12 font at12 native pixels scaled to canvas width, without synthetic bold. Desktop and narrow screenshots were reviewed after applying this font. The menu regression also compares the guest canvas pixel buffer before and after host Arrow/Escape navigation; it remains unchanged, verifying those host inputs do not affect the guest in this test. The512K menu workflow was regression-tested before the final font-only styling;128K passed again with Chicago.


## Screen-only automatic startup — 2026-10-23

The page now automatically boots the actual128K ROM/default disk, with no Start panel, surrounding toolbar, help, footer or visible status line. The existing HappyMac screenshot is the real guest-ROM frame, not a substitute graphic. Disks and Downloads remain hidden throughout startup until the guest draws a real menu bar. They hide for Alice’s full-screen help/game and return after its own Quit command restores Finder.

Menu detection samples the guest framebuffer’s white strip, black lower rule, and menu glyphs. The WebGL drawing buffer is retained so samples between SDL renders do not read discarded pixels. Two present / three absent100ms samples suppress transient detection changes; this is a visual heuristic, not a guest-OS API, and arbitrary other software has not been exhaustively checked. The tested startup sequence showed four hidden samples followed by stable visible menus.

Checks passed in Chrome/Playwright: automatic boot; actual HappyMac capture; Finder→Alice→Finder host-menu visibility; live disk insert, guest eject, same-copy reinsert; CRC-valid two-disk ZIP; host keyboard input isolation; menu keyboard/outside-click behavior; live catalog refresh; no page errors; narrow layout without horizontal overflow. `test_live_disks.py` reproduces the drive/menu regression and `test_guest_visibility.py` reproduces the Alice transition using the installed local game library.

Screenshots: [Finder](evidence/screen-only-finder.png), [Alice without host menus](evidence/screen-only-alice.png), [returned Finder](evidence/screen-only-return-finder.png). The disk chooser is now **Disks → Load disk file…**; selected files insert automatically. Missing assets/errors use an accessible in-screen dialog. Source disks remain unchanged; guest writes remain in private browser-memory copies until downloaded.

`test_file_loading.py` also passed: a simulated missing-ROM response opened the in-screen recovery dialog; choosing the local ROM recovered into Finder, and **Disks → Load disk file…** inserted a second local disk while the machine continued running.


## JMR About customization — 2026-10-23

The served default disk booted successfully into Finder, and its Apple → About the Finder command displayed both requested JMR lines in the real guest dialog (see [screenshot](evidence/jmr-finder-about.png)). The transformation is guarded by the original Finder resource-fork SHA256; unit checks verify equal disk size, unchanged directory/data forks and other resource forks, unchanged code outside the single relative reference, idempotence, and unchanged master media.

The scaling regression `test_integer_display.py` compares the desktop checkerboard against the native framebuffer pixel for pixel. It passed at display density 1, 1.25, 1.5 and 2, including a three-physical-pixel scale, resizing, and narrow-window scrolling. It also verifies the exact persistent browser title and the Instructions/credits menu opening a separate tab. Evidence: [results](evidence/integer-display-results.json).

Direct file launches of index.html and 512.html were checked: both show the local launcher instructions. Both HTTP entry points booted to Finder without JavaScript errors after the loader change.


## In-screen instructions and symmetric corners — 2026-10-23

`test_help_window.py` passed: both right corner pixel regions exactly mirror their left counterparts; all five Chicago-text help pages fit; Previous/Next, close and Escape operate inside one browser tab; help interaction leaves the guest framebuffer unchanged. `test_integer_display.py` now expects in-screen help and retains the physical-pixel dither checks at four display densities. The right-corner layer is presentation only; guest memory is unchanged and the layer hides with the host menus during fullscreen games.


## Cursor and downloadable notices — 2026-10-23

The host buttons and links use the default arrow cursor, including Disks and Downloads. The help-window test checks computed cursor styles, downloads the GPL and third-party notices, compares their exact bytes to the source files, and verifies that no additional browser tab opens. The requested personalized-wording sentence is removed. Credits were checked against the pinned Mini vMac source, license files, provenance and static/local asset loaders; the stale claim that the hosted build contains no ROM/disks was corrected.


## About logo, ROM cursor and readable startup — 2026-10-23

The requested Enterprise logo fits between the actual Finder About text lines. `test_finder_logo.py` checks that it appears only with that dialog and disappears when the Mac dismisses it. Host cursor tests now check the ROM-arrow layer over controls and its removal outside the screen, with pointer movement forwarded but clicks isolated.

`test_startup_hold.py` passed in both 128K and 512K: the real boot framebuffer remains unchanged during the four-second pause, host menus remain hidden, and Finder appears after automatic resume. Measured holds were 4005 ms and 4003 ms. The core was rebuilt for both models with the pinned Emscripten SDK; asset and binary hashes were refreshed in provenance.json.
