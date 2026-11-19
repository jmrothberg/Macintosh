# JMR's Macintosh in your Browser

Run original Macintosh software in a browser using the Mini vMac 68000 software emulator compiled to WebAssembly. The default machine has 512 KiB RAM, a 64 KiB ROM, two 400K floppy drives and a 512×342 monochrome display. `?ram=128` starts the 128K core. The FPGA stays 128K. This is separate from the FPGA RTL simulator: browser success does not establish FPGA readiness.

## Start

From the Macintosh project folder, double-click **Start Macintosh.desktop** or run:

```bash
./run_browser.sh
```

The launcher opens http://127.0.0.1:8088 and reuses an existing local server. Keep its terminal open. The installed ROM and **Write & Paint** disk load automatically; direct file opens of the HTML pages show launcher instructions because the emulator needs HTTP.

The page contains only the Macintosh screen. Both genuine startup screens—**Happy Mac** and **Welcome to Macintosh**—remain visible for four extra seconds each. The emulator clock pauses while those actual guest frames remain unchanged, then resumes automatically. No replacement startup picture is drawn.

![Real Welcome to Macintosh startup screen](evidence/welcome-startup.png)

## Use the Macintosh

Click the display to use the mouse and keyboard. Hold the left mouse button to draw or drag. Alt maps to Command, Windows/Meta to Option, and Control opens Mini vMac's control menu. Browser and operating-system shortcuts may intercept some combinations.

**Keyboard:** the on-screen keyboard is visible below the Macintosh by default, including on iPhone and iPad. Tap inside a Mac document, then tap the keys to type. **Hide keyboard** gives the screen more room; **Show keyboard** brings it back. Shift applies to the next key; Command, Option and Control stay active until tapped again. **Device keyboard** opens the iPhone/iPad system keyboard after your tap. Attached keyboards work normally. Text entry supports English letters, numbers, punctuation, Return and deletion; other scripts are not yet supported. This keyboard is not loaded by the RTL frontend.

In Finder, open **Write & Paint**, then MacPaint or MacWrite. MacPaint's Close command closes a document while retaining its tools; **File → Quit** returns to Finder.

The additional **Disks** and **Downloads** menus appear only in Finder. They are hidden during startup and while a game is showing its own menus. Their Chicago font and arrow cursor come from the original Macintosh assets. Menu visibility uses guest-pixel recognition of Finder’s Special menu, not a modification to the guest operating system.

## Disks and saved work

- **Disks → a game disk** inserts it into the second drive without restarting. Keep the startup disk inserted. The menu is alphabetical and shows the game’s name only.
- A name ending in **- Boot** restarts the Macintosh onto that disk and the game starts. The file on disk ends in `BOOT`; the menu shows the same **- Boot** words as the FPGA. Leaving the game, or choosing **Disks → Finder**, restarts again onto Write & Paint. The browser does not ask you to leave the page. A System folder on the disk is not enough to mark it boot. Brickles and Chipwits run from the second drive.
- A two-disk game mounts the disk named **2** in the other drive. Any other boot game mounts **Save Games** there. A disk that was already in that drive is ejected by the restart. Saved games stay in this browser tab. On the working 512K FPGA image, a **- Boot** pick mounts the next card file in the other drive. On the 128K image, mount disk 2 or Save Games yourself before that pick.
- To replace an ordinary game disk, quit its application, select its icon in Finder and choose **File → Eject**, then choose another disk from Disks. The browser never forces an eject. An ejected disk from this tab remains available for reinsertion.
- **Disks → Load disk file…** inserts a raw 400K `.dsk` or `.img` from your computer. Files are read locally, not uploaded.
- Save and quit inside the Mac application before downloading. **Downloads** exports the selected working disk or all working disks in one ZIP. Load the downloaded disk next time to recover your documents.

Working disks exist in browser memory only. Closing or refreshing the page without downloading loses changes; downloading cannot save an unsaved application document. Original files remain unchanged. There is no automatic local-storage persistence.

Add valid 400K MFS disk images to `disks/` to extend the local library; Disks refreshes it when opened. The RTL simulator and microSD copy use that same folder. Images placed in `DISK_512K/` are added to the browser Disks menu. `scripts/copy_disks.py` copies them to the FPGA card as well. An HFS image is skipped, because this ROM cannot mount it. See [the play guide](../docs/play-guide.md). The hosted edition's library changes when its static package is rebuilt.

## Help and display

**Downloads → Instructions/credits** opens a five-page Macintosh-style help window inside the display. Previous/Next, its close box and Escape navigate or close it. The credits page links to project source and downloads the GPL and third-party notices.

The display scales by whole physical pixels to preserve the original checkerboard without moiré. Unused space is black; resize the window to change scale. A viewport narrower than 512 physical pixels scrolls at native resolution instead of resampling. The right corner presentation mirrors the original left corners without altering guest memory.

