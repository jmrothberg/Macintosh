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

MacWrite editing/saving, sound quality, physical keyboard layouts, Firefox/Safari/mobile, live disk swapping, alternate ROMs and other games have not been accepted. Mini vMac's legacy SDL audio emits a ScriptProcessor deprecation warning in Chrome. No public deployment, RTL verification, FPGA synthesis or physical hardware test is implied. The browser disk-save success does not resolve the independent RTL write issue.

For the 512K test, also set `MAC_URL=http://127.0.0.1:8088/512.html`.

![512K build reopening the saved drawing](evidence/reopened-512k.png)
