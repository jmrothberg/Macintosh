# JMR's Macintosh in your Browser

A fast **software emulator**, separate from the FPGA's RTL simulator. It runs an actual 68000 Macintosh 128K with your original 64 KiB ROM and 400K disk images. HTML and JavaScript provide the interface; Mini vMac compiled to WebAssembly executes the Macintosh. It is not an RTL translation and does not validate the FPGA hardware.

## Start

```bash
cd /home/jonathan/Macintosh
./run_browser.sh
```

Double-click **Start Macintosh.desktop** in the project folder, or use the terminal command above. The launcher opens **http://127.0.0.1:8088** automatically. Repeated launches reuse the running server. Direct file opens of `index.html` or `512.html` show a launch guide; those source pages require HTTP to boot. Keep its terminal open. The original Macintosh 128K boots automatically using the installed ROM and startup disk. The page shows only the Mac screen, including the actual ROM startup graphics. The two additional menus appear only when the guest's normal menu bar is visible.

Default files:

- ROM: `../roms/Macintosh-128K-28BA61CE.rom`
- Disk: `../disks/library/write-paint-missile.dsk`

After Finder appears, double-click the **Write & Paint** disk, then double-click MacPaint or MacWrite. The server serves this directory plus the configured local ROM and disk-library endpoints for loopback clients. It does not expose the parent ROM/disk directories. The file picker reads files locally into browser memory; no upload endpoint, telemetry, remote dependency, or external account is used. Original files are never modified.

The hosted edition packages the configured default ROM and disks as static assets, so visitors do not need to find files. `scripts/prepare_site.py --output NEW_DIRECTORY --url SITE_URL` assembles that edition, including social-preview metadata and the original startup screenshot. Serve `.wasm` as `application/wasm`; no special cross-origin isolation or backend is required. Copying only the Git-tracked web folder without those local assets leaves the manual file pickers available.

## Mouse, keyboard and saving

Click inside the display. The computer mouse controls the Mac pointer; hold the left button to draw or drag. Keyboard events include key releases and modifiers. Alt maps to Command; Windows/Meta maps to Option. Control opens Mini vMac's own control menu. Browser/OS shortcuts may intercept some combinations.

The boot disk is writable **in memory**, not read-only. Save and quit within the Mac application, wait for Finder, then open **Downloads** in the upper-right corner of the Mac display and choose the selected disk. Keep that downloaded `.dsk` and select it next time. Closing/reloading the page without downloading loses changes. Browser download does not force a Mac application to save an unsaved document. This implementation intentionally avoids invisible persistent storage or overwriting the source disk.

To play games, choose **Missile & Orion** from **Disks** in the upper-right corner of the Mac display. It mounts in the second drive without restarting the Macintosh. Keep **Write & Paint**, the boot/system disk, inserted: Finder may refuse to eject it because the system is using it. To replace the software disk, quit its application, select its icon in Finder and choose **File → Eject**, then choose another disk from **Disks**. Previously inserted disks remain in **Disks** as working copies; choosing one reinserts its changed bytes. Choosing an already inserted disk selects it for downloading without reinserting it. There is no forced eject. Both drives accept raw 409600-byte images. Download selected or all working copies (one ZIP) from **Downloads** before closing the page. MacPaint Close leaves its tool palettes; File → Quit returns to Finder.

## Compatibility and speed

Configuration is Macintosh **128K RAM**, 64 KiB ROM, 512×342 monochrome display, 68000 CPU. The core's default speed setting is 8× original speed (host performance permitting). It is substantially cheaper than simulating individual RTL clock transitions. It does not run every old Mac program: software requiring 512K, a Plus/II, color, newer system software, PowerPC or OS X needs another machine configuration. Dark Castle's 512K requirement excludes it from this 128K build.

MacPaint save/download/cold-reopen passes in both128K and512K modes; MacWrite typing/save/download/cold-reopen passes in128K mode. See [VALIDATION.md](VALIDATION.md) for test evidence and limits. These results apply to the browser software emulator, not the FPGA.

## Architecture

```mermaid
flowchart LR
  ROM[Local ROM file] --> PICK[Browser file picker]
  DISK[Local boot disk] --> PICK
  PICK --> MEM[Private in-memory filesystem]
  MEM <--> CORE[Mini vMac 128K / 68000 / WebAssembly]
  INPUT[Computer mouse and keyboard] --> SDL[SDL2 browser adapter]
  SDL <--> CORE
  CORE --> SCREEN[512 x 342 canvas]
  CORE --> AUDIO[Browser audio]
  MEM --> DL[Download working disk]
```

## Source, license and rebuilding