The served copy of the known Finder 1.0 has the requested JMR About wording. Original disks and unknown Finder versions are not patched. The supplied Enterprise artwork appears only over that real About dialog. The browser and native FPGA overlay use the same 190×95 monochrome bitmap; the RTL mode displays the circuit's pixels without adding a duplicate browser image. This presentation does not change the original software's authorship or licensing.

## Compatibility

Neither the 512K browser nor the 128K FPGA is a Macintosh Plus or a universal emulator for later Mac software.

The core normally runs at its 8× speed setting, subject to host performance. Application, disk, input and display checks are documented in [VALIDATION.md](VALIDATION.md). Full sound fidelity, every keyboard layout, every browser and every old program are not guaranteed.

## Files, source and rebuilding

`index.html` / `512.html`, `launch.js` and `app.js` are the entry pages, loader and browser integration. `mobile-keyboard.js` provides opt-in touch text entry; `serve.py` serves the local ROM/library; `assets/` contains the font, cursor, About artwork and recognition signatures. `vendor/mac128.*` and `vendor/mac512.*` are the two runnable cores. `vendor/src`, `vendor/setup`, and `vendor/cfg*` retain corresponding source and model configurations. `test_*.py` and `evidence/` are validation material, not runtime dependencies.

The pinned core is [yksoft1/minivmac-em](https://github.com/yksoft1/minivmac-em), commit `c8561015d9679572c507b276eec78eb29474f1f3`, based on Paul C. Pratt's Mini vMac 36.04. JMR integration adds the library/menus, input handling, working-copy downloads, display presentation, startup holds and tests. Local core adaptations support modern Asyncify sleeps, completed-write flushing, drive insertion/status and the stopped-clock startup hold.

Emulator code is GPL-2.0-only; preserve [LICENSE](LICENSE), corresponding source and upstream notices. ROMs, System/Finder, applications, the original font/cursor and supplied artwork retain their own rights and are not relicensed as GPL. See [THIRD_PARTY.md](THIRD_PARTY.md) and [provenance.json](provenance.json).

Prebuilt cores are included. To rebuild, activate Emscripten 3.1.74 and run from this directory:

```bash
./build.sh       #128K
./build.sh 512   #512K
```

The hosted edition is assembled by `scripts/prepare_site.py --output NEW_DIRECTORY --url SITE_URL` from the project root. It includes configured local ROM/disks as separate static assets; no ROM or applications are compiled into the WASM core. Serve `.wasm` as `application/wasm`. A copy of this tracked directory alone requires manually supplied media.

## The circuit’s screen

`./run_gui.sh` from the project root opens this. The page is `rtl.html` at `http://127.0.0.1:8089/rtl.html`. Leave the terminal open. While it is open the browser stays connected and shows each new frame from the circuit, so this computer is showing the screen the circuit is drawing. That is the same screen the board’s VGA monitor shows. The page uses the same scaling, help and host cursor as the fast emulator. The frames and the mouse come from the circuit.

To point it at a card you already made, run `scripts/serve_rtl.py --card /absolute/path/to/working-card.img --port 8089`, then open `http://127.0.0.1:8089/rtl.html`. Use a separate working card copy and never let two simulator processes write the same card.

Disks reflects the actual card catalogue. Eject a disk inside Finder before replacing it. Rescan requires both disks ejected; there is no browser file upload in this mode. When the native circuit menu is enabled, all HTML menus are hidden and FPGA-style operation has no Downloads menu. The server retains disk-export endpoints for testing and backup tools. RTL speed remains much slower than the software emulator. This local endpoint is not available on the published static website.

The actual RTL backend has separately passed a saved MacPaint drawing's cold
reopen with an exact pixel match; see [the acceptance record](VALIDATION.md#final-rtl-macpaint-acceptance-2026-10-23).
The corrected RTL core also passed native insertion, Finder eject/reinsertion,
and opening the game disk to show its application icons, with the startup disk
retained and no reset. That exchange used a previously interrupted disposable
card repaired by Finder; it is not a clean-card or power-loss guarantee.
These results are independent of the software-emulator tests. The owner has since run the same disk library on the custom FPGA microSD. Browser success is still not a substitute for a new circuit change.

## Hosted release check

The hosted static package must retain its bundled `local-default.rom`, every
disk URL in `local-library.json`, both WebAssembly cores, and its icon. A clean
source checkout alone may omit these release assets. Preserve the complete
working release when changing page metadata. Before publishing, run:

```sh
python3 scripts/verify_browser_release.py hosting/macintosh/dist
```

This check rejects missing or empty startup files and a default ROM of the
wrong size. After publishing, verify automatic Finder startup in a fresh browser
page; checking the page and icon URLs alone does not verify the emulator boots.
