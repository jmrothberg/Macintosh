# Third-party components

- Mini vMac 36.04, Paul C. Pratt and contributors; SDL2/Emscripten fork by yksoft1: https://github.com/yksoft1/minivmac-em at c8561015d9679572c507b276eec78eb29474f1f3. GPL version 2. Corresponding source is included under vendor. License: LICENSE.
- Emscripten 3.1.74 compiler/runtime: https://github.com/emscripten-core/emscripten/tree/3.1.74. MIT and University of Illinois/NCSA licenses; text in vendor/EMSCRIPTEN-LICENSE.txt. This runtime contributes generated JavaScript and libc support.
- SDL2 Emscripten port (SDL release-2.30.9 selected by Emscripten's port specification): https://github.com/libsdl-org/SDL. zlib license, text in vendor/SDL-LICENSE.txt. Actual selected version is recorded in build provenance; the compiler's pinned port defines the exact source archive.

No ROM, system disk, application disk or third-party prebuilt demo disk is distributed here. Screenshots are captures of this user's local software in the running emulator.


### Original Macintosh Chicago12 font

`assets/chicago-12.ttf` and `assets/chicago-12.json` reproduce the original System FONT12 bitmap as pixel outlines/bitmap data. This is Apple’s original font artwork, not new GPL-licensed emulator code; the project does not claim a GPL license or grant redistribution rights to that artwork. The parent project’s extraction script records the local source and conversion. The host Disks/Downloads menus use it at12 native Macintosh pixels, scaled with the display; glyph shapes already include their original weight, so no synthetic bold is applied.