The emulator integration and Mini vMac code are distributed under **GPL-2.0-only**; see [LICENSE](LICENSE). Mini vMac is principally Paul C. Pratt's work; this SDL2/Emscripten fork is from [yksoft1/minivmac-em](https://github.com/yksoft1/minivmac-em), pinned at `c8561015d9679572c507b276eec78eb29474f1f3`. ROMs, System/Finder, MacPaint, MacWrite and other packaged media retain their original rights and are not relicensed under GPL. Full core sources, configuration generator and generated 128K configuration are included in `vendor/src`, `vendor/setup`, and `vendor/cfg`. Original copyright notices are preserved.

Our new work is the file-picker UI, safe local-only server, download workflow, reproducible build command, tests and documentation. Core adaptations replace obsolete `emscripten_sleep_with_yield` with modern `emscripten_sleep` (Asyncify), flush completed disk writes so browser downloads see them, and expose insertion/status APIs for two guest-controlled drives. The new JavaScript retains ejected working copies and exports an uncompressed ZIP with CRC32 checksums. The 128K configuration was generated with the upstream tool using `-t lx64 -api sd2 -m 128K`; its fixed-width C integer types are compatible with the wasm32 compilation. No Mac ROM or applications are compiled into the module.

Built with **Emscripten 3.1.74** and its SDL2 port. Install/activate that SDK using the [official Emscripten SDK](https://github.com/emscripten-core/emsdk), then:

```bash
source /path/to/emsdk/emsdk_env.sh
./build.sh
```

The generated JavaScript/WebAssembly are included, so normal users do not need a compiler. When redistributing modified builds, preserve the GPL license and provide the corresponding source. Emscripten/SDL dependencies retain their upstream licenses; see [THIRD_PARTY.md](THIRD_PARTY.md).

## Optional 512K machine

The default is **128K**. If needed, open `512.html` instead. It boots automatically too. This is the same original-ROM machine with 512 KiB RAM, generated by upstream `-m 128K -mem 512K`. It still uses the 64 KiB original ROM and raw 400K disks. This removes the 128K memory ceiling for compatible software, but does not make newer Mac software universally compatible. Dark Castle itself has not been tested in this browser build. Download your working disk before switching modes.

Rebuild it with `./build.sh 512`; the default `./build.sh` builds 128K. Both configurations and binaries are included.


### In-screen menus and disk names

![Two disks in Finder, compact desktop interface](evidence/live-disks-desktop.png)

The **Disks** menu combines the installed library and this session’s working copies. **Downloads** exports the selected disk or all working copies. Both menus sit over the right end of the Mac display’s menu bar; they are browser controls, not patches to Finder. Original guest menus remain on the left. Load a downloaded working disk through **Disks → Load disk file…**. Help and source credits are in this README rather than around the display. Disks refreshes the local library on every opening, so valid images added to the project’s `games/` folder appear without rebooting. A hosted static catalog updates when the site is republished. Arrow keys navigate these menus; Escape or clicking outside closes them. If an already-open session still shows the old Write/Paint names, download your work and refresh once to load the corrected master images. Routine software disk changes do not require refresh.


## Display and personalized About box

The display uses whole physical pixels at the current browser zoom/display density. This preserves the original black-and-white checkerboard that appears gray, without fractional-scaling bands. Resize the window to choose the largest whole-pixel scale that fits. On screens narrower than 512 physical pixels the native display scrolls instead of resampling. **Downloads → Instructions/credits** opens a Macintosh-style window on the screen, using the original Chicago typeface, a striped title bar and five readable pages. Use Previous/Next, the top-left close box, or Escape. The final credits page links to project source and downloads the full GPL license and third-party notices without opening another tab.

The browser-served copy of the known Finder 1.0 displays “JMR's Macintosh Finder” and “(c) 1984 JMR Enterprises” in its actual About dialog. `software/personalize_finder.py` applies this requested cosmetic customization to copies only; unknown Finder versions and original master disks remain untouched. This personalized text does not change authorship or licensing: the original Finder is Apple's software, and original/upstream credits remain in [THIRD_PARTY.md](THIRD_PARTY.md).

The right screen corners mirror the original left corner pixels. This prevents the host menu from squaring off the upper-right corner and matches the lower-right curve without resampling the desktop.


The real Happy Mac startup frame remains on screen for four extra seconds before boot continues. The core uses its existing stopped-clock path during that pause.

About the Finder includes the supplied Enterprise logo between the JMR title and copyright text. The browser displays the original supplied asset as a monochrome presentation layer only when both text lines of the real guest About dialog match; clicking still reaches the Mac and dismisses the dialog. This logo layer is browser-specific, not embedded into the FPGA's disk image.

Host menus and help use the original ROM arrow at native display scale. Mouse movement updates the guest cursor beneath host controls; clicks on those controls stay with the host UI. The computer pointer returns outside the Macintosh screen.
