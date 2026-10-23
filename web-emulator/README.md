# Macintosh in your browser

A fast **software emulator**, separate from the FPGA's RTL simulator. It runs an actual 68000 Macintosh 128K with your original 64 KiB ROM and 400K disk images. HTML and JavaScript provide the interface; Mini vMac compiled to WebAssembly executes the Macintosh. It is not an RTL translation and does not validate the FPGA hardware.

## Start

```bash
cd /home/jonathan/Macintosh/web-emulator
python3 serve.py
```

Open **http://127.0.0.1:8088** in Chrome or Firefox. Choose:

- ROM: `../roms/Macintosh-128K-28BA61CE.rom`
- Disk: `../disks/MacWrite-1.0-MacPaint-1.0.dsk`

Click **Start Macintosh**, double-click the Write/Paint disk, then double-click MacPaint or MacWrite. The server serves only this directory. The file picker reads files locally into browser memory; no upload endpoint, telemetry, remote dependency, or external account is used. Original files are never modified.

For a static web host, copy this folder (including `vendor/mac128.js` and `vendor/mac128.wasm`) to its document root. Serve `.wasm` as `application/wasm`. No special cross-origin isolation or backend is required. Users supply their own files through the picker. Do not upload proprietary ROMs or software with the site. No public deployment was performed.

## Mouse, keyboard and saving

Click inside the display. The computer mouse controls the Mac pointer; hold the left button to draw or drag. Keyboard events include key releases and modifiers. Alt maps to Command; Windows/Meta maps to Option. Control opens Mini vMac's own control menu. Browser/OS shortcuts may intercept some combinations.

The boot disk is writable **in memory**, not read-only. Save and quit within the Mac application, wait for Finder, then click **Download working disk**. Keep that downloaded `.dsk` and select it next time. Closing/reloading the page without downloading loses changes. Browser download does not force a Mac application to save an unsaved document. This implementation intentionally avoids invisible persistent storage or overwriting the source disk.

To change disks, download first and reload. This first build accepts one raw 409600-byte disk at startup; live disk swapping and larger images are not exposed. MacPaint Close leaves its tool palettes; File → Quit returns to Finder.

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

The entire web-emulator subtree is distributed under **GPL-2.0-only**; see [LICENSE](LICENSE). Mini vMac is principally Paul C. Pratt's work; this SDL2/Emscripten fork is from [yksoft1/minivmac-em](https://github.com/yksoft1/minivmac-em), pinned at `c8561015d9679572c507b276eec78eb29474f1f3`. Full core sources, configuration generator and generated 128K configuration are included in `vendor/src`, `vendor/setup`, and `vendor/cfg`. Original copyright notices are preserved.

Our new work is the file-picker UI, safe local-only server, download workflow, reproducible build command, tests and documentation. Core adaptations replace obsolete `emscripten_sleep_with_yield` with modern `emscripten_sleep` (Asyncify), and flush completed disk writes so browser downloads see them. The 128K configuration was generated with the upstream tool using `-t lx64 -api sd2 -m 128K`; its fixed-width C integer types are compatible with the wasm32 compilation. No Mac ROM or applications are compiled into the module.

Built with **Emscripten 3.1.74** and its SDL2 port. Install/activate that SDK using the [official Emscripten SDK](https://github.com/emscripten-core/emsdk), then:

```bash
source /path/to/emsdk/emsdk_env.sh
./build.sh
```

The generated JavaScript/WebAssembly are included, so normal users do not need a compiler. When redistributing modified builds, preserve the GPL license and provide the corresponding source. Emscripten/SDL dependencies retain their upstream licenses; see [THIRD_PARTY.md](THIRD_PARTY.md).

## Optional 512K machine

Use the **512K mode** link above the title, or open `512.html`. This is the same original-ROM machine with 512 KiB RAM, generated by upstream `-m 128K -mem 512K`. It still uses the 64 KiB original ROM and raw 400K disks. This removes the 128K memory ceiling for compatible software, but does not make newer Mac software universally compatible. Dark Castle itself has not been tested in this browser build. Download your working disk before switching modes.

Rebuild it with `./build.sh 512`; the default `./build.sh` builds 128K. Both configurations and binaries are included.
