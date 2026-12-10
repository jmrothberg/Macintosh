# Macintosh RTL simulator

`./run_gui.sh` is how this computer shows the circuit’s screen. From the project root it builds a stale or missing FAT32 backend, creates a persistent card file once, and opens `http://127.0.0.1:8089/rtl.html`. Keep the terminal open. That open terminal is the connection: the page keeps receiving frames and shows the screen the circuit is drawing, the same screen the board sends to its VGA monitor. `python3 GUI.py` is the same command. `--macpaint` selects a separate application-startup working card; `--card PATH` uses an existing card file. `--tk` draws that screen in a plain desktop window.

The pixels come from the fx68k circuit. The page is HTML, and it is this circuit’s screen, separate from the fast Mini vMac page. Boot takes many minutes because Verilator executes every circuit clock. Use `./run_browser.sh` to play.

## Input and display

The computer mouse supplies decoded PS/2 motion/button packets. Keyboard events use the Macintosh keyboard adapter; Alt maps to Command and Super/Windows to Option. The input queue coalesces adjacent motion without crossing button edges and delivers bounded simulation slices to keep display updates moving.

The simulator captures the original 512×342 monochrome raster with vertical doubling removed. The native Disks menu overlays that raster in RTL and appears only when the guest menu bar is detected. HTML menu overlays are disabled when the core reports `core_menu=1`. [Native menu design](NATIVE_DISK_MENU.md).

## Storage

The default backend uses the same FAT32 mapper, two-drive selection, SD SPI transactions, track cache and GCR path as the FPGA. A bit-level external SD model holds the card file. Completed writes replace that file atomically; library images stay unchanged. The local server locks its card against another instance of that server. Do not also open it in a direct backend process or image editor.

Macintosh saves live inside the mounted image. There is no native Downloads menu: on hardware the data is already on SD, and in this simulator it is already in the card file. See [microSD workflow](MICROSD.md).

## Build and diagnostics

```bash
python3 build.py --fat32 --test-cache --test-fat32 --test-video --test-mouse --test-audio
python3 tests/test_native_menu.py
python3 -m unittest discover -s tests -q
```

The backend protocol includes RUN, STATUS, FRAME, MOUSE, KEY, PEEK, CATALOG, INSERT, RESCAN, RESET and QUIT. Observation commands do not advance time. INSERT/RESCAN must be accepted while the selected media is ejected and storage idle. CATALOG reports the actual RTL directory entries. FRAME includes the synthesizable menu.

Build logs are under `build/`; current acceptance boundaries are in [FPGA completion](FPGA_COMPLETION.md) and [open issues](ISSUES.md). Software-emulator save tests are independent evidence, not RTL proof.

## Long acceptance runs on Linux

For a long automated GUI test, a temporary user service keeps the server independent of a terminal/tool session. Build the FAT32 backend first and create a disposable card using the [fixture command](MICROSD.md#test-the-same-path-locally). From the repository root:

```bash
systemd-run --user --collect --unit=macintosh-rtl-acceptance \
  --working-directory="$PWD" /usr/bin/python3 scripts/serve_rtl.py \
  --card "$PWD/build/test-card.img" --port 8090
systemctl --user status macintosh-rtl-acceptance
```

Open `http://127.0.0.1:8090/rtl.html`. This is a transient test service, not an installed boot service. Do not share its writable card with another simulator. After saving/quitting and letting disk activity finish, stop it with `systemctl --user stop macintosh-rtl-acceptance`. Its card file persists for a cold-reopen check. Diagnostic logs are per-card files under `build/rtl-*.log`; the GUI input helper is documented in [MacPaint acceptance](RTL_MACPAINT_ACCEPTANCE.md).
