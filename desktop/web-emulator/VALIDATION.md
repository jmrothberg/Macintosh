# Browser validation

The browser executes the original Macintosh ROM and software through Mini vMac. These checks use real Chrome/Playwright mouse and keyboard events on Linux. They do not establish RTL timing, FPGA synthesis, physical microSD reliability or board readiness.

## Touch keyboard

`test_touch_keyboard.py` passes in both 128K and 512K using a touch-capable Chrome context and real Mini vMac/MacPaint. Text insertion, touch Backspace and attached-keyboard typing save the exact filename `Touch Test!1`; download and cold reopen preserve the drawing without changing the source image. A rapid paste/delete/character/Return sequence also passes in 128K; submission waits for queued text. The editor is focused only by Downloads → Show keyboard. Separate checks confirm no editor is installed on desktop-only contexts or the RTL backend. Desktop save/reopen and the five-page help regressions also pass. This validates the input bridge, not the iOS system keyboard itself: physical iPhone/iPad Safari keyboard opening and dismissal still require device testing. Input currently supports English letters, numbers and punctuation.

![Touch-entered filename in real MacPaint](evidence/touch-keyboard-filename.png)

## Current startup and interface

The latest startup test passes in both 128K and 512K. It recognizes and pauses the real **Happy Mac** and **Welcome to Macintosh** frames independently for four seconds each, verifies the framebuffer remains unchanged, confirms host menus stay hidden, then waits for Finder after automatic resume. Timings and screenshots are in [startup-holds.json](evidence/startup-holds.json), [Happy Mac](evidence/original-startup.png) and [Welcome](evidence/welcome-startup.png).

Other verified browser behaviors:

- Automatic boot; recovery from a missing ROM through the in-screen file dialog; live loading through **Disks → Load disk file…**.
- Finder → Alice → Finder transitions hide and restore host menus. Recognition samples a white menu strip, black lower rule and menu glyphs, with two present / three absent 100ms samples. The WebGL drawing buffer is retained to avoid discarded-frame reads. This is a visual heuristic, not a universal guest-OS API.
- Two-drive insertion, guest File → Eject, same-copy reinsertion, and CRC-valid ZIP download. Working copies survive ejection within the session, not page closure.
- Keyboard menu navigation, Escape, outside-click closing, live library refresh and isolation of host controls from guest clicks/keys.
- Exact desktop-pixel comparison at device pixel ratios 1, 1.25, 1.5 and 2, including odd physical 3× scaling, resizing and narrow-window native-resolution scrolling. See [pixel results](evidence/integer-display-results.json).
- Five-page in-screen help, navigation/closing and exact GPL/third-party notice downloads; no extra help tab. Right corner pixels mirror their left counterparts. The original ROM-arrow layer appears over host controls and disappears outside the display.
- The requested About wording appears in the actual served Finder dialog. The Enterprise artwork layer appears only while both recognized About text lines are present and disappears when the guest dismisses the dialog. The browser and native circuit use the same monochrome bitmap; the RTL backend suppresses the HTML image. Native component tests check both signature matches, rejection after mismatches, exact bitmap output, unchanged surrounding guest pixels and ROM cursor priority. This component check is separate from full-system application acceptance.

![Finder with screen-only interface](evidence/screen-only-finder.png)
![Full-screen Alice with host menus hidden](evidence/screen-only-alice.png)

## Application and persistence evidence

MacPaint 1.0 passed launch, drawing, save, quit, full-disk download, fresh-browser boot and reopen in both 128K and 512K. The saved drawing survived; original disk hashes remained unchanged. [128K reopened drawing](evidence/reopened.png), [512K reopened drawing](evidence/reopened-512k.png).

MacWrite 1.0 passed typing `hello from the browser macintosh`, saving `browserwrite`, quitting, downloading, fresh-browser boot and reopening with the complete text. This is basic 128K editing/persistence acceptance, not long-document, printing or 512K MacWrite acceptance. [Reopened document](evidence/macwrite-reopened.png), [test details](evidence/macwrite-results.json).

An independently copied RTL-written disk reopened the saved `rtl` drawing in this browser. Only the copy's startup-application field was changed to Finder for navigation. This proves cross-emulator readability of that saved drawing, not an RTL cold boot or physical SD acceptance. [Drawing](evidence/rtl-disk-reopened.png), [snapshot details](evidence/rtl-cross-emulator.json).

Original reference ROM SHA256: `13fe8312cf6167a2bb4351297b48cc1ee29c523b788e58270434742bfeda864c`. Original Write/Paint disk SHA256: `3e84410645da6251d2a96f1f76bc170b40015a95cbd277f84b5f62393ad400c0`. The current served library may contain explicitly prepared/customized copies; it is not expected to share that original disk hash.

## Run focused checks

Start the local server with `./run_browser.sh` from the repository root. Tests need Python with Playwright and Pillow, plus Chrome at `/usr/bin/google-chrome`. From the repository root:

```bash
python3 desktop/web-emulator/test_browser.py
python3 desktop/web-emulator/test_startup_hold.py
python3 desktop/web-emulator/test_live_disks.py
python3 desktop/web-emulator/test_guest_visibility.py
python3 desktop/web-emulator/test_file_loading.py
python3 desktop/web-emulator/test_integer_display.py
python3 desktop/web-emulator/test_help_window.py
python3 desktop/web-emulator/test_finder_logo.py
```

