# Macintosh RTL simulator

Run `./run_gui.sh` or `python3 GUI.py` from the project root. The launcher builds a stale/missing FAT32 backend, creates a persistent card file once, and opens `http://127.0.0.1:8089/rtl.html`. Keep the terminal open. `--macpaint` selects a separate application-startup working card; `--card PATH` uses an existing card file. `--tk` retains the raw single-image diagnostic frontend.

The screen is real fx68k/peripheral RTL output. The shared HTML interface supplies input and displays frames; it does not substitute Mini vMac. Boot takes many minutes because Verilator executes every circuit clock. Use `./run_browser.sh` for fast software/UI experimentation instead.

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
