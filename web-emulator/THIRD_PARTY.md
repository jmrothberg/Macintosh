# Third-party components

- Mini vMac 36.04, Paul C. Pratt and contributors; SDL2/Emscripten fork by yksoft1: https://github.com/yksoft1/minivmac-em at c8561015d9679572c507b276eec78eb29474f1f3. GPL version 2. Corresponding source is included under vendor. License: LICENSE.
- Emscripten 3.1.74 compiler/runtime: https://github.com/emscripten-core/emscripten/tree/3.1.74. MIT and University of Illinois/NCSA licenses; text in vendor/EMSCRIPTEN-LICENSE.txt. This runtime contributes generated JavaScript and libc support.
- SDL2 Emscripten port (SDL release-2.30.9 selected by Emscripten's port specification): https://github.com/libsdl-org/SDL. zlib license, text in vendor/SDL-LICENSE.txt. Actual selected version is recorded in build provenance; the compiler's pinned port defines the exact source archive.

The browser source and emulator binaries are in this folder. The local server supplies the installed original ROM and disk library; the hosted build packages those assets so it boots automatically. ROM, System/Finder, applications and game images retain their respective authors’ rights and are not covered by the emulator’s GPL license. Screenshots show software running in the emulator.

JMR integration includes the default library, live disk menus and retained working copies, downloads, input handling, in-screen help, whole-pixel display sizing, corner presentation and customized Finder About text. The browser executes the Mini vMac software CPU; the FPGA RTL implementation is a separate system.


### Original Macintosh Chicago12 font

`assets/chicago-12.ttf` and `assets/chicago-12.json` reproduce the original System FONT12 bitmap as pixel outlines/bitmap data. This is Apple’s original font artwork, not new GPL-licensed emulator code; the project does not claim a GPL license or grant redistribution rights to that artwork. The parent project’s extraction script records the local source and conversion. The host Disks/Downloads menus use it at12 native Macintosh pixels, scaled with the display; glyph shapes already include their original weight, so no synthetic bold is applied.


### About artwork and cursor

`assets/enterprise.webp` is the user's supplied ship artwork, preserved byte-for-byte. `assets/enterprise-native.png` is the 190×95 Macintosh bitmap made by `scripts/generate_about_logo.py`: the ship only, in black and white, with “JMR Enterprises” in Chicago 12. The NCC-1701 and USS ENTERPRISE lines on the source sheet are not copied. The same generator writes `rtl/board/mac_about_logo.vh`. The original and derivative artwork are not part of the emulator's GPL code. `assets/mac-arrow.json` records the original ROM's 16×16 cursor data/mask and hotspot from offset 0x58DE of the installed 64 KiB ROM; the browser draws that same cursor on host menus. The cursor artwork retains its original authorship.