Use each test's environment options for another URL/output directory. The startup test runs both memory configurations automatically and writes evidence to `/tmp/mac-startup-hold` by default. Game/UI tests require the installed game library and known Finder layouts; they are not general-purpose tests for arbitrary disks. The startup change was freshly verified with `test_startup_hold.py`; the other evidence records focused checks of their respective features, not a claim that every suite was rerun for this documentation update.

`test_browser.py` now uses automatic boot and the current Downloads menu. Fresh acceptance passed mouse drawing, keyboard filename entry, save, quit, complete disk download, a new browser boot and reopening the drawing, with the original disk hash unchanged. Test fixtures are supplied through intercepted local asset requests; no guest memory or application code is patched.

## Limits and retained files

Firefox/Safari/mobile input, all physical keyboard layouts, full sound fidelity, arbitrary ROMs and all historical applications have not been accepted. Browser/OS shortcuts can intercept input; the SDL audio backend emits a ScriptProcessor deprecation warning. Save inside the guest before downloading; no automatic browser persistence is provided.

The browser-file audit found no safe-to-remove runtime component: both cores support documented entry points, all referenced assets are used, and vendor source/configuration/license files are retained for reproducibility and source obligations. Tests and evidence remain available even when not loaded at runtime. Generated `__pycache__` is an ignored local cache. Original media, tests, sources and notices were not deleted during documentation cleanup.

## Opt-in RTL browser transport

`rtl.html` reuses the host interface with `rtl-backend.js` instead of Mini vMac. `test_rtl_transport.py` passes mocked catalogue/insertion, mouse/key requests and disk export checks. Its fixture/menu visibility override is transport-only evidence, never RTL video or application acceptance. The existing software backend also passed both real startup holds in 128K/512K after the shared hooks changed. Actual RTL backend validation is reported separately; a new bitstream is not implied.

Actual backend smoke passed on an isolated FAT32 card copy: the shared canvas received genuine Verilator startup pixels, the card catalogue returned BOOT.DSK with its internal Write/Paint volume label, and export returned 409,600 bytes. The boot disk subsequently appeared mounted in drive 0. This initial check established transport/video/card discovery. The later full application test below establishes MacPaint persistence separately.

![Genuine RTL Happy Mac in the shared browser interface](evidence/rtl-browser-startup.png)

The shared-hook regression also passed the complete software-backend MacPaint draw/save/quit/download/cold-boot/reopen test; original media stayed unchanged.

Native-menu mode was also checked through the shared transport: `core_menu=true` suppresses both HTML Disks/Downloads and their corner layer. The actual synthesized menu uses the separate RTL renderer. Its unit-raster screenshots are [Disks](evidence/native-disks-menu.png) and [Instructions](evidence/native-menu-help.png); these are not full-system application acceptance.

## Final RTL MacPaint acceptance (2026-10-23)

Actual Verilator frames and browser mouse/keyboard events passed MacPaint launch,
drawing, keyboard filename entry, Save and Quit. A fresh simulator process then
booted the same writable FAT32 card with the final core, opened `rtlproof`, and
restored the complete L-shaped drawing. The saved and reopened drawing region
matched exactly: **691 black pixels, zero differing pixels**. The browser's
software emulator independently reopened a copy of that RTL-written file too.

![Actual final RTL cold-reopened drawing](evidence/rtl-final-cold-reopened.png)

The initial save and current cold-reopen executables were different. The current
core (`5b948215…`) also includes the target-drive insertion guard and preemptible
FAT mapping. On a new copy of the saved card it completed 24 workspace writes
and restored the same 691 pixels with zero differences, with the normal arrow
outside the comparison region. [Exact hashes, snapshot provenance and pixel comparison](evidence/rtl-final-acceptance.json)
record this distinction. This is not an identical-binary restart or a physical
FPGA/microSD test. Initial Quit removed MacPaint's tools and window; Finder was
still loading when that first process was stopped. Physical-board verification remains separate from these simulator checks.

## Corrected RTL disk exchange and Finder icons

The same current core (`5b948215…`) passed native Disks insertion, original Finder
File → Eject, native reinsertion and Finder recognition without a CPU reset,
while retaining the startup disk. Double-clicking the reinserted volume showed
real Orion 1.82 and Missile 2.3 application icons. Apple → About the Finder also
displayed the circuit's Enterprise bitmap and JMR signature, with HTML overlays
disabled. [Exact snapshots and provenance](evidence/rtl-disk-exchange.json).

![Actual corrected RTL game-disk contents](evidence/rtl-game-disk-icons.png)
![Actual corrected RTL Finder About](evidence/rtl-finder-about.png)

This used a disposable previously interrupted card that Finder repaired; it is
not clean-card boot, gameplay or physical-board acceptance. Both motors were off
during this corrected GUI reinsertion. Separate exhaustive guard tests cover the
unrelated-running-motor defect, and storage regressions cover incoming saves
while metadata mapping yields and retries. Original source media were preserved.
